# Plan de trabajo hasta la entrega

- **Fecha límite interna**: domingo **14/12/2026** (congelamiento + tag `v1.0-tfi`).
- **Entrega**: 16/12/2026.
- **Metodología**: Spec Kit (spec-driven development). Reglas del proyecto en
  [`.specify/memory/constitution.md`](../.specify/memory/constitution.md).

## Features (Spec Kit)

| # | Feature | Estado | Artefactos | Peso en la rúbrica |
|---|---|---|---|---|
| 001 | Evaluación agéntica e2e + quality gate + reglas vs Gemini | implementada ✅ · corrida con Gemini 11/12 (gate bloqueado por latencia) · ajustes 12/12 · corrida final 14/12 ✅ gate apto | [`specs/001-evaluacion-agentica/`](../specs/001-evaluacion-agentica/) | Evaluación y trazabilidad 20% · diseño agéntico 25% |
| 002 | Consola de administración y demo (flujo, HITL, traza, evals) | implementada ✅ (3/12) · guion del video ✅ | [`specs/002-consola-demo/`](../specs/002-consola-demo/) | End-to-end 30% · presentación 10% |
| 003 | Facturación electrónica real (ARCA directo: WSAA + WSFEv1, homologación) | implementada ✅ (12/12) · probada contra ARCA homologación: rechazo 10015 y emisión con CAE | [`specs/003-facturacion-electronica/`](../specs/003-facturacion-electronica/) | Integración externa |

## Cronograma

> **Al 3/12**: 001 y 002 ya están implementadas (adelantadas respecto de este cronograma). Los días
> liberados van a 003 y a los opcionales.

| Día | Qué | Feature / tareas |
|---|---|---|
| mié 3/12 | Constitución, specs, planes y tareas | Spec Kit |
| jue 4/12 | Registro de auditoría (base de 001 y 002) + gate | 001 T001–T006 |
| vie 5/12 | Suite e2e: casos, runner, checks, métricas, reporte | 001 T007–T014 |
| sáb 6/12 | CLI + comparación con Gemini real | 001 T015–T019 |
| dom 7/12 | Ajuste de prompts con Gemini, README de evaluación · arranque de la consola (API, 409, health) | 001 T019–T022 · 002 T001–T003 |
| lun 8/12 | API de la consola (grafo, flujo, eventos, checkpoints) + layout | 002 T004–T007 |
| mar 9/12 | Flujo resaltado + panel HITL | 002 T008–T011 |
| mié 10/12 | Traza, checkpoints, pestaña Evaluación · plan de 003 | 002 T012–T015 · 003 plan |
| jue 11/12 | Demo y pulido de la consola · 003 implementación · opcionales (Langfuse, juez LLM) | 002 T016–T018 · 003 · 001 T024–T027 |
| vie 12/12 | Docker Compose probado en tu PC, README final, capturas | Cierre |
| sáb 13/12 | Corrida final del gate · presentación de la defensa | Cierre |
| dom 14/12 | Congelamiento, PR final, tag `v1.0-tfi` | Cierre |
| 15–16/12 | Margen · carga de la entrega | — |

**Orden de recorte** si falta tiempo: opcionales (juez LLM, Langfuse) → 003 (queda la facturación
simulada, documentada) → US5/US4 de la consola. **No se recorta**: 001 US1–US2 y 002 US1–US2.

## Dependencias externas

| Qué | De quién | Para cuándo | Si no llega |
|---|---|---|---|
| 30–40 consultas reales (anonimizadas) | Clienta | 7/12 | ⚠️ No llegaron: se entrega con el dataset sintético, declarado como tal |
| Lista de precios, tono y paleta reales | Clienta | 10/12 | Quedan los valores provisorios, marcados como tales |
| Credenciales de homologación de facturación | Clienta / autor | 10/12 | ✅ Llegaron el 12/12 (certificado con el CUIT de la diseñadora) |
| Prueba de `docker compose` | Autor (PC con Docker Desktop) | 12/12 | Se documenta el procedimiento con venv como "procedimiento verificable" |

## Cómo se trabaja cada feature

1. Rama `feature/<nombre>` desde `main`.
2. `/speckit-implement` sobre `tasks.md` (o implementación guiada por las tareas) y
   `/speckit-converge` al final.
3. `pytest -q` y `mora eval-e2e` en verde (gate `apto`).
4. Pull request revisado y mergeado por el autor.

## Checklist de entrega (instrucciones ITBA)

| Requisito | Estado |
|---|---|
| 1. Capacidad agéntica con decisión real | ✅ Validada con Gemini (router 97,5%, 0 violaciones críticas) |
| 2. Skill reutilizable | ✅ (valores de marca provisorios) |
| 3. Estado y memoria | ✅ |
| 4. HITL aprobar / modificar / rechazar | ✅ |
| 5. Integración externa con valor real | ✅ Gemini + Postgres + facturación real en la homologación de ARCA |
| 6. Interfaz accesible | ✅ consola (002) |
| 7. Ejecución reproducible | ✅ Probada con venv desde un clon limpio en la PC del autor (12/12: tests, arca-check y consola) · 🟡 Docker Compose sin probar |
| 8. Evidencia de calidad | ✅ Suite e2e + gate + comparación con Gemini · ⚠️ casos sintéticos |
| Arquitectura B: delegación + consolidación | ✅ |
| README con las 13 secciones | ✅ actualizado al 13/12, con tabla de cobertura de requisitos |
| Video 3–5 min | No requerido: la cátedra lo exime si el repositorio es accesible con el README completo (14/12). El guion queda en [`guion_video.md`](guion_video.md) |
| Repositorio accesible + tag `v1.0-tfi` | ⏳ 14/12 |
