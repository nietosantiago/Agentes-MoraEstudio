# Publicar Mora Estudio en Render + Neon (planes gratuitos)

La app corre en **Render** (servicio web con el `Dockerfile` del repo, configurado por `render.yaml`) y
guarda todo en un Postgres de **Neon**: clientes, cobros, facturas, conversaciones, usuarios y auditoría.
Render da la dirección con HTTPS. Cada merge a `main` se publica solo.

Ningún secreto va al repositorio: la cadena de conexión de Neon y la clave de Gemini se cargan en el
panel de Render, y el certificado de ARCA, cuando haga falta, como archivo secreto de Render.

## 1. Base de datos en Neon

El proyecto **`mora-estudio`** ya está creado en la organización de Neon, separado de los otros
proyectos: región AWS US East 1 (N. Virginia), base `mora`, rol `mora`, Postgres 18.

1. Entrar a console.neon.tech → proyecto **mora-estudio** → botón **Connect**.
2. Elegir la base `mora` y el rol `mora`, y **apagar "Connection pooling"**: la app ya maneja sus
   propias conexiones.
3. Copiar la cadena de conexión (`postgresql://mora:...@...neon.tech/mora?sslmode=require`).
   **Es una contraseña:** no se pega en chats, mails ni en el repo.

## 2. Crear los usuarios (desde tu PC, contra Neon)

En el plan gratuito de Render no hay terminal en el servidor, así que los usuarios se crean desde la PC
apuntando a la base de Neon. Esto también crea las tablas. En PowerShell, dentro del repo y con el venv
activo (la variable dura solo mientras esté abierta esa terminal):

```powershell
$env:MORA_DATABASE_URL="<cadena de conexión de Neon>"; $env:MORA_ENTORNO="produccion"
```
```powershell
mora usuario-crear santi --nombre "Santiago" --rol admin
```
```powershell
mora usuario-crear mora --nombre "Mora" --rol estudio
```
```powershell
mora usuario-listar
```

Después cerrá esa terminal, así tu PC vuelve a usar la base local.

## 3. La app en Render

1. Entrar a dashboard.render.com con la cuenta de GitHub.
2. **New → Blueprint**, elegir el repositorio `Agentes-MoraEstudio` y la rama `main`. Render lee
   `render.yaml` y propone el servicio **mora-estudio** (plan Free, región Virginia).
3. Te pide los dos valores secretos:
   - `MORA_DATABASE_URL`: la cadena de conexión de Neon del paso 1.
   - `GEMINI_API_KEY`: la clave de Gemini.
4. **Apply.** La primera publicación tarda unos minutos. En **Events** tiene que terminar en *Live*.
5. Abrir la dirección que muestra Render (algo como `https://mora-estudio.onrender.com`): tiene que
   aparecer la pantalla de ingreso.

## 4. Probarlo

1. Ingresar con el usuario `santi`.
2. Cargar un cliente de prueba en **Clientes y obras**.
3. Pedir algo simple, por ejemplo: "Armale un recordatorio de pago a <cliente de prueba>", y rechazarlo.
4. Revisar que no aparezcan *Pedidos de demo*, *Reiniciar datos* ni la pestaña *Evaluación*.
5. Salir y volver a entrar con el usuario `mora`.

## 5. En el iPad o el celular de Mora

Abrir la dirección en Safari → botón **Compartir** → **Agregar a pantalla de inicio**. Queda como un ícono
más. La sesión dura 12 horas.

## Lo que hay que saber del plan gratuito

| Qué | Efecto |
|---|---|
| **Render se duerme** después de unos 15 minutos sin uso | La primera visita después tarda alrededor de un minuto en cargar. Las siguientes son normales. Con el plan pago queda siempre prendida. |
| **Neon apaga la base** a los pocos minutos sin uso | La app se reconecta sola; la primera consulta tarda un poco más. |
| **Restauración en Neon**: unas 6 horas de historial | Si algo se borra por error se puede volver atrás dentro de esa ventana. Para más, hace falta un plan pago o una copia periódica. |
| **Gemini gratuito** | Tiene un límite de llamadas por día y Google puede usar el contenido para mejorar sus productos. Con datos reales de clientes conviene el plan pago (unos US$ 5 por mes medidos). |

## Más adelante: el certificado de ARCA

Cuando se facture con ARCA, el certificado y la clave van como **Secret Files** del servicio en Render
(Environment → Secret Files), por ejemplo `mora_arca.crt` y `mora_arca.key`. Render los deja en
`/etc/secrets/`, así que alcanza con agregar estas variables y cambiar `MORA_FACTURACION` a `arca`:

```
MORA_ARCA_CERT=/etc/secrets/mora_arca.crt
MORA_ARCA_KEY=/etc/secrets/mora_arca.key
MORA_ARCA_CUIT=<CUIT de Mora>
MORA_ARCA_AMBIENTE=homologacion
```
