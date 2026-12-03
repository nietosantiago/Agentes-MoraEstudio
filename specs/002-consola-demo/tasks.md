# Tasks: Consola de administración y demo

**Input**: Design documents from `/specs/002-consola-demo/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api.md y la **fase 2 de
la feature 001** (tabla `auditoria`).

**Tests**: incluidos (constitución IV).

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Crear `data/demo/pedidos.json` con 6 pedidos de demo (multi-intención, informativo, aclaración, comercial, contenidos, presupuesto) [7/12]

## Phase 2: Foundational (contrato API, Clase 14)

- [X] T002 `service.py`: validar el hash antes de reanudar y levantar `Conflicto`; `api.py` lo traduce a 409 [7/12]
- [X] T003 [P] `/health/live` y `/health/ready` (503 si la base no está lista) [7/12]
- [X] T004 [P] `src/mora/flujo.py`: grafo serializable con layout y tipo por nodo; estado del flujo por turno [7/12]
- [X] T005 Endpoints `grafo`, `flujo`, `eventos`, `checkpoints` y `export` en `api.py` [8/12]
- [X] T006 [P] Tests de contrato en `tests/test_api_consola.py` (incluye 409 por versión vieja sin cambiar el estado) [8/12]

**Checkpoint**: todo lo que la consola necesita existe en la API y en `/docs`.

## Phase 3: User Story 1 - Recorrido en una pantalla (P1) 🎯 MVP

- [X] T007 [US1] Layout de la consola en `static/index.html`: chat de la diseñadora, bandeja de aprobación, lo que reciben los clientes [8/12]
- [X] T008 [US1] Pestaña Flujo: SVG con nodos reales, leyenda y estados (recorrido, actual, espera, tool, externo, bloqueo) [8/12–9/12]
- [X] T009 [US1] Delegación en paralelo y consolidación visibles en el flujo [9/12]

## Phase 4: User Story 2 - Ciclo de vida HITL (P1)

- [X] T010 [US2] Panel "Estado · humano en el ciclo": acción pendiente, riesgo, versiones, efectos e historial [9/12]
- [X] T011 [US2] Mensaje claro ante 409 (versión vieja) sin perder lo mostrado [9/12]

## Phase 5: User Story 3 - Traza, costo y checkpoints (P2)

- [X] T012 [US3] Pestaña Traza: tabla por paso, barra de proporción de tiempo, totales por turno y conversación, aclaración "modo local" [10/12]
- [X] T013 [US3] Lista de checkpoints del hilo [10/12]

## Phase 6: User Story 4 - Evaluación en la consola (P2)

- [X] T014 [US4] Endpoints `/api/eval/ultimo` y `/api/eval/corridas` (hilo, solo local) [10/12]
- [X] T015 [US4] Pestaña Evaluación: métricas, gate y casos fallidos; botón para correr con progreso [10/12]

## Phase 7: User Story 5 - Preparar y guardar la demo (P3)

- [X] T016 [US5] `/api/demo/reset`, `/api/demo/pedidos` y botones de demo y "Guardar conversación" [11/12]

## Phase 8: Polish

- [X] T017 Responsive (≥ 360 px sin scroll horizontal) y modo oscuro [11/12]
- [X] T018 [P] Smoke test con Playwright del recorrido principal (`tests/test_consola_smoke.py`, se saltea si no hay navegador) [11/12]
- [X] T019 Capturas para el README (`docs/img/consola_*.png`) y guion del video basado en la consola (`docs/guion_video.md`) [12/12]

## Dependencies & Execution Order

- Requiere la fase 2 de 001 (auditoría) antes de T010.
- Phase 2 → US1 → US2; US3, US4 y US5 son independientes entre sí.
- Orden de recorte si falta tiempo: US5 → US4 (queda el reporte por CLI) → US3.
