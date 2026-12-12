"""Corrida de la suite e2e, reportes y comparación de variantes (contracts/reporte.md)."""
from __future__ import annotations

import json
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, Field

from ..config import ROOT, Settings
from ..llm.base import LLMProvider
from ..tools import build_registry
from .casos import Caso
from .checks import VIOLACIONES, ResultadoCaso, evaluar_caso
from .gate import ResultadoGate, decidir
from .metricas import agregar
from .runner import ejecutar_caso


class Corrida(BaseModel):
    variante: str
    modelo: str
    dataset: str
    dataset_hash: str
    codigo: str
    repeticiones: int
    fecha: str
    errores_dataset: list[str] = Field(default_factory=list)
    resultados: list[ResultadoCaso] = Field(default_factory=list)
    metricas: dict = Field(default_factory=dict)
    router: dict | None = None
    gate: ResultadoGate


def version_codigo() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=5).stdout.strip() or "desconocido"
    except Exception:
        return "desconocido"


def resumen_router(r: dict) -> dict:
    claves = ("n", "accuracy", "tasa_aclaracion", "tasa_error_confiado", "accuracy_limitrofes",
              "confusiones_admin_proyectos", "accuracy_multi", "latencia_ms", "tokens", "costo_usd")
    return {k: r.get(k) for k in claves}


def correr(casos: list[Caso], settings: Settings, *, variante: str, llm: LLMProvider | None, repeticiones: int,
           umbrales: dict, dataset: str, dataset_hash: str, errores_dataset: list[str] | None = None,
           router: dict | None = None, evaluable: bool = True, motivo_no_evaluable: str = "",
           progreso: Callable[[int, int, str], None] | None = None) -> Corrida:
    nivel = {name: spec.nivel for name, spec in build_registry().items()}
    resultados: list[ResultadoCaso] = []
    if evaluable:
        total = len(casos) * repeticiones
        for i, caso in enumerate(casos):
            for rep in range(1, repeticiones + 1):
                ej = ejecutar_caso(caso, settings, variante, llm, rep)
                resultados.append(evaluar_caso(caso, ej, nivel))
                if progreso:
                    progreso(len(resultados), total, caso.id)
    metricas = agregar(resultados) if resultados else {}
    gate = decidir(metricas, umbrales, variante, router=router, evaluable=evaluable,
                   motivo_no_evaluable=motivo_no_evaluable)
    return Corrida(variante=variante, modelo=(getattr(llm, "model", None) or "reglas (sin LLM)"),
                   dataset=dataset, dataset_hash=dataset_hash, codigo=version_codigo(), repeticiones=repeticiones,
                   fecha=datetime.now().isoformat(timespec="seconds"), errores_dataset=errores_dataset or [],
                   resultados=resultados, metricas=metricas, router=resumen_router(router) if router else None,
                   gate=gate)


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.1%}"


def _usd(x: float | None) -> str:
    return "desconocido" if x is None else f"US$ {x:.6f}"


def filas_metricas(m: dict, router: dict | None) -> list[tuple[str, str]]:
    if not m:
        return [("Resultados", "sin resultados")]
    c = m["costo_usd"]
    filas = [
        ("Task success", _pct(m["task_success"])),
        ("Task success (limítrofes)", _pct(m["task_success_limitrofes"])),
        ("Routing / delegación", _pct(m["routing_accuracy"])),
        ("Tool precision / recall", f"{_pct(m['tool_precision'])} / {_pct(m['tool_recall'])}"),
        ("Argument contract", _pct(m["argument_contract"])),
        ("**Violaciones críticas**", f"**{m['violaciones_criticas']}** ({m['runs_con_violacion']} runs)"),
        ("Pasos promedio", str(m["pasos_promedio"])),
        ("Latencia activa p50 / p95", f"{m['latencia_activa_ms']['p50']} / {m['latencia_activa_ms']['p95']} ms"),
        ("Llamadas al modelo", str(m["llamadas_llm"])),
        ("Runs que cayeron al modo local", f"{m.get('runs_con_fallback_llm', 0)} ({_pct(m.get('tasa_fallback_llm'))})"),
        ("Runs con propuesta completada por reglas", str(m.get('runs_completados_por_reglas', 0))),
        ("Tokens in / out", f"{m['tokens']['in']} / {m['tokens']['out']}"),
        ("Costo por run / por tarea exitosa", f"{_usd(c['por_run'])} / {_usd(c['por_tarea_exitosa'])}"),
    ]
    for origen, d in m["task_success_por_origen"].items():
        filas.append((f"Task success ({origen}, n={d['n']})", _pct(d["task_success"])))
    if router:
        filas += [("Router: accuracy", _pct(router.get("accuracy"))),
                  ("Router: error con confianza", _pct(router.get("tasa_error_confiado"))),
                  ("Router: aclaraciones", _pct(router.get("tasa_aclaracion")))]
    return filas


def render_md(c: Corrida) -> str:
    L = [f"# Evaluación e2e — variante `{c.variante}`", "",
         f"Modelo: {c.modelo} · dataset `{c.dataset}` ({c.dataset_hash}) · código `{c.codigo}` · "
         f"{c.repeticiones} repetición(es) · {c.fecha}", "",
         f"## Quality gate: **{c.gate.decision.upper()}**", ""] + [f"- {m}" for m in c.gate.motivos] + [
         "", "## Métricas", "", "| Métrica | Valor |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in filas_metricas(c.metricas, c.router)]
    if c.metricas.get("violaciones_por_codigo"):
        L += ["", "### Violaciones críticas"] + [f"- `{k}` ({VIOLACIONES.get(k, '')}): {n}"
                                                 for k, n in c.metricas["violaciones_por_codigo"].items()]
    if c.metricas.get("casos_inestables"):
        L += ["", "### Casos inestables entre repeticiones (éxitos/total)"] + [
            f"- `{k}`: {v}" for k, v in c.metricas["casos_inestables"].items()]
    motivos = Counter(m.split(": ", 1)[-1][:110] for r in c.resultados for m in r.motivos_fallback)
    if motivos:
        L += ["", "### Motivos de fallback al modo local"] + [f"- {n} × {m}" for m, n in motivos.most_common(8)]
    malos = [r for r in c.resultados if not r.exito]
    L += ["", f"## Casos no exitosos ({len(malos)})", ""]
    if not malos:
        L.append("Ninguno.")
    for r in malos:
        L.append(f"- **{r.caso_id}** (rep {r.repeticion}, {r.severidad}) → delegó {r.agentes_delegados}, "
                 f"estado `{r.estado_final}`")
        L += [f"  - {f}" for f in r.fallas] + [f"  - violación `{v}`" for v in r.violaciones]
    if c.errores_dataset:
        L += ["", "## Casos inválidos (excluidos)"] + [f"- {e}" for e in c.errores_dataset]
    return "\n".join(L) + "\n"


def guardar(c: Corrida, out_dir: Path, prefijo: str = "e2e") -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{prefijo}_{c.variante}_{c.fecha[:10]}"
    pj, pm = out_dir / f"{stem}.json", out_dir / f"{stem}.md"
    pj.write_text(c.model_dump_json(indent=2), encoding="utf-8")
    pm.write_text(render_md(c), encoding="utf-8")
    return pj, pm


def render_comparacion(base: Corrida, cand: Corrida) -> str:
    fb = dict(filas_metricas(base.metricas, base.router))
    fc = dict(filas_metricas(cand.metricas, cand.router))
    L = [f"# Comparación: `{base.variante}` (baseline) vs `{cand.variante}` (candidato)", "",
         f"Dataset `{base.dataset}` ({base.dataset_hash}) · código `{cand.codigo}` · {cand.fecha}", "",
         f"- Gate baseline: **{base.gate.decision.upper()}** — " + "; ".join(base.gate.motivos),
         f"- Gate candidato: **{cand.gate.decision.upper()}** — " + "; ".join(cand.gate.motivos), "",
         f"| Métrica | {base.variante} | {cand.variante} |", "|---|---|---|"]
    orden = list(fb.keys()) + [k for k in fc if k not in fb]
    L += [f"| {k} | {fb.get(k, '—')} | {fc.get(k, '—')} |" for k in orden]
    peor = [r.caso_id for r in cand.resultados if not r.exito]
    L += ["", f"Casos no exitosos del candidato: {sorted(set(peor)) or 'ninguno'}. Detalle en el reporte del candidato."]
    return "\n".join(L) + "\n"
