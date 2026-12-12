"""Integración de facturación electrónica detrás de una interfaz.

La integración real es ARCA directo (WSFEv1, homologación): `integrations/arca`, se activa con
MORA_FACTURACION=arca. Sin eso se usa MockFacturacion, que respeta el mismo contrato y marca cada
comprobante como MOCK.

Contrato de errores: `FacturacionRechazada` = no se emitió (definitivo); `FacturacionError` = resultado
incierto (pudo emitirse). Ante un resultado incierto nunca se vuelve a emitir sin `consultar` antes.
"""
from __future__ import annotations

import hashlib
import json
from typing import Protocol

from pydantic import BaseModel


class FacturacionError(RuntimeError):
    """Resultado INCIERTO: el servicio pudo haber emitido aunque no llegó la respuesta (timeout, caída)."""


class FacturacionRechazada(FacturacionError):
    """Rechazo DEFINITIVO del servicio (datos del receptor, importe, etc.): no se emitió nada."""


class Comprobante(BaseModel):
    numero: str
    tipo: str
    cae: str
    proveedor: str
    cae_vto: str | None = None  # vencimiento del CAE (AAAAMMDD), solo proveedores reales
    recuperado: bool = False   # True si se encontró consultando al proveedor, sin volver a emitir
    datos: dict | None = None  # datos fiscales con los que el proveedor lo registró (para comparar al recuperar)


class FacturacionProvider(Protocol):
    name: str

    def emitir(self, *, datos: dict, concepto: str, idempotency_key: str) -> Comprobante:
        """`datos`: los DatosFiscales aprobados. El proveedor arma el pedido SOLO con ellos."""
        ...

    def consultar(self, idempotency_key: str) -> Comprobante | None:
        """Busca en el proveedor un comprobante ya emitido con esa clave. None = no se emitió."""
        ...


class MockFacturacion:
    """Simula la API con su propio registro "del lado del proveedor" (`mock_proveedor_emitidos`).

    Modos (para tests y evaluación):
    - ``ok``: emite con numeración correlativa y CAE ficticio (marcado MOCK, sin validez fiscal).
    - ``caido``: no responde (`FacturacionError`, no emite).
    - ``timeout_tras_emitir``: la primera vez emite y pierde la respuesta; después responde normal.
    - ``rechaza_una_vez``: la primera vez rechaza por datos del receptor; después emite.
    """

    name = "mock"

    def __init__(self, db, punto_venta: str = "0001", fallar: bool = False, modo: str = "ok"):
        self.db, self.pv = db, punto_venta
        self.modo = "caido" if fallar else modo
        self._fallas = 0

    def _siguiente(self) -> str:
        nums = [int(r["numero"].split("-")[-1]) for r in self.db.query("SELECT numero FROM facturas")]
        nums += [int(r["numero"].split("-")[-1]) for r in self.db.query("SELECT numero FROM mock_proveedor_emitidos")]
        return f"C-{self.pv}-{(max(nums, default=0) + 1):08d}"

    def emitir(self, *, datos, concepto, idempotency_key) -> Comprobante:
        monto = datos["importe"]
        if self.modo == "caido":
            raise FacturacionError("servicio de facturación no disponible (simulado)")
        if monto <= 0:
            raise FacturacionRechazada("monto inválido")
        if self.modo == "rechaza_una_vez" and not self._fallas:
            self._fallas += 1
            raise FacturacionRechazada("10015: datos del receptor inválidos (simulado)")
        comp = Comprobante(numero=self._siguiente(), tipo="C", proveedor=self.name,
                           cae="MOCK-" + hashlib.sha1(f"{idempotency_key}|{self._fallas}".encode()).hexdigest()[:10].upper())
        self.db.insert("mock_proveedor_emitidos", {"idempotency_key": idempotency_key, "numero": comp.numero,
                                                   "cae": comp.cae, "monto": monto,
                                                   "datos": json.dumps(datos, sort_keys=True)})
        if self.modo == "timeout_tras_emitir" and not self._fallas:
            self._fallas += 1
            raise FacturacionError("timeout esperando la respuesta del servicio (simulado)")
        return comp

    def consultar(self, idempotency_key: str) -> Comprobante | None:
        if self.modo == "caido":
            raise FacturacionError("servicio de facturación no disponible (simulado)")
        r = self.db.one("SELECT * FROM mock_proveedor_emitidos WHERE idempotency_key=? ORDER BY numero LIMIT 1",
                        (idempotency_key,))
        if not r:
            return None
        return Comprobante(numero=r["numero"], tipo="C", cae=r["cae"], proveedor=self.name, recuperado=True,
                           datos=json.loads(r["datos"]) if r.get("datos") else None)
