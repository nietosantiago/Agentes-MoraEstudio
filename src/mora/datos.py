"""Alta de clientes y obras desde la consola (datos maestros que carga la diseñadora).

No pasa por el grafo ni por la aprobación: es la diseñadora cargando sus propios datos, no un agente
actuando hacia afuera. Se valida todo lo que después usan las tools (CUIT y condición frente al IVA
para facturar, canal para avisar, fechas para los plazos).
"""
from __future__ import annotations

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

CANALES = Literal["email", "whatsapp", "instagram"]
CONDICIONES = Literal["consumidor_final", "monotributo", "responsable_inscripto"]
ETAPAS = Literal["relevamiento", "diseno", "documentacion", "ejecucion", "finalizada"]


class DatoInvalido(ValueError):
    pass


def cuit_valido(cuit: str) -> bool:
    d = re.sub(r"\D", "", cuit or "")
    if len(d) != 11:
        return False
    r = 11 - sum(int(a) * b for a, b in zip(d, (5, 4, 3, 2, 7, 6, 5, 4, 3, 2))) % 11
    return {11: 0, 10: 9}.get(r, r) == int(d[-1])


def _texto(v: str | None) -> str | None:
    v = (v or "").strip()
    return v or None


class ClienteNuevo(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    email: str | None = Field(default=None, max_length=200)
    telefono: str | None = Field(default=None, max_length=40)
    ciudad: str | None = Field(default=None, max_length=80)
    canal_preferido: CANALES = "email"
    cuit: str | None = Field(default=None, max_length=20)
    condicion_iva: CONDICIONES = "consumidor_final"

    @field_validator("nombre", "email", "telefono", "ciudad", "cuit", mode="before")
    @classmethod
    def _limpiar(cls, v):
        return _texto(v) if isinstance(v, str) or v is None else v

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("el e-mail no tiene un formato válido")
        return v

    @field_validator("cuit")
    @classmethod
    def _cuit(cls, v):
        if v and not cuit_valido(v):
            raise ValueError("el CUIT no es válido (11 dígitos con dígito verificador correcto)")
        if v:
            d = re.sub(r"\D", "", v)
            return f"{d[:2]}-{d[2:10]}-{d[10]}"
        return v

    @model_validator(mode="after")
    def _contacto(self):
        if self.condicion_iva != "consumidor_final" and not self.cuit:
            raise ValueError("para monotributo o responsable inscripto hace falta el CUIT (para facturar)")
        canal = {"email": self.email, "whatsapp": self.telefono, "instagram": True}[self.canal_preferido]
        if not canal:
            raise ValueError(f"falta el dato de contacto para el canal preferido ({self.canal_preferido})")
        return self


class ObraNueva(BaseModel):
    cliente_id: str
    nombre: str = Field(min_length=2, max_length=160)
    direccion: str | None = Field(default=None, max_length=200)
    etapa: ETAPAS = "relevamiento"
    inicio: date | None = None
    entrega_prevista: date | None = None
    publicable: bool = False
    notas: str | None = Field(default=None, max_length=1000)

    @field_validator("nombre", "direccion", "notas", mode="before")
    @classmethod
    def _limpiar(cls, v):
        return _texto(v) if isinstance(v, str) or v is None else v

    @field_validator("inicio", "entrega_prevista", mode="before")
    @classmethod
    def _fecha_vacia(cls, v):
        return None if v == "" else v

    @model_validator(mode="after")
    def _fechas(self):
        if self.inicio and self.entrega_prevista and self.entrega_prevista < self.inicio:
            raise ValueError("la entrega prevista es anterior al inicio")
        return self


def _siguiente_id(db, tabla: str, prefijo: str) -> str:
    nums = [int(m.group(1)) for r in db.query(f"SELECT id FROM {tabla}")
            if (m := re.fullmatch(rf"{prefijo}-(\d+)", r["id"]))]
    return f"{prefijo}-{max(nums, default=0) + 1:02d}"


def crear_cliente(db, c: ClienteNuevo) -> dict:
    if c.cuit and db.one("SELECT id FROM clientes WHERE cuit=?", (c.cuit,)):
        raise DatoInvalido(f"ya existe un cliente con el CUIT {c.cuit}")
    if db.one("SELECT id FROM clientes WHERE lower(nombre)=lower(?)", (c.nombre,)):
        raise DatoInvalido(f"ya existe un cliente llamado {c.nombre}")
    fila = {"id": _siguiente_id(db, "clientes", "CLI"), **c.model_dump()}
    fila["cuit"] = fila["cuit"] or ""
    db.insert("clientes", fila)
    return fila


def crear_obra(db, o: ObraNueva) -> dict:
    if not db.one("SELECT id FROM clientes WHERE id=?", (o.cliente_id,)):
        raise DatoInvalido(f"no existe el cliente {o.cliente_id}")
    fila = {"id": _siguiente_id(db, "obras", "OBR"), **o.model_dump()}
    fila.update(inicio=o.inicio.isoformat() if o.inicio else None,
                entrega_prevista=o.entrega_prevista.isoformat() if o.entrega_prevista else None,
                publicable=int(o.publicable))
    db.insert("obras", fila)
    return fila
