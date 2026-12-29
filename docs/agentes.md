# Agentes y tools

Un agente = instrucciones (frontera + identidad de marca) + **sus** tools + contrato `ResultadoAgente` + límites. Todos leen la misma base y la misma Skill de marca.

## Router — `agents/router.py`
- Salida: `DecisionRouter{agente, confianza, justificacion, subpedidos, metodo}`. `subpedidos` (2–3) solo si el pedido mezcla áreas.
- Modo LLM: prompt con la frontera explícita y ejemplos limítrofes ("¿Cuándo me paga Gómez?" → administrativo; "¿Cuándo entrego los renders de Gómez?" → proyectos).
- Modo reglas: señales ponderadas por dominio; `confianza = s1 / (s1 + s2 + 0,8)`, así que si dos dominios compiten la confianza baja y se pregunta.

## Consolidador — `consolidacion.py`
No es un agente con LLM: es un nodo determinístico que junta los resultados cuando el router delegó a varios agentes. Arma una respuesta, una acción y observaciones (duplicados, mismo destinatario, cruce plata × tiempo, fallas parciales). Ver [`arquitectura.md`](arquitectura.md#delegación-y-consolidación-arquitectura-b-mecanismo-de-delegación--consolidación-de-resultados).

## Frontera crítica: administrativo = PLATA, proyectos = TIEMPO
Está escrita en el prompt del router y en la `frontera` de cada agente, y el código la refuerza: proyectos **no tiene** tools de cobros y administrativo **no tiene** tools de hitos. El dataset de evaluación incluye 7 casos limítrofes entre estos dos agentes.

## Comercial — `agents/comercial.py`
Calificación y seguimiento de leads. No da precios (eso es de administrativo).

| Tool | Tipo | Nivel | Riesgo |
|---|---|---|---|
| `buscar_contacto` | lectura | 1 | bajo |
| `listar_leads` | lectura | 1 | bajo |
| `calificar_lead` (A/B/C: zona, presupuesto, tipo de proyecto) | lectura | 1 | bajo |
| `consultar_servicios` (sin precios) | lectura | 1 | bajo |
| `registrar_lead` | interna | 2 | bajo |
| `enviar_mensaje` | **externa** | 3 | medio |

Pedidos típicos: "Me escribió Carla por Instagram: '…'" → califica, registra y redacta la respuesta. "Haceme el seguimiento de los leads que no contestaron" → lista los leads con más de 5 días sin contacto y prepara un mensaje para cada uno.

## Contenidos — `agents/contenidos.py`
Calendario editorial y borradores (copy, hashtags y **brief visual en texto**; no genera imágenes). Solo usa obras marcadas como `publicable`.

| Tool | Tipo | Nivel | Riesgo |
|---|---|---|---|
| `calendario_contenidos`, `pilares_contenido`, `obras_publicables`, `consultar_servicios`, `piezas_guardadas` | lectura | 1 | bajo |
| `programar_posts` | **externa** | 3 | medio |

Pedidos típicos: "Armame el calendario de posts de diciembre" (martes y viernes, rotando pilares) o "Un reel con tips de iluminación para el viernes". `programar_posts` rechaza fechas que ya pasaron, y lo revisa al proponer.

## Creador de contenido — `agents/creador.py`
Agregado después de la entrega del TFI. **Escribe** la pieza completa; contenidos **planifica** (qué y cuándo se
publica). Frontera: "escribime el guion de un reel sobre iluminación" o "redactame los textos del carrusel de Ríos"
va al creador; "armame el calendario de diciembre" o "programá el reel del viernes" va a contenidos.

Cada pieza trae caption, una variante corta, hashtags, el guion (5-8 slides de carrusel, 4-6 escenas de reel con
sus segundos o 3-5 cuadros de historia) y un **brief visual en texto** para la diseñadora gráfica, con la paleta de
la marca y el formato. El estilo visual va siempre en las instrucciones del agente. No genera imágenes, no firma
los textos de redes y no publica: propone `guardar_pieza` y, al aprobarla, la pieza queda en la biblioteca
(`piezas`, estado `aprobada`).

| Tool | Tipo | Nivel | Riesgo |
|---|---|---|---|
| `pilares_contenido`, `obras_publicables`, `estilo_visual`, `piezas_guardadas` | lectura | 1 | bajo |
| `guardar_pieza` | interna | 2 | bajo |

Controles al **proponer** (no solo al ejecutar): la obra tiene que tener permiso de publicación y el guion tiene que
estar completo. Si falla, el motivo vuelve al modelo para que corrija antes de llegar a la bandeja.

**Escribir y programar en un pedido** ("escribime un carrusel de la casa Gómez y programalo para el viernes"): el
router lo parte en creador + contenidos y queda **una sola aprobación**. El consolidador copia la pieza en el post
(después de las ediciones de la diseñadora), así lo que se programa es exactamente lo que se aprobó; al ejecutarse,
la pieza pasa a `programada` y el post queda vinculado a ella.

## Administrativo — `agents/administrativo.py` (PLATA)

| Tool | Tipo | Nivel | Riesgo |
|---|---|---|---|
| `consultar_precios`, `calcular_presupuesto`, `resumen_facturacion`, `cobros_pendientes`, `buscar_contacto` | lectura | 1 | bajo |
| `registrar_cobro` | interna | 2 | bajo |
| `enviar_presupuesto` | **externa** | 3 | medio |
| `enviar_recordatorio_cobro` (precondición: 7 días) | **externa** | 3 | medio |
| `emitir_factura` (precondiciones: no duplicar, no exceder) | **externa** | 3 | **alto** |
| `aplicar_descuento` | — | **4** | no delegable |

Pedidos típicos: "¿Cuánto facturé en octubre?" (informativo), "¿Quién me debe plata?", "Facturale el saldo a Martín Gómez", "Presupuesto para Sofía: 2 ambientes y 3 renders", "Mandale un recordatorio de pago a Gómez".

## Gestión de proyectos — `agents/proyectos.py` (TIEMPO)

| Tool | Tipo | Nivel | Riesgo |
|---|---|---|---|
| `listar_obras`, `consultar_obra`, `proximos_hitos`, `buscar_contacto` | lectura | 1 | bajo |
| `actualizar_hito` | interna | 2 | bajo |
| `enviar_mensaje` (aviso al cliente) | **externa** | 3 | medio |
| `agendar_evento` (invita al cliente) | **externa** | 3 | medio |

Pedidos típicos: "¿Qué entregas tengo esta semana?", "¿Cómo va la obra de Valentina?", "Se atrasaron los muebles de Gómez, pasalo al 25/11 y avisale", "Marcá como cumplida la planta de equipamiento".

## Dónde vive el estado de cada obra (resuelve el pendiente §9)
En las tablas `obras` (etapa, fechas, `publicable`), `hitos` (tipo `hito` o `entregable`, fecha, estado, responsable) y `eventos`, del mismo Postgres. El agente de proyectos las consulta con `consultar_obra` y `proximos_hitos`, y las modifica solo proponiendo `actualizar_hito` o `agendar_evento`.

## Modo LLM (agent loop)
`AgenteBase._loop_llm`: el modelo devuelve un `PasoAgente` estructurado (`tool` con `args_json`, o `final` con `operaciones`). El runtime valida el JSON, aplica la policy y ejecuta **solo lecturas**; los errores vuelven al modelo como observación. El loop tiene un límite de 5 pasos. Si el LLM falla, se usa el modo local y queda registrado en la traza (`modo = llm_fallback_local`).
