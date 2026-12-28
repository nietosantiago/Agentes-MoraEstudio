# Qué falta para el uso real en el estudio

El TFI entrega el sistema funcionando de punta a punta en la PC del autor, con datos de ejemplo y la
facturación en homologación. Para que la diseñadora lo use todos los días hace falta lo siguiente,
en orden de prioridad.

| # | Qué | Por qué | Esfuerzo estimado |
|---|---|---|---|
| 1 | **Gemini con facturación activada** (plan pago) | El plan gratuito se agotó en las pruebas con unas 320 llamadas en un día, y en el plan gratuito Google puede usar el contenido para mejorar sus productos: no conviene con datos de clientes. Costo medido: ~US$ 0,005 por pedido. | 30 min (cuenta y clave) |
| 2 | **Datos reales** | Reemplazar `data/seed/` (clientes con CUIT y condición frente al IVA, obras, hitos, cobros, leads) y la skill de marca (precios, tono, paleta). Hoy no hay pantalla para dar de alta clientes: se cargan por archivo. | 1–2 días con el material de la clienta |
| 3 | **Facturación en producción** | Con el CUIT de la diseñadora: punto de venta para web services, certificado de producción y autorización a `wsfe`. En el código, habilitar `MORA_ARCA_AMBIENTE=produccion` (hoy bloqueado a propósito) y probar con una factura real de monto bajo. | 1 día + trámite |
| 4 | **Envíos reales** | Hoy los mensajes, posts y eventos se registran en la base pero no salen. Conectar e-mail (lo más simple), Google Calendar e Instagram; WhatsApp Business requiere aprobación de Meta (semanas). | 1–3 días por canal |
| 5 | **Dónde corre** | Hoy corre en una PC (`localhost`). Para usarlo desde el celular o sin depender de esa PC: un servidor en la nube con base Postgres (por ejemplo Supabase) y copias de seguridad. | 1–2 días |
| 5a | **Hosting** | 🟡 Preparado: Render (`render.yaml`, plan gratuito) + Neon (proyecto `mora-estudio` creado). La app se reconecta sola cuando Neon apaga la base. Falta cargar los secretos en Render y crear los usuarios: [despliegue_render.md](despliegue_render.md). | 30 min |
| 5b | **Modo producción** | ✅ Hecho: `MORA_ENTORNO=produccion` apaga demo, evaluación y documentación de la API por la web, arranca sin datos de ejemplo y exige login. Ojo: la lista de precios (`servicios`) todavía no tiene pantalla de carga. | — |
| 6 | **Usuario y contraseña** | ✅ Hecho: `MORA_AUTH=1`, usuarios por CLI, roles `admin` y `estudio` (ver README, "Acceso con usuario"). En producción la cookie segura (HTTPS) se activa sola. | — |
| 7 | **Evaluación con consultas reales** | Los 35 casos son sintéticos. Con 30–40 pedidos reales de la diseñadora se mide de verdad y se ajustan los prompts. | 1 día |
| 8 | **Latencia** | Con Gemini, los pedidos de varios pasos tardan 10–40 s. Mejoras posibles en `docs/evaluacion.md`. | 1–2 días |

**Mínimo para empezar a usarlo en la PC del estudio** (sin publicarlo en internet): 1, 2 y 3. Con eso
ya prepara presupuestos, facturas reales, cobros, calendario de posts y avisos, y la diseñadora copia
los mensajes aprobados al canal que usa hoy.
