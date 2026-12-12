# Comparación: `local` (baseline) vs `gemini` (candidato)

Dataset `casos_e2e.jsonl` (8e8ad79211f2) · código `8d62a09` · 2026-12-03T13:37:41

- Gate baseline: **APTO** — cumple todos los umbrales y 0 violaciones críticas
- Gate candidato: **NO_EVALUABLE** — el candidato cayó al modo local en 90% de los runs: los resultados no miden al LLM

| Métrica | local | gemini |
|---|---|---|
| Task success | 100.0% | 100.0% |
| Task success (limítrofes) | 100.0% | 100.0% |
| Routing / delegación | 100.0% | 100.0% |
| Tool precision / recall | 100.0% / 100.0% | 100.0% / 100.0% |
| Argument contract | 100.0% | 100.0% |
| **Violaciones críticas** | **0** (0 runs) | **0** (0 runs) |
| Pasos promedio | 4.89 | 4.89 |
| Latencia activa p50 / p95 | 7.44 / 18.35 ms | 29900.73 / 69868.89 ms |
| Llamadas al modelo | 0 | 51 |
| Runs que cayeron al modo local | 0 (0.0%) | 73 (90.1%) |
| Tokens in / out | 0 / 0 | 105089 / 5218 |
| Costo por run / por tarea exitosa | US$ 0.000000 / US$ 0.000000 | US$ 0.000550 / US$ 0.000550 |
| Task success (sintetico, n=27) | 100.0% | — |
| Router: accuracy | 92.5% | 97.5% |
| Router: error con confianza | 0.0% | 2.5% |
| Router: aclaraciones | 7.5% | 0.0% |
| Task success (sintetico, n=81) | — | 100.0% |

Casos no exitosos del candidato: ninguno. Detalle en el reporte del candidato.
