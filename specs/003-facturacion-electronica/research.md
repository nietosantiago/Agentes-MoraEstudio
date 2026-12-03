# Research: Facturación electrónica real (homologación)

## R1. Proveedor: ARCA directo
- **Decision**: web services oficiales de ARCA (ex AFIP): **WSAA** + **WSFEv1**, en homologación.
- **Rationale**: es la "API directa" pedida en la clarificación, sin costo y sin un tercero que
  guarde credenciales fiscales; el homologador está disponible para cualquier CUIT con clave
  fiscal. Es además lo que el TFI puede defender técnicamente (firma, tickets, idempotencia).
- **Alternatives considered**: AFIP SDK, TusFacturasAPP, Facturante (API REST que envuelve a ARCA):
  menos código, pero suman cuenta, token y dependencia de un intermediario. AFIP SDK queda como
  **plan B** si el trámite del certificado se traba: la interfaz `FacturacionProvider` no cambia.

## R2. Librerías
- **Decision**: `httpx` + XML armado a mano y `xml.etree` para parsear; `cryptography` para la
  firma CMS (`pkcs7.PKCS7SignatureBuilder`, contenido adjunto, DER, SHA-256).
- **Rationale**: son 4 operaciones con XML chico; ambas librerías ya están en el entorno.
- **Alternatives considered**: `zeep` (cliente SOAP genérico: pesado para 4 llamadas); `pyafipws`
  (completo pero antiguo, con dependencias de Python 2 en partes); `openssl smime` por subprocess
  (depende del binario del sistema, frágil en Windows).

## R3. Autenticación (WSAA)
- Ticket de requerimiento (TRA): XML con `uniqueId`, `generationTime`, `expirationTime` (±10 min) y
  `service=wsfe`; firmado en CMS con el certificado y la clave; enviado a `LoginCms`.
- La respuesta trae `token`, `sign` y `expirationTime` (12 h). ARCA **rechaza** pedir un ticket
  nuevo mientras hay uno vigente → caché en `runtime/arca_ta.json` y renovación solo al vencer.
- Endpoint de homologación: `https://wsaahomo.afip.gov.ar/ws/services/LoginCms`.

## R4. Factura C (WSFEv1)
- Endpoint de homologación: `https://wswhomo.afip.gov.ar/wsfev1/service.asmx`.
- `CbteTipo=11` (Factura C), `Concepto=2` (servicios) con `FchServDesde`, `FchServHasta` y
  `FchVtoPago`; `ImpTotal = ImpNeto`, `ImpIVA = 0` y **sin** bloque `Iva` (monotributo).
- Receptor: con CUIT → `DocTipo=80`; sin CUIT → consumidor final `DocTipo=99`, `DocNro=0`.
- `CondicionIVAReceptorId` obligatorio (RG 5616): consumidor final = 5, monotributo = 6,
  responsable inscripto = 1. Se toma del cliente; si falta, consumidor final.
- `MonId=PES`, `MonCotiz=1`. Número = `FECompUltimoAutorizado + 1`.
- Errores de negocio (`Errors`/`Observaciones`) → `FacturacionError` con código y mensaje, para que
  la diseñadora vea el motivo y pueda modificar la propuesta (edge case de la spec).

## R5. Idempotencia y respuestas perdidas (FR-004)
- **Decision**: reserva en la base antes de llamar a ARCA.
  1. Con la `idempotency_key` de la operación, si ya hay un comprobante `autorizado` → se devuelve
     ese, sin llamar a ARCA.
  2. Si hay una reserva `pendiente` (la llamada anterior no terminó) → `FECompConsultar` de ese
     número: si existe con el mismo importe, se adopta; si no existe, se reintenta con el mismo
     número (o el siguiente libre si otro lo ocupó).
  3. Si no hay nada → `FECompUltimoAutorizado`, se reserva `N+1` como `pendiente`, `FECAESolicitar`
     y se marca `autorizado` con CAE y vencimiento.
- **Rationale**: el ledger de efectos ya evita re-ejecutar una operación terminada; esto cubre el
  hueco entre "ARCA emitió" y "la base lo registró".
- Nunca se reintenta sola: un error deja la operación `fallida` (spec, escenario 2).

## R6. TLS con los servidores de ARCA
- Los hosts de homologación negocian parámetros que OpenSSL 3 con nivel de seguridad por defecto
  puede rechazar (`DH_KEY_TOO_SMALL` / handshake failure).
- **Decision**: `ssl.SSLContext` propio **solo para esos hosts**, con `SECLEVEL=1` si el handshake
  por defecto falla; verificación de certificado siempre activa. Se documenta en el quickstart.

## R7. Credenciales y configuración (FR-005, FR-006)
- Variables: `MORA_FACTURACION=arca|mock` (por defecto `mock`), `MORA_ARCA_CUIT`,
  `MORA_ARCA_CERT` y `MORA_ARCA_KEY` (**rutas** a archivos fuera del repo), `MORA_ARCA_PTO_VTA`
  (por defecto 1), `MORA_ARCA_AMBIENTE=homologacion` (único valor aceptado).
- Si `MORA_FACTURACION=arca` y falta algo → error claro al arrancar (no se cae al mock en silencio);
  si es `mock` → comprobantes marcados "sin validez fiscal".
- `.gitignore` suma `*.key`, `*.crt`, `*.csr`, `*.pem` y `runtime/`.

## R8. Quién tramita y con qué CUIT
- Para homologación alcanza el **CUIT del autor** con clave fiscal nivel 3; no hace falta el de la
  clienta. Producción (CUIT de la clienta, punto de venta "RECE" y certificado de producción) queda
  fuera de alcance y se documenta como siguiente paso.
