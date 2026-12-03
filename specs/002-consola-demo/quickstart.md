# Quickstart: validar la feature 002

1. Levantar la consola:
   ```bash
   mora reset-db
   ```
   ```bash
   MORA_HOY=2026-11-02 mora serve
   ```
   Abrir http://localhost:8000.
2. Recorrido principal: botón de demo "Facturar y avisar atraso" → el flujo resalta router,
   administrativo y proyectos en paralelo, consolidador y **revisión** (en espera). La bandeja
   muestra la propuesta con riesgo alto y el aviso plata × tiempo.
3. Modificar el mensaje → aparece v2; aprobar v2 → el panel HITL muestra v1 "reemplazada", v2
   "aprobada", efectos "ejecutado una vez", y "lo que reciben los clientes" muestra el mensaje.
4. Pestaña Traza: latencia, tokens y costo por paso; abrir checkpoints.
5. Pestaña Evaluación: correr la suite local y ver el gate `apto`.
6. Swagger: http://localhost:8000/docs → probar aprobar una versión vieja → 409.
7. Tests:
   ```bash
   pytest -q tests/test_api_consola.py
   ```
