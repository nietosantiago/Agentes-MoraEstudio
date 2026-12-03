# Data Model: Facturación electrónica real

## comprobantes_fiscales (creada el 3/12 con el mock; ARCA suma columnas)

Una fila por **clave de negocio** de la factura; es la reserva que evita duplicados (research R5).
Hoy tiene `idempotency_key, proveedor, estado, numero, cae, error, actualizado`; con ARCA se suman
`punto_venta`, `cbte_tipo`, `cae_vto`, `ambiente` y `datos_hash`.

| Campo | Tipo | Notas |
|---|---|---|
| idempotency_key | TEXT PK | clave de negocio: `cliente\|cobro\|importe` (sin cobro: `cliente\|fecha\|importe`) |
| proveedor | TEXT | `arca` o `mock` |
| ambiente | TEXT | `homologacion` o `simulado` |
| punto_venta | INTEGER | |
| cbte_tipo | INTEGER | 11 = Factura C |
| numero | INTEGER | reservado antes de llamar a ARCA |
| importe | DOUBLE | para verificar al recuperar con `FECompConsultar` |
| estado | TEXT | `incierto` → `autorizado` \| `rechazado` |
| datos_hash | TEXT | hash de los datos fiscales aprobados que se enviaron (R9) |
| cae | TEXT NULL | |
| cae_vto | TEXT NULL | AAAA-MM-DD |
| error | TEXT NULL | código y mensaje de ARCA |
| creado, actualizado | TEXT | ISO 8601 |

Transiciones: `incierto → autorizado` (CAE recibido, o recuperado con `consultar` y datos iguales),
`incierto → rechazado` (error de negocio). Una `incierta` sin respuesta se resuelve consultando en el
próximo intento; si no se puede consultar, no se emite.

## facturas (existente, columnas nuevas)

| Campo | Notas |
|---|---|
| punto_venta | INTEGER |
| cae_vto | TEXT |
| ambiente | `homologacion` \| `simulado` |

`numero` sigue con el formato `C-0001-00000014`.

## Comprobante (modelo Pydantic, existente, campos nuevos)

`numero`, `tipo`, `cae`, `proveedor` + `punto_venta`, `cae_vto`, `ambiente`.

## clientes (existente, columna opcional nueva)

| Campo | Notas |
|---|---|
| condicion_iva | `consumidor_final` (por defecto) \| `monotributo` \| `responsable_inscripto` |

## DatosFiscales (nuevo, argumentos de `emitir_factura`, research R9)

| Campo | Ejemplo | Origen al proponer |
|---|---|---|
| tipo_cbte | 11 | fijo (Factura C) |
| punto_venta | 1 | `MORA_ARCA_PTO_VTA` |
| doc_tipo / doc_nro | 80 / 20123456789, o 99 / 0 | `clientes.cuit` |
| condicion_iva_receptor | 5 | `clientes.condicion_iva` |
| fecha_cbte | 2026-11-02 | fecha del sistema |
| importe | 1340000.00 | cobro o monto pedido |

Se muestran en la bandeja, entran en el hash de la acción y el adaptador los usa tal cual.
