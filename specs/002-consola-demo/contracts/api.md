# Contrato API (nuevo o modificado)

| Método | Ruta | Respuesta | Errores |
|---|---|---|---|
| GET | `/health/live` | `{"status": "ok"}` | — |
| GET | `/health/ready` | `{"status": "ready", "db": "sqlite\|postgres"}` | 503 |
| GET | `/api/grafo` | `{nodos: [{id, tipo, x, y, etiqueta}], aristas: [{origen, destino, condicional}]}` | — |
| GET | `/api/conversaciones/{id}/flujo` | `{turno, recorridos: [nodo], actual: nodo\|null, esperando: bool, bloqueados: [nodo]}` | 404 |
| GET | `/api/conversaciones/{id}/eventos` | lista de eventos de auditoría ordenados | 404 |
| GET | `/api/conversaciones/{id}/checkpoints` | `[{checkpoint_id, paso, next, interrupcion, creado}]` | 404 |
| GET | `/api/conversaciones/{id}/export` | JSON descargable (mensajes, eventos, resultados, trazas) | 404 |
| POST | `/api/conversaciones/{id}/decision` | vista (existente) | **409** si el hash no es el vigente o no hay pendiente; 404 |
| POST | `/api/demo/reset` | `{"ok": true}` (vuelve a los datos de ejemplo) | — |
| GET | `/api/demo/pedidos` | `[{titulo, texto, cliente_id}]` | — |
| GET | `/api/eval/ultimo` | último reporte e2e (json) o 404 si no hay | 404 |
| POST | `/api/eval/corridas` | `{id, estado: "en_curso"}` (solo variante local) | 409 si ya hay una en curso |
| GET | `/api/eval/corridas/{id}` | `{estado: en_curso\|terminada\|fallida, reporte?}` | 404 |

Los endpoints existentes (`/api/salud`, `/api/clientes`, `/api/conversaciones`, mensajes,
aclaración, `/api/salientes`) no cambian. `/docs` documenta todo (OpenAPI).
