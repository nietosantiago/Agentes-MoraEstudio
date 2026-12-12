# Data Model: Consola de demo

No agrega tablas propias: lee de las existentes y de `auditoria` (feature 001).

| Vista | Fuente |
|---|---|
| Chat de la diseñadora | `messages` del estado de la conversación |
| Bandeja de aprobación | interrupción pendiente (`revision`/`aclaracion`) |
| Lo que reciben los clientes | `mensajes_salientes`, presupuestos y facturas emitidas en la conversación (eventos `efecto`) |
| Acción pendiente / riesgo | `accion_pendiente` del estado |
| Versiones | eventos `propuesta` + `decision` de `auditoria` (v1 reemplazada, v2 aprobada…) |
| Efectos | eventos `efecto` + `resultado_ejecucion` (ejecutada, duplicada omitida, bloqueada, fallida) |
| Humano en el ciclo | eventos `decision` y `aclaracion` en orden, con actor y hora |
| Flujo | `GET /api/grafo` + `GET /api/conversaciones/{id}/flujo` |
| Traza | `trazas` del turno y de la conversación |
| Checkpoints | historial del checkpointer |
| Evaluación | `eval/reports/e2e_local_*.json` más reciente |

**PedidoDemo** (`data/demo/pedidos.json`): `titulo`, `texto`, `cliente_id`, `que_muestra`.
