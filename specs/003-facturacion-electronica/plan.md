# Implementation Plan: Facturación electrónica real (homologación)

**Branch**: `003-facturacion-electronica` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-facturacion-electronica/spec.md`

## Summary

Un `ArcaFacturacion` que implementa la interfaz `FacturacionProvider` existente y emite **Factura C**
contra los web services de ARCA en **homologación**, sin intermediarios:

- **WSAA** (autenticación): firma un ticket de acceso con el certificado de homologación del autor
  y obtiene `token` + `sign`, válidos 12 h, que se guardan en caché.
- **WSFEv1** (facturación): consulta el último comprobante del punto de venta, pide el CAE con
  `FECAESolicitar` y, ante una respuesta perdida, recupera el comprobante con `FECompConsultar`.

La emisión sigue ocurriendo solo en el ejecutor, después de la aprobación de la versión exacta
(sin cambios en el grafo). Sin credenciales configuradas se usa `MockFacturacion`, como hoy, y la
consola lo indica.

**Ajustes por el feedback del profesor (3/12):**

1. **Se emite exactamente lo aprobado**: los datos fiscales (receptor, documento, condición IVA,
   fecha, punto de venta, tipo, importe) se fijan al proponer, se ven en la bandeja y entran en el
   hash; el adaptador no completa nada desde la base y la precondición bloquea si cambiaron (R9).
   **Implementado el 11/12** (provider-agnóstico, con el mock y la violación V9).
2. **Protección por clave de negocio** (cliente, cobro, importe), no por operación: volver a pedir la
   misma factura desde otra conversación no reserva otro número. Una emisión incierta bloquea
   emitir de nuevo hasta consultarla (R5). **Ya implementado con el mock**.
3. **Al recuperar se comparan todos los datos fiscales**, no solo el importe; si no coinciden, no se
   adopta el comprobante y se pide verificar (R5). **Implementado con el mock**; con ARCA falta mapear
   la respuesta de `FECompConsultar` a esos mismos campos.

**Estado (12/12):** adaptador implementado en `src/mora/integrations/arca/` (WSAA, WSFEv1,
`ArcaFacturacion`) con `mora arca-check` y 10 tests contra un ARCA simulado (`tests/test_arca.py`):
emisión con los datos aprobados, firma CMS, caché y renovación del ticket, rechazo, timeout antes y
después de emitir, recuperación sin duplicar y datos distintos no adoptados. Certificado de
homologación y autorización a `wsfe` obtenidos.

**Prueba real en homologación (12/12, PC del autor, CUIT de la diseñadora):**

1. `mora arca-check`: clave y certificado pareja, servidores `OK`, ticket de acceso, último
   comprobante C del punto de venta 1 = 0. No emitió nada.
2. Rechazo: Factura C a un cliente con CUIT de prueba inventado → **ARCA 10015** (DocNro no
   registrado). Quedó como `rechazado` (definitivo), sin número consumido; se pudo volver a pedir.
3. Emisión: Factura C a consumidor final sin identificar (DocTipo 99), dentro de un pedido
   multiagente (factura + mover hito + aviso) → **C-0001-00000001 con CAE**. Las otras dos
   operaciones se ejecutaron después.

No se probó contra ARCA real el timeout después de emitir (no se puede provocar a pedido); ese camino
está cubierto por los tests con ARCA simulado y el caso e2e `falla-timeout-reintento-001`.
La evaluación y los tests usan siempre el simulador.

## Technical Context

**Language/Version**: Python 3.11–3.14.

**Primary Dependencies**: `httpx` (ya instalada por `google-genai`; se declara explícita) para SOAP
con XML armado a mano; `cryptography` para firmar el ticket (CMS/PKCS#7). Sin `zeep` ni
`pyafipws` (ver research R2).

**Storage**: tabla nueva `comprobantes_fiscales` (reserva y resultado de cada emisión); columnas
nuevas en `facturas` (`punto_venta`, `cae_vto`, `ambiente`). Caché del ticket de acceso en
`runtime/arca_ta.json` (no se versiona).

**Testing**: pytest con `httpx.MockTransport` y respuestas SOAP grabadas de homologación (sin red);
un test de integración real marcado `arca` que se saltea sin credenciales; casos nuevos en la suite
e2e (emisión, servicio caído, reintento sin duplicar).

**Target Platform**: la PC del autor (credenciales locales). El contenedor de desarrollo en la nube
no llega a los hosts de ARCA; ahí se usan los tests con respuestas grabadas.

**Project Type**: integración externa detrás de una interfaz existente.

**Performance Goals**: emisión < 5 s en homologación con el ticket en caché.

**Constraints**: solo homologación (producción fuera de alcance); certificado y clave fuera del
repo; nada de reintentos automáticos de la emisión (spec, escenario 2).

**Scale/Scope**: 1 proveedor, 3 operaciones de WSFEv1, 1 de WSAA; ~400 líneas + tests.

## Constitution Check

| Principio | Cumplimiento |
|---|---|
| I. HITL | La emisión sigue en el ejecutor, tras aprobar la versión exacta; los datos que se envían a ARCA son los aprobados (R9). ✅ |
| II. Fronteras | Solo Administrativo propone `emitir_factura`; el proveedor real se inyecta en `Deps` como el mock. ✅ |
| III. Contratos | Request y respuesta de ARCA mapeados a modelos Pydantic; errores de ARCA → `FacturacionError` con código y mensaje. ✅ |
| IV. Evidencia | Casos e2e de emisión, caída y reintento con 0 duplicados (SC-002); test real opcional. ✅ |
| V. Observabilidad sin datos sensibles | Ni token, ni sign, ni clave privada en trazas, auditoría o export; el CUIT del emisor se enmascara. ✅ |
| VI. Simplicidad | Dos dependencias ya presentes; sin SDK de terceros; la interfaz no cambia. ✅ |

## Project Structure

### Documentation (this feature)

```text
specs/003-facturacion-electronica/
├── plan.md
├── research.md          # R1–R8: proveedor, librerías, Factura C, idempotencia, TLS, credenciales
├── data-model.md
├── quickstart.md        # trámite en ARCA paso a paso + prueba
├── contracts/arca.md    # mapeo FacturacionProvider ↔ WSAA / WSFEv1
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
src/mora/
├── config.py                       # MOD: MORA_FACTURACION, MORA_ARCA_* (rutas y CUIT, nunca contenidos)
├── deps.py                         # MOD: elegir ArcaFacturacion si hay credenciales; si no, Mock
├── schema.sql                      # MOD: comprobantes_fiscales + columnas de facturas
├── integrations/
│   ├── facturacion.py              # MOD: Comprobante suma punto_venta, cae_vto, ambiente
│   └── arca/
│       ├── __init__.py
│       ├── wsaa.py                 # NUEVO: TRA, firma CMS, LoginCms, caché del ticket
│       ├── wsfe.py                 # NUEVO: FECompUltimoAutorizado, FECAESolicitar, FECompConsultar
│       ├── soap.py                 # NUEVO: sobre SOAP, parseo, contexto TLS (R6)
│       └── proveedor.py            # NUEVO: ArcaFacturacion (reserva → emisión → confirmación)
├── agents/administrativo.py        # MOD: datos fiscales en la propuesta (R9)
├── tools/administrativo.py         # MOD: DatosFiscales en EmitirFacturaArgs; precondición de datos (la
│                                   #      reserva por clave de negocio ya está hecha)
├── cli.py                          # MOD: `mora arca-check` (ticket + último comprobante, sin emitir)
└── static/index.html               # MOD: rótulo "homologación ARCA" / "simulada" en la factura
tests/
├── fixtures/arca/*.xml             # respuestas grabadas de homologación (sin datos sensibles)
├── test_arca.py                    # NUEVO: firma, caché, mapeo, errores, recuperación
└── test_arca_real.py               # NUEVO: emisión real, se saltea sin credenciales
eval/casos_e2e.jsonl                # ya tiene caída, rechazo y timeout con reintento (mock);
                                    # suma "datos cambiaron entre propuesta y aprobación" (V9)
```

**Structure Decision**: subpaquete `integrations/arca/` detrás de la interfaz existente.

## Riesgos

| Riesgo | Mitigación |
|---|---|
| Las credenciales no llegan a tiempo (10/12) | Se recorta: queda el mock (ya cumple el contrato) y el código con tests grabados. |
| TLS de los servidores de ARCA rechazado por OpenSSL moderno | Contexto TLS propio solo para esos hosts (R6). |
| "Ya existe un ticket válido" al pedir otro | Caché del ticket en disco hasta su vencimiento (R3). |
| Respuesta perdida tras emitir | Reserva por clave de negocio + `FECompConsultar` antes de reintentar, comparando todos los datos (R5). |
| Se emite algo distinto de lo aprobado | Datos fiscales en la propuesta + precondición + V9 (R9). |

## Complexity Tracking

Sin violaciones a la constitución.
