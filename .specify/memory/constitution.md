# Mora Estudio — Asistente multiagente Constitution

Reglas no negociables del proyecto (TFI · AI Agent Developer · ITBA). Toda spec, plan, tarea e
implementación generada con Spec Kit tiene que respetarlas. Fuentes: `README.md`,
`docs/arquitectura.md`, `docs/contexto_tfi.md` y las instrucciones oficiales de entrega.

## Core Principles

### I. Humano en el ciclo antes de cualquier efecto (NON-NEGOTIABLE)

- Los agentes MUST NOT ejecutar efectos. Solo leen con tools de lectura y proponen una
  `AccionPendiente`. El único componente que ejecuta es el ejecutor, después de una aprobación
  humana explícita de la **versión exacta** propuesta (hash).
- Toda acción de tipo `interna` o `externa` MUST pasar por revisión (aprobar / modificar /
  rechazar). Las de nivel 4 (por ejemplo, descuentos) MUST quedar bloqueadas por la policy.
- El ejecutor MUST re-validar policy, schema y precondiciones de negocio antes del efecto, y MUST
  usar una clave de idempotencia por conversación, acción y operación. Una falla con resultado
  ambiguo MUST quedar registrada y MUST NOT reintentarse sola.
- Rationale: es el punto más fuerte del caso real (la diseñadora no puede enviar una factura o
  un mensaje equivocado) y un requisito obligatorio de la consigna.

### II. Fronteras de dominio y mínimo privilegio

- Cada agente MUST usar solo sus propias tools. La frontera crítica es
  **administrativo = plata** (presupuesto, factura, cobro) y **proyectos = tiempo** (fecha,
  hito, entregable), y MUST figurar en los prompts, en el registro de tools y en el dataset de
  evaluación.
- El riesgo y el carácter externo de una acción MUST salir del registro de tools, nunca del LLM.
- Agregar un agente, una tool o un framework MUST justificarse por el problema y la rúbrica, no
  por complejidad.
- Rationale: la separación de permisos y riesgos es lo que justifica el diseño multiagente.

### III. Contratos tipados y LLM con red de seguridad

- Todo lo que cruza una frontera (router, agentes, consolidador, ejecutor, decisión humana, API)
  MUST ser un modelo Pydantic validado. Las salidas del LLM MUST validarse con structured output.
- El texto del usuario y de las tools MUST tratarse como dato, no como instrucción.
- El modo local determinístico (sin API key) MUST seguir funcionando. Todo uso de LLM MUST tener
  fallback y el fallback MUST quedar registrado en la traza.
- Rationale: reproducibilidad, tests sin costo y degradación controlada ante fallas del proveedor.

### IV. Evidencia medible antes que impresiones

- Cada cambio de comportamiento MUST tener tests (pytest) que pasen. Los efectos MUST verificarse
  contra el estado persistido y el ledger, no solo contra el texto de respuesta.
- Las evaluaciones MUST reportar éxito de tarea, routing, uso de tools, latencia p50/p95, costo
  por run y **violaciones críticas**. El umbral de violaciones críticas es **0 observadas** y no
  se compensa con promedios.
- Un cambio de prompt, modelo o proveedor es un cambio de comportamiento: MUST correr la
  evaluación y compararse contra el baseline antes de mergearse.
- Rationale: evaluación y trazabilidad valen el 20% de la nota (Clase 15).

### V. Observabilidad sin exponer datos

- Cada nodo del grafo MUST registrar latencia, llamadas al modelo, tokens, costo estimado y
  resultado. Las decisiones humanas y los efectos MUST quedar auditados (actor, versión aprobada,
  resultado).
- La telemetría MUST NOT incluir secretos, API keys ni datos personales innecesarios. Los datos
  de ejemplo son ficticios y MUST indicarse como tales.
- Rationale: poder explicar en la defensa qué pasó, dónde y con qué costo.

### VI. Simplicidad y alcance acotado

- Una solución acotada, estable y evaluada MUST priorizarse sobre una arquitectura ambiciosa
  incompleta. Cada feature MUST poder demostrarse de punta a punta por sí sola.
- Ante falta de tiempo, el orden de recorte es: features opcionales → contenidos → proyectos. El
  flujo principal con HITL y la evaluación MUST NOT recortarse.
- Rationale: el 30% de la nota es funcionamiento end-to-end.

## Restricciones técnicas y de entrega

- Stack: Python 3.11–3.14, LangGraph, Pydantic, FastAPI, Gemini (opcional), PostgreSQL/Supabase o
  SQLite con el mismo esquema.
- Capas separadas (Clase 14): dominio agéntico → servicio → API HTTP → interfaz. La interfaz MUST
  consumir la API y MUST NOT contener reglas de aprobación ni lógica del agente.
- Una transición inválida (por ejemplo, aprobar una versión vieja) MUST responder 409 sin
  modificar el estado.
- El repositorio MUST NOT contener credenciales. La configuración va en `.env` (ignorado por git)
  y se documenta en `.env.example`.
- La ejecución MUST ser reproducible por un tercero con el README (instalación, configuración,
  ejecución, uso y evaluación). Docker Compose MUST estar probado antes de la entrega.
- Documentación y artefactos de especificación en español.

## Flujo de desarrollo y quality gates

- Cada feature sigue el ciclo Spec Kit: `specify` → `clarify` → `plan` → `tasks` → `analyze` →
  `implement` → `converge`.
- Se trabaja en una rama por feature. Nunca se pushea directo a `main`: todo entra por pull
  request revisado y mergeado por el autor del TFI.
- Gate de merge: `pytest` en verde, cero violaciones críticas en la suite de evaluación, el
  router no empeora su tasa de error con confianza y el README refleja el cambio.
- Fecha límite interna: 2026-12-14 (congelamiento y tag `v1.0-tfi`). Entrega: 2026-12-16.

## Governance

- Esta constitución prevalece sobre cualquier otra práctica del repositorio. Las specs, planes y
  tareas MUST verificar su cumplimiento (sección "Constitution Check" del plan).
- Una enmienda MUST documentarse en este archivo con su versión y fecha, y MUST revisar las specs
  activas afectadas.
- Versionado semántico: MAJOR si se elimina o redefine un principio; MINOR si se agrega uno o se
  amplía materialmente; PATCH para aclaraciones.
- Toda excepción a un principio MUST justificarse por escrito en el plan de la feature
  (sección "Complexity Tracking").

**Version**: 1.0.0 | **Ratified**: 2026-12-03 | **Last Amended**: 2026-12-03
