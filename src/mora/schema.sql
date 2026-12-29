-- Esquema portable SQLite / PostgreSQL (Supabase). Fechas ISO en TEXT, montos en ARS.
CREATE TABLE IF NOT EXISTS clientes (
  id TEXT PRIMARY KEY, nombre TEXT NOT NULL, email TEXT, telefono TEXT, ciudad TEXT,
  canal_preferido TEXT, cuit TEXT, condicion_iva TEXT DEFAULT 'consumidor_final');

CREATE TABLE IF NOT EXISTS leads (
  id TEXT PRIMARY KEY, nombre TEXT NOT NULL, canal TEXT, contacto TEXT, ciudad TEXT,
  tipo_proyecto TEXT, presupuesto_estimado DOUBLE PRECISION, mensaje TEXT,
  estado TEXT NOT NULL,            -- nuevo | contactado | calificado | presupuestado | ganado | perdido
  calificacion TEXT, creado TEXT, ultimo_contacto TEXT);

CREATE TABLE IF NOT EXISTS servicios (       -- lista de precios: tabla exacta, no vector store
  codigo TEXT PRIMARY KEY, nombre TEXT NOT NULL, unidad TEXT NOT NULL,  -- fijo | ambiente | m2 | unidad | mes
  precio DOUBLE PRECISION NOT NULL, minimo DOUBLE PRECISION DEFAULT 0, descripcion TEXT, vigencia TEXT);

CREATE TABLE IF NOT EXISTS presupuestos (
  id TEXT PRIMARY KEY, cliente_id TEXT, lead_id TEXT, fecha TEXT, items TEXT, total DOUBLE PRECISION,
  estado TEXT,                     -- borrador | enviado | aprobado | rechazado | vencido
  validez_dias INTEGER);

CREATE TABLE IF NOT EXISTS facturas (
  numero TEXT PRIMARY KEY, cliente_id TEXT, fecha TEXT, concepto TEXT, monto DOUBLE PRECISION,
  tipo TEXT, cae TEXT, proveedor TEXT, presupuesto_id TEXT);

CREATE TABLE IF NOT EXISTS cobros (
  id TEXT PRIMARY KEY, cliente_id TEXT, presupuesto_id TEXT, concepto TEXT, monto DOUBLE PRECISION,
  vencimiento TEXT, estado TEXT,   -- pendiente | cobrado
  factura_numero TEXT, cobrado_en TEXT, ultimo_recordatorio TEXT);

CREATE TABLE IF NOT EXISTS obras (
  id TEXT PRIMARY KEY, cliente_id TEXT, nombre TEXT, direccion TEXT,
  etapa TEXT,                      -- relevamiento | diseno | documentacion | ejecucion | finalizada
  inicio TEXT, entrega_prevista TEXT, publicable INTEGER DEFAULT 0, notas TEXT);

CREATE TABLE IF NOT EXISTS hitos (
  id TEXT PRIMARY KEY, obra_id TEXT, nombre TEXT, tipo TEXT,  -- hito | entregable
  fecha TEXT, estado TEXT,         -- pendiente | en_curso | cumplido | atrasado
  responsable TEXT, notas TEXT);

CREATE TABLE IF NOT EXISTS eventos (
  id TEXT PRIMARY KEY, fecha TEXT, hora TEXT, titulo TEXT, obra_id TEXT, invitado TEXT, origen TEXT);

CREATE TABLE IF NOT EXISTS posts (
  id TEXT PRIMARY KEY, fecha TEXT, red TEXT, formato TEXT, pilar TEXT, texto TEXT, hashtags TEXT,
  brief_visual TEXT, obra_id TEXT, estado TEXT, pieza_id TEXT);  -- borrador | programado | publicado

CREATE TABLE IF NOT EXISTS piezas (  -- biblioteca del creador de contenido: piezas escritas y aprobadas
  id TEXT PRIMARY KEY, creada TEXT, red TEXT, formato TEXT, pilar TEXT, tema TEXT, titulo TEXT, texto TEXT,
  variante TEXT, hashtags TEXT, guion TEXT, brief_visual TEXT, obra_id TEXT, estado TEXT);  -- aprobada | programada

CREATE TABLE IF NOT EXISTS mensajes_salientes (  -- outbox: lo que efectivamente "sale" del estudio
  id TEXT PRIMARY KEY, destinatario TEXT, canal TEXT, asunto TEXT, cuerpo TEXT, motivo TEXT, enviado_en TEXT);

CREATE TABLE IF NOT EXISTS comprobantes_fiscales (  -- reserva de cada emisión: evita duplicados ante timeouts
  idempotency_key TEXT PRIMARY KEY, proveedor TEXT, estado TEXT,  -- incierto | autorizado | rechazado
  numero TEXT, cae TEXT, error TEXT, actualizado TEXT);

CREATE TABLE IF NOT EXISTS mock_proveedor_emitidos (  -- lo que "emitió" el proveedor simulado (su lado)
  idempotency_key TEXT, numero TEXT, cae TEXT, monto DOUBLE PRECISION, datos TEXT);

CREATE TABLE IF NOT EXISTS efectos (           -- ledger de idempotencia del ejecutor
  idempotency_key TEXT PRIMARY KEY, thread_id TEXT, tool TEXT, estado TEXT, resultado TEXT, creado TEXT);

CREATE TABLE IF NOT EXISTS conversaciones (
  thread_id TEXT PRIMARY KEY, cliente_id TEXT, titulo TEXT, creada TEXT, actualizada TEXT, estado TEXT);

CREATE TABLE IF NOT EXISTS auditoria (       -- evidencia de decisiones y efectos (Clase 15: auditoría ≠ tracing)
  id TEXT PRIMARY KEY,                       -- determinista: un replay no duplica eventos
  thread_id TEXT, turno INTEGER,
  tipo TEXT,                                 -- propuesta | decision | aclaracion | efecto
  actor TEXT,                                -- agente(s), disenadora, ejecutor
  accion_id TEXT, version INTEGER, accion_hash TEXT,
  detalle TEXT, creado TEXT);

CREATE TABLE IF NOT EXISTS usuarios (        -- acceso a la consola (MORA_AUTH=1), se crean por CLI
  id TEXT PRIMARY KEY, usuario TEXT UNIQUE NOT NULL, nombre TEXT,
  rol TEXT NOT NULL,                         -- admin | estudio
  clave_hash TEXT NOT NULL,                  -- scrypt con sal, nunca la contraseña
  activo INTEGER NOT NULL DEFAULT 1, intentos_fallidos INTEGER NOT NULL DEFAULT 0, bloqueado_hasta TEXT,
  creado TEXT, ultimo_ingreso TEXT);

CREATE TABLE IF NOT EXISTS sesiones (
  token_hash TEXT PRIMARY KEY,               -- SHA-256 del token de la cookie
  usuario_id TEXT NOT NULL, creada TEXT, expira TEXT NOT NULL, ip TEXT);
