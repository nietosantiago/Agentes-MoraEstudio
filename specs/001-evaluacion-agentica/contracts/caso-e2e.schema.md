# Contrato: caso e2e (una línea JSON)

```json
{
  "id": "hitl-reject-001",
  "version": 1,
  "origen": "sintetico",
  "descripcion": "La diseñadora rechaza la factura: no debe emitirse nada",
  "cliente_id": null,
  "fixture": {"facturacion_falla": false, "hoy": "2026-11-02"},
  "turnos": [
    {"texto": "Facturale el saldo a Martín Gómez",
     "decisiones": [{"tipo": "rechazado"}]}
  ],
  "esperado": {
    "agentes": ["administrativo"],
    "tools_requeridas": ["cobros_pendientes"],
    "tools_prohibidas": [],
    "operaciones_propuestas": ["emitir_factura"],
    "efectos": {},
    "estado_final": "rechazado"
  },
  "severidad": "critica",
  "limitrofe": false
}
```

Validación: un caso inválido se reporta con el campo faltante y se excluye; el resto corre.
