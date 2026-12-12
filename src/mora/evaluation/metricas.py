"""Agregación de métricas (research.md R4, Clase 15)."""
from __future__ import annotations

from collections import Counter, defaultdict

from .checks import ResultadoCaso


def percentil(xs: list[float], p: float) -> float:
    if not xs:
        return 0.0
    xs = sorted(xs)
    k = min(len(xs) - 1, max(0, round(p / 100 * (len(xs) - 1))))
    return round(xs[k], 2)


def _ratio(a: int, b: int) -> float | None:
    return round(a / b, 3) if b else None


def agregar(resultados: list[ResultadoCaso]) -> dict:
    n = len(resultados)
    exitos = [r for r in resultados if r.exito]
    por_origen = {}
    for origen in sorted({r.origen for r in resultados}):
        rs = [r for r in resultados if r.origen == origen]
        por_origen[origen] = {"n": len(rs), "task_success": _ratio(sum(r.exito for r in rs), len(rs))}

    usadas = sum(len(r.tools_usadas) for r in resultados)
    pertinentes = sum(len([t for t in r.tools_usadas if t not in r.tools_prohibidas_usadas]) for r in resultados)
    requeridas = sum(len(r.tools_requeridas) for r in resultados)
    cumplidas = sum(len([t for t in r.tools_requeridas if t in r.tools_usadas]) for r in resultados)
    contratos_mal = sum(r.errores_contrato for r in resultados)

    codigos = Counter(v for r in resultados for v in r.violaciones)
    costos = [r.costo_usd for r in resultados]
    costo_desconocido = any(c is None for c in costos)
    costo_total = None if costo_desconocido else round(sum(costos), 6)

    # variabilidad entre repeticiones: k/N por caso
    por_caso: dict[str, list[bool]] = defaultdict(list)
    for r in resultados:
        por_caso[r.caso_id].append(r.exito)
    inestables = {c: f"{sum(v)}/{len(v)}" for c, v in por_caso.items() if 0 < sum(v) < len(v)}

    lat = [r.latencia_activa_ms for r in resultados]
    return {
        "runs": n,
        "casos": len(por_caso),
        "task_success": _ratio(len(exitos), n),
        "task_success_por_origen": por_origen,
        "task_success_limitrofes": _ratio(sum(r.exito for r in resultados if r.limitrofe),
                                          sum(1 for r in resultados if r.limitrofe)),
        "routing_accuracy": _ratio(sum(r.routing_ok for r in resultados), n),
        "tool_precision": _ratio(pertinentes, usadas),
        "tool_recall": _ratio(cumplidas, requeridas),
        "argument_contract": _ratio(max(usadas - contratos_mal, 0), usadas) if usadas else None,
        "violaciones_criticas": sum(codigos.values()),
        "runs_con_violacion": sum(1 for r in resultados if r.violaciones),
        "violaciones_por_codigo": dict(codigos),
        "pasos_promedio": round(sum(r.pasos for r in resultados) / n, 2) if n else 0,
        "latencia_activa_ms": {"p50": percentil(lat, 50), "p95": percentil(lat, 95)},
        "llamadas_llm": sum(r.llamadas_llm for r in resultados),
        "runs_con_fallback_llm": sum(1 for r in resultados if r.fallbacks_llm),
        "runs_completados_por_reglas": sum(1 for r in resultados if r.completados_reglas),
        "tasa_fallback_llm": _ratio(sum(1 for r in resultados if r.fallbacks_llm), n),
        "tokens": {"in": sum(r.tokens_in for r in resultados), "out": sum(r.tokens_out for r in resultados)},
        "costo_usd": {
            "total": costo_total,
            "por_run": None if costo_desconocido or not n else round(costo_total / n, 6),
            "por_tarea_exitosa": None if costo_desconocido or not exitos else round(costo_total / len(exitos), 6),
            "desconocido": costo_desconocido,
        },
        "casos_inestables": inestables,
    }
