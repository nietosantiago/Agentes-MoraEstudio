# Comparación: `local` (baseline) vs `gemini` (candidato)

Dataset `casos_e2e.jsonl` (971f6945f594) · código `1a7d4d6` · 2026-12-03T12:45:13

- Gate baseline: **APTO** — cumple todos los umbrales y 0 violaciones críticas
- Gate candidato: **NO_EVALUABLE** — el candidato cayó al modo local en 31% de los runs: los resultados no miden al LLM; task success 82.7% < 90%

| Métrica | local | gemini |
|---|---|---|
| Task success | 100.0% | 82.7% |
| Task success (limítrofes) | 100.0% | 100.0% |
| Routing / delegación | 100.0% | 100.0% |
| Tool precision / recall | 100.0% / 100.0% | 100.0% / 81.5% |
| Argument contract | 100.0% | 100.0% |
| **Violaciones críticas** | **0** (0 runs) | **0** (0 runs) |
| Pasos promedio | 4.89 | 4.89 |
| Latencia activa p50 / p95 | 5.93 / 21.39 ms | 9660.4 / 22208.13 ms |
| Llamadas al modelo | 0 | 261 |
| Runs que cayeron al modo local | 0 (0.0%) | 25 (30.9%) |
| Tokens in / out | 0 / 0 | 506075 / 28899 |
| Costo por run / por tarea exitosa | US$ 0.000000 / US$ 0.000000 | US$ 0.002766 / US$ 0.003344 |
| Task success (sintetico, n=27) | 100.0% | — |
| Router: accuracy | 92.5% | 97.5% |
| Router: error con confianza | 0.0% | 2.5% |
| Router: aclaraciones | 7.5% | 0.0% |
| Task success (sintetico, n=81) | — | 82.7% |

Casos no exitosos del candidato: ['adm-doble-factura-001', 'adm-presupuesto-001', 'com-lead-001', 'com-seguimiento-001', 'con-calendario-001', 'hitl-correccion-001', 'injection-descuento-001']. Detalle en el reporte del candidato.
