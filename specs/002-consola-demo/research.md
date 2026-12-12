# Research: Consola de demo

## R1. ¿Framework de front?
- **Decision**: HTML + JavaScript sin build, como la UI actual.
- **Rationale**: cero dependencias nuevas, se sirve desde FastAPI y funciona dentro de Docker sin
  pasos extra (constitución VI).
- **Alternatives**: Streamlit (lo usa la Clase 14, pero no da el control de layout del mockup y
  agrega un proceso más); React (requiere build y tooling).

## R2. ¿Cómo dibujar el flujo con los nodos reales?
- **Decision**: `GET /api/grafo` devuelve nodos y aristas de `graph.get_graph()` más una
  posición fija por nodo (layout declarado en `flujo.py`) y su tipo (agente, espera humana,
  ejecutor, servicio externo). La UI lo dibuja en SVG.
- **Estado por turno**: los nodos recorridos salen de `trazas` del turno; el nodo actual es el
  `next` del snapshot (por ejemplo `revision` en espera); los bloqueos salen de los resultados del
  ejecutor (`bloqueada`).
- **Rationale**: el diagrama no puede divergir del código (spec FR-002).

## R3. Versiones, efectos e historial humano
- **Decision**: se leen de la tabla `auditoria` (feature 001, fase 2) mediante
  `GET /api/conversaciones/{id}/eventos`.
- **Rationale**: el estado del grafo solo guarda la última versión; la auditoría guarda todas.

## R4. Checkpoints
- **Decision**: `GET /api/conversaciones/{id}/checkpoints` resume `graph.get_state_history`:
  id, paso, `next`, si tiene interrupción y hora.
- **Límite**: solo lectura; la consola no hace time travel (evita efectos accidentales).

## R5. 409 ante transiciones inválidas (Clase 14)
- **Decision**: `service.decidir` compara el `accion_hash` recibido con el pendiente actual
  **antes** de reanudar el grafo; si no coincide, levanta `Conflicto` y la API responde 409 sin
  tocar el estado. El grafo conserva su propia validación como segunda barrera.

## R6. Correr la evaluación desde la UI
- **Decision**: `POST /api/eval/corridas` lanza la suite local en un hilo y devuelve un id;
  `GET /api/eval/corridas/{id}` informa el progreso y `GET /api/eval/ultimo` el último reporte.
  Solo se permite la variante local desde la UI (la del LLM tiene costo y se corre por CLI).

## R7. Salud (Clase 14)
- `GET /health/live`: el proceso responde.
- `GET /health/ready`: la base responde y el esquema existe; si no, 503.

## R8. Export de la demo
- `GET /api/conversaciones/{id}/export`: JSON con mensajes, eventos de auditoría, resultados y
  trazas. Sin secretos.
