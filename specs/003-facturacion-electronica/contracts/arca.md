# Contrato: FacturacionProvider ↔ ARCA

La interfaz que usa el ejecutor **no cambia**:

```python
emitir(*, cuit_receptor: str | None, concepto: str, monto: float, idempotency_key: str) -> Comprobante
```

## Flujo de `ArcaFacturacion.emitir`

```text
1. comprobantes_fiscales[idempotency_key]
   ├─ autorizado → devolver Comprobante (sin llamar a ARCA)
   └─ pendiente  → FECompConsultar(pv, 11, numero)
                    ├─ existe y ImpTotal == importe → marcar autorizado, devolver
                    └─ no existe → seguir en 3 con ese número
2. sin fila → ticket = WSAA (caché) ; N = FECompUltimoAutorizado(pv, 11) + 1 ; reservar N pendiente
3. FECAESolicitar(N) ──► Resultado "A" → autorizado (CAE, CAEFchVto) → Comprobante
                     ├─► Resultado "R" / Errors → rechazado → FacturacionError("ARCA <cod>: <msg>")
                     └─► timeout / red      → queda pendiente → FacturacionError("sin respuesta")
```

## Mapeo de campos (FECAESolicitar)

| Campo ARCA | Valor |
|---|---|
| Auth.Token / Sign / Cuit | ticket WSAA + `MORA_ARCA_CUIT` |
| FeCabReq.CantReg / PtoVta / CbteTipo | 1 / `MORA_ARCA_PTO_VTA` / 11 |
| Concepto | 2 (servicios) |
| DocTipo / DocNro | 80 / CUIT si `cuit_receptor`; si no 99 / 0 |
| CondicionIVAReceptorId | según `clientes.condicion_iva` (5 por defecto) |
| CbteDesde = CbteHasta | N |
| CbteFch, FchServDesde, FchServHasta, FchVtoPago | fecha del sistema (`MORA_HOY` en demo) |
| ImpTotal = ImpNeto | `monto` |
| ImpTotConc, ImpOpEx, ImpIVA, ImpTrib | 0 |
| MonId / MonCotiz | PES / 1 |

## Errores

| Situación | Resultado para el ejecutor |
|---|---|
| Error de negocio (receptor, importe, fecha) | `FacturacionError("ARCA 10015: …")` → operación `fallida` con motivo |
| Sin red / timeout | `FacturacionError("sin respuesta de ARCA; se verificará antes de reintentar")` |
| Ticket vencido | se renueva una vez y se repite la llamada (no es emisión duplicada: aún no se emitió) |
| Credenciales mal configuradas | error al arrancar, no en la emisión |

## Lo que nunca sale de este módulo

Token, sign, clave privada y contenido del certificado. En trazas y auditoría solo quedan número,
CAE, vencimiento, ambiente y el código de error.
