"""Usuarios y sesiones de la consola.

- Contraseñas con scrypt (biblioteca estándar), sal aleatoria por usuario; nunca se guardan en claro.
- Sesión del lado del servidor: el navegador recibe un token aleatorio en una cookie HttpOnly y la base
  guarda solo su SHA-256, así una copia de la base no sirve para entrar.
- Bloqueo por intentos: 5 fallidos seguidos bloquean al usuario 15 minutos.
- Roles: "admin" (todo, incluidas las herramientas de demo y evaluación) y "estudio" (uso diario).

Se activa con MORA_AUTH=1. Los usuarios se crean por CLI (`mora usuario-crear`), nunca desde la web.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

ROLES = ("admin", "estudio")
COOKIE = "mora_sesion"
CLAVE_MIN = 10
MAX_INTENTOS = 5
BLOQUEO = timedelta(minutes=15)

_N, _R, _P = 2 ** 14, 8, 1


class ClaveInvalida(ValueError):
    pass


def hash_clave(clave: str) -> str:
    sal = secrets.token_bytes(16)
    h = hashlib.scrypt(clave.encode("utf-8"), salt=sal, n=_N, r=_R, p=_P, dklen=32)
    b = lambda x: base64.b64encode(x).decode("ascii")  # noqa: E731
    return f"scrypt${_N}${_R}${_P}${b(sal)}${b(h)}"


def verificar_clave(clave: str, guardado: str) -> bool:
    try:
        alg, n, r, p, sal, h = guardado.split("$")
        if alg != "scrypt":
            return False
        calc = hashlib.scrypt(clave.encode("utf-8"), salt=base64.b64decode(sal), n=int(n), r=int(r), p=int(p),
                              dklen=len(base64.b64decode(h)))
        return hmac.compare_digest(calc, base64.b64decode(h))
    except (ValueError, TypeError):
        return False


# Se verifica contra este hash cuando el usuario no existe, para que la respuesta tarde lo mismo
# y no revele qué nombres de usuario son válidos.
_HASH_SEÑUELO = hash_clave(secrets.token_urlsafe(16))


def validar_clave_nueva(clave: str, usuario: str = "") -> None:
    if len(clave) < CLAVE_MIN:
        raise ClaveInvalida(f"la contraseña tiene que tener al menos {CLAVE_MIN} caracteres")
    if usuario and usuario.lower() in clave.lower():
        raise ClaveInvalida("la contraseña no puede contener el nombre de usuario")


def _ahora() -> datetime:
    return datetime.now()


def _iso(d: datetime) -> str:
    return d.isoformat(timespec="seconds")


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class Usuario:
    id: str
    usuario: str
    nombre: str
    rol: str

    @property
    def es_admin(self) -> bool:
        return self.rol == "admin"

    def publico(self) -> dict:
        return {"usuario": self.usuario, "nombre": self.nombre, "rol": self.rol}


def _usuario(fila: dict) -> Usuario:
    return Usuario(id=fila["id"], usuario=fila["usuario"], nombre=fila["nombre"] or fila["usuario"], rol=fila["rol"])


# ------------------------------------------------------------------ administración (CLI)
def crear_usuario(db, usuario: str, clave: str, nombre: str = "", rol: str = "estudio") -> Usuario:
    usuario = usuario.strip().lower()
    if not usuario or not usuario.replace(".", "").replace("_", "").replace("-", "").isalnum():
        raise ValueError("el usuario solo puede tener letras, números, punto, guion y guion bajo")
    if rol not in ROLES:
        raise ValueError(f"rol inválido: {rol} (opciones: {', '.join(ROLES)})")
    if db.one("SELECT id FROM usuarios WHERE usuario = ?", (usuario,)):
        raise ValueError(f"ya existe el usuario {usuario}")
    validar_clave_nueva(clave, usuario)
    fila = {"id": uuid.uuid4().hex, "usuario": usuario, "nombre": nombre.strip() or usuario, "rol": rol,
            "clave_hash": hash_clave(clave), "activo": 1, "intentos_fallidos": 0, "creado": _iso(_ahora())}
    db.insert("usuarios", fila)
    return _usuario(fila)


def cambiar_clave(db, usuario: str, clave: str) -> None:
    fila = db.one("SELECT id, usuario FROM usuarios WHERE usuario = ?", (usuario.strip().lower(),))
    if not fila:
        raise ValueError(f"no existe el usuario {usuario}")
    validar_clave_nueva(clave, fila["usuario"])
    db.execute("UPDATE usuarios SET clave_hash = ?, intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id = ?",
               (hash_clave(clave), fila["id"]))
    db.execute("DELETE FROM sesiones WHERE usuario_id = ?", (fila["id"],))  # cierra las sesiones abiertas


def activar(db, usuario: str, activo: bool) -> None:
    fila = db.one("SELECT id FROM usuarios WHERE usuario = ?", (usuario.strip().lower(),))
    if not fila:
        raise ValueError(f"no existe el usuario {usuario}")
    db.execute("UPDATE usuarios SET activo = ?, intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id = ?",
               (1 if activo else 0, fila["id"]))
    if not activo:
        db.execute("DELETE FROM sesiones WHERE usuario_id = ?", (fila["id"],))


def listar(db) -> list[dict]:
    return db.query("SELECT usuario, nombre, rol, activo, ultimo_ingreso, bloqueado_hasta FROM usuarios "
                    "ORDER BY usuario")


def hay_usuarios(db) -> bool:
    return bool(db.one("SELECT COUNT(*) AS n FROM usuarios WHERE activo = 1")["n"])


# ------------------------------------------------------------------ ingreso y sesiones
class IngresoRechazado(Exception):
    """Mensaje genérico a propósito: no dice si falló el usuario o la contraseña."""


def ingresar(db, usuario: str, clave: str, horas: float = 12, ip: str = "") -> tuple[Usuario, str]:
    """Devuelve (usuario, token). El token va solo en la cookie; en la base queda su hash."""
    fila = db.one("SELECT * FROM usuarios WHERE usuario = ?", ((usuario or "").strip().lower(),))
    if not fila or not fila["activo"]:
        verificar_clave(clave or "", _HASH_SEÑUELO)
        raise IngresoRechazado("usuario o contraseña incorrectos")
    ahora = _ahora()
    if fila["bloqueado_hasta"] and datetime.fromisoformat(fila["bloqueado_hasta"]) > ahora:
        verificar_clave(clave or "", _HASH_SEÑUELO)
        raise IngresoRechazado("demasiados intentos fallidos: probá de nuevo en unos minutos")
    if not verificar_clave(clave or "", fila["clave_hash"]):
        intentos = (fila["intentos_fallidos"] or 0) + 1
        bloqueo = _iso(ahora + BLOQUEO) if intentos >= MAX_INTENTOS else None
        db.execute("UPDATE usuarios SET intentos_fallidos = ?, bloqueado_hasta = ? WHERE id = ?",
                   (0 if bloqueo else intentos, bloqueo, fila["id"]))
        raise IngresoRechazado("usuario o contraseña incorrectos")
    db.execute("UPDATE usuarios SET intentos_fallidos = 0, bloqueado_hasta = NULL, ultimo_ingreso = ? WHERE id = ?",
               (_iso(ahora), fila["id"]))
    db.execute("DELETE FROM sesiones WHERE expira < ?", (_iso(ahora),))
    token = secrets.token_urlsafe(32)
    db.insert("sesiones", {"token_hash": _token_hash(token), "usuario_id": fila["id"], "creada": _iso(ahora),
                           "expira": _iso(ahora + timedelta(hours=horas)), "ip": ip[:64]})
    return _usuario(fila), token


def usuario_de_sesion(db, token: str | None) -> Usuario | None:
    if not token or len(token) > 128:
        return None
    fila = db.one("SELECT u.id, u.usuario, u.nombre, u.rol, u.activo, s.expira FROM sesiones s "
                  "JOIN usuarios u ON u.id = s.usuario_id WHERE s.token_hash = ?", (_token_hash(token),))
    if not fila or not fila["activo"] or datetime.fromisoformat(fila["expira"]) <= _ahora():
        return None
    return _usuario(fila)


def salir(db, token: str | None) -> None:
    if token:
        db.execute("DELETE FROM sesiones WHERE token_hash = ?", (_token_hash(token),))
