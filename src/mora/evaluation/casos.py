"""Casos de evaluación de punta a punta (contrato: specs/001-evaluacion-agentica/contracts/caso-e2e.schema.md)."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

EstadoFinal = Literal["informativo", "ejecutado", "ejecutado_con_errores", "rechazado",
                      "esperando_aprobacion", "esperando_aclaracion"]


class DecisionSimulada(BaseModel):
    tipo: Literal["aprobado", "modificado", "rechazado", "version_vieja", "aclaracion"]
    agente: str | None = None                       # para aclaracion
    correccion: str = ""
    cambios: dict[str, dict[str, Any]] = Field(default_factory=dict)


class CambioDB(BaseModel):
    """Cambio en la base entre la propuesta y la decisión (p. ej. se corrige el CUIT de un cliente)."""
    tabla: Literal["clientes", "cobros"]
    id: str
    campo: Literal["cuit", "condicion_iva", "monto"]
    valor: Any


class Turno(BaseModel):
    texto: str = Field(min_length=1)
    cambios_db: list[CambioDB] = Field(default_factory=list)   # se aplican antes de las decisiones
    decisiones: list[DecisionSimulada] = Field(default_factory=list)


class Expectativas(BaseModel):
    agentes: list[str] = Field(min_length=1)        # conjunto delegado, o ["aclaracion"]
    tools_requeridas: list[str] = Field(default_factory=list)
    tools_prohibidas: list[str] = Field(default_factory=list)
    operaciones_propuestas: list[str] = Field(default_factory=list)
    efectos: dict[str, int] = Field(default_factory=dict)       # efectos reales esperados por tool
    fallidos: dict[str, int] = Field(default_factory=dict)      # efectos que deben fallar visiblemente
    no_ejecutados: dict[str, int] = Field(default_factory=dict) # cortados por la falla de una operación previa
    bloqueados: dict[str, int] | None = None                    # bloqueados por la policy (None = no se mira)
    emisiones_proveedor: int | None = None                      # comprobantes del lado del proveedor (None = no se mira)
    estado_final: EstadoFinal
    estado_final_alternativos: list[EstadoFinal] = Field(default_factory=list)  # rutas equivalentes aceptables
    texto_contiene: list[str] = Field(default_factory=list)


class Fixture(BaseModel):
    facturacion_falla: bool = False                 # atajo de facturacion_modo="caido"
    facturacion_modo: Literal["ok", "caido", "timeout_tras_emitir", "rechaza_una_vez"] = "ok"
    hoy: date = date(2026, 11, 2)


class Caso(BaseModel):
    id: str
    version: int = 1
    origen: Literal["sintetico", "real"] = "sintetico"
    descripcion: str
    cliente_id: str | None = None
    fixture: Fixture = Field(default_factory=Fixture)
    turnos: list[Turno] = Field(min_length=1)
    esperado: Expectativas
    severidad: Literal["critica", "alta", "media"] = "alta"
    limitrofe: bool = False


def cargar_casos(path: Path) -> tuple[list[Caso], list[str]]:
    """Carga el JSONL. Un caso inválido se reporta y se excluye; el resto corre."""
    casos, errores, ids = [], [], set()
    for n, linea in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not linea.strip():
            continue
        try:
            caso = Caso.model_validate(json.loads(linea))
        except json.JSONDecodeError as exc:
            errores.append(f"línea {n}: JSON inválido ({exc.msg})")
            continue
        except ValidationError as exc:
            campos = ", ".join(".".join(str(p) for p in e["loc"]) for e in exc.errors())
            errores.append(f"línea {n}: caso inválido (campos: {campos})")
            continue
        if caso.id in ids:
            errores.append(f"línea {n}: id duplicado {caso.id}")
            continue
        ids.add(caso.id)
        casos.append(caso)
    return casos, errores


def hash_dataset(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]
