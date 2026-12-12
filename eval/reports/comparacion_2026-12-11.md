# Comparación: `local` (baseline) vs `gemini` (candidato)

Dataset `casos_e2e.jsonl` (eec12c71a20e) · código `b71da15` · 2026-12-11T14:45:32

- Gate baseline: **APTO** — cumple todos los umbrales y 0 violaciones críticas
- Gate candidato: **BLOQUEADO** — latencia activa p95 37418 ms > 30000 ms

| Métrica | local | gemini |
|---|---|---|
| Task success | 100.0% | 94.1% |
| Task success (limítrofes) | 100.0% | 100.0% |
| Routing / delegación | 100.0% | 100.0% |
| Tool precision / recall | 100.0% / 100.0% | 100.0% / 100.0% |
| Argument contract | 100.0% | 100.0% |
| **Violaciones críticas** | **0** (0 runs) | **0** (0 runs) |
| Pasos promedio | 5.5 | 5.47 |
| Latencia activa p50 / p95 | 7.13 / 14.51 ms | 14960.07 / 37418.21 ms |
| Llamadas al modelo | 0 | 159 |
| Runs que cayeron al modo local | 0 (0.0%) | 0 (0.0%) |
| Tokens in / out | 0 / 0 | 367012 / 19271 |
| Costo por run / por tarea exitosa | US$ 0.000000 / US$ 0.000000 | US$ 0.004655 / US$ 0.004946 |
| Task success (sintetico, n=34) | 100.0% | 94.1% |
| Router: accuracy | 92.5% | 97.5% |
| Router: error con confianza | 0.0% | 2.5% |
| Router: aclaraciones | 7.5% | 0.0% |

Casos no exitosos del candidato: ['adm-presupuesto-001', 'con-calendario-001']. Detalle en el reporte del candidato.
