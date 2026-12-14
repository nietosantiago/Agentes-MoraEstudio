# Manual de uso

Para la diseñadora (uso diario) y para quien instala la herramienta. La parte 1 no requiere
conocimientos técnicos.

---

## Parte 1 · Uso diario

### La idea en una frase

Le pedís cosas en lenguaje natural, el sistema **prepara** el trabajo y **nada sale del estudio**
(ni una factura, ni un mensaje, ni un post) **hasta que vos lo aprobás**.

### La pantalla

| Zona | Para qué sirve |
|---|---|
| **Arriba** | Elegir el cliente activo (opcional), abrir una *Nueva conversación*, *Pedidos de demo*, *Reiniciar datos* y *Guardar conversación*. A la derecha se ve qué modelo usa (Gemini o reglas) y si la facturación es real o simulada. |
| **Chat · diseñadora** | Donde escribís el pedido. *Enter* envía. |
| **Bandeja de aprobación** | Lo que el sistema quiere hacer y espera tu decisión: *Aprobar*, *Modificar* o *Rechazar*. |
| **Estado · humano en el ciclo** | En qué punto está la propuesta: pendiente, versión nueva, aprobada, rechazada. |
| **Lo que reciben los clientes** | Lo que efectivamente salió del estudio: facturas, mensajes, presupuestos, posts. Separado de los cambios internos. |
| **Flujo / Traza / Evaluación** | Pestañas técnicas: por dónde pasó el pedido, cuánto tardó y costó, y la calidad medida. No hacen falta para el uso diario. |

### Qué le podés pedir

El sistema tiene cuatro áreas. No hace falta elegirla: un router decide sola a cuál va cada pedido
y, si mezclás dos cosas, las resuelve juntas.

| Área | Ejemplos de pedidos |
|---|---|
| **Comercial** (clientes nuevos) | "Me escribió Carla Benítez por Instagram: 'quiero renovar la cocina, tengo 3 millones', es de Santa Fe" · "Haceme el seguimiento de los leads que no contestaron" |
| **Contenidos** (redes) | "Armame el calendario de posts de diciembre" · "Un reel con tips de iluminación" |
| **Administrativo** (plata) | "¿Quién me debe plata?" · "¿Cuánto facturé en octubre?" · "Facturale el saldo a Martín Gómez" · "Presupuesto para Sofía Acuña: 2 ambientes y 3 renders" · "Mandale un recordatorio de pago a Gómez" |
| **Proyectos** (tiempo) | "¿Qué entregas tengo esta semana?" · "¿Cómo va la obra de Valentina?" · "Se atrasaron los muebles de Gómez, pasalo al 23/12 y avisale" |
| **Dos cosas a la vez** | "Facturale el saldo a Gómez y avisale que se atrasan los muebles de cocina" |

Consejos para pedir:

- Nombrá al cliente ("a Martín Gómez") o elegilo arriba como cliente activo.
- Para presupuestos, decí qué incluye: "2 ambientes", "3 renders", "proyecto integral de 80 m2",
  "asesoría", "seguimiento de obra 2 meses". Los montos los calcula siempre la lista de precios, no
  el modelo.
- Si el pedido es ambiguo ("Fijate lo de Gómez"), el sistema te pregunta a qué área va. Elegí y sigue.

### Aprobar, modificar o rechazar

Cada vez que el pedido implica hacer algo hacia afuera, aparece en la **bandeja** con:

- un resumen y el **nivel de riesgo** (las facturas son de riesgo alto porque son irreversibles);
- avisos para revisar, por ejemplo: *"le estás cobrando a alguien cuya obra se atrasa"*;
- cada operación por separado (la factura, el mensaje, el cambio de fecha…);
- en las facturas, la tabla **"Datos fiscales que se envían"**: tipo de comprobante, punto de venta,
  documento del cliente, fecha e importe. **Lo que aprobás es exactamente lo que se emite.**

Tus tres opciones:

1. **Aprobar**: se ejecuta todo, una sola vez. En *Última ejecución* ves cómo salió cada operación
   (en las facturas: número y CAE).
2. **Modificar**: escribí la corrección en el cuadro de texto ("la nueva fecha es el 23/12", "el
   mensaje más corto y sin emojis") y apretá *Modificar*. El sistema arma una
   **versión 2** y la vuelve a poner en la bandeja. La versión anterior ya no se puede aprobar.
3. **Rechazar**: no se hace nada. Podés volver a pedirlo cuando quieras.

### Qué pasa si algo falla

- **La factura no sale** (ARCA la rechaza o no responde): la operación figura como *fallida* con
  el motivo. Lo que dependía de ella **no sale** (por ejemplo, el mensaje "te mando la factura").
  Lo de otras áreas (mover una fecha) sí se hace.
- **Se cortó la conexión justo al facturar**: no hace falta preocuparse por duplicados. La próxima
  vez que la pidas, el sistema primero le pregunta a ARCA si ya se emitió y no factura dos veces.
- **Le pediste algo dos veces** (la misma factura desde otra conversación): se bloquea, porque ese
  cobro ya está facturado.
- **Los datos del cliente cambiaron** entre que se armó la propuesta y la aprobaste: se bloquea y te
  pide volver a pedirla, para no emitir algo distinto de lo que viste.

### Lo que el sistema nunca hace solo

- Ejecutar algo hacia afuera sin tu aprobación.
- **Aplicar descuentos**: eso lo decidís vos fuera del sistema.
- Inventar montos: todos salen de la lista de precios o de los cobros cargados.

### Cargar clientes y obras

Botón **Clientes y obras** (arriba). En la pestaña *Clientes* completás nombre, contacto, canal
preferido y, para facturar, la **condición frente al IVA** y el **CUIT** (obligatorio si es
monotributo o responsable inscripto; el sistema revisa que el CUIT sea válido). En *Obras* elegís el
cliente y cargás la obra con su etapa y fechas. Lo que cargues lo usan los agentes enseguida: ya
podés pedir "Facturale $50.000 a Lucía Ferreyra por una asesoría".

### Guardar y retomar

Cada conversación queda guardada en la lista de la izquierda y se puede retomar más tarde, aunque
cierres el navegador o reinicies la computadora. *Guardar conversación* la descarga completa.

---

## Parte 2 · Instalación y arranque (para quien la instala)

Requisitos: Python 3.11 a 3.14 y Git. Los pasos de instalación están en el
[README](../README.md#instalación).

### Arrancar la herramienta (Windows, PowerShell)

Desde la carpeta del proyecto:

```powershell
.venv\Scripts\Activate.ps1
```
```powershell
mora serve
```

Abrir **http://localhost:8000**. Para cerrarla: `Ctrl+C` en la terminal.

### Configuración (`.env`)

| Para | Variable |
|---|---|
| Usar Gemini (recomendado) | `MORA_LLM=gemini` y `GEMINI_API_KEY` |
| Usar solo reglas, sin modelo | `MORA_LLM=local` |
| Factura real en homologación de ARCA | `MORA_FACTURACION=arca`, `MORA_ARCA_CUIT`, `MORA_ARCA_CERT`, `MORA_ARCA_KEY` y `MORA_HOY` vacío |
| Factura simulada | `MORA_FACTURACION=mock` |
| Base en Postgres/Supabase | `MORA_DATABASE_URL=postgresql://…` |

Antes de facturar con ARCA conviene correr `mora arca-check` (verifica todo sin emitir nada). El
trámite del certificado está en el
[quickstart de 003](../specs/003-facturacion-electronica/quickstart.md).

### Comandos útiles

| Comando | Qué hace |
|---|---|
| `mora serve` | Levanta la consola |
| `mora arca-check` | Verifica certificado, ticket y conexión con ARCA, sin emitir |
| `mora reset-db` | Vuelve la base a los datos de ejemplo (**borra lo cargado**) |
| `mora chat --cliente CLI-02` | Conversación por terminal |
| `mora eval-e2e` | Corre la suite de evaluación |

### Problemas frecuentes

| Síntoma | Qué hacer |
|---|---|
| El encabezado dice "reglas (modo local)" aunque quería Gemini | Revisar `MORA_LLM=gemini` y la clave en `.env`, y reiniciar `mora serve` |
| Respuestas lentas o "cayó a modo local" | Cuota de Gemini agotada o servicio saturado: esperar o pasar a un plan pago (ver README) |
| `facturación rechazada: ARCA 10015` | El CUIT del cliente no está registrado en ARCA: revisar el dato del cliente |
| ARCA rechaza por fecha | Dejar `MORA_HOY` vacío: ARCA no acepta fechas de más de 10 días atrás |
| `not a git repository` | La terminal no está en la carpeta del proyecto (`cd` a la carpeta correcta) |
