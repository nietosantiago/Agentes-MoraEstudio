# Implementation Plan: Consola de administración y demo

**Branch**: `002-consola-demo` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-consola-demo/spec.md`

## Summary

Una consola web inspirada en la demo de la cursada, que reemplaza la UI actual en `/`. Muestra:

- arriba, el chat de la diseñadora, la bandeja de aprobación y el panel "lo que reciben los
  clientes";
- a la derecha, el panel "Estado · humano en el ciclo": acción pendiente, versiones, efectos e
  historial de decisiones;
- abajo, las pestañas **Flujo** (grafo real con el nodo actual resaltado), **Traza** (tiempo,
  costo y checkpoints) y **Evaluación** (último reporte y botón para correr la suite local).

Todo se obtiene por API (Clase 14: la UI es un cliente más). La API suma health checks, eventos
de auditoría, checkpoints, el grafo, endpoints de demo y de evaluación, y devuelve **409** ante
transiciones inválidas.

## Technical Context

**Language/Version**: Python 3.11–3.14; front en HTML + JavaScript sin build.

**Primary Dependencies**: FastAPI (existente). Front sin frameworks; el diagrama es SVG generado
desde `graph.get_graph()`.

**Storage**: la misma base; tabla `auditoria` (feature 001, fase 2).

**Testing**: pytest + `fastapi.testclient` para contratos; Playwright para un smoke test visual
del recorrido principal (ya disponible en el entorno de desarrollo).

**Target Platform**: navegador de escritorio y celular; servidor local o Docker Compose.

**Project Type**: web application (API + UI estática servida por la misma app).

**Performance Goals**: cada interacción de la UI se actualiza en < 1 s en modo local.

**Constraints**: sin lógica de aprobación en la UI; sin autenticación (demo local); ancho mínimo
360 px sin scroll horizontal.

**Scale/Scope**: 1 pantalla con 3 pestañas; ~10 endpoints nuevos.

## Constitution Check

| Principio | Cumplimiento |
|---|---|
| I. HITL | La UI solo envía decisiones; la validación de versión/hash vive en el servicio (409). ✅ |
| II. Fronteras | Sin cambios de dominio. ✅ |
| III. Contratos | Endpoints nuevos con modelos Pydantic de respuesta. ✅ |
| IV. Evidencia | La pestaña Evaluación muestra el gate; tests de contrato para cada endpoint. ✅ |
| V. Observabilidad sin datos sensibles | La traza no muestra secretos; los datos son ficticios y se rotulan. ✅ |
| VI. Simplicidad | Sin framework de front ni build; un solo archivo HTML/JS/CSS. ✅ |

## Project Structure

### Documentation (this feature)

```text
specs/002-consola-demo/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/api.md
└── tasks.md
```

### Source Code (repository root)

```text
src/mora/
├── api.py                 # MOD: endpoints nuevos y 409
├── service.py             # MOD: validación previa de decisiones (Conflicto), eventos, checkpoints,
│                          #      grafo, estado del flujo por turno, export, demo
├── flujo.py               # NUEVO: grafo serializable + estado de cada nodo en el turno
└── static/
    └── index.html         # REEMPLAZO: consola (chat, aprobaciones, salientes, HITL, pestañas)
data/demo/pedidos.json     # NUEVO: pedidos de demo de un clic
tests/
├── test_api_consola.py    # NUEVO: contratos de los endpoints nuevos y 409
└── test_consola_smoke.py  # NUEVO (opcional en CI): Playwright, recorrido principal
```

**Structure Decision**: web application servida por la misma app FastAPI.

## Complexity Tracking

Sin violaciones a la constitución.
