# Contrato CLI

| Comando | Qué hace | Salida |
|---|---|---|
| `mora eval-e2e` | Corre la suite e2e en la variante de `MORA_LLM` (default `local`) | Reporte md/json en `eval/reports/e2e_<variante>_<fecha>.*`; código de salida 0 si el gate es `apto`, 1 si `bloqueado`, 2 si `no_evaluable` |
| `mora eval-e2e --variante gemini --repeticiones 3` | Corre con el LLM real | Ídem; si no hay credencial, `no_evaluable` |
| `mora eval-comparar` | Corre `local` y `gemini` sobre los mismos casos (e2e + router) | `eval/reports/comparacion_<fecha>.md` con ambas columnas y el gate del candidato |
| `mora eval-router` | Existente | Sin cambios |

Opciones comunes: `--casos <ruta>`, `--filtro <id-o-prefijo>`, `--juez` (activa US4),
`--langfuse` (exporta si hay claves).
