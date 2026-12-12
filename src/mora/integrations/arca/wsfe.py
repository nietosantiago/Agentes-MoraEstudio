"""WSFEv1: último comprobante, solicitud de CAE y consulta de un comprobante emitido."""
from __future__ import annotations

from dataclasses import dataclass, field

import httpx

from .soap import llamar, sobre, texto, todos

URLS = {"homologacion": "https://wswhomo.afip.gov.ar/wsfev1/service.asmx",
        "produccion": "https://servicios1.afip.gov.ar/wsfev1/service.asmx"}
NS = "http://ar.gov.afip.dif.FEV1/"
COD_TOKEN_INVALIDO = {"600", "601"}   # ticket vencido o inválido: se renueva una vez
COD_NO_EXISTE = "602"                 # FECompConsultar: no hay comprobante con esos parámetros


class ErrorWSFE(RuntimeError):
    """ARCA respondió con errores (la respuesta llegó: no es un resultado incierto)."""

    def __init__(self, errores: list[tuple[str, str]]):
        self.errores = errores
        super().__init__("; ".join(f"ARCA {c}: {m}" for c, m in errores))

    @property
    def codigos(self) -> set[str]:
        return {c for c, _ in self.errores}


@dataclass
class ResultadoCAE:
    resultado: str                       # "A" aprobado | "R" rechazado | "P" parcial
    cae: str = ""
    cae_vto: str = ""
    observaciones: list[tuple[str, str]] = field(default_factory=list)


def _fecha(iso: str) -> str:
    return iso.replace("-", "")


def _importe(x: float) -> str:
    return f"{x:.2f}"


class WSFE:
    def __init__(self, cliente: httpx.Client, ambiente: str, cuit: str):
        self.cliente, self.url, self.cuit = cliente, URLS[ambiente], cuit

    def _auth(self, ticket) -> str:
        return (f"<ar:Auth><ar:Token>{ticket.token}</ar:Token><ar:Sign>{ticket.sign}</ar:Sign>"
                f"<ar:Cuit>{self.cuit}</ar:Cuit></ar:Auth>")

    def _llamar(self, metodo: str, interior: str):
        body = llamar(self.cliente, self.url, NS + metodo, sobre(f"<ar:{metodo}>{interior}</ar:{metodo}>", {"ar": NS}))
        res = next(iter(todos(body, f"{metodo}Result")), None)
        errores = [(texto(e, "Code"), texto(e, "Msg")) for e in todos(res, "Err")]
        return res, errores

    def dummy(self) -> dict[str, str]:
        res, _ = self._llamar("FEDummy", "")
        return {k: texto(res, k) for k in ("AppServer", "DbServer", "AuthServer")}

    def ultimo_autorizado(self, ticket, pto_vta: int, cbte_tipo: int) -> int:
        res, errores = self._llamar("FECompUltimoAutorizado",
                                    f"{self._auth(ticket)}<ar:PtoVta>{pto_vta}</ar:PtoVta><ar:CbteTipo>{cbte_tipo}</ar:CbteTipo>")
        if errores:
            raise ErrorWSFE(errores)
        return int(texto(res, "CbteNro", "0") or 0)

    def solicitar_cae(self, ticket, numero: int, d: dict) -> ResultadoCAE:
        """Arma el pedido SOLO con los datos fiscales aprobados `d` (DatosFiscales)."""
        f = _fecha(d["fecha_cbte"])
        det = (f"<ar:FECAEDetRequest><ar:Concepto>2</ar:Concepto><ar:DocTipo>{d['doc_tipo']}</ar:DocTipo>"
               f"<ar:DocNro>{d['doc_nro']}</ar:DocNro><ar:CbteDesde>{numero}</ar:CbteDesde>"
               f"<ar:CbteHasta>{numero}</ar:CbteHasta><ar:CbteFch>{f}</ar:CbteFch>"
               f"<ar:ImpTotal>{_importe(d['importe'])}</ar:ImpTotal><ar:ImpTotConc>0</ar:ImpTotConc>"
               f"<ar:ImpNeto>{_importe(d['importe'])}</ar:ImpNeto><ar:ImpOpEx>0</ar:ImpOpEx>"
               f"<ar:ImpTrib>0</ar:ImpTrib><ar:ImpIVA>0</ar:ImpIVA><ar:FchServDesde>{f}</ar:FchServDesde>"
               f"<ar:FchServHasta>{f}</ar:FchServHasta><ar:FchVtoPago>{f}</ar:FchVtoPago>"
               f"<ar:MonId>PES</ar:MonId><ar:MonCotiz>1</ar:MonCotiz>"
               f"<ar:CondicionIVAReceptorId>{d['condicion_iva_receptor']}</ar:CondicionIVAReceptorId>"
               f"</ar:FECAEDetRequest>")
        cab = (f"<ar:FeCabReq><ar:CantReg>1</ar:CantReg><ar:PtoVta>{d['punto_venta']}</ar:PtoVta>"
               f"<ar:CbteTipo>{d['tipo_cbte']}</ar:CbteTipo></ar:FeCabReq>")
        res, errores = self._llamar("FECAESolicitar",
                                    f"{self._auth(ticket)}<ar:FeCAEReq>{cab}<ar:FeDetReq>{det}</ar:FeDetReq></ar:FeCAEReq>")
        resp_det = next(iter(todos(res, "FECAEDetResponse")), None)
        obs = [(texto(o, "Code"), texto(o, "Msg")) for o in todos(resp_det, "Obs")]
        resultado = texto(resp_det, "Resultado") or texto(res, "Resultado")
        if errores and resultado != "A":
            raise ErrorWSFE(errores + obs)
        return ResultadoCAE(resultado=resultado or "R", cae=texto(resp_det, "CAE"),
                            cae_vto=texto(resp_det, "CAEFchVto"), observaciones=obs)

    def consultar(self, ticket, pto_vta: int, cbte_tipo: int, numero: int) -> dict | None:
        """Devuelve el comprobante en el formato de DatosFiscales (+ cae, cae_vto) o None si no existe."""
        res, errores = self._llamar(
            "FECompConsultar", f"{self._auth(ticket)}<ar:FeCompConsReq><ar:CbteTipo>{cbte_tipo}</ar:CbteTipo>"
                               f"<ar:CbteNro>{numero}</ar:CbteNro><ar:PtoVta>{pto_vta}</ar:PtoVta></ar:FeCompConsReq>")
        if errores:
            if COD_NO_EXISTE in {c for c, _ in errores}:
                return None
            raise ErrorWSFE(errores)
        g = next(iter(todos(res, "ResultGet")), None)
        if g is None:
            return None
        f = texto(g, "CbteFch")
        cond = texto(g, "CondicionIVAReceptorId")
        return {"tipo_cbte": int(texto(g, "CbteTipo", str(cbte_tipo))), "punto_venta": int(texto(g, "PtoVta", str(pto_vta))),
                "doc_tipo": int(texto(g, "DocTipo", "0")), "doc_nro": texto(g, "DocNro", "0"),
                "condicion_iva_receptor": int(cond) if cond else None,
                "fecha_cbte": f"{f[:4]}-{f[4:6]}-{f[6:8]}" if len(f) == 8 else f,
                "importe": round(float(texto(g, "ImpTotal", "0")), 2),
                "cae": texto(g, "CodAutorizacion"), "cae_vto": texto(g, "FchVto")}
