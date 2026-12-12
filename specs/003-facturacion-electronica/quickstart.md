# Quickstart: facturación real en homologación de ARCA

Todo esto se hace **una vez**, en tu PC, con **tu** CUIT y clave fiscal. Tiempo estimado: 30–45 min.
La clave privada y el certificado nunca se suben al repo ni se pegan en un chat.

## 1. Requisitos

- Clave fiscal **nivel 3** o superior.
- OpenSSL. En Windows viene con Git for Windows: abrí **Git Bash**.

## 2. Habilitar el servicio de certificados de homologación

1. Entrá a **arca.gob.ar** con tu CUIT y clave fiscal.
2. Abrí **Administrador de Relaciones de Clave Fiscal** → **Adherir servicio** → ARCA →
   *Servicios interactivos* → **WSASS – Autogestión Certificados Homologación** → confirmar.
3. Cerrá sesión y volvé a entrar: WSASS aparece en *Mis servicios*.

## 3. Generar la clave privada y el pedido de certificado (CSR)

En una carpeta **fuera del repo**, por ejemplo `C:\Users\<vos>\arca-homo\`:

```bash
openssl genrsa -out mora_homo.key 2048
```
```bash
openssl req -new -key mora_homo.key -subj "/C=AR/O=Santiago Nieto/CN=mora-homo/serialNumber=CUIT 20XXXXXXXXX" -out mora_homo.csr
```

Reemplazá `20XXXXXXXXX` por tu CUIT, sin guiones. El archivo `.key` es secreto.

## 4. Obtener el certificado y autorizar el servicio de facturación

En **WSASS**:

1. **Nuevo certificado**: nombre `mora-homo`, pegá el contenido completo de `mora_homo.csr`
   (incluidas las líneas BEGIN/END) → *Crear DN y obtener certificado*.
2. Copiá el certificado que muestra y guardalo como `mora_homo.crt` en la misma carpeta.
3. **Crear autorización a servicio**: elegí el certificado `mora-homo`, tu CUIT como representado y
   el servicio **wsfe – Facturación Electrónica** → *Crear autorización*.

En homologación no hace falta dar de alta un punto de venta: se usa el 1.

> **Lo que aprendimos haciendo el trámite (12/12):** el nombre simbólico del DN solo acepta letras y
> números (`mora-homo` da error; usar p. ej. `morademarcohomo`). WSASS arma el CN del certificado con
> ese nombre simbólico, aunque el CSR diga otra cosa: lo que importa es que el `.crt` y el `.key`
> sean pareja (`openssl x509 -noout -modulus` y `openssl rsa -noout -modulus` dan el mismo MD5) y que
> la autorización a `wsfe` se cree con **ese** certificado. Si el trámite se hace con la clave fiscal de
> la diseñadora, el CUIT del certificado y `MORA_ARCA_CUIT` son los de ella.

## 5. Configurar la app

En tu `.env` (nunca en `.env.example`):

```bash
MORA_FACTURACION=arca
MORA_ARCA_AMBIENTE=homologacion
MORA_ARCA_CUIT=20XXXXXXXXX
MORA_ARCA_CERT=C:\Users\<vos>\arca-homo\mora_homo.crt
MORA_ARCA_KEY=C:\Users\<vos>\arca-homo\mora_homo.key
MORA_ARCA_PTO_VTA=1
```

## 6. Probar

```bash
mora arca-check
```

Verifica en tres pasos, **sin emitir nada**: (1) que la clave corresponda al certificado, (2) el
estado de los servidores de ARCA y el ticket de acceso, (3) el último comprobante C del punto de venta.
Después, en la consola: *Pedidos de demo → Facturar y avisar atraso → Aprobar*. La factura sale con
CAE real de homologación y el rótulo "homologación ARCA".

## Problemas conocidos

| Mensaje | Qué hacer |
|---|---|
| `El CEE ya posee un TA valido` | Ya hay un ticket vigente: la app lo reusa desde `runtime/arca_ta.json`; si lo borraste, esperá a que venza (máx. 12 h). |
| `Computador no autorizado a acceder al servicio` | Falta el paso 4.3 (autorización a `wsfe`). |
| Error de TLS / `DH_KEY_TOO_SMALL` | La app usa un contexto TLS compatible para los hosts de ARCA; si persiste, avisá con el mensaje completo. |
| `10015 ... DocNro ... no se encuentra registrado` | El CUIT del receptor no existe en el padrón de ARCA (pasó el 12/12 con un CUIT de prueba inventado). Los clientes particulares de la demo se facturan como consumidor final sin identificar (DocTipo 99); un cliente con CUIT necesita uno real. El rechazo es definitivo: no se emite nada y se puede volver a pedir. |
| `CondicionIVAReceptorId` | El cliente necesita condición frente al IVA; por defecto, consumidor final. |

## Fuera de alcance: producción

Para facturar de verdad hace falta, con el CUIT de la clienta: punto de venta tipo "RECE para
aplicativo y web services", certificado de producción (*Administración de Certificados Digitales*)
y delegar el servicio `wsfe`. Se documenta como siguiente paso del proyecto.
