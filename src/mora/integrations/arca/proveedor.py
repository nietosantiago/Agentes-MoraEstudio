"""ArcaFacturacion: implementa FacturacionProvider contra WSFEv1 (homologación).

Flujo de una emisión (la reserva por clave de negocio la crea `tools/administrativo.emitir_factura`):

1. ticket WSAA (caché local);
2. N = último autorizado + 1, y se GUARDA N en la reserva ANTES de pedir el CAE;
3. FECAESolicitar(N, datos aprobados) → "A": Comprobante | "R"/errores: FacturacionRechazada |
   red/timeout: FacturacionError (incierto: el próximo intento llama a `consultar`).

`consultar(clave)` busca N en la reserva y pregunta a ARCA por ese número (FECompConsultar). Devuelve
los datos con los que ARCA lo registró para que el llamador los compare con los aprobados.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import httpx

from ..facturacion import Comprobante, FacturacionError, FacturacionRechazada
from .soap import ErrorTransporte, FaultSOAP, contexto_tls
from .wsaa import WSAA, ErrorCredenciales
from .wsfe import COD_TOKEN_INVALIDO, WSFE, ErrorWSFE

TIPO_C = 11


@dataclass(frozen=True)
class ConfigArca:
    cuit: str
    cert: Path
    key: Path
    ambiente: str = "homologacion"
    punto_venta: int = 1
    cache_ta: Path = Path("data/runtime/arca_ta.json")
    timeout_s: float = 30.0

    def validar(self) -> None:
        if self.ambiente != "homologacion":
            raise ErrorCredenciales("solo está habilitado el ambiente de homologación (MORA_ARCA_AMBIENTE)")
        if not (self.cuit.isdigit() and len(self.cuit) == 11):
            raise ErrorCredenciales("MORA_ARCA_CUIT tiene que ser el CUIT del emisor: 11 dígitos, sin guiones")


def numero_fmt(pv: int, n: int) -> str:
    return f"C-{pv:04d}-{n:08d}"


def numero_parse(s: str) -> tuple[int, int]:
    _, pv, n = s.split("-")
    return int(pv), int(n)


class ArcaFacturacion:
    name = "arca-homologacion"

    def __init__(self, db, cfg: ConfigArca, transport: httpx.BaseTransport | None = None):
        cfg.validar()
        self.db, self.cfg = db, cfg
        self.cliente = httpx.Client(timeout=cfg.timeout_s, transport=transport,
                                    verify=True if transport else contexto_tls())
        self.wsaa = WSAA(self.cliente, cfg.ambiente, cfg.cert, cfg.key, cfg.cache_ta)
        self.wsfe = WSFE(self.cliente, cfg.ambiente, cfg.cuit)

    # ---------------------------------------------------------------- utilidades
    def _con_ticket(self, fn):
        """Ejecuta fn(ticket); si ARCA dice que el ticket venció, lo renueva UNA vez y repite.
        Es seguro repetir: con el token inválido ARCA no procesó nada."""
        try:
            return fn(self._ticket())
        except ErrorWSFE as exc:
            if exc.codigos & COD_TOKEN_INVALIDO:
                return fn(self._ticket(forzar=True))
            raise

    def _ticket(self, forzar: bool = False):
        try:
            return self.wsaa.ticket(forzar=forzar)
        except ErrorTransporte:
            raise
        except ErrorCredenciales as exc:  # sin ticket no se llegó a emitir: definitivo
            raise FacturacionRechazada(str(exc)) from exc

    def _reservar_numero(self, clave: str, numero: str) -> None:
        self.db.execute("UPDATE comprobantes_fiscales SET numero=? WHERE idempotency_key=?", (numero, clave))

    # ---------------------------------------------------------------- interfaz
    def emitir(self, *, datos: dict, concepto: str, idempotency_key: str) -> Comprobante:
        pv, tipo = int(datos["punto_venta"]), int(datos["tipo_cbte"])
        if tipo != TIPO_C:
            raise FacturacionRechazada(f"tipo de comprobante no soportado: {tipo} (solo Factura C)")
        try:  # antes de pedir el CAE: un error acá es definitivo (todavía no se pidió nada)
            n = self._con_ticket(lambda t: self.wsfe.ultimo_autorizado(t, pv, tipo)) + 1
        except (ErrorWSFE, FaultSOAP) as exc:
            raise FacturacionRechazada(f"no se pudo obtener el próximo número: {exc}") from exc
        except ErrorTransporte as exc:
            raise FacturacionRechazada(f"ARCA no responde; no se pidió el CAE ({exc})") from exc
        numero = numero_fmt(pv, n)
        self._reservar_numero(idempotency_key, numero)  # queda registrado ANTES de pedir el CAE
        try:
            r = self._con_ticket(lambda t: self.wsfe.solicitar_cae(t, n, datos))
        except ErrorWSFE as exc:
            raise FacturacionRechazada(str(exc)) from exc
        except FaultSOAP as exc:
            raise FacturacionRechazada(f"ARCA: {exc}") from exc
        except ErrorTransporte as exc:  # el pedido pudo haber llegado: incierto
            raise FacturacionError(f"sin respuesta de ARCA al pedir el CAE de {numero} ({exc})") from exc
        if r.resultado != "A" or not r.cae:
            detalle = "; ".join(f"{c}: {m}" for c, m in r.observaciones) or f"resultado {r.resultado}"
            raise FacturacionRechazada(f"ARCA rechazó {numero}: {detalle}")
        return Comprobante(numero=numero, tipo="C", cae=r.cae, proveedor=self.name, cae_vto=r.cae_vto,
                           datos=dict(datos))

    def consultar(self, idempotency_key: str) -> Comprobante | None:
        fila = self.db.one("SELECT numero FROM comprobantes_fiscales WHERE idempotency_key=?", (idempotency_key,))
        if not fila or not fila["numero"]:
            return None  # nunca se llegó a reservar número: no se pidió el CAE
        pv, n = numero_parse(fila["numero"])
        try:
            g = self._con_ticket(lambda t: self.wsfe.consultar(t, pv, TIPO_C, n))
        except (ErrorWSFE, FaultSOAP, ErrorTransporte, FacturacionRechazada) as exc:
            raise FacturacionError(f"no se pudo consultar {fila['numero']} en ARCA ({exc})") from exc
        if g is None:
            return None
        cae, cae_vto = g.pop("cae"), g.pop("cae_vto")
        return Comprobante(numero=fila["numero"], tipo="C", cae=cae, proveedor=self.name, recuperado=True,
                           cae_vto=cae_vto, datos=g)

    # ---------------------------------------------------------------- diagnóstico
    def chequear(self) -> dict:
        """Para `mora arca-check`: estado de servidores, ticket y último número. No emite nada."""
        estado = self.wsfe.dummy()
        t = self.wsaa.ticket()
        ultimo = self._con_ticket(lambda tk: self.wsfe.ultimo_autorizado(tk, self.cfg.punto_venta, TIPO_C))
        return {"servidores": estado, "ticket_vence": t.vence.isoformat(), "punto_venta": self.cfg.punto_venta,
                "ultimo_comprobante_c": ultimo}
