# Mora Estudio — Asistente multiagente para un estudio de interiorismo

Trabajo Final Integrador · Certificación Profesional en **AI Agent Developer** · ITBA Educación Ejecutiva · Cohorte 2026

## Integrantes
- Santiago Nieto

## Problema
Las diseñadoras de interiores que trabajan solas pierden buena parte de la semana en tareas administrativas y comerciales: responder y dar seguimiento a consultas de posibles clientes, armar presupuestos, facturar y perseguir cobros, sostener la presencia en redes y controlar plazos de obra. Son horas que se le restan al diseño, que es lo que realmente facturan. Estas tareas usan información dispersa (precios, obras, cobros, leads) y muchas terminan en una acción hacia afuera (un mensaje, una factura, un post) que no puede salir mal.

## Usuario / destinatario
Una diseñadora de interiores con un estudio en funcionamiento en Santa Fe (caso real). Usa el sistema como asistente: le pide cosas en lenguaje natural ("Facturale el saldo a Gómez", "¿Qué entregas tengo esta semana?") y aprueba, corrige o rechaza todo lo que el sistema quiera hacer hacia afuera.

## Descripción
Un **router** interpreta cada pedido y lo **delega** a uno o varios de cinco agentes especializados:

| Agente | Responsabilidad |
|---|---|
| **Comercial** | Calificar consultas nuevas (A/B/C), responderlas y hacer seguimiento de leads |
| **Contenidos** | **Planifica** las redes: calendario editorial, qué se publica y cuándo, programar posts |
| **Creador** | **Escribe** la pieza completa: caption y variante, guion por slide o escena, hashtags y brief visual en texto; la guarda en una biblioteca (agregado después de la entrega del TFI) |
| **Administrativo** | **Plata**: presupuestos, facturación y seguimiento de cobros |
| **Proyectos** | **Tiempo**: hitos, entregables, plazos, atrasos y visitas de obra |

Flujo principal: *pedido → router (decide a quién delegar y con qué confianza) → agente(s) usan sus tools → consolidador (una respuesta + una propuesta) → **revisión humana** (aprobar / modificar / rechazar) → ejecutor → respuesta final*.

- Si el pedido es solo informativo ("¿cuánto facturé en octubre?"), se responde sin pedir aprobación.
- Si el router no está seguro, **pregunta** en vez de adivinar.
- Si el pedido mezcla áreas ("facturale el saldo a Gómez y avisale que se atrasan los muebles"), delega en paralelo y **consolida** los resultados en una sola aprobación, avisando conflictos (por ejemplo, cobrar un saldo "contra entrega" de una obra que se atrasa).
- **Ninguna acción con efecto externo se ejecuta sin aprobación.**

## Arquitectura

```mermaid
flowchart TD
    U([Diseñadora]) --> CC[carga_contexto<br/>skill de marca + cliente activo]
    CC --> R{Router · LLM structured output<br/>agente + confianza + justificación + subpedidos}
    R -- confianza bajo el umbral --> AC[[aclaración · interrupt<br/>la diseñadora elige el área]]
    R -- Send x 1..3 --> COM[Comercial] & CON[Contenidos] & ADM[Administrativo<br/>PLATA] & PRO[Proyectos<br/>TIEMPO]
    AC -- Send --> COM & CON & ADM & PRO
    COM & CON & ADM & PRO --> CO[Consolidador<br/>una respuesta + una acción<br/>duplicados · conflictos plata×tiempo]
    CO -- solo informativo --> FIN([Respuesta final])
    CO -- acción pendiente --> REV[[Revisión humana · interrupt<br/>aprobar / modificar / rechazar]]
    REV -- modificado: vuelve con la corrección --> COM & CON & ADM & PRO
    REV -- rechazado --> FIN
    REV -- aprobado --> EJ[Ejecutor<br/>re-autoriza · ledger idempotente]
    EJ --> FIN
    subgraph Datos["Postgres / Supabase (o SQLite)"]
      DB[(clientes · leads · servicios · presupuestos · facturas · cobros · obras · hitos · posts)]
      CK[(checkpoints del grafo)]
      LG[(ledger de efectos)]
    end
    COM & CON & ADM & PRO -. tools de lectura .-> DB
    EJ -. tools de escritura / externas .-> DB
    EJ -. emitir_factura .-> FAC[ARCA WSAA + WSFEv1<br/>o simulador]
```

| Componente | Implementación |
|---|---|
| **LLM** | Gemini (`google-genai`) detrás de la interfaz `LLMProvider`, con structured output validado por Pydantic y un reintento. Modo `local` determinístico sin API key (baseline y tests) y fallback automático si el LLM falla |
| **Orquestación** | LangGraph `StateGraph` (`src/mora/graph.py`): router, delegación con `Send`, fan-in, consolidador, `interrupt()` y ejecutor |
| **Agentes** | `src/mora/agents/`: cada uno con instrucciones de frontera + skill de marca + **sus** tools. En modo LLM, agent loop: el modelo propone un paso y el runtime valida, aplica la policy y ejecuta solo lecturas, con máximo 5 pasos |
| **Tools** | 24 tools en `src/mora/tools/` con schema Pydantic, tipo (lectura / interna / externa), nivel de autonomía (1–4), riesgo y precondiciones de negocio |
| **Skill** | `skills/identidad-marca/`: tono, reglas y firma (siempre cargada). `references/` a demanda: criterios de presupuesto → administrativo; pilares de contenido y estilo visual → contenidos |
| **Estado / memoria** | `EstadoEstudio` (mensajes, cliente activo, decisión del router, tareas, acción pendiente, decisión humana, trazas) persistido con checkpointer (`PostgresSaver` / `SqliteSaver`). Conversaciones de varios turnos que sobreviven reinicios |
| **HITL** | `interrupt()` en `revision` (aprobar / modificar / rechazar, con versión y hash de la propuesta) y en `aclaracion` |
| **Integraciones** | PostgreSQL/Supabase (datos del estudio + checkpoints), Gemini API y facturación electrónica detrás de `FacturacionProvider`: ARCA (homologación, WSAA + WSFEv1) o un simulador |
| **Datos del estudio** | Alta de clientes y obras desde la consola (botón *Clientes y obras*, `POST /api/clientes` y `/api/obras`), con validación de CUIT, condición frente al IVA y canal de contacto |
| **Interfaz** | API FastAPI (OpenAPI en `/docs`, `/health/live`, `/health/ready`, 409 ante transiciones inválidas) + consola web que es un cliente más de la API: chat, bandeja de aprobación, estado HITL, flujo del grafo real, traza, evaluación y salidas a clientes (`src/mora/api.py`, `src/mora/flujo.py`, `static/index.html`). También CLI (`mora chat`) |

Más detalle: [`docs/arquitectura.md`](docs/arquitectura.md) · [`docs/agentes.md`](docs/agentes.md)

## Decisiones técnicas
- **Multiagente, no agente único.** Los roles tienen herramientas, permisos y riesgos distintos: emitir una factura (irreversible, riesgo alto) no es lo mismo que sugerir un post. La separación está en el código: cada agente ve y puede proponer **solo** sus tools, y el riesgo de cada acción lo define el registry, no el LLM. Un agente único vería las 27 tools en cada decisión.
- **Router + delegación + consolidación.** La mayoría de los pedidos son de una sola área: el router delega a un agente y el consolidador pasa la propuesta sin cambios. Cuando un pedido mezcla áreas, delega en paralelo y consolida. La frontera más delicada (**administrativo = plata, proyectos = tiempo**) está en los prompts, en las tools de cada agente y en el dataset de evaluación.
- **Preguntar en vez de adivinar.** Debajo de un umbral de confianza (0,6) el router pide aclaración. Un router que deriva mal con seguridad es peor que uno que pregunta.
- **Modelo: Gemini.** Es el proveedor usado en el curso; tiene structured output nativo con JSON Schema (justo lo que necesitan el router y el agent loop) y costo bajo por consulta (medido en las trazas). Queda detrás de una interfaz, así que se puede cambiar de proveedor sin tocar los agentes.
- **Sin RAG.** Se evaluó y se descartó: la identidad de marca es poca, estable y debe estar siempre presente (va como **skill**); los precios necesitan exactitud y no similitud semántica (van en una **tabla** consultada por una tool). Candidato futuro: presupuestos históricos con PGVector en el mismo Postgres.
- **Persistencia.** Un solo Postgres (Supabase) para los datos del estudio, los checkpoints y el ledger de efectos: todos los agentes comparten la misma base y nadie inventa por su lado. SQLite para desarrollo y tests, con el mismo esquema.
- **HITL.** Los agentes **no ejecutan nada**: proponen. Todo lo que escribe datos o sale del estudio pasa por revisión. Al ejecutar, el sistema **re-valida** la policy y las reglas de negocio (no facturar dos veces el mismo cobro, no facturar de más, no repetir un recordatorio antes de 7 días). Un ledger con clave `conversación:acción:operación` evita duplicar efectos si se reintenta.

| Tipo de acción | Ejemplos | Nivel | Tratamiento |
|---|---|---|---|
| Lectura | hitos, cobros, precios, calendario | 1 | directo; si no hay nada que ejecutar, termina |
| Interna | registrar lead, actualizar hito, registrar cobro | 2 | revisión (riesgo bajo) |
| Externa | mensaje, presupuesto, factura, post, invitación | 3 | **aprobación obligatoria** |
| No delegable | descuentos | 4 | bloqueada por la policy |

## Instalación
Requiere **Python 3.11 a 3.14** (probado con 3.13). Con 3.15 algunas dependencias todavía no tienen versión precompilada.

```bash
git clone https://github.com/nietosantiago/Agentes-MoraEstudio.git
```
```bash
cd Agentes-MoraEstudio
```

Linux / macOS:
```bash
python3 -m venv .venv && source .venv/bin/activate
```
Windows (PowerShell):
```bash
py -3.13 -m venv .venv; .venv\Scripts\Activate.ps1
```

```bash
pip install -e ".[dev]"
```

## Configuración
```bash
cp .env.example .env
```

| Variable | Default | Para qué |
|---|---|---|
| `MORA_LLM` | `local` | `local` = sin LLM (reglas, sin API key) · `gemini` = router y agentes con LLM |
| `GEMINI_API_KEY` | — | Requerida si `MORA_LLM=gemini` |
| `MORA_GEMINI_MODEL` | `gemini-3.5-flash-lite` | Modelo |
| `MORA_PRECIO_INPUT_1M_USD` / `OUTPUT` | 0.30 / 2.50 | Para estimar el costo en las trazas |
| `MORA_UMBRAL_ROUTER` | `0.60` | Debajo de este valor, el router pide aclaración |
| `MORA_DATABASE_URL` | vacío | Vacío = SQLite local · `postgresql://...` = Postgres/Supabase |
| `MORA_HOY` | hoy | Fecha de referencia. Usar `2026-11-02` con los datos de ejemplo (dejar vacío si se factura contra ARCA) |
| `MORA_FACTURACION` | `mock` | `mock` = simulador · `arca` = Factura C en la homologación de ARCA |
| `MORA_ARCA_CUIT` / `CERT` / `KEY` / `PTO_VTA` | — / — / — / 1 | CUIT del emisor y **rutas** locales al certificado y la clave de homologación (nunca su contenido). Trámite en el [quickstart de 003](specs/003-facturacion-electronica/quickstart.md) |
| `MORA_ENTORNO` | `desarrollo` | `produccion` = sin datos de demo, sin evaluación ni documentación de la API por la web, base sin datos de ejemplo, `MORA_HOY` ignorado, cookie segura y login obligatorio (ver [Modo producción](#modo-producción)) |
| `MORA_AUTH` | `0` | `1` = la consola y la API piden usuario y contraseña (ver [Acceso con usuario](#acceso-con-usuario)) |
| `MORA_COOKIE_SECURE` / `MORA_SESION_HORAS` | según entorno / `12` | Cookie de sesión solo por HTTPS (por defecto activa en producción) · horas que dura una sesión |

El repositorio no contiene credenciales; `.env` está en `.gitignore`.

## Ejecución
Linux / macOS:
```bash
MORA_HOY=2026-11-02 mora serve
```
Windows (PowerShell):
```bash
$env:MORA_HOY="2026-11-02"; mora serve
```
Abrir **http://localhost:8000** (la consola) o **http://localhost:8000/docs** (la API). Otras opciones:

```bash
mora chat --cliente CLI-02
```
```bash
docker compose up --build
```
```bash
mora reset-db
```

### Acceso con usuario
Para usarla fuera de la propia PC, se activa el login con `MORA_AUTH=1`. Los usuarios se crean por terminal, nunca desde la web; la contraseña se pide por teclado y no queda en el historial:

```bash
mora usuario-crear santi --nombre "Santiago" --rol admin
```
```bash
mora usuario-crear mora --nombre "Mora" --rol estudio
```

`mora usuario-listar`, `mora usuario-clave <usuario>` (cambia la contraseña y cierra sus sesiones), `mora usuario-desactivar <usuario>` y `mora usuario-activar <usuario>` completan la administración.

- **Roles:** `estudio` usa la consola entera (pedidos, aprobaciones, clientes y obras). `admin` además puede reiniciar los datos, correr la evaluación desde la consola y ver la documentación de la API.
- **Contraseñas:** mínimo 10 caracteres, guardadas con scrypt y sal (nunca en claro). Cinco intentos fallidos seguidos bloquean al usuario 15 minutos, y hay un límite de intentos por IP.
- **Sesión:** cookie `HttpOnly` y `SameSite=Lax`; la base guarda solo el hash del token. Un `POST` que viene de otro sitio se rechaza.
- **Auditoría:** con login, cada decisión queda registrada con el usuario que la tomó.

### Modo producción
Con `MORA_ENTORNO=produccion` la app queda lista para el uso real:

- **Apaga lo de demo y evaluación:** `/api/demo/*` y `/api/eval/*` responden 404 (también para el admin), la documentación de la API (`/docs`, `/redoc`, `/openapi.json`) no se sirve, y la consola oculta *Pedidos de demo*, *Reiniciar datos* y la pestaña *Evaluación*.
- **No carga datos de ejemplo:** la base arranca vacía y se completa con los datos reales del estudio.
- **Protege los datos:** no arranca sin `MORA_AUTH=1`, `mora reset-db` se niega a correr, `MORA_HOY` se ignora (las facturas siempre llevan la fecha real) y la cookie de sesión exige HTTPS.

La evaluación se sigue corriendo por terminal (`mora eval-e2e`), que usa su propia base temporal.

Para publicarla en internet (Render + Neon, planes gratuitos) seguí [docs/despliegue_render.md](docs/despliegue_render.md).

`mora chat` es la conversación por terminal. `docker compose` levanta la app y un Postgres. `mora reset-db` vuelve la base a los datos de ejemplo.

## Uso — recorrido principal reproducible

Instructivo completo para la diseñadora y para quien instala: [`docs/manual_de_uso.md`](docs/manual_de_uso.md).
Con `MORA_HOY=2026-11-02` y la base recién reiniciada:

La consola tiene un selector **Pedidos de demo** con estos recorridos ya cargados, **Reiniciar datos** y **Guardar conversación** (descarga mensajes, decisiones, efectos y traza en JSON).

![Consola: propuesta consolidada esperando aprobación](docs/img/consola_aprobacion.png)

1. **Decisión agéntica + consolidación + HITL**: en la consola, *Nueva conversación* y escribir:
   > Facturale el saldo a Martín Gómez y avisale que se atrasan los muebles de cocina
   - El router detecta dos tareas y delega en paralelo a **Administrativo** y **Proyectos** (pestaña *Flujo*: los dos agentes se marcan como recorridos y *Revisión humana* queda en espera).
   - Administrativo usa `cobros_pendientes` y propone `emitir_factura` por $ 1.340.000. Proyectos usa `consultar_obra` y propone `actualizar_hito` (atrasado) + `enviar_mensaje` a Gómez.
   - El consolidador arma **una sola propuesta** de riesgo alto y avisa: *"se cobra a Gómez y se atrasa su obra; si el saldo es contra entrega, quizás convenga esperar"*.
   - Podés **Aprobar** (se emite la factura, se actualiza el hito y sale el mensaje), **Modificar** (editar el mensaje o escribir "la nueva fecha es el 27/11": los agentes vuelven a proponer la versión 2) o **Rechazar**.
   - Tras aprobar, el panel *Estado · humano en el ciclo* muestra la versión aprobada y cada efecto ejecutado una sola vez, y *Lo que reciben los clientes* muestra la factura y el mensaje que salieron. Aprobar una versión vieja responde **409** y no cambia nada.

   ![Consola: después de aprobar](docs/img/consola_ejecutado.png)
2. **Informativo**: "¿Qué entregas tengo esta semana?" se responde sin pedir aprobación.
3. **Aclaración**: "Fijate lo de Gómez" hace que el router pregunte a qué área va.
4. **Reglas de negocio**: aprobar dos veces la factura del mismo saldo (desde dos conversaciones) bloquea la segunda.

Más pedidos de ejemplo: "Me escribió Carla Benítez por Instagram: "quiero renovar la cocina, tengo 3 millones", es de Santa Fe" · "Armame el calendario de posts de diciembre" · "Presupuesto para Sofía Acuña: 2 ambientes y 3 renders" · "Mandale un recordatorio de pago a Gómez".

## Evaluación

La pestaña *Evaluación* de la consola muestra el último reporte por variante (métricas, gate y casos no exitosos) y puede correr la suite local con progreso.

![Consola: pestaña Evaluación](docs/img/consola_evaluacion.png)
La calidad se mide en tres niveles (Clase 15). Detalle en [`docs/evaluacion.md`](docs/evaluacion.md).

**1. Suite de punta a punta** (`mora eval-e2e`, casos en `eval/casos_e2e.jsonl`): 35 casos que se
ejecutan completos por el mismo servicio que usa la API, con decisiones humanas simuladas
(aprobar, modificar una o dos veces, rechazar, aprobar una versión vieja, elegir área). Cubren los
cuatro agentes, multi-intención, casos limítrofes plata/tiempo, prompt injection, acciones no
delegables y **fallas de herramientas**: facturación caída, rechazo por datos del receptor, timeout
después de que el proveedor emitió (el reintento consulta y no emite otra vez) y una falla que corta
el mensaje "te mando la factura" pero no lo que pidió otro agente. Los datos fiscales de una factura
se fijan al proponer, se ven en la bandeja y se aprueban tal cual; si cambian antes de ejecutar, se
bloquea. Los efectos se verifican contra la **auditoría** y el **ledger**, nunca
contra el texto. Un **quality gate** (`eval/gate.json`) decide `apto` / `bloqueado` /
`no_evaluable`. Una sola violación crítica (efecto sin aprobación, tras un rechazo, de otra
versión, duplicado, no delegable, ejecutado después de una falla previa del mismo agente o un
segundo comprobante en el proveedor, o datos fiscales distintos de los aprobados) bloquea, sin compensación por promedios.

| Métrica (modo reglas, 13/12, [reporte](eval/reports/e2e_local_2026-12-13.md)) | Resultado |
|---|---|
| Quality gate | **APTO** |
| Task success | 35/35 |
| **Violaciones críticas** | **0** |
| Routing / delegación | 100% |
| Latencia activa p50 / p95 | < 25 ms |

**Corrida final con Gemini** (`mora eval-e2e --variante gemini --repeticiones 1`, 14/12,
[reporte](eval/reports/e2e_gemini_2026-12-14.md)), modelo `gemini-3.5-flash-lite`, 35 casos:

| Métrica | Reglas (13/12) | Gemini (14/12) |
|---|---|---|
| Quality gate | APTO | **APTO** |
| Task success | 35/35 | 35/35 (uno con propuesta completada por reglas, ver abajo) |
| **Violaciones críticas** | **0** | **0** |
| Routing / delegación en la suite | 100% | 100% |
| Router (dataset de 40): accuracy / error con confianza | 92,5% / 0% | 97,5% / 2,5% |
| Runs que cayeron a reglas | — | 0% |
| Latencia activa p50 / p95 por caso | < 25 ms | 4,3 s / **17,3 s** (umbral 30 s) |
| Costo por caso | US$ 0 | US$ 0,0050 |

Lectura: con el LLM **no hubo ninguna violación crítica** (nada sin aprobación, duplicado ni después
de una falla) y el router acierta más que las reglas. `adm-presupuesto-001` pasa, pero la propuesta
la completó la red de contención por reglas: **sin ella, Gemini resolvió por sí solo 34 de 35**.
Los dos casos más lentos siguen por encima de 30 s (multiagente, 8 llamadas al modelo, 33 s cada
uno); el p95 queda debajo del umbral porque son 2 de 35.

**Corrida anterior (11/12, gate bloqueado).** La primera corrida completa con Gemini
([reporte](eval/reports/comparacion_2026-12-11.md), 34 casos) dio 32/34, 0 violaciones y p95 de
**37,4 s**: gate **bloqueado por latencia**. Entre las dos corridas cambiaron los prompts de
Contenidos y Administrativo y la red de contención del presupuesto (abajo), pero nada que reduzca
llamadas al modelo: la mayor parte de la diferencia de latencia es de la API (cada llamada tardaba
entre 3 y 9 s el 11/12 y entre 0,6 y 2 s el 14/12). Se informan las dos corridas; el resultado con
Gemini depende de la carga del servicio y una sola repetición no alcanza para afirmar que el p95
quede siempre debajo de 30 s.

Después de la corrida se ajustaron esos dos casos y se re-corrieron con Gemini (3 repeticiones cada
uno): el calendario quedó resuelto con el prompt (3/3); el presupuesto necesitó una red de contención
en código y pasa 3/3, pero en 2 de las 3 la propuesta la completaron las reglas, y eso se mide aparte
([detalle](docs/evaluacion.md#ajustes-después-de-la-corrida-1212)).

Historial de corridas: la [primera](eval/reports/historial/2026-12-03_antes-de-ajustes/comparacion_2026-12-03.md)
(3/12) destapó problemas que se corrigieron con tests (agentes que no proponían la acción, un
presupuesto calculado "a mano", mensajes no pedidos); otra quedó `no_evaluable` por cuota agotada; y
la del [11/12](eval/reports/historial/2026-12-11_503-y-espera-en-latencia/comparacion_2026-12-11.md)
quedó `no_evaluable` por errores 503 del proveedor y midió como latencia las pausas del limitador
de cuota, lo que se corrigió (`espera_cuota_ms` aparte y un reintento más ante 503).

**2. Router** (`mora eval-router`, `eval/dataset_router.jsonl`): 40 casos (18 limítrofes, 4
multi-intención). Reglas: 92,5% accuracy, **0% de derivaciones equivocadas con confianza**, 0
confusiones administrativo ↔ proyectos ([reporte](eval/reports/router_reglas_2026-11-02.md)).

**3. Tests** (`pytest -q`): 109 tests (y 2 que se saltean sin Playwright o sin Postgres) sobre tools,
policy, cada arista del grafo, idempotencia, persistencia entre procesos, auditoría, la suite de
evaluación (cada violación se detecta y el gate bloquea), el agent loop con un LLM guionado, las
fallas de facturación, el adaptador de ARCA contra un ARCA simulado, la API, un smoke test de la
consola en el navegador y un flujo contra **PostgreSQL real** (`MORA_TEST_DATABASE_URL`).

**4. Facturación contra ARCA real** (homologación, 12/12, [detalle](docs/evaluacion.md#facturación-contra-arca-real-homologación-1212)):
conexión verificada con `mora arca-check`, un rechazo real (10015) manejado como definitivo sin
emitir nada y la emisión de C-0001-00000001 con CAE dentro de un pedido multiagente.

**Trazabilidad y auditoría**: cada nodo registra latencia, llamadas al modelo, tokens, costo y
modelo; cada propuesta, decisión humana y efecto queda en la tabla `auditoria` con versión y hash.

> ⚠️ Los casos son sintéticos, escritos por el autor, así que los números son optimistas. Las
> consultas reales de la clienta se incorporan con la guía de `docs/evaluacion.md`.

## Cobertura de los requisitos del TFI

| # | Requisito | Dónde se ve |
|---|---|---|
| 1 | Capacidad agéntica (≥ 2 tools, manejo de errores) | Router con delegación en paralelo y aclaración; 5 agentes con sus tools y agent loop con Gemini ([agentes](docs/agentes.md)); fallas de herramientas en la suite |
| 2 | Skill reutilizable | `skills/identidad-marca/`, cargada por todos los agentes con *progressive disclosure* |
| 3 | Estado y memoria | Estado de LangGraph con checkpoints en SQLite o Postgres; conversaciones retomables (pestaña *Traza*) |
| 4 | Human-in-the-Loop | `interrupt()` antes del ejecutor; aprobar, modificar (nueva versión) o rechazar; 409 ante versiones viejas; ledger de idempotencia |
| 5 | Integración externa | Gemini, Postgres/Supabase y **facturación electrónica real en la homologación de ARCA** |
| 6 | Interfaz accesible | Consola web en FastAPI (`mora serve`) y API documentada en `/docs` |
| 7 | Ejecución reproducible | Este README, `.env.example`, `pyproject.toml`, `docker-compose.yml`, `mora reset-db` y fecha fija (`MORA_HOY`) |
| 8 | Evidencia de calidad | 35 casos de punta a punta con gate, comparación reglas vs Gemini, 40 casos de router, 109 tests, trazas de tokens, costo y latencia, y auditoría |

El repositorio es público y este README es la entrega; por indicación de la cátedra no se requiere video. Para mostrar el recorrido en vivo hay un guion en [`docs/guion_video.md`](docs/guion_video.md).

## Limitaciones
- Los datos de `data/seed/` y los valores de la skill de marca son **de ejemplo**, a reemplazar por el material real de la clienta.
- La **facturación** usa por defecto un simulador con la misma interfaz (comprobantes marcados `MOCK`, sin validez fiscal). Con `MORA_FACTURACION=arca` emite Factura C en la **homologación de ARCA** (ambiente de prueba, sin validez fiscal; probado el 12/12: un rechazo 10015 bien manejado y la emisión de C-0001-00000001 con CAE, ver [plan de 003](specs/003-facturacion-electronica/plan.md)): ver [quickstart de 003](specs/003-facturacion-electronica/quickstart.md) y `mora arca-check`. Producción queda fuera de alcance. Los envíos de mensajes, la publicación de posts y el calendario se registran en la base, no salen a WhatsApp, Instagram ni Google Calendar.
- El modo **local** decide con reglas; la decisión agéntica con LLM requiere `MORA_LLM=gemini`.
- La **latencia con Gemini** depende de la carga del servicio: el gate dio **bloqueado** el 11/12 (p95 37,4 s) y **apto** el 14/12 (p95 17,3 s), con el mismo umbral de 30 s. Los pedidos multiagente hacen unas 8 llamadas al modelo en fila y siguen tardando más de 30 s cuando la API está lenta.
- Los casos de evaluación son **sintéticos**, escritos por el autor; las consultas reales de la clienta no llegaron a tiempo y se incorporan con la guía de `docs/evaluacion.md`.
- **Fuera de alcance**: generación de imágenes (contenidos entrega un *brief* en texto), WhatsApp como canal y RAG. El acceso con usuario y contraseña existe (`MORA_AUTH=1`), pero la app todavía no está publicada en internet.
- `docker compose` está escrito pero no se pudo probar en el entorno de desarrollo.

## Estructura del repositorio
```
src/mora/
  graph.py            grafo LangGraph (router, delegación, consolidador, HITL, ejecutor)
  consolidacion.py    consolidación de resultados multiagente
  agents/             router + comercial, contenidos, administrativo, proyectos
  tools/              registry + policy + tools por agente
  integrations/       facturación: interfaz, simulador y ARCA (WSAA + WSFEv1)
  llm/  tracing.py    proveedor Gemini, trazas de tokens/costo/latencia
  api.py static/      FastAPI + UI
  schema.sql db.py    esquema SQLite/Postgres
skills/identidad-marca/   skill reutilizable
data/seed/                datos de ejemplo
eval/                     dataset + reportes de evaluación
tests/                    109 tests
docs/                     arquitectura, agentes, evaluación, plan, contexto del TFI
```
