"""Sobres SOAP 1.1 armados a mano (sin zeep) y un contexto TLS compatible con los hosts de ARCA."""
from __future__ import annotations

import ssl
import xml.etree.ElementTree as ET

import httpx

from ..facturacion import FacturacionError

SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"


class ErrorTransporte(FacturacionError):
    """No hubo respuesta válida (red, timeout, HTTP inesperado). El resultado de la operación es incierto."""


class FaultSOAP(RuntimeError):
    """El servicio respondió con un SOAP Fault (respuesta recibida, operación no realizada)."""


def contexto_tls() -> ssl.SSLContext:
    # Los servidores de ARCA usan parámetros DH que OpenSSL 3 rechaza con el nivel de seguridad por
    # defecto (DH_KEY_TOO_SMALL). Se baja a SECLEVEL=1 SOLO para estos hosts; el certificado se verifica igual.
    ctx = ssl.create_default_context()
    ctx.set_ciphers("DEFAULT@SECLEVEL=1")
    return ctx


def sobre(cuerpo: str, ns: dict[str, str]) -> str:
    decl = "".join(f' xmlns:{k}="{v}"' for k, v in ns.items())
    return (f'<?xml version="1.0" encoding="UTF-8"?><soapenv:Envelope xmlns:soapenv="{SOAP_NS}"{decl}>'
            f"<soapenv:Header/><soapenv:Body>{cuerpo}</soapenv:Body></soapenv:Envelope>")


def llamar(cliente: httpx.Client, url: str, accion: str, cuerpo_xml: str) -> ET.Element:
    """POST del sobre y devuelve el Body. Fault -> FaultSOAP; red/timeout/HTTP raro -> ErrorTransporte."""
    try:
        r = cliente.post(url, content=cuerpo_xml.encode("utf-8"),
                         headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": f'"{accion}"'})
    except httpx.TimeoutException as exc:
        raise ErrorTransporte(f"timeout esperando a ARCA ({type(exc).__name__})") from exc
    except httpx.HTTPError as exc:
        raise ErrorTransporte(f"sin conexión con ARCA ({type(exc).__name__}: {exc})") from exc
    try:
        raiz = ET.fromstring(r.content)
    except ET.ParseError as exc:
        raise ErrorTransporte(f"respuesta de ARCA ilegible (HTTP {r.status_code})") from exc
    body = raiz.find(f"{{{SOAP_NS}}}Body")
    if body is None:
        raise ErrorTransporte(f"respuesta de ARCA sin Body (HTTP {r.status_code})")
    fault = body.find(f"{{{SOAP_NS}}}Fault")
    if fault is not None:
        raise FaultSOAP((fault.findtext("faultstring") or "SOAP Fault").strip())
    if r.status_code >= 400:
        raise ErrorTransporte(f"HTTP {r.status_code} de ARCA")
    return body


def texto(elem: ET.Element | None, ruta: str, default: str = "") -> str:
    """findtext ignorando namespaces: ruta 'A/B/C' por nombres locales."""
    if elem is None:
        return default
    actual = [elem]
    for parte in ruta.split("/"):
        actual = [h for e in actual for h in e.iter() if h is not e and h.tag.rsplit("}", 1)[-1] == parte][:1]
        if not actual:
            return default
    return (actual[0].text or default).strip()


def todos(elem: ET.Element | None, nombre: str) -> list[ET.Element]:
    return [] if elem is None else [h for h in elem.iter() if h.tag.rsplit("}", 1)[-1] == nombre]
