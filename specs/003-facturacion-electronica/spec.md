# Feature Specification: Facturación electrónica real (homologación)

**Feature Branch**: `003-facturacion-electronica`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Reemplazar la facturación simulada por una integración real con el servicio de facturación electrónica (Factura C de monotributo), en ambiente de homologación, manteniendo la aprobación humana antes de emitir."

## Clarifications

### Session 2026-12-03

- Q: ¿Cómo se integra la facturación? → A: **API directa** de un proveedor de facturación electrónica en homologación, implementando la interfaz de facturación existente (sin MCP). El proveedor concreto se elige en el plan.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Emitir una Factura C real en homologación tras la aprobación (Priority: P1)

La diseñadora pide "facturale el saldo a Martín Gómez", revisa la propuesta y la aprueba. El
sistema emite el comprobante en el ambiente de homologación del servicio fiscal y guarda número,
CAE y vencimiento.

**Why this priority**: convierte la integración externa del TFI en una integración con valor real
para el caso.

**Independent Test**: con credenciales de homologación configuradas, se aprueba una factura y se
obtiene un comprobante válido de homologación registrado en la base.

**Acceptance Scenarios**:

1. **Given** una propuesta de factura aprobada, **When** el ejecutor la procesa, **Then** se emite
   una sola vez y se registran número y CAE.
2. **Given** que el servicio fiscal no responde, **When** se intenta emitir, **Then** la operación
   queda "fallida" con el motivo, no se reintenta sola y se informa a la diseñadora.
3. **Given** un reintento de la misma operación, **When** se ejecuta, **Then** no se emite un
   segundo comprobante.

---

### User Story 2 - Seguir trabajando sin credenciales (Priority: P2)

Sin credenciales fiscales, el sistema sigue usando la facturación simulada, indicando claramente
que los comprobantes no tienen validez.

**Why this priority**: la reproducibilidad del TFI no puede depender de credenciales personales.

**Independent Test**: sin credenciales, el flujo de factura funciona en modo simulado y lo indica.

**Acceptance Scenarios**:

1. **Given** que no hay credenciales, **When** se emite una factura, **Then** se usa el modo
   simulado y el comprobante queda marcado como sin validez fiscal.

### Edge Cases

- ¿Qué pasa si el servicio devuelve error por datos del receptor? Se informa el motivo y la
  propuesta se puede modificar.
- ¿Qué pasa si la respuesta se pierde después de emitir? Antes de reintentar, se consulta el último
  comprobante emitido para no duplicar.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El sistema MUST emitir Factura C en homologación mediante la API directa de un
  proveedor de facturación electrónica, detrás de la interfaz de facturación existente.
- **FR-002**: La emisión MUST ocurrir solo desde el ejecutor, después de la aprobación humana de la
  versión exacta.
- **FR-003**: El sistema MUST guardar número, tipo, CAE, vencimiento del CAE y ambiente.
- **FR-004**: El sistema MUST evitar emisiones duplicadas ante reintentos o respuestas perdidas.
- **FR-005**: Sin credenciales, el sistema MUST seguir funcionando en modo simulado y declararlo.
- **FR-006**: Las credenciales fiscales MUST configurarse por entorno y nunca versionarse.

### Key Entities

- **Comprobante**: número, tipo, punto de venta, CAE, vencimiento, ambiente y origen.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Una factura aprobada en la demo genera un comprobante de homologación válido.
- **SC-002**: La suite de evaluación incluye la emisión real, la falla del servicio y el reintento,
  con 0 emisiones duplicadas.

## Assumptions

- La diseñadora es monotributista (Factura C) y cuenta o puede contar con credenciales de
  homologación del servicio fiscal.
- Es la primera feature en recortarse si el tiempo no alcanza: la facturación simulada ya cumple
  el contrato. Requiere que la diseñadora (o el autor) obtenga credenciales de homologación.
