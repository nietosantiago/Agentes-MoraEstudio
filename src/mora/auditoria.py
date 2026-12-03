"""Registro de auditoría: quién propuso, quién decidió qué versión y qué efecto se ejecutó.

Clase 15: la auditoría no es tracing. El tracing se puede muestrear y sirve para diagnosticar; la
auditoría es evidencia completa y durable de decisiones y efectos. Cada evento tiene un id
determinista, así que un replay o la re-entrada de un nodo no lo duplica.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Literal

TipoEvento = Literal["propuesta", "decision", "aclaracion", "efecto"]


def huella(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:8]


def registrar(db, *, id: str, thread_id: str, turno: int, tipo: TipoEvento, actor: str,
              accion_id: str | None = None, version: int | None = None, accion_hash: str | None = None,
              detalle: dict[str, Any] | None = None) -> bool:
    """Devuelve True si el evento es nuevo (False si ya existía: replay)."""
    return bool(db.insert("auditoria", {
        "id": id, "thread_id": thread_id, "turno": turno, "tipo": tipo, "actor": actor,
        "accion_id": accion_id, "version": version, "accion_hash": accion_hash,
        "detalle": json.dumps(detalle or {}, ensure_ascii=False, default=str),
        "creado": datetime.now().isoformat(timespec="microseconds"),
    }, on_conflict_nothing=True))


def eventos(db, thread_id: str) -> list[dict[str, Any]]:
    filas = db.query("SELECT * FROM auditoria WHERE thread_id=? ORDER BY creado, id", (thread_id,))
    for f in filas:
        f["detalle"] = json.loads(f["detalle"] or "{}")
    return filas
