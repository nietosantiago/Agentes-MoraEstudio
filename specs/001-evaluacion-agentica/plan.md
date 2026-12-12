# Implementation Plan: Evaluación agéntica y validación con LLM real

**Branch**: `001-evaluacion-agentica` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-evaluacion-agentica/spec.md`

## Summary

Hoy solo se evalúa el router. Esta feature agrega una **suite de evaluación de punta a punta**
(resultado, trayectoria y efectos) que ejecuta cada caso por el mismo `MoraService` que usa la API,
simula las decisiones humanas y verifica los efectos contra la base y un nuevo **registro de
auditoría**. Calcula las métricas de la Clase 15, aplica un **quality gate** con criterios no
negociables y compara la variante por reglas contra **Gemini real** con repeticiones. Langfuse y
el juez LLM quedan como extensiones opcionales.

## Technical Context

**Language/Version**: Python 3.11–3.14 (desarrollo en 3.13)

**Primary Dependencies**: LangGraph, Pydantic, google-genai (existentes). Opcional: `langfuse`
(extra `[langfuse]`).

**Storage**: SQLite en un directorio temporal por caso (aislamiento total); mismo esquema que
Postgres. Reportes en `eval/reports/`.

**Testing**: pytest (los tests corren la suite en modo local; el modo LLM se corre aparte con
presupuesto).

**Target Platform**: CLI local / contenedor Linux.

**Project Type**: single project (paquete `mora`).

**Performance Goals**: suite local completa < 60 s; costo LLM por corrida completa < USD 0,10.

**Constraints**: 0 violaciones críticas; no versionar credenciales; la espera humana no cuenta
como latencia activa; costo desconocido ≠ 0.

**Scale/Scope**: ≥ 20 casos e2e + 40 casos de router; 3 repeticiones por caso en modo LLM.

## Constitution Check

| Principio | Cumplimiento |
|---|---|
| I. HITL antes de efectos | La suite verifica explícitamente las violaciones de HITL (FR-004) contra el ledger y la auditoría. El registro de auditoría refuerza el principio. ✅ |
| II. Fronteras de dominio | Casos limítrofes plata/tiempo y verificación de tools por agente. ✅ |
| III. Contratos y fallback | Casos, resultados y reportes son modelos Pydantic; la variante LLM sin credencial queda "no evaluable". ✅ |
| IV. Evidencia medible | Es el objetivo de la feature; el gate encoda el umbral de 0 violaciones. ✅ |
| V. Observabilidad sin datos sensibles | Langfuse opcional exporta solo metadatos y scores; no se exportan claves ni datos personales. ✅ |
| VI. Simplicidad | Sin frameworks de evals nuevos; reusa `MoraService`. Juez LLM y Langfuse son opcionales. ✅ |

## Project Structure

### Documentation (this feature)

```text
specs/001-evaluacion-agentica/
├── plan.md              # este archivo
├── research.md          # decisiones técnicas
├── data-model.md        # casos, corridas, auditoría, gate
├── quickstart.md        # cómo validar la feature
├── contracts/
│   ├── caso-e2e.schema.md
│   ├── cli.md
│   └── reporte.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
src/mora/
├── auditoria.py                 # NUEVO: registro de auditoría (propuestas, decisiones, efectos)
├── graph.py                     # MOD: escribe auditoría en consolidador, revisión y ejecutor
├── schema.sql                   # MOD: tabla auditoria
├── evaluation/
│   ├── router_eval.py           # existente
│   ├── casos.py                 # NUEVO: modelos Caso/Turno/Expectativas + carga del dataset
│   ├── runner.py                # NUEVO: ejecuta un caso de punta a punta y captura trayectoria
│   ├── checks.py                # NUEVO: verificadores determinísticos y violaciones críticas
│   ├── metricas.py              # NUEVO: agregación, p50/p95, costo por tarea exitosa
│   ├── gate.py                  # NUEVO: quality gate con umbrales declarados
│   ├── reporte.py               # NUEVO: reportes md/json y comparación de variantes
│   └── juez.py                  # OPCIONAL (US4): juez LLM con rúbrica
├── observability/
│   └── langfuse_export.py       # OPCIONAL: exportación de trazas y scores
└── cli.py                       # MOD: comandos eval-e2e y eval-comparar
eval/
├── casos_e2e.jsonl              # NUEVO: ≥ 20 casos
├── gate.json                    # NUEVO: umbrales del quality gate
└── reports/                     # reportes generados
tests/
├── test_auditoria.py            # NUEVO
└── test_eval_e2e.py             # NUEVO
```

**Structure Decision**: single project; la evaluación vive en `src/mora/evaluation/` junto a la
evaluación del router existente.

## Complexity Tracking

Sin violaciones a la constitución.
