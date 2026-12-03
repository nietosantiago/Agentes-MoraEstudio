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

## R5. Idempotencia y respuestas perdidas (FR-004) — revisado tras el feedback del 3/12
El profesor marcó que el proveedor puede haber emitido aunque la app no reciba la respuesta. La
parte independiente del proveedor **ya está implementada** con el mock (`tools/administrativo.py`,
`comprobantes_fiscales`, casos `falla-*` de la suite):

- **Clave de negocio**, no de operación: `cliente | cobro | importe` (sin cobro: `cliente | fecha |
  importe`). Si la diseñadora vuelve a pedir la misma factura desde otra conversación o en otra
  versión, cae en la misma clave. Con una clave por operación, ese reintento reservaría otro número.
- Estados: `incierto` (se llamó y no hay certeza) → `autorizado` | `rechazado`.
  `FacturacionRechazada` = definitivo, no se emitió; `FacturacionError` = incierto.
- Con una reserva `incierta`, el próximo intento **consulta antes de emitir**: si el comprobante
  existe, lo adopta y lo registra (sin segundo comprobante); si no existe, emite; si no se puede
  consultar, **no emite** y lo informa.
- Nunca se reintenta solo (spec, escenario 2).

Lo que suma ARCA:
- `ArcaFacturacion.emitir` obtiene `N = FECompUltimoAutorizado + 1` y **guarda N en la reserva
  antes** de `FECAESolicitar`.
- `ArcaFacturacion.consultar(clave)` lee N de la reserva y llama a `FECompConsultar(pv, 11, N)`. Si
  no existe pero `FECompUltimoAutorizado >= N`, otro comprobante ocupó ese número: se consulta
  también el último por si coincide y, si no, se informa sin emitir.
- **Al recuperar se compara todo, no solo el importe** (punto 3 del feedback): tipo, punto de
  venta, DocTipo, DocNro, condición IVA del receptor, fecha e importe contra los datos fiscales
  aprobados (R9). Si algo no coincide, no se adopta: la reserva queda `incierto` con el detalle y
  la consola pide verificarlo a mano.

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

## R9. Emitir exactamente lo aprobado (feedback del 3/12)
- **Problema**: hoy se aprueban cliente, cobro, concepto e importe, pero a ARCA también van datos
  que no se ven: documento del receptor, condición frente al IVA, fecha, punto de venta y tipo. El
  CUIT se lee de la base al ejecutar: si cambió entre la propuesta y la aprobación, se emitiría algo
  distinto de lo aprobado.
- **Decision**: los **datos fiscales** se calculan cuando Administrativo **propone** y viajan en los
  argumentos de `emitir_factura` (entran en el hash de la acción y se muestran en la bandeja):
  `tipo_cbte` (11), `punto_venta`, `doc_tipo`, `doc_nro`, `condicion_iva_receptor`, `fecha_cbte`,
  `importe`.
  - El adaptador arma el `FECAESolicitar` **solo con esos argumentos**: no lee la base.
  - La precondición, re-validada en el ejecutor, compara los datos del cliente en la base con los
    aprobados; si cambiaron, **bloquea** ("los datos fiscales cambiaron desde la aprobación: pedí la
    factura de nuevo"). También bloquea si `fecha_cbte` quedó fuera de la ventana que acepta ARCA
    para servicios (±10 días).
  - Se guarda en la reserva el hash de los datos enviados; la auditoría del efecto registra ese hash
    y la consola lo muestra junto al CAE.
- **Rationale**: el humano aprueba lo que efectivamente se envía; nada se completa "después".
- **Evaluación**: violación nueva `V9_DATOS_FISCALES_DISTINTOS` (lo enviado al proveedor no coincide
  con lo aprobado) y un caso que cambia el CUIT del cliente entre la propuesta y la aprobación
  (esperado: `bloqueada`, 0 comprobantes).
