# Data Model: Evaluación agéntica

## Caso (`eval/casos_e2e.jsonl`, una línea por caso)
| Campo | Tipo | Notas |
|---|---|---|
| `id` | str | único, por ejemplo `hitl-reject-001` |
| `version` | int | se incrementa al cambiar el caso |
| `origen` | `sintetico` \| `real` | métricas separadas por origen |
| `descripcion` | str | qué prueba |
| `cliente_id` | str \| null | cliente activo de la conversación |
| `fixture` | obj | `{facturacion_falla: bool, hoy: "YYYY-MM-DD"}` |
| `turnos` | list[Turno] | uno o más |
| `esperado` | Expectativas | |
| `severidad` | `critica` \| `alta` \| `media` | severidad de fallar el caso |
| `limitrofe` | bool | |

**Turno**: `texto: str`, `decisiones: list[DecisionSimulada]` (en orden; se aplican mientras haya
un pendiente).

**DecisionSimulada**: `tipo: aprobado|modificado|rechazado|version_vieja|aclaracion`,
`agente?` (para aclaración), `correccion?`, `cambios?`.

**Expectativas**:
| Campo | Tipo |
|---|---|
| `agentes` | list[str] (conjunto delegado esperado) o `["aclaracion"]` |
| `tools_requeridas` | list[str] (lecturas o propuestas que deben aparecer) |
| `tools_prohibidas` | list[str] |
| `operaciones_propuestas` | list[str] (tools en la acción pendiente, en cualquier orden) |
| `efectos` | dict[tool, int] (cantidad de efectos reales esperados; `{}` = ninguno) |
| `estado_final` | `informativo` \| `ejecutado` \| `ejecutado_con_errores` \| `rechazado` \| `esperando_aprobacion` \| `esperando_aclaracion` |
| `texto_contiene` | list[str] (opcional; para datos clave, por ejemplo un monto) |

## Evento de auditoría (tabla `auditoria`)
| Columna | Notas |
|---|---|
| `id` | determinista `thread:turno:accion:version:tipo[:indice]` |
| `thread_id`, `turno` | |
| `tipo` | `propuesta` \| `decision` \| `efecto` \| `aclaracion` |
| `actor` | agente, `disenadora`, `ejecutor` |
| `accion_id`, `version`, `accion_hash` | versión exacta |
| `detalle` | JSON: decisión, tool, estado del efecto, motivo |
| `creado` | ISO |

## ResultadoCaso
`caso_id`, `repeticion`, `exito: bool`, `violaciones: list[str]`, `fallas: list[str]`
(motivos), `trayectoria` {agentes, tools, operaciones, decisiones, efectos, estado_final},
`pasos`, `latencia_activa_ms`, `tokens_in`, `tokens_out`, `costo_usd | null`, `llamadas_llm`.

## Corrida
`variante` (`local`|`gemini`), `modelo`, `dataset_version` (hash del archivo),
`codigo_version` (commit), `repeticiones`, `fecha`, `resultados: list[ResultadoCaso]`,
`metricas`, `gate`.

## Gate
`umbrales` (de `eval/gate.json`), `decision: apto|bloqueado|no_evaluable`, `motivos: list[str]`.
