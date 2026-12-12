# Feature Specification: Consola de administración y demo (seguimiento y evaluación)

**Feature Branch**: `002-consola-demo`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Una vista de administrador o demo para probar el seguimiento y las evaluaciones, inspirada en la demo de la cursada: chats lado a lado, panel de estado del humano en el ciclo (acción pendiente, versiones, efectos e historial de decisiones), el flujo del grafo con el nodo actual resaltado, la traza con tiempo y costo, los checkpoints y los pasos del mensaje."

## Clarifications

### Session 2026-12-03

- Q: ¿Qué paneles de chat muestra la consola? → A: El chat de la diseñadora (pedidos y respuestas del asistente), la bandeja de aprobación (HITL) y un panel "lo que reciben los clientes" con los mensajes, presupuestos y facturas que efectivamente salieron. No se simula un cliente entrante.
- Q: ¿Se muestran trazas de Langfuse? → A: La consola muestra las trazas propias; si Langfuse está configurado, agrega un enlace a la traza correspondiente.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ver en una sola pantalla qué hace el sistema con un pedido (Priority: P1)

El autor (o el docente en la defensa) escribe un pedido y ve, sin cambiar de pantalla: la
conversación, a qué agentes se derivó y con qué confianza, el recorrido por el flujo con el paso
actual resaltado, las tools usadas y la acción que quedó esperando aprobación.

**Why this priority**: es la demo del recorrido principal que exige la consigna ("entrada →
decisión → tools → resultado → intervención humana → respuesta").

**Independent Test**: se envía el pedido de demo del README y la pantalla muestra el flujo
resaltado hasta "revisión humana" con la propuesta y su riesgo.

**Acceptance Scenarios**:

1. **Given** un pedido nuevo, **When** se envía, **Then** el diagrama del flujo marca los nodos
   recorridos, el nodo actual y los nodos de espera humana, con una leyenda de colores.
2. **Given** un pedido con varias intenciones, **When** se procesa, **Then** el flujo muestra la
   delegación en paralelo y la consolidación.
3. **Given** un pedido solo informativo, **When** se procesa, **Then** el flujo muestra que terminó
   sin pasar por revisión humana.

---

### User Story 2 - Seguir el ciclo de vida de la aprobación humana (Priority: P1)

Un panel "Estado · humano en el ciclo" muestra la acción pendiente, su riesgo, las versiones de
la propuesta (cuál fue reemplazada y cuál aprobada), los efectos ejecutados una sola vez y el
historial de decisiones humanas en orden.

**Why this priority**: el HITL es el punto más fuerte del caso; mostrar versiones y efectos únicos
hace visible la seguridad del diseño.

**Independent Test**: se modifica una propuesta (v2), se aprueba y el panel muestra v1
"reemplazada", v2 "aprobada", los efectos con "ejecutado una vez" y la línea de tiempo de
decisiones.

**Acceptance Scenarios**:

1. **Given** una propuesta modificada, **When** se aprueba la nueva versión, **Then** el panel
   lista ambas versiones con su estado.
2. **Given** un intento de aprobar una versión vieja, **When** se envía, **Then** la pantalla
   muestra el rechazo de la transición y el estado no cambia.
3. **Given** una acción ejecutada, **When** se reintenta la ejecución, **Then** el panel muestra
   la operación como "duplicada omitida" y no aparece un segundo efecto.

---

### User Story 3 - Inspeccionar traza, tiempos, costo y checkpoints (Priority: P2)

Una pestaña "Traza" muestra cada paso con su latencia, llamadas al modelo, tokens y costo, el
total del turno y de la conversación, y un acceso a los checkpoints guardados del hilo.

**Why this priority**: es la evidencia de trazabilidad para la defensa; ya existe la información,
falta mostrarla bien.

**Independent Test**: después de un pedido, la pestaña muestra la tabla de pasos y una barra con
la proporción de tiempo por paso, y los totales coinciden con la suma de los pasos.

**Acceptance Scenarios**:

1. **Given** un turno con LLM, **When** se abre la traza, **Then** se ve el costo y los tokens por
   paso y el total del turno.
2. **Given** una conversación pausada en revisión, **When** se abre "checkpoints", **Then** se lista
   el historial del hilo y en qué paso quedó.

---

### User Story 4 - Ver y lanzar evaluaciones desde la consola (Priority: P2)

Una pestaña "Evaluación" muestra el último reporte (métricas, quality gate, casos fallidos con
motivo) y permite lanzar la suite en modo local.

**Why this priority**: conecta la consola con la feature 001 y permite mostrar la calidad en vivo.

**Independent Test**: se lanza la suite local desde la consola y al terminar se ve el reporte
nuevo con la decisión del gate.

**Acceptance Scenarios**:

1. **Given** un reporte existente, **When** se abre la pestaña, **Then** se ven las métricas
   principales y la decisión del gate.
2. **Given** la suite en curso, **When** se espera, **Then** la consola indica el progreso y al
   terminar muestra el reporte nuevo.

---

### User Story 5 - Preparar y guardar una demo (Priority: P3)

El autor puede reiniciar la base a los datos de ejemplo, cargar pedidos de demo con un clic y
descargar la conversación con su traza para adjuntarla como evidencia.

**Why this priority**: hace la defensa y el video reproducibles, pero no agrega capacidad nueva.

**Independent Test**: se reinicia, se cargan los pedidos de demo y se descarga un archivo con la
conversación y la traza.

**Acceptance Scenarios**:

1. **Given** una base con cambios, **When** se reinicia, **Then** vuelve a los datos de ejemplo.
2. **Given** una conversación, **When** se guarda, **Then** se descarga un archivo con mensajes,
   decisiones, efectos y traza.

### Edge Cases

- ¿Qué pasa si el servicio no responde? La consola lo indica y no pierde lo que ya mostró.
- ¿Qué pasa con dos pestañas mirando la misma conversación? Ambas reflejan el mismo estado; la
  fuente de verdad es el servidor.
- ¿Qué pasa en pantallas chicas? Los paneles se apilan y siguen siendo usables.
- ¿Qué pasa si una conversación no tiene traza de LLM (modo local)? Se muestran 0 llamadas y
  costo 0 con la aclaración "modo local".

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: La consola MUST mostrar en simultáneo: el chat de la diseñadora, la bandeja de
  aprobación, el panel "lo que reciben los clientes" (salidas efectivas), el panel de estado HITL
  y el flujo del grafo.
- **FR-002**: El diagrama del flujo MUST reflejar los nodos reales del sistema y marcar: recorrido,
  actual, espera humana, tool, servicio externo y bloqueo por policy.
- **FR-003**: El panel HITL MUST mostrar acción pendiente, riesgo, si sale del estudio, versiones
  con su estado, efectos con su estado (ejecutado, duplicado omitido, bloqueado, fallido) e
  historial de decisiones humanas con actor y hora.
- **FR-004**: La consola MUST permitir aprobar, modificar (texto o campos) y rechazar, y mostrar el
  rechazo de transiciones inválidas.
- **FR-005**: La pestaña Traza MUST mostrar por paso: latencia, llamadas al modelo, tokens, costo y
  modelo; y totales por turno y por conversación.
- **FR-006**: La consola MUST listar los checkpoints del hilo con el paso en el que quedó cada uno.
- **FR-007**: La pestaña Evaluación MUST mostrar el último reporte de la feature 001 y permitir
  lanzar la suite local.
- **FR-008**: La consola MUST obtener todo a través del contrato público del sistema (API), sin
  lógica de aprobación propia.
- **FR-009**: El sistema MUST exponer señales de salud ("vivo" y "listo") y el historial de
  eventos de una conversación.
- **FR-010**: La consola MUST permitir reiniciar los datos de ejemplo, cargar pedidos de demo y
  descargar la conversación con su traza.
- **FR-011**: La consola MUST funcionar sin LLM (modo local) y con LLM.

### Key Entities

- **Conversación**: hilo con cliente activo, turnos, estado y pendiente actual.
- **Paso de flujo**: nodo del grafo con su estado en el turno (recorrido, actual, espera).
- **Propuesta/versión**: acción pendiente con número de versión, hash y estado.
- **Efecto**: operación ejecutada con su clave de idempotencia y resultado.
- **Evento de auditoría**: quién decidió qué, sobre qué versión y con qué resultado.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El recorrido principal del README se puede demostrar completo en la consola en menos
  de 3 minutos, sin usar la terminal.
- **SC-002**: Una persona que no conoce el código identifica, mirando solo la consola, qué agente
  actuó, qué tool usó, qué se aprobó y cuánto costó.
- **SC-003**: Todas las acciones de la consola tienen su equivalente en la API documentada.
- **SC-004**: La consola es usable en un ancho de pantalla de 1280 px y en un celular, sin scroll
  horizontal.

## Assumptions

- Reemplaza o extiende la interfaz web actual; la API sigue siendo la fuente de verdad.
- Se ejecuta localmente o con Docker Compose; no requiere despliegue en la nube.
- Sin autenticación: es una consola de demo para el TFI y no se expone públicamente.
- El canal real (WhatsApp) sigue fuera de alcance; cualquier "chat de cliente" es simulado.
