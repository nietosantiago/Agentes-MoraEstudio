"""WSAA: pide el ticket de acceso (token + sign, ~12 h) firmando un TRA con el certificado del emisor."""
from __future__ import annotations

import base64
import hashlib
import json
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.serialization import pkcs7

from .soap import FaultSOAP, llamar, sobre, texto

URLS = {"homologacion": "https://wsaahomo.afip.gov.ar/ws/services/LoginCms",
        "produccion": "https://wsaa.afip.gov.ar/ws/services/LoginCms"}
NS = "http://wsaa.view.sua.dvadac.desein.afip.gov"
ART = timezone(timedelta(hours=-3))


class ErrorCredenciales(RuntimeError):
    """Certificado, clave o autorización mal configurados: se informa al arrancar, no se emite."""


@dataclass
class Ticket:
    token: str
    sign: str
    vence: datetime

    def vigente(self, margen_s: int = 600) -> bool:
        return datetime.now(timezone.utc) + timedelta(seconds=margen_s) < self.vence


def cargar_credenciales(cert_path: Path, key_path: Path):
    for p, que in ((cert_path, "certificado (MORA_ARCA_CERT)"), (key_path, "clave privada (MORA_ARCA_KEY)")):
        if not p.is_file():
            raise ErrorCredenciales(f"no encuentro el {que}: {p}")
    try:
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    except ValueError as exc:
        raise ErrorCredenciales("el certificado no es un PEM válido (¿copiaste las líneas BEGIN/END?)") from exc
    try:
        key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    except (ValueError, TypeError) as exc:
        raise ErrorCredenciales("la clave privada no es un PEM válido o tiene contraseña") from exc
    if cert.public_key().public_numbers() != key.public_key().public_numbers():
        raise ErrorCredenciales("la clave privada no corresponde al certificado")
    return cert, key


def tra(servicio: str, ahora: datetime | None = None) -> bytes:
    ahora = (ahora or datetime.now(ART)).astimezone(ART).replace(microsecond=0)
    return (f'<?xml version="1.0" encoding="UTF-8"?><loginTicketRequest version="1.0"><header>'
            f"<uniqueId>{int(time.time())}</uniqueId>"
            f"<generationTime>{(ahora - timedelta(minutes=10)).isoformat()}</generationTime>"
            f"<expirationTime>{(ahora + timedelta(minutes=10)).isoformat()}</expirationTime>"
            f"</header><service>{servicio}</service></loginTicketRequest>").encode("utf-8")


def firmar(datos: bytes, cert, key) -> str:
    """CMS (PKCS#7 SignedData) con el contenido incluido, en base64: lo que espera LoginCms."""
    cms = pkcs7.PKCS7SignatureBuilder().set_data(datos).add_signer(cert, key, hashes.SHA256()) \
        .sign(serialization.Encoding.DER, [])
    return base64.b64encode(cms).decode("ascii")


class WSAA:
    def __init__(self, cliente: httpx.Client, ambiente: str, cert_path: Path, key_path: Path, cache_path: Path,
                 servicio: str = "wsfe"):
        self.cliente, self.ambiente, self.servicio = cliente, ambiente, servicio
        self.cert, self.key = cargar_credenciales(cert_path, key_path)
        self.cache_path = cache_path
        huella = self.cert.fingerprint(hashes.SHA256()).hex()[:16]
        self._clave_cache = f"{ambiente}|{servicio}|{huella}"
        self._ticket: Ticket | None = None

    def _leer_cache(self) -> Ticket | None:
        try:
            d = json.loads(self.cache_path.read_text(encoding="utf-8")).get(self._clave_cache)
            return Ticket(d["token"], d["sign"], datetime.fromisoformat(d["vence"])) if d else None
        except (OSError, ValueError, KeyError):
            return None

    def _guardar_cache(self, t: Ticket) -> None:
        try:
            todo = json.loads(self.cache_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            todo = {}
        todo[self._clave_cache] = {"token": t.token, "sign": t.sign, "vence": t.vence.isoformat()}
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(todo), encoding="utf-8")

    def ticket(self, forzar: bool = False) -> Ticket:
        if not forzar:
            for t in (self._ticket, self._leer_cache()):
                if t and t.vigente():
                    self._ticket = t
                    return t
        cms = firmar(tra(self.servicio), self.cert, self.key)
        cuerpo = sobre(f"<wsaa:loginCms><wsaa:in0>{cms}</wsaa:in0></wsaa:loginCms>", {"wsaa": NS})
        try:
            body = llamar(self.cliente, URLS[self.ambiente], "", cuerpo)
        except FaultSOAP as exc:
            msg = str(exc)
            if "ya posee un TA valido" in msg:
                raise ErrorCredenciales(
                    "ARCA dice que ya hay un ticket vigente pero no está en la caché local "
                    f"({self.cache_path.name}); esperá a que venza (máx. 12 h) o usá la misma carpeta de runtime") from exc
            raise ErrorCredenciales(f"WSAA rechazó el pedido de acceso: {msg}") from exc
        ret = texto(body, "loginCmsReturn")
        if not ret:
            raise ErrorCredenciales("WSAA respondió sin ticket de acceso")
        ta = ET.fromstring(ret.encode("utf-8"))
        t = Ticket(token=texto(ta, "token"), sign=texto(ta, "sign"),
                   vence=datetime.fromisoformat(texto(ta, "expirationTime")))
        self._ticket = t
        self._guardar_cache(t)
        return t

    @staticmethod
    def huella_publica(cert) -> str:
        return hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest()[:12]
