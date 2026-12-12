# Quickstart: validar la feature 001

1. Suite local (sin API key):
   ```bash
   mora eval-e2e
   ```
   Esperado: reporte en `eval/reports/e2e_local_<fecha>.md`, gate `apto`, 0 violaciones.
2. Probar que el gate bloquea: correr los tests, que incluyen una corrida con una violación
   inyectada.
   ```bash
   pytest -q tests/test_eval_e2e.py
   ```
3. Comparar contra Gemini (requiere `GEMINI_API_KEY`):
   ```bash
   mora eval-comparar
   ```
   Esperado: `eval/reports/comparacion_<fecha>.md` con ambas columnas y costo medido.
4. Sin credencial: `MORA_LLM=gemini GEMINI_API_KEY= mora eval-e2e --variante gemini` → gate
   `no_evaluable`, código de salida 2.
