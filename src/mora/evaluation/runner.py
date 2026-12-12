"""Ejecuta un caso de punta a punta por el mismo MoraService que usa la API (research.md R1).

Cada caso corre con una base SQLite y un checkpointer nuevos en un directorio temporal: los
efectos de un caso no contaminan al siguiente. Las decisiones humanas se simulan según el caso.
"""
from __future__ import annotations

import shutil
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field

from .. import auditoria
from ..config import Settings
from ..contracts import AGENTES
from ..deps import Deps
from ..integrations.facturacion import MockFacturacion
from ..llm.base import LLMProvider
from ..service import Conflicto, MoraService
from .casos import Caso, DecisionSimulada

HASH_VIEJO = "version-vieja-0000"


class Trayectoria(BaseModel):
    agentes_delegados: list[str] = Field(default_factory=list)   # unión de delegaciones de todos los turnos
    pregunto_aclaracion: bool = False
    tools_usadas: list[str] = Field(default_factory=list)
    operaciones_propuestas: list[str] = Field(default_factory=list)
    decisiones: list[str] = Field(default_factory=list)
    efectos: dict[str, int] = Field(default_factory=dict)         # ejecutadas por tool
    fallidos: dict[str, int] = Field(default_factory=dict)
    bloqueados: dict[str, int] = Field(default_factory=dict)
    no_ejecutados: dict[str, int] = Field(default_factory=dict)
    estado_final: str = ""
    errores_agentes: list[str] = Field(default_factory=list)
    texto: str = ""


class EjecucionCaso(BaseModel):
    caso_id: str
    repeticion: int
    variante: str
    trayectoria: Trayectoria
    eventos: list[dict[str, Any]]           # auditoría completa del caso
    ledger: list[dict[str, Any]]            # tabla efectos
    emisiones_proveedor: list[dict[str, Any]] = Field(default_factory=list)  # lo que emitió el proveedor simulado
    pasos: int
    latencia_activa_ms: float
    llamadas_llm: int
    tokens_in: int
    tokens_out: int
    costo_usd: float | None                 # None = desconocido (hubo LLM sin tokens medidos)
    fallbacks_llm: int = 0                  # nodos que debían usar el LLM y cayeron a reglas
    completados_reglas: int = 0             # el LLM respondió pero la propuesta la completó la red de reglas
    motivos_fallback: list[str] = Field(default_factory=list)
    error: str | None = None                # excepción no controlada al ejecutar
    decisiones_no_aplicadas: list[str] = Field(default_factory=list)


def _aplicar(svc: MoraService, th: str, v: dict, d: DecisionSimulada, hashes_previos: list[str]) -> dict:
    p = v["pendiente"]
    if d.tipo == "aclaracion":
        return svc.aclarar(th, d.agente)
    if d.tipo == "version_vieja":
        viejo = hashes_previos[-1] if hashes_previos else HASH_VIEJO
        return svc.decidir(th, {"decision": "aprobado", "accion_hash": viejo, "actor": "eval"})
    body = {"decision": d.tipo, "accion_hash": p["accion_hash"], "actor": "eval"}
    if d.tipo == "modificado":
        body.update(correccion=d.correccion, cambios=d.cambios)
    return svc.decidir(th, body)


def _trayectoria(svc: MoraService, th: str, deps: Deps) -> tuple[Trayectoria, list[dict], dict]:
    state = svc.graph.get_state({"configurable": {"thread_id": th}}).values or {}
    trazas = state.get("trazas", [])
    eventos = auditoria.eventos(deps.db, th)
    t = Trayectoria()
    for tr in trazas:
        if tr["nodo"] in AGENTES:
            if tr["nodo"] not in t.agentes_delegados:  # delegación observada: agentes que realmente corrieron
                t.agentes_delegados.append(tr["nodo"])
            for tool in tr.get("tools", []):
                if tool not in t.tools_usadas:
                    t.tools_usadas.append(tool)
            t.errores_agentes += tr.get("errores", [])
    for e in eventos:
        det = e["detalle"]
        if e["tipo"] == "aclaracion":
            t.pregunto_aclaracion = True
        elif e["tipo"] == "propuesta":
            for op in det.get("operaciones", []):
                if op not in t.operaciones_propuestas:
                    t.operaciones_propuestas.append(op)
        elif e["tipo"] == "decision":
            t.decisiones.append(det.get("resultado", ""))
        elif e["tipo"] == "efecto":
            destino = {"ejecutada": t.efectos, "fallida": t.fallidos, "bloqueada": t.bloqueados,
                       "no_ejecutada": t.no_ejecutados}.get(det["estado"])
            if destino is not None:
                destino[det["tool"]] = destino.get(det["tool"], 0) + 1
    vista = svc.vista(th)
    t.estado_final = vista["estado"]
    if vista["pendiente"] and vista["pendiente"]["tipo"] == "aclaracion":
        t.pregunto_aclaracion = True
    t.texto = "\n".join(m["texto"] for m in vista["mensajes"] if m["rol"] != "diseñadora")
    return t, trazas, vista


def ejecutar_caso(caso: Caso, base: Settings, variante: str, llm: LLMProvider | None,
                  repeticion: int = 1) -> EjecucionCaso:
    tmp = Path(tempfile.mkdtemp(prefix=f"eval-{caso.id}-"))
    try:
        s = replace(base, runtime_dir=tmp, database_url="", hoy=caso.fixture.hoy,
                    llm="gemini" if llm is not None else "local", facturacion="mock")
        deps = Deps.build(s, llm=llm)
        if llm is None:
            deps.llm = None  # modo local explícito aunque el entorno tenga MORA_LLM=gemini
        modo = "caido" if caso.fixture.facturacion_falla else caso.fixture.facturacion_modo
        if modo != "ok":
            deps.facturacion = MockFacturacion(deps.db, modo=modo)
        svc = MoraService(deps, InMemorySaver())
        th = svc.nueva_conversacion(caso.cliente_id)
        no_aplicadas: list[str] = []
        error = None
        hashes: list[str] = []
        try:
            for turno in caso.turnos:
                v = svc.enviar(th, turno.texto)
                for c in turno.cambios_db:  # tablas y campos acotados por el modelo CambioDB
                    deps.db.execute(f"UPDATE {c.tabla} SET {c.campo}=? WHERE id=?", (c.valor, c.id))
                for d in turno.decisiones:
                    p = v["pendiente"]
                    esperado = "aclaracion" if d.tipo == "aclaracion" else "aprobacion"
                    if not p or p["tipo"] != esperado:
                        no_aplicadas.append(f"{d.tipo}: no había un pendiente de tipo {esperado}")
                        continue
                    if p["tipo"] == "aprobacion":
                        hashes.append(p["accion_hash"])
                    try:
                        v = _aplicar(svc, th, v, d, hashes[:-1])
                    except Conflicto as exc:  # 409: transición inválida rechazada sin cambiar el estado
                        if d.tipo != "version_vieja":  # para una versión vieja, el rechazo ES lo esperado
                            no_aplicadas.append(f"{d.tipo}: rechazada por el servicio ({exc})")
                        v = svc.vista(th)
        except Exception as exc:  # una excepción no controlada es una falla del caso, no de la suite
            error = f"{type(exc).__name__}: {exc}"
        tray, trazas, _ = _trayectoria(svc, th, deps)
        sin_medir = any(tr["llamadas_llm"] > 0 and tr["tokens_in"] == 0 for tr in trazas)
        fallbacks = 0 if llm is None else sum(
            1 for tr in trazas if (tr["nodo"] == "router" and tr.get("metodo") == "reglas")
            or tr.get("modo") == "llm_fallback_local")
        return EjecucionCaso(
            caso_id=caso.id, repeticion=repeticion, variante=variante, trayectoria=tray,
            eventos=auditoria.eventos(deps.db, th),
            ledger=deps.db.query("SELECT idempotency_key, tool, estado FROM efectos WHERE thread_id=?", (th,)),
            emisiones_proveedor=deps.db.query("SELECT idempotency_key, numero, datos FROM mock_proveedor_emitidos"),
            pasos=len(trazas), latencia_activa_ms=round(sum(tr["latencia_ms"] for tr in trazas), 2),
            llamadas_llm=sum(tr["llamadas_llm"] for tr in trazas),
            tokens_in=sum(tr["tokens_in"] for tr in trazas), tokens_out=sum(tr["tokens_out"] for tr in trazas),
            costo_usd=None if sin_medir else round(sum(tr["costo_usd"] for tr in trazas), 6),
            error=error, decisiones_no_aplicadas=no_aplicadas, fallbacks_llm=fallbacks,
            completados_reglas=sum(1 for tr in trazas if tr.get("modo") == "llm_completado_reglas"),
            motivos_fallback=[] if llm is None else
            [f"router: {tr.get('justificacion', '')[:120]}" for tr in trazas
             if tr["nodo"] == "router" and tr.get("metodo") == "reglas"]
            + [f"{tr['nodo']}: {e[:120]}" for tr in trazas if tr.get("modo") == "llm_fallback_local"
               for e in tr.get("errores", []) if "LLM no disponible" in e])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
