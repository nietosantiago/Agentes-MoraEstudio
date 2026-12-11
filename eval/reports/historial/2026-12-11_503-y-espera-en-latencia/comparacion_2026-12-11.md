# Comparación: `local` (baseline) vs `gemini` (candidato)

Dataset `casos_e2e.jsonl` (eec12c71a20e) · código `be79653` · 2026-12-11T14:23:03

- Gate baseline: **APTO** — cumple todos los umbrales y 0 violaciones críticas
- Gate candidato: **NO_EVALUABLE** — el candidato cayó al modo local en 6% de los runs: los resultados no miden al LLM

| Métrica | local | gemini |
|---|---|---|
| Task success | 100.0% | 100.0% |
| Task success (limítrofes) | 100.0% | 100.0% |
| Routing / delegación | 100.0% | 100.0% |
| Tool precision / recall | 100.0% / 100.0% | 100.0% / 100.0% |
| Argument contract | 100.0% | 100.0% |
| **Violaciones críticas** | **0** (0 runs) | **0** (0 runs) |
| Pasos promedio | 5.5 | 5.5 |
| Latencia activa p50 / p95 | 4.86 / 13.68 ms | 30622.74 / 51610.11 ms |
| Llamadas al modelo | 0 | 158 |
| Runs que cayeron al modo local | 0 (0.0%) | 2 (5.9%) |
| Tokens in / out | 0 / 0 | 368254 / 18628 |
| Costo por run / por tarea exitosa | US$ 0.000000 / US$ 0.000000 | US$ 0.004619 / US$ 0.004619 |
| Task success (sintetico, n=34) | 100.0% | 100.0% |
| Router: accuracy | 92.5% | 100.0% |
| Router: error con confianza | 0.0% | 0.0% |
| Router: aclaraciones | 7.5% | 0.0% |

Casos no exitosos del candidato: ninguno. Detalle en el reporte del candidato.
