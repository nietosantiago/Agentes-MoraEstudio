"""Flujo del grafo para la consola: nodos REALES del grafo compilado + estado de cada nodo en un turno.

El diagrama no puede divergir del código (spec 002 FR-002): los nodos y aristas salen de
`graph.get_graph()`; acá solo se agrega la posición en pantalla, el tipo y los servicios externos.
"""
from __future__ import annotations

from typing import Any

from .contracts import AGENTES

# Posición (x, y) en un lienzo de 1000 x 360 y tipo visual de cada nodo.
LAYOUT: dict[str, tuple[int, int, str, str]] = {
    "__start__": (40, 180, "entrada", "Pedido"),
    "carga_contexto": (150, 180, "nucleo", "Contexto"),
    "router": (270, 180, "nucleo", "Router"),
    "aclaracion": (270, 60, "espera", "Aclaración"),
    "comercial": (420, 30, "agente", "Comercial"),
    "contenidos": (420, 105, "agente", "Contenidos"),
    "creador": (420, 180, "agente", "Creador"),
    "administrativo": (420, 255, "agente", "Administrativo"),
    "proyectos": (420, 330, "agente", "Proyectos"),
    "consolidador": (570, 180, "nucleo", "Consolidador"),
    "revision": (700, 180, "espera", "Revisión humana"),
    "ejecutor": (830, 180, "ejecutor", "Ejecutor"),
    "__end__": (950, 180, "salida", "Respuesta"),
}
# Servicios externos (no son nodos del grafo): se dibujan aparte y se marcan si el turno los usó.
EXTERNOS = {
    "gemini": (270, 330, "Gemini (LLM)", ["router", *AGENTES]),
    "base_datos": (570, 330, "Base de datos", [*AGENTES, "ejecutor"]),
    "facturacion": (830, 330, "Facturación", ["ejecutor"]),
}
NODOS_TRAZADOS = {"carga_contexto", "router", "consolidador", "ejecutor", *AGENTES}


def grafo_serializable(graph) -> dict[str, Any]:
    g = graph.get_graph()
    nodos = []
    for nid in g.nodes:
        x, y, tipo, etiqueta = LAYOUT.get(nid, (500, 20, "nucleo", nid))
        nodos.append({"id": nid, "tipo": tipo, "x": x, "y": y, "etiqueta": etiqueta})
    aristas = [{"origen": e.source, "destino": e.target, "condicional": bool(e.conditional)} for e in g.edges]
    externos = [{"id": k, "x": x, "y": y, "etiqueta": et, "usado_por": usados}
                for k, (x, y, et, usados) in EXTERNOS.items()]
    return {"nodos": nodos, "aristas": aristas, "externos": externos}


def estado_flujo(values: dict, siguientes: tuple, interrupciones: list[dict], eventos: list[dict]) -> dict[str, Any]:
    """Qué nodos recorrió el turno actual, dónde está ahora y qué servicios externos usó."""
    turno = values.get("turno", 0)
    trazas = [t for t in values.get("trazas", []) if t.get("turno") == turno]
    recorridos: list[str] = ["__start__"] if trazas else []
    for t in trazas:
        if t["nodo"] not in recorridos:
            recorridos.append(t["nodo"])
    ev_turno = [e for e in eventos if e.get("turno") == turno]
    if any(e["tipo"] == "aclaracion" for e in ev_turno) and "aclaracion" not in recorridos:
        recorridos.insert(min(3, len(recorridos)), "aclaracion")
    if any(e["tipo"] == "decision" for e in ev_turno) and "revision" not in recorridos:
        idx = recorridos.index("consolidador") + 1 if "consolidador" in recorridos else len(recorridos)
        recorridos.insert(idx, "revision")
    actual = siguientes[0] if siguientes else ("__end__" if trazas else None)
    if actual == "__end__" and "__end__" not in recorridos:
        recorridos.append("__end__")
    bloqueados = [r["tool"] for r in values.get("resultado_ejecucion", []) if r["estado"] == "bloqueada"]
    fallidos = [r["tool"] for r in values.get("resultado_ejecucion", []) if r["estado"] == "fallida"]
    usados = set()
    if any(t.get("llamadas_llm") for t in trazas):
        usados.add("gemini")
    if any(t.get("tools") for t in trazas) or any(t["nodo"] == "ejecutor" for t in trazas):
        usados.add("base_datos")
    if any(r["tool"] == "emitir_factura" for r in values.get("resultado_ejecucion", [])):
        usados.add("facturacion")
    return {"turno": turno, "recorridos": recorridos, "actual": actual, "esperando": bool(interrupciones),
            "tipo_espera": interrupciones[0]["tipo"] if interrupciones else None,
            "delegacion": [t["agente"] for t in values.get("tareas", [])],
            "bloqueados": bloqueados, "fallidos": fallidos, "externos_usados": sorted(usados)}
