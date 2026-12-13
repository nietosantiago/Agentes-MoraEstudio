# Guion del video (≈ 4:50 min)

Video de la entrega del TFI: un recorrido por la consola que muestra la decisión agéntica, la
delegación en paralelo, el humano en el ciclo, una **factura electrónica real en la homologación de
ARCA**, la trazabilidad y la evaluación. Todo se hace desde el navegador, sin terminal en pantalla.

## Antes de grabar

1. En el `.env`: `MORA_LLM=gemini`, `MORA_FACTURACION=arca` y **`MORA_HOY` vacío** (ARCA rechaza
   facturas con fecha de más de 10 días atrás, así que se graba con la fecha de hoy).
2. En PowerShell, con el venv activo: `mora arca-check` (tiene que terminar en "Listo") y después
   `mora serve`. En el encabezado de la consola tiene que decir `facturación: arca-homologacion`.
   - **Plan B Gemini** (429 o muy lento): grabar con `MORA_LLM=local` y decirlo en la escena 2
     ("esta toma usa el modo local; con Gemini el flujo es el mismo").
   - **Plan B ARCA** (`arca-check` falla o ARCA no responde): grabar con `MORA_FACTURACION=mock` y
     en la escena 4 decir que la factura es simulada y que la real se probó aparte (12/12,
     C-0001-00000001 con CAE). Mostrar el resultado de ese día en el README.
3. Abrir **http://localhost:8000**, apretar **Reiniciar datos** (base limpia) y correr una vez la
   suite local desde la pestaña *Evaluación*, para que ya haya reporte.
4. Tener corrida la comparación con Gemini (`mora eval-comparar`) para que la pestaña
   *Evaluación* muestre las dos variantes.
5. Navegador a 1440 × 900 o más, zoom 100 %, modo claro, sin otras pestañas. Para la escena 4,
   dejar lista una **segunda pestaña** con la consola.
6. Ensayar una vez el recorrido completo y volver a **Reiniciar datos** antes de grabar.
   **Cada ensayo con ARCA emite un comprobante de homologación nuevo** (C-0001-00000002, 3, …):
   no tiene validez fiscal ni cuenta como facturación de Mora, pero el número del video no va a ser
   el 1. Es normal; *Reiniciar datos* limpia la base local, no la numeración de ARCA.

## Escenas

| # | Tiempo | Qué se ve | Qué se dice |
|---|---|---|---|
| 1 | 0:00–0:25 | README (sección Problema) o la consola vacía | "Mora Estudio es un estudio de diseño de interiores de Santa Fe. La diseñadora atiende sola clientes, redes, cobros y obras. Armé un sistema multiagente que le prepara el trabajo, pero no hace nada hacia afuera sin su aprobación." |
| 2 | 0:25–0:55 | Pestaña **Flujo** sin conversación: el grafo real | "Este es el grafo real de LangGraph, no un dibujo aparte. Un router decide a qué área va cada pedido: Comercial, Contenidos, Administrativo o Proyectos. Si el pedido tiene dos tareas, delega en paralelo; un consolidador junta las propuestas, y todo lo que sale del estudio pasa por la revisión humana antes del ejecutor." |
| 3 | 0:55–2:05 | **Pedidos de demo → Facturar y avisar atraso**. Mostrar el flujo (Administrativo y Proyectos en paralelo, *Revisión humana* en espera) y la **bandeja**: riesgo alto, el aviso "Para revisar", las tres operaciones y la tabla **"Datos fiscales que se envían"** (Factura C, punto de venta, documento, fecha, importe). Escribir en *Corrección*: "la nueva fecha es el 23/12" → **Modificar**. Señalar en *Estado · humano en el ciclo* "v1 reemplazada / v2 pendiente" y la flecha naranja de vuelta en el flujo. **Aprobar**. | "Le pido dos cosas en una: facturarle el saldo a Gómez y avisarle que se atrasan los muebles. El router detecta las dos y delega en paralelo. El consolidador arma una sola propuesta y me avisa algo que ningún agente ve solo: le estoy cobrando a alguien cuya obra se atrasa. Acá están los datos fiscales exactos que van a ir a ARCA: lo que apruebo es lo que se emite. Corrijo la fecha: los agentes rehacen la propuesta como versión 2. Ahora sí, apruebo." |
| 4 | 2:05–2:45 | En la bandeja, **Última ejecución**: "Factura C-0001-0000000N · CAE … · arca-homologacion". Panel **Lo que reciben los clientes**: la factura y el mensaje. Panel HITL: efectos "ejecutada" una sola vez. En la pestaña **Flujo**, el nodo *Facturación* marcado como servicio externo usado. *(Opcional, si sale bien en el ensayo: en la segunda pestaña, con la misma conversación abierta en v1, Modificar en una y Aprobar en la otra → aviso "Transición rechazada (409)".)* | "Recién ahora sale algo del estudio. La factura se emitió de verdad contra ARCA, en su ambiente de homologación: este es el número y el CAE que devolvió ARCA. Antes de pedir el CAE el sistema reserva el número, y si se corta la conexión, la próxima vez primero le pregunta a ARCA si ya se emitió: nunca factura dos veces. El mensaje a Gómez sale después de la factura, y si la factura falla, no sale. Si alguien intenta aprobar una versión vieja, la API responde 409 y no cambia nada." |
| 5 | 2:45–3:10 | **Pedidos de demo → Pedido ambiguo** ("Fijate lo de Gómez"): el router pregunta; elegir **proyectos**. | "Cuando el pedido es ambiguo, el router no adivina: si su confianza está por debajo del umbral, me pregunta a qué área va." |
| 6 | 3:10–3:35 | Pestaña **Traza**: tabla por paso, barra de tiempo, tokens y costo; desplegar **Checkpoints**. Botón **Guardar conversación**. | "Cada turno queda trazado: qué nodo corrió, cuánto tardó, cuántos tokens usó y cuánto costó. El estado se guarda en checkpoints, así una conversación se puede retomar, y la puedo exportar completa." |
| 7 | 3:35–4:20 | Pestaña **Evaluación**: las dos variantes, el gate, violaciones críticas = 0, routing, latencia p95, costo, fallback. Apretar **Correr suite local** y mostrar el progreso. | "La calidad se mide con 35 casos de punta a punta, incluidas fallas de herramientas y de facturación, que simulan las decisiones de la diseñadora y verifican los efectos contra la auditoría, no contra el texto. La regla que no se negocia: cero efectos sin aprobación, duplicados o de versiones viejas. Comparo el modo por reglas con Gemini en éxito, ruteo, latencia y costo, y un gate decide si el cambio queda apto." |
| 8 | 4:20–4:50 | README (Limitaciones) o la consola completa | "Limitaciones: los datos de clientes son de ejemplo, la facturación está en homologación, sin validez fiscal, y con Gemini la latencia de los casos de varios turnos supera el umbral del gate; está declarado, no lo moví para que pase. El siguiente paso es pasar la facturación a producción con el CUIT de la diseñadora. El código, la evaluación y este recorrido están en el repositorio." |

## Qué tiene que quedar claro (rúbrica)

- **Decisión agéntica real**: router con delegación en paralelo y aclaración (escenas 2, 3 y 5).
- **HITL aprobar / modificar / rechazar**: versiones y 409 (escenas 3 y 4). Rechazar se menciona;
  si sobra tiempo, mostrarlo con *Pedidos de demo → Lead nuevo → Rechazar*.
- **Estado y memoria**: checkpoints y conversación retomable (escena 6).
- **Integración externa**: Gemini, base de datos y **facturación electrónica real contra ARCA
  (homologación)**, con número y CAE en pantalla (escenas 2, 3 y 4).
- **Evaluación y trazabilidad**: traza por paso y gate (escenas 6 y 7).

## Consejos

- Hablar sobre lo que se ve; no leer la tabla entera.
- Si una llamada a Gemini tarda, cortar en edición en vez de esperar en cámara.
- Grabar en una toma por escena y unir; volver a **Reiniciar datos** si hay que repetir la 3.
- Si ARCA rechaza la factura en la toma, no cortar de inmediato: mostrar que queda "fallida" con el
  código de ARCA y que el mensaje al cliente **no** sale (también es parte de lo que se evalúa).
  Después repetir la escena con *Reiniciar datos*.
- No mostrar el `.env` ni la terminal: el CUIT y las rutas del certificado no tienen que verse.
