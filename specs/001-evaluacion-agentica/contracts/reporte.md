# Contrato: reporte de corrida

Markdown con:
1. Encabezado: variante, modelo, dataset (hash), commit, repeticiones, fecha.
2. **Quality gate**: decisión y motivos.
3. Tabla de métricas: task success (total y por origen), routing, tool precision/recall,
   argument contract, violaciones críticas (cantidad y códigos), pasos promedio, latencia activa
   p50/p95, costo por run, costo por tarea exitosa, llamadas LLM.
4. Casos no exitosos: id, motivo(s), violaciones, trayectoria resumida.
5. (Comparación) Columnas `local` vs `gemini` y delta.

JSON con la misma información y los resultados por caso (`ResultadoCaso`).
