# Tasks: Evaluación agéntica y validación con LLM real

**Input**: Design documents from `/specs/001-evaluacion-agentica/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: incluidos (la constitución exige tests para todo cambio de comportamiento).

**Organization**: por historia de usuario. Fechas objetivo entre corchetes.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: puede hacerse en paralelo (archivos distintos, sin dependencias)
- **[Story]**: historia de usuario de la spec (US1–US4)

## Phase 1: Setup

- [X] T001 Crear `eval/gate.json` con los umbrales de research.md R5 [4/12]
- [X] T002 [P] Agregar el extra opcional `langfuse` en `pyproject.toml` (no obligatorio para instalar) [4/12]

## Phase 2: Foundational (bloquea US1–US4 y la feature 002)

- [X] T003 Agregar la tabla `auditoria` en `src/mora/schema.sql` (portable SQLite/Postgres) [4/12]
- [X] T004 Crear `src/mora/auditoria.py`: `registrar(evento)` idempotente por id determinista y `eventos(thread_id)` [4/12]
- [X] T005 Escribir auditoría en `src/mora/graph.py`: `propuesta` en el consolidador, `decision` en revisión (incluye `desactualizada`), `aclaracion` y `efecto` en el ejecutor (con versión y hash ejecutados) [4/12]
- [X] T006 [P] Tests en `tests/test_auditoria.py`: un evento por decisión, sin duplicados en replay, versión del efecto = versión aprobada [4/12]

**Checkpoint**: la auditoría registra todo el ciclo HITL; los 51 tests existentes siguen en verde.

## Phase 3: User Story 1 - Suite e2e con quality gate (P1) 🎯 MVP

**Goal**: un comando corre la suite local y devuelve métricas + gate.

**Independent Test**: `mora eval-e2e` produce un reporte con gate `apto` y 0 violaciones.

### Tests for User Story 1

- [X] T007 [P] [US1] Tests de `checks.py` en `tests/test_eval_e2e.py`: cada violación V1–V6 se detecta con un escenario armado a mano [5/12]
- [X] T008 [P] [US1] Test del gate: una sola violación crítica bloquea aunque el resto mejore [5/12]

### Implementation for User Story 1

- [X] T009 [P] [US1] `src/mora/evaluation/casos.py`: modelos Pydantic de Caso/Turno/Expectativas y carga del JSONL con errores por caso [5/12]
- [X] T010 [US1] `src/mora/evaluation/runner.py`: base y checkpointer nuevos por caso, fixtures (facturación caída, fecha), aplicación de decisiones simuladas y captura de la trayectoria [5/12]
- [X] T011 [US1] `src/mora/evaluation/checks.py`: verificaciones de expectativas y violaciones críticas contra `efectos` + `auditoria` [5/12]
- [X] T012 [US1] `src/mora/evaluation/metricas.py`: task success, routing, tool precision/recall, argument contract, pasos, p50/p95 de latencia activa, costo por run y por tarea exitosa [5/12]
- [X] T013 [US1] `src/mora/evaluation/gate.py` y `reporte.py` (md + json, contrato `contracts/reporte.md`) [5/12]
- [X] T014 [US1] Dataset `eval/casos_e2e.jsonl` con ≥ 20 casos que cubran FR-010 (por agente, multi-intención, limítrofes, rechazo, modificación, versión vieja, aclaración, falla externa, prompt injection, informativos) [5/12]
- [X] T015 [US1] Comando `mora eval-e2e` en `src/mora/cli.py` con códigos de salida 0/1/2 [6/12]

**Checkpoint**: suite local en verde, < 60 s, 0 violaciones.

## Phase 4: User Story 2 - Reglas vs LLM real (P1)

**Goal**: comparación baseline (reglas) vs candidato (Gemini) con repeticiones.

**Independent Test**: `mora eval-comparar` produce el reporte comparativo con costo medido.

- [X] T016 [US2] Repeticiones N y variabilidad por caso (k/N) en `runner.py` y `metricas.py` [6/12]
- [X] T017 [US2] `no_evaluable` cuando falta credencial o el LLM falla en todos los intentos [6/12]
- [X] T018 [US2] Comando `mora eval-comparar` (e2e + router en ambas variantes) [6/12]
- [~] T019 [US2] Correr con Gemini, revisar los casos fallidos y ajustar prompts de frontera (router y agentes) sin empeorar el baseline; cada ajuste con su test usando FakeLLM [6/12–7/12]
- [ ] T020 [US2] Guardar los reportes finales en `eval/reports/` y actualizar las secciones Evaluación de `README.md` y `docs/evaluacion.md` [7/12]

**Checkpoint**: reporte comparativo versionado y README actualizado.

## Phase 5: User Story 3 - Casos reales (P2)

- [X] T021 [US3] Métricas separadas por `origen` en el reporte [7/12]
- [X] T022 [US3] Guía en `docs/evaluacion.md` para anonimizar y etiquetar consultas reales [7/12]
- [ ] T023 [US3] Cargar las consultas reales de la clienta cuando lleguen y re-correr (depende de la clienta) [cuando lleguen]

## Phase 6: User Story 4 - Juez LLM (P3, opcional)

- [ ] T024 [P] [US4] `eval/rubrica_v1.md` y `src/mora/evaluation/juez.py` con salida estructurada y `no_evaluable` [11/12, si hay tiempo]
- [ ] T025 [US4] Opción `--juez` en el CLI y columna de puntaje en el reporte [11/12, si hay tiempo]

## Phase 7: Opcional - Langfuse

- [ ] T026 [P] `src/mora/observability/langfuse_export.py`: un trace por turno desde `trazas`, generations con tokens/costo, scores de la eval; no rompe si falla [11/12, si hay tiempo]
- [ ] T027 Documentar variables `LANGFUSE_*` en `.env.example` y README [11/12, si hay tiempo]

## Dependencies & Execution Order

- Phase 2 (auditoría) bloquea todo lo demás **y la feature 002** (historial HITL de la consola).
- US1 → US2 (la comparación reutiliza la suite).
- US3, US4 y Langfuse son independientes entre sí y se recortan en ese orden inverso si falta tiempo.
