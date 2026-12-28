"""Fachada del sistema: conversaciones, mensajes, decisiones humanas y vistas. La usan la API y la CLI."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

from . import auditoria
from .contracts import DecisionHumana
from .deps import Deps
from .graph import build_graph
from .flujo import estado_flujo, grafo_serializable
from .tracing import resumen_trazas


def make_checkpointer(deps: Deps):
    """thread_id por conversación y cliente. Postgres si hay MORA_DATABASE_URL; si no, SQLite local."""
    s = deps.settings
    if s.es_postgres:
        from langgraph.checkpoint.postgres import PostgresSaver
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        # Pool que revisa cada conexión antes de usarla: si Neon la cortó por inactividad, abre otra.
        pool = ConnectionPool(s.database_url, min_size=1, max_size=4, open=True, check=ConnectionPool.check_connection,
                              max_idle=240, kwargs={"autocommit": True, "prepare_threshold": 0,
                                                    "row_factory": dict_row, "connect_timeout": 15})
        saver = PostgresSaver(pool)
        saver.setup()
        return saver
    import sqlite3

    from langgraph.checkpoint.sqlite import SqliteSaver

    s.runtime_dir.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(s.runtime_dir / "checkpoints.sqlite", check_same_thread=False))


class Conflicto(RuntimeError):
    """Transición inválida para el estado actual (la API la traduce a 409). No modifica el estado."""


class MoraService:
    def __init__(self, deps: Deps | None = None, checkpointer=None):
        self.deps = deps or Deps.build()
        self.graph = build_graph(self.deps, checkpointer or make_checkpointer(self.deps))

    def _cfg(self, thread_id: str) -> dict:
        return {"configurable": {"thread_id": thread_id}, "recursion_limit": 30}

    # ------------------------------------------------------------ conversaciones
    def nueva_conversacion(self, cliente_id: str | None = None, titulo: str = "") -> str:
        thread_id = f"{cliente_id or 'general'}-{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat(timespec="seconds")
        self.deps.db.insert("conversaciones", {"thread_id": thread_id, "cliente_id": cliente_id,
                                               "titulo": titulo or "Nueva conversación", "creada": now,
                                               "actualizada": now, "estado": "nueva"})
        return thread_id

    def listar_conversaciones(self) -> list[dict]:
        return self.deps.db.query("SELECT * FROM conversaciones ORDER BY actualizada DESC")

    def _touch(self, thread_id: str, vista: dict, titulo: str | None = None) -> None:
        sql, params = "UPDATE conversaciones SET actualizada=?, estado=?", [datetime.now().isoformat(timespec="seconds"),
                                                                             vista["estado"]]
        if titulo:
            sql += ", titulo=CASE WHEN titulo='Nueva conversación' THEN ? ELSE titulo END"
            params.append(titulo[:60])
        self.deps.db.execute(sql + " WHERE thread_id=?", params + [thread_id])

    # ------------------------------------------------------------ interacción
    def enviar(self, thread_id: str, texto: str) -> dict:
        conv = self.deps.db.one("SELECT * FROM conversaciones WHERE thread_id=?", (thread_id,))
        if conv is None:
            raise KeyError(f"conversación inexistente: {thread_id}")
        if self.vista(thread_id)["pendiente"]:
            raise Conflicto("Hay una decisión pendiente en esta conversación: resolvela antes de seguir.")
        self.graph.invoke({"messages": [HumanMessage(texto)], "cliente_activo": conv["cliente_id"],
                           "thread_id": thread_id},
                          self._cfg(thread_id))
        v = self.vista(thread_id)
        self._touch(thread_id, v, titulo=texto)
        return v

    def decidir(self, thread_id: str, decision: DecisionHumana | dict) -> dict:
        d = DecisionHumana.model_validate(decision)
        self._exigir_pendiente(thread_id, "aprobacion")
        p = self.vista(thread_id)["pendiente"]
        if d.accion_hash != p["accion_hash"]:
            # Clase 14: aprobar una versión vieja es un 409 y el estado no cambia. El intento queda auditado.
            a = p["accion"]
            turno = (self.graph.get_state(self._cfg(thread_id)).values or {}).get("turno", 0)
            auditoria.registrar(
                self.deps.db, id=f"{thread_id}:t{turno}:{a['accion_id']}:v{a['version']}:decision:desactualizada:"
                                 f"{auditoria.huella(d.model_dump())}",
                thread_id=thread_id, turno=turno, tipo="decision", actor=d.actor, accion_id=a["accion_id"],
                version=a["version"], accion_hash=p["accion_hash"],
                detalle={"resultado": "desactualizada", "decision_pedida": d.decision, "hash_recibido": d.accion_hash})
            raise Conflicto(f"La decisión es sobre otra versión de la propuesta (hash {d.accion_hash}); "
                            f"la vigente es la v{a['version']} (hash {p['accion_hash']}).")
        self.graph.invoke(Command(resume=d.model_dump()), self._cfg(thread_id))
        v = self.vista(thread_id)
        self._touch(thread_id, v)
        return v

    def aclarar(self, thread_id: str, agente: str | None) -> dict:
        self._exigir_pendiente(thread_id, "aclaracion")
        self.graph.invoke(Command(resume={"agente": agente}), self._cfg(thread_id))
        v = self.vista(thread_id)
        self._touch(thread_id, v)
        return v

    def _exigir_pendiente(self, thread_id: str, tipo: str) -> None:
        p = self.vista(thread_id)["pendiente"]
        if not p or p.get("tipo") != tipo:
            raise Conflicto(f"No hay una {tipo} pendiente en {thread_id}.")

    # ------------------------------------------------------------ consola (feature 002)
    def existe(self, thread_id: str) -> None:
        if not self.deps.db.one("SELECT thread_id FROM conversaciones WHERE thread_id=?", (thread_id,)):
            raise KeyError(f"conversación inexistente: {thread_id}")

    def grafo(self) -> dict:
        return grafo_serializable(self.graph)

    def eventos(self, thread_id: str) -> list[dict]:
        self.existe(thread_id)
        return auditoria.eventos(self.deps.db, thread_id)

    def flujo(self, thread_id: str) -> dict:
        self.existe(thread_id)
        snap = self.graph.get_state(self._cfg(thread_id))
        interrupciones = [i.value for t in snap.tasks for i in t.interrupts]
        return estado_flujo(dict(snap.values or {}), tuple(snap.next or ()), interrupciones,
                            auditoria.eventos(self.deps.db, thread_id))

    def checkpoints(self, thread_id: str, limite: int = 50) -> list[dict]:
        self.existe(thread_id)
        out = []
        for sn in self.graph.get_state_history(self._cfg(thread_id)):
            out.append({"checkpoint_id": sn.config["configurable"].get("checkpoint_id"),
                        "paso": (sn.metadata or {}).get("step"), "next": list(sn.next or ()),
                        "interrupcion": any(t.interrupts for t in sn.tasks),
                        "turno": (sn.values or {}).get("turno"), "creado": sn.created_at})
            if len(out) >= limite:
                break
        return out

    def export(self, thread_id: str) -> dict:
        self.existe(thread_id)
        v = self.vista(thread_id)
        values = self.graph.get_state(self._cfg(thread_id)).values or {}
        return {"thread_id": thread_id, "exportado": datetime.now().isoformat(timespec="seconds"),
                "mensajes": v["mensajes"], "estado": v["estado"], "eventos": self.eventos(thread_id),
                "resultado_ejecucion": v["resultado_ejecucion"], "trazas": values.get("trazas", []),
                "nota": "Datos de ejemplo ficticios. No incluye credenciales."}

    def listo(self) -> dict:
        """Readiness (Clase 14): la base responde y el esquema existe."""
        self.deps.db.one("SELECT COUNT(*) AS n FROM conversaciones")
        self.deps.db.one("SELECT COUNT(*) AS n FROM auditoria")
        return {"status": "ready", "db": self.deps.db.kind}

    def reiniciar_demo(self) -> None:
        self.deps.db.reset()
        self.deps.db.seed(self.deps.settings.seed_dir)

    # ------------------------------------------------------------ lectura
    def vista(self, thread_id: str) -> dict[str, Any]:
        snap = self.graph.get_state(self._cfg(thread_id))
        v = dict(snap.values or {})
        pendientes = [i.value for t in snap.tasks for i in t.interrupts]
        pendiente = pendientes[0] if pendientes else None
        estado = v.get("estado", "nueva")
        if pendiente:
            estado = "esperando_aprobacion" if pendiente["tipo"] == "aprobacion" else "esperando_aclaracion"
        mensajes = [{"rol": "diseñadora" if isinstance(m, HumanMessage) else (m.name or "sistema"),
                     "texto": str(m.content)} for m in v.get("messages", []) if isinstance(m, (HumanMessage, AIMessage))]
        turno = v.get("turno")
        return {
            "thread_id": thread_id, "estado": estado, "pendiente": pendiente, "mensajes": mensajes,
            "router": {"agente": v.get("agente_destino"), "confianza": v.get("confianza_router"),
                       "justificacion": v.get("justificacion_router"), "metodo": v.get("metodo_router")},
            "delegacion": [t["agente"] for t in v.get("tareas", [])],
            "resultado_ejecucion": v.get("resultado_ejecucion", []),
            "trazas_turno": [t for t in v.get("trazas", []) if t.get("turno") == turno],
            "resumen_turno": resumen_trazas(v.get("trazas", []), turno),
            "resumen_conversacion": resumen_trazas(v.get("trazas", [])),
        }
