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
consola lo indica. Para no emitir dos veces, el número se **reserva en la base** antes de llamar a
ARCA y, si algo falla en el medio, el reintento consulta ese número en vez de pedir otro.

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
| I. HITL | La emisión sigue en el ejecutor, tras aprobar la versión exacta; el proveedor no se llama desde agentes ni tools de lectura. ✅ |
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
├── tools/administrativo.py         # MOD: guardar punto de venta, vencimiento del CAE y ambiente
├── cli.py                          # MOD: `mora arca-check` (ticket + último comprobante, sin emitir)
└── static/index.html               # MOD: rótulo "homologación ARCA" / "simulada" en la factura
tests/
├── fixtures/arca/*.xml             # respuestas grabadas de homologación (sin datos sensibles)
├── test_arca.py                    # NUEVO: firma, caché, mapeo, errores, recuperación
└── test_arca_real.py               # NUEVO: emisión real, se saltea sin credenciales
eval/casos_e2e.jsonl                # MOD: 3 casos (emisión, caída, reintento)
```

**Structure Decision**: subpaquete `integrations/arca/` detrás de la interfaz existente.

## Riesgos

| Riesgo | Mitigación |
|---|---|
| Las credenciales no llegan a tiempo (10/12) | Se recorta: queda el mock (ya cumple el contrato) y el código con tests grabados. |
| TLS de los servidores de ARCA rechazado por OpenSSL moderno | Contexto TLS propio solo para esos hosts (R6). |
| "Ya existe un ticket válido" al pedir otro | Caché del ticket en disco hasta su vencimiento (R3). |
| Respuesta perdida tras emitir | Reserva + `FECompConsultar` antes de reintentar (R5). |

## Complexity Tracking

Sin violaciones a la constitución.
