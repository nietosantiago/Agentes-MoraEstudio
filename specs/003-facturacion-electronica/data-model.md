# Data Model: Facturación electrónica real

## comprobantes_fiscales (nueva)

Una fila por intento de emisión; es la reserva que evita duplicados (research R5).

| Campo | Tipo | Notas |
|---|---|---|
| idempotency_key | TEXT PK | la de la operación (`cliente|cobro|monto`) |
| proveedor | TEXT | `arca` o `mock` |
| ambiente | TEXT | `homologacion` o `simulado` |
| punto_venta | INTEGER | |
| cbte_tipo | INTEGER | 11 = Factura C |
| numero | INTEGER | reservado antes de llamar a ARCA |
| importe | DOUBLE | para verificar al recuperar con `FECompConsultar` |
| estado | TEXT | `pendiente` → `autorizado` \| `rechazado` |
| cae | TEXT NULL | |
| cae_vto | TEXT NULL | AAAA-MM-DD |
| error | TEXT NULL | código y mensaje de ARCA |
| creado, actualizado | TEXT | ISO 8601 |

Transiciones: `pendiente → autorizado` (CAE recibido o recuperado), `pendiente → rechazado` (ARCA
devolvió error de negocio). Una `pendiente` sin respuesta se resuelve en el reintento.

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
