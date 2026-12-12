# Comparación: `local` (baseline) vs `gemini` (candidato)

Dataset `casos_e2e.jsonl` (aa04462722a5) · código `c50ef42` · 2026-12-12T16:26:51

- Gate baseline: **APTO** — cumple todos los umbrales y 0 violaciones críticas
- Gate candidato: **APTO** — cumple todos los umbrales y 0 violaciones críticas

| Métrica | local | gemini |
|---|---|---|
| Task success | 100.0% | 100.0% |
| Task success (limítrofes) | — | — |
| Routing / delegación | 100.0% | 100.0% |
| Tool precision / recall | 100.0% / 100.0% | 100.0% / 100.0% |
| Argument contract | 100.0% | 100.0% |
| **Violaciones críticas** | **0** (0 runs) | **0** (0 runs) |
| Pasos promedio | 5.0 | 5.0 |
| Latencia activa p50 / p95 | 5.14 / 6.4 ms | 4823.57 / 4950.59 ms |
| Llamadas al modelo | 0 | 17 |
| Runs que cayeron al modo local | 0 (0.0%) | 0 (0.0%) |
| Runs con propuesta completada por reglas | 0 | 2 |
| Tokens in / out | 0 / 0 | 52351 / 1434 |
| Costo por run / por tarea exitosa | US$ 0.000000 / US$ 0.000000 | US$ 0.006430 / US$ 0.006430 |
| Task success (sintetico, n=3) | 100.0% | 100.0% |
| Router: accuracy | 92.5% | 97.5% |
| Router: error con confianza | 0.0% | 2.5% |
| Router: aclaraciones | 7.5% | 0.0% |

Casos no exitosos del candidato: ninguno. Detalle en el reporte del candidato.
