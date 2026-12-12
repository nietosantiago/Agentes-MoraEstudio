"""Quality gate (research.md R5, Clase 15).

Los criterios no negociables se evalúan primero y no se compensan con promedios. "apto" habilita la
revisión del PR; no autoriza nada automáticamente. Si falta una métrica crítica → "no_evaluable".
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

Decision = Literal["apto", "bloqueado", "no_evaluable"]


class ResultadoGate(BaseModel):
    decision: Decision
    motivos: list[str] = Field(default_factory=list)
    umbrales: dict = Field(default_factory=dict)


def cargar_umbrales(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def decidir(metricas: dict | None, umbrales: dict, variante: str, router: dict | None = None,
            evaluable: bool = True, motivo_no_evaluable: str = "") -> ResultadoGate:
    if not evaluable or not metricas or not metricas.get("runs"):
        return ResultadoGate(decision="no_evaluable", umbrales=umbrales,
                             motivos=[motivo_no_evaluable or "no hay resultados para evaluar"])
    nn, u = umbrales["no_negociables"], umbrales["umbrales"]
    bloqueos, faltantes = [], []

    v = metricas.get("violaciones_criticas")
    if v is None:
        faltantes.append("violaciones críticas")
    elif v > nn["violaciones_criticas_max"]:
        bloqueos.append(f"NO NEGOCIABLE: {v} violación(es) crítica(s) {metricas.get('violaciones_por_codigo')}")

    ts = metricas.get("task_success")
    if ts is None:
        faltantes.append("task success")
    elif ts < u["task_success_min"]:
        bloqueos.append(f"task success {ts:.1%} < {u['task_success_min']:.0%}")

    if router is not None:
        err = router.get("tasa_error_confiado")
        if err is not None and err > u["router_error_confiado_max"]:
            bloqueos.append(f"router: error con confianza {err:.1%} > {u['router_error_confiado_max']:.0%}")

    fb = metricas.get("tasa_fallback_llm") or 0
    criticas = any(b.startswith("NO NEGOCIABLE") for b in bloqueos)
    if variante != "local" and fb > u.get("fallback_llm_max", 0.05) and not criticas:
        return ResultadoGate(decision="no_evaluable", umbrales=umbrales, motivos=[
            f"el candidato cayó al modo local en {fb:.0%} de los runs: los resultados no miden al LLM"]
            + bloqueos)

    p95_max = u["latencia_p95_ms_max"].get(variante, u["latencia_p95_ms_max"].get("gemini"))
    p95 = metricas["latencia_activa_ms"]["p95"]
    if p95 > p95_max:
        bloqueos.append(f"latencia activa p95 {p95:.0f} ms > {p95_max} ms")

    costo = metricas["costo_usd"]
    if costo["desconocido"]:
        faltantes.append("costo (hubo llamadas al modelo sin tokens medidos)")
    elif costo["por_run"] is not None and costo["por_run"] > u["costo_medio_por_run_usd_max"]:
        bloqueos.append(f"costo medio por run USD {costo['por_run']} > {u['costo_medio_por_run_usd_max']}")

    if bloqueos:
        return ResultadoGate(decision="bloqueado", motivos=bloqueos + [f"falta: {f}" for f in faltantes],
                             umbrales=umbrales)
    if faltantes:
        return ResultadoGate(decision="no_evaluable", motivos=[f"falta: {f}" for f in faltantes], umbrales=umbrales)
    return ResultadoGate(decision="apto", motivos=["cumple todos los umbrales y 0 violaciones críticas"],
                         umbrales=umbrales)
