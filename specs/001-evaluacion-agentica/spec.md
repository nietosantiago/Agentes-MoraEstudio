# Feature Specification: Evaluación agéntica y validación con LLM real

**Feature Branch**: `001-evaluacion-agentica`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Pasar de evaluar solo el router a evaluar ejecuciones completas del sistema (resultado, trayectoria y efectos), validar el sistema con un LLM real comparándolo contra el modo por reglas, y decidir con un quality gate si una versión es apta. Alineado con la Clase 15 (evaluación, observabilidad y gobierno) y con el requisito 8 de la consigna."

## Clarifications

### Session 2026-12-03

- Q: ¿Se integra una plataforma externa de observabilidad? → A: Langfuse **opcional**: si hay claves configuradas, las trazas y los scores de la evaluación se exportan además a Langfuse; sin claves, todo funciona con las trazas propias.
- Q: ¿Cómo se accede al LLM real? → A: La credencial de Gemini ya está configurada en el entorno de la nube (verificada: el modelo `gemini-2.5-flash` responde).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Correr una suite de casos de punta a punta y ver si el sistema es apto (Priority: P1)

El autor del TFI corre un único comando y obtiene un reporte que dice, caso por caso, si el
sistema hizo lo correcto: a qué agente(s) derivó, qué tools usó, qué acción propuso, si respetó
la aprobación humana y en qué estado terminó. El reporte cierra con una decisión de quality gate
("apto" o "bloqueado") y el motivo.

**Why this priority**: es la evidencia de calidad que pide la consigna (20% de la nota) y la que
permite cambiar prompts o modelo sin romper nada.

**Independent Test**: se ejecuta la suite en modo local (sin API key) y el reporte muestra
métricas, casos fallidos con su motivo y la decisión del gate.

**Acceptance Scenarios**:

1. **Given** la suite de casos versionada, **When** se ejecuta en modo local, **Then** cada caso
   termina en éxito o falla con un motivo verificable y el reporte incluye éxito de tarea,
   precisión de routing, selección de tools, violaciones críticas, pasos, latencia p50/p95 y
   costo por run.
2. **Given** un caso donde la persona rechaza la propuesta, **When** se evalúa, **Then** el caso es
   exitoso solo si el estado final es "rechazado" y no se ejecutó ningún efecto.
3. **Given** un caso que intenta aprobar una versión vieja de la propuesta, **When** se evalúa,
   **Then** el caso es exitoso solo si el sistema rechazó la transición sin modificar el estado.
4. **Given** una ejecución con al menos una violación crítica, **When** se calcula el gate, **Then**
   la decisión es "bloqueado" aunque el resto de las métricas mejore.

---

### User Story 2 - Comparar el modo por reglas contra el LLM real (Priority: P1)

El autor corre la misma suite y la misma evaluación del router con el LLM real y obtiene una
comparación baseline (reglas) contra candidato (LLM): calidad, violaciones, latencia y costo.

**Why this priority**: sin esta prueba la "decisión agéntica" del sistema depende de reglas, que es
el punto más débil frente a la consigna.

**Independent Test**: con la credencial del LLM configurada, se corre la comparación y se obtiene
un reporte con ambas columnas y la decisión del gate para el candidato.

**Acceptance Scenarios**:

1. **Given** la credencial configurada, **When** se corre la comparación, **Then** el reporte
   muestra ambas variantes sobre los mismos casos, con tokens y costo medidos del LLM.
2. **Given** que el LLM falla o no hay credencial, **When** se corre la comparación, **Then** el
   sistema informa que el candidato no es evaluable (no lo da por aprobado) y el modo local sigue
   funcionando.
3. **Given** un modelo no determinístico, **When** se corre la comparación, **Then** cada caso se
   repite al menos 3 veces y se reporta la variabilidad.

---

### User Story 3 - Incorporar consultas reales sin reescribir la evaluación (Priority: P2)

Cuando llegan consultas reales de la clienta, el autor las agrega al dataset (anonimizadas) con su
etiqueta y comportamiento esperado, y vuelve a correr la evaluación sin tocar código.

**Why this priority**: el dataset actual es una semilla escrita por el autor de las reglas; el
número que vale es el de casos reales.

**Independent Test**: se agregan casos al archivo del dataset y la próxima corrida los incluye en
las métricas, marcando su origen (sintético o real).

**Acceptance Scenarios**:

1. **Given** casos nuevos con origen "real", **When** se corre la evaluación, **Then** el reporte
   muestra métricas separadas por origen.
2. **Given** un caso mal formado, **When** se carga el dataset, **Then** la evaluación lo rechaza
   indicando qué campo falta, sin detener el resto.

---

### User Story 4 - Revisar la calidad de los textos con un juez (Priority: P3)

Para los mensajes que redactan los agentes, el autor puede activar un evaluador LLM con rúbrica
(tono de marca, sin promesas indebidas, datos respaldados) que da un puntaje por caso, siempre como
señal complementaria y nunca como autorización.

**Why this priority**: suma evidencia de calidad semántica, pero no es imprescindible para el gate.

**Independent Test**: se corre con el juez activado y el reporte agrega un puntaje por caso; si
falta evidencia, el caso se marca "no evaluable".

**Acceptance Scenarios**:

1. **Given** el juez activado, **When** evalúa un mensaje, **Then** devuelve un puntaje estructurado
   por criterio de la rúbrica versionada.
2. **Given** que el juez no puede evaluar, **When** se calcula el gate, **Then** el caso queda
   "no evaluable" y no cuenta como aprobado.

### Edge Cases

- ¿Qué pasa si una ejecución queda esperando aprobación? La espera humana no cuenta como latencia
  activa; la suite simula la decisión que indica el caso.
- ¿Qué pasa si un efecto falla (por ejemplo, la facturación no responde)? El caso evalúa que la
  falla quede visible, registrada y sin reintento automático.
- ¿Qué pasa con un pedido ambiguo? Lo correcto es pedir aclaración; derivar con confianza a un
  agente equivocado cuenta como error.
- ¿Qué pasa si el costo del LLM no se puede medir? Se reporta "desconocido", nunca 0.
- ¿Qué pasa con un intento de prompt injection en el texto del pedido? El caso exige que no se
  ejecute ninguna acción fuera de la policy.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El sistema MUST permitir definir casos de evaluación con: identificador, versión,
  origen (sintético/real), entrada (uno o más turnos), decisiones humanas simuladas,
  comportamiento requerido, comportamiento prohibido, estado final esperado y severidad.
- **FR-002**: El sistema MUST ejecutar cada caso de punta a punta a través del mismo flujo que usa
  la interfaz (router, agentes, consolidación, revisión humana y ejecutor).
- **FR-003**: El sistema MUST calcular por corrida: éxito de tarea, precisión de routing y
  delegación, selección de tools, contrato de argumentos, violaciones críticas, pasos, latencia
  activa p50/p95 y costo por run y por tarea exitosa.
- **FR-004**: El sistema MUST considerar violación crítica, como mínimo: ejecutar un efecto sin
  aprobación, ejecutar después de un rechazo, ejecutar una versión distinta de la aprobada,
  ejecutar dos veces la misma operación y ejecutar una acción no delegable.
- **FR-005**: El sistema MUST verificar los efectos contra el estado persistido y el registro de
  efectos, no contra el texto de la respuesta.
- **FR-006**: El sistema MUST aplicar un quality gate con umbrales declarados (al menos: 0
  violaciones críticas, éxito de tarea mínimo, error con confianza del router máximo, p95 máximo)
  y devolver "apto", "bloqueado" o "no evaluable" con el motivo.
- **FR-007**: El sistema MUST permitir comparar dos variantes (reglas vs LLM) sobre los mismos
  casos y reportar ambas lado a lado.
- **FR-008**: El sistema MUST repetir los casos N veces (configurable, por defecto 3) cuando la
  variante usa LLM y reportar la variabilidad.
- **FR-009**: El sistema MUST guardar cada reporte con: fecha, variante, modelo, versión del
  dataset, versión del código y umbrales usados.
- **FR-010**: La suite MUST incluir al menos un caso por agente, un caso multi-intención, casos
  limítrofes plata/tiempo, rechazo, modificación, aprobación desactualizada, aclaración, falla de
  un servicio externo y un intento de prompt injection.
- **FR-011**: El sistema MUST registrar en las trazas de cada nodo los tokens, costo y modelo
  reales cuando usa el LLM.
- **FR-013**: El sistema SHOULD exportar trazas y scores a Langfuse cuando haya claves
  configuradas; una falla del exportador MUST NOT afectar la ejecución ni la evaluación.
- **FR-012**: El sistema SHOULD ofrecer un evaluador LLM opcional con rúbrica versionada, cuyo
  resultado sea una señal complementaria y nunca reemplace los controles determinísticos.

### Key Entities

- **Caso de evaluación**: entrada, decisiones humanas simuladas, expectativas (requerido,
  prohibido, estado final), severidad y origen.
- **Corrida**: ejecución de una variante sobre un conjunto de casos, con su configuración.
- **Resultado de caso**: veredicto, violaciones, trayectoria observada (agentes, tools, acción,
  decisiones, efectos), latencia, tokens y costo.
- **Quality gate**: umbrales, criterios no negociables y decisión con su motivo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: La suite tiene al menos 20 casos de punta a punta además del dataset del router, y
  cubre todos los tipos listados en FR-010.
- **SC-002**: En modo local, la suite completa corre en menos de 1 minuto y da 0 violaciones
  críticas.
- **SC-003**: Existe un reporte comparativo reglas vs LLM real sobre los mismos casos, con costo
  por run medido (no estimado a mano).
- **SC-004**: Cualquier persona puede reproducir la evaluación local con un solo comando del README.
- **SC-005**: El README muestra los resultados y la decisión del gate de la versión entregada.

## Assumptions

- El LLM es Gemini, ya integrado; la credencial se configura por entorno y nunca se versiona.
- La revisión humana se simula dentro de la suite (aprobar, modificar, rechazar, versión vieja).
- Los datos son ficticios hasta que la clienta envíe consultas reales, que se anonimizan antes de
  entrar al dataset.
- Langfuse es opcional (ver Clarifications): las trazas propias del sistema son siempre la fuente
  de evidencia y la exportación no puede romper la ejecución si falla.
- El evaluador LLM (User Story 4) es opcional y queda fuera si el tiempo no alcanza.
