# Guion del video (≈ 4:45 min)

Video de la entrega del TFI: un recorrido por la consola que muestra la decisión agéntica, la
delegación en paralelo, el humano en el ciclo, la trazabilidad y la evaluación. Todo se hace desde
el navegador, sin terminal en pantalla.

## Antes de grabar

1. Levantar la app con fecha fija y Gemini (variante que se defiende):

   ```bash
   MORA_HOY=2026-11-02 MORA_LLM=gemini mora serve
   ```

   En Windows: `$env:MORA_HOY="2026-11-02"; $env:MORA_LLM="gemini"; mora serve`.
   **Plan B** si Gemini responde 429 o tarda demasiado: grabar con `MORA_LLM=local` y decirlo en
   la escena 2 ("esta toma usa el modo local; con Gemini el flujo es el mismo").
2. Abrir **http://localhost:8000**, apretar **Reiniciar datos** (base limpia) y correr una vez la
   suite local desde la pestaña *Evaluación*, para que ya haya reporte.
3. Tener corrida la comparación con Gemini (`mora eval-comparar`) para que la pestaña
   *Evaluación* muestre las dos variantes.
4. Navegador a 1440 × 900 o más, zoom 100 %, modo claro, sin otras pestañas. Para la escena 4,
   dejar lista una **segunda pestaña** con la consola.
5. Ensayar una vez el recorrido completo y volver a **Reiniciar datos** antes de grabar.

## Escenas

| # | Tiempo | Qué se ve | Qué se dice |
|---|---|---|---|
| 1 | 0:00–0:25 | README (sección Problema) o la consola vacía | "Mora Estudio es un estudio de diseño de interiores de Santa Fe. La diseñadora atiende sola clientes, redes, cobros y obras. Armé un sistema multiagente que le prepara el trabajo, pero no hace nada hacia afuera sin su aprobación." |
| 2 | 0:25–0:55 | Pestaña **Flujo** sin conversación: el grafo real | "Este es el grafo real de LangGraph, no un dibujo aparte. Un router decide a qué área va cada pedido: Comercial, Contenidos, Administrativo o Proyectos. Si el pedido tiene dos tareas, delega en paralelo; un consolidador junta las propuestas, y todo lo que sale del estudio pasa por la revisión humana antes del ejecutor." |
| 3 | 0:55–2:05 | **Pedidos de demo → Facturar y avisar atraso**. Mostrar el flujo (Administrativo y Proyectos en paralelo, *Revisión humana* en espera) y la **bandeja**: riesgo alto, el aviso "Para revisar", las tres operaciones. Escribir en *Corrección*: "la nueva fecha es el 27/11" → **Modificar**. Señalar en *Estado · humano en el ciclo* "v1 reemplazada / v2 pendiente" y la flecha naranja de vuelta en el flujo. **Aprobar**. | "Le pido dos cosas en una: facturarle el saldo a Gómez y avisarle que se atrasan los muebles. El router detecta las dos y delega en paralelo. El consolidador arma una sola propuesta y me avisa algo que ningún agente ve solo: le estoy cobrando a alguien cuya obra se atrasa. Corrijo la fecha: los agentes rehacen la propuesta como versión 2. Ahora sí, apruebo." |
| 4 | 2:05–2:35 | Panel **Lo que reciben los clientes**: la factura y el mensaje. Panel HITL: efectos "ejecutada" una sola vez. *(Opcional, si sale bien en el ensayo: en la segunda pestaña, con la misma conversación abierta en v1, Modificar en una y Aprobar en la otra → aviso "Transición rechazada (409)".)* | "Recién ahora sale algo del estudio: la factura y el mensaje a Gómez, cada uno una sola vez. Si alguien intenta aprobar una versión vieja, la API responde 409 y no cambia nada." |
| 5 | 2:35–3:05 | **Pedidos de demo → Pedido ambiguo** ("Fijate lo de Gómez"): el router pregunta; elegir **proyectos**. | "Cuando el pedido es ambiguo, el router no adivina: si su confianza está por debajo del umbral, me pregunta a qué área va." |
| 6 | 3:05–3:35 | Pestaña **Traza**: tabla por paso, barra de tiempo, tokens y costo; desplegar **Checkpoints**. Botón **Guardar conversación**. | "Cada turno queda trazado: qué nodo corrió, cuánto tardó, cuántos tokens usó y cuánto costó. El estado se guarda en checkpoints, así una conversación se puede retomar, y la puedo exportar completa." |
| 7 | 3:35–4:20 | Pestaña **Evaluación**: las dos variantes, el gate, violaciones críticas = 0, routing, latencia p95, costo, fallback. Apretar **Correr suite local** y mostrar el progreso. | "La calidad se mide con 34 casos de punta a punta, incluidas fallas de herramientas, que simulan las decisiones de la diseñadora y verifican los efectos contra la auditoría, no contra el texto. La regla que no se negocia: cero efectos sin aprobación, duplicados o de versiones viejas. Comparo el modo por reglas con Gemini en éxito, ruteo, latencia y costo, y un gate decide si el cambio queda apto." |
| 8 | 4:20–4:45 | README (Limitaciones) o la consola completa | "Limitaciones: los datos son de ejemplo y la facturación es simulada; el siguiente paso es la facturación electrónica real en homologación. El código, la evaluación y este recorrido están en el repositorio." |

## Qué tiene que quedar claro (rúbrica)

- **Decisión agéntica real**: router con delegación en paralelo y aclaración (escenas 2, 3 y 5).
- **HITL aprobar / modificar / rechazar**: versiones y 409 (escenas 3 y 4). Rechazar se menciona;
  si sobra tiempo, mostrarlo con *Pedidos de demo → Lead nuevo → Rechazar*.
- **Estado y memoria**: checkpoints y conversación retomable (escena 6).
- **Integración externa**: Gemini, base de datos y facturación marcados en el flujo (escenas 2 y 4).
- **Evaluación y trazabilidad**: traza por paso y gate (escenas 6 y 7).

## Consejos

- Hablar sobre lo que se ve; no leer la tabla entera.
- Si una llamada a Gemini tarda, cortar en edición en vez de esperar en cámara.
- Grabar en una toma por escena y unir; volver a **Reiniciar datos** si hay que repetir la 3.
