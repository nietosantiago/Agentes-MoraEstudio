# Contrato: FacturacionProvider ↔ ARCA

La interfaz que usa el ejecutor (ya implementada con el mock):

```python
emitir(*, datos: DatosFiscales, idempotency_key: str) -> Comprobante   # DatosFiscales: R9
consultar(idempotency_key: str) -> Comprobante | None                   # None = no se emitió
```

`emitir` levanta `FacturacionRechazada` (definitivo) o `FacturacionError` (incierto). Hoy la firma
recibe `cuit_receptor`, `concepto` y `monto`; con R9 pasa a recibir los datos fiscales aprobados.

## Flujo

La reserva por clave de negocio vive en `tools/administrativo.py` (independiente del proveedor):

```text
reserva[clave]
├─ autorizado → no se emite (ya existe)
├─ incierto   → consultar(clave)
│                ├─ comprobante con los mismos datos fiscales → adoptar, registrar, fin
│                ├─ no existe → emitir (abajo)
│                └─ no se pudo consultar / datos distintos → fallida, NO se emite
└─ sin fila / rechazado → emitir

ArcaFacturacion.emitir(datos, clave):
  ticket = WSAA (caché)
  N = FECompUltimoAutorizado(pv, 11) + 1 ; guardar N en la reserva          ← antes de llamar
  FECAESolicitar(N, datos) ─► "A" → Comprobante(N, CAE, CAEFchVto)
                           ├─► "R" / Errors → FacturacionRechazada("ARCA <cod>: <msg>")
                           └─► timeout / red → FacturacionError (queda incierto)

ArcaFacturacion.consultar(clave):
  N = reserva.numero ; FECompConsultar(pv, 11, N)
  existe → comparar tipo, pv, DocTipo, DocNro, CondicionIVAReceptorId, CbteFch, ImpTotal con lo aprobado
```

## Mapeo de campos (FECAESolicitar)

Todos los valores salen de los **datos fiscales aprobados** (R9); el adaptador no lee la base.

| Campo ARCA | Valor |
|---|---|
| Auth.Token / Sign / Cuit | ticket WSAA + `MORA_ARCA_CUIT` |
| FeCabReq.CantReg / PtoVta / CbteTipo | 1 / `MORA_ARCA_PTO_VTA` / 11 |
| Concepto | 2 (servicios) |
| DocTipo / DocNro | `datos.doc_tipo` / `datos.doc_nro` (aprobados: 80 + CUIT, o 99 / 0) |
| CondicionIVAReceptorId | `datos.condicion_iva_receptor` (aprobado) |
| CbteDesde = CbteHasta | N |
| CbteFch, FchServDesde, FchServHasta, FchVtoPago | `datos.fecha_cbte` (aprobada) |
| ImpTotal = ImpNeto | `datos.importe` (aprobado) |
| ImpTotConc, ImpOpEx, ImpIVA, ImpTrib | 0 |
| MonId / MonCotiz | PES / 1 |

## Errores

| Situación | Resultado para el ejecutor |
|---|---|
| Error de negocio (receptor, importe, fecha) | `FacturacionRechazada("ARCA 10015: …")` → `fallida` con motivo; se puede volver a pedir |
| Datos del cliente cambiaron desde la aprobación | la precondición **bloquea** antes de llamar a ARCA |
| Sin red / timeout | `FacturacionError("sin respuesta de ARCA; se verificará antes de reintentar")` |
| Ticket vencido | se renueva una vez y se repite la llamada (no es emisión duplicada: aún no se emitió) |
| Credenciales mal configuradas | error al arrancar, no en la emisión |

## Lo que nunca sale de este módulo

Token, sign, clave privada y contenido del certificado. En trazas y auditoría solo quedan número,
CAE, vencimiento, ambiente y el código de error.
