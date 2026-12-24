"""Login de la consola (MORA_AUTH=1): sesiones, roles, bloqueo por intentos y auditoría del decisor."""
from dataclasses import replace
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from mora import auth
from mora.api import create_app
from mora.deps import Deps
from mora.service import MoraService

CLAVE = "arena-terracota-42"


@pytest.fixture
def svc_auth(settings):
    s = replace(settings, auth=True)
    svc = MoraService(Deps.build(s), InMemorySaver())
    auth.crear_usuario(svc.deps.db, "mora", CLAVE, "Mora", "estudio")
    auth.crear_usuario(svc.deps.db, "santi", CLAVE + "x", "Santiago", "admin")
    return svc


def _cliente(svc, usuario=None, clave=CLAVE):
    c = TestClient(create_app(svc))
    if usuario:
        r = c.post("/api/auth/login", json={"usuario": usuario, "clave": clave})
        assert r.status_code == 200, r.text
    return c


def test_hash_no_guarda_la_clave_y_verifica():
    h = auth.hash_clave(CLAVE)
    assert CLAVE not in h and h.startswith("scrypt$")
    assert auth.verificar_clave(CLAVE, h)
    assert not auth.verificar_clave(CLAVE + "!", h)
    assert auth.hash_clave(CLAVE) != h  # sal distinta cada vez


def test_clave_corta_o_con_usuario_se_rechaza(svc_auth):
    with pytest.raises(auth.ClaveInvalida):
        auth.crear_usuario(svc_auth.deps.db, "ana", "corta", rol="estudio")
    with pytest.raises(auth.ClaveInvalida):
        auth.crear_usuario(svc_auth.deps.db, "ana", "ana-1234567890", rol="estudio")
    with pytest.raises(ValueError):
        auth.crear_usuario(svc_auth.deps.db, "mora", CLAVE)  # repetido


def test_sin_sesion_api_401_y_pagina_redirige_al_login(svc_auth):
    c = _cliente(svc_auth)
    assert c.get("/api/clientes").status_code == 401
    r = c.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")
    assert c.get("/login").status_code == 200
    assert c.get("/health/live").status_code == 200
    assert c.get("/api/auth/yo").status_code == 401


def test_ingreso_y_salida(svc_auth):
    c = _cliente(svc_auth, "mora")
    cookie = c.cookies.get(auth.COOKIE)
    assert cookie and c.get("/api/clientes").status_code == 200
    assert c.get("/api/auth/yo").json()["usuario"] == {"usuario": "mora", "nombre": "Mora", "rol": "estudio"}
    # en la base queda el hash del token, no el token
    assert not svc_auth.deps.db.one("SELECT 1 AS x FROM sesiones WHERE token_hash = ?", (cookie,))
    c.post("/api/auth/logout")
    c.cookies.set(auth.COOKIE, cookie)  # aunque alguien reuse la cookie vieja, ya no sirve
    assert c.get("/api/clientes").status_code == 401


def test_cookie_httponly_y_samesite(svc_auth):
    r = TestClient(create_app(svc_auth)).post("/api/auth/login", json={"usuario": "mora", "clave": CLAVE})
    sc = r.headers["set-cookie"].lower()
    assert "httponly" in sc and "samesite=lax" in sc


def test_error_generico_y_bloqueo_por_intentos(svc_auth):
    c = _cliente(svc_auth)
    r1 = c.post("/api/auth/login", json={"usuario": "nadie", "clave": CLAVE})
    r2 = c.post("/api/auth/login", json={"usuario": "mora", "clave": "equivocada-123"})
    assert r1.status_code == r2.status_code == 401 and r1.json() == r2.json()
    for _ in range(auth.MAX_INTENTOS - 1):
        c.post("/api/auth/login", json={"usuario": "mora", "clave": "equivocada-123"})
    r = c.post("/api/auth/login", json={"usuario": "mora", "clave": CLAVE})  # bloqueado aunque sea la correcta
    assert r.status_code == 401 and "intentos" in r.json()["detail"]
    pasado = (datetime.now() - timedelta(minutes=1)).isoformat(timespec="seconds")
    svc_auth.deps.db.execute("UPDATE usuarios SET bloqueado_hasta = ? WHERE usuario = 'mora'", (pasado,))
    assert c.post("/api/auth/login", json={"usuario": "mora", "clave": CLAVE}).status_code == 200


def test_sesion_vencida(svc_auth):
    c = _cliente(svc_auth, "mora")
    svc_auth.deps.db.execute("UPDATE sesiones SET expira = ?", ("2000-01-01T00:00:00",))
    assert c.get("/api/clientes").status_code == 401


def test_cambiar_clave_o_desactivar_cierra_sesiones(svc_auth):
    c = _cliente(svc_auth, "mora")
    auth.cambiar_clave(svc_auth.deps.db, "mora", "otra-clave-larga-1")
    assert c.get("/api/clientes").status_code == 401
    c2 = _cliente(svc_auth, "mora", "otra-clave-larga-1")
    auth.activar(svc_auth.deps.db, "mora", False)
    assert c2.get("/api/clientes").status_code == 401
    assert c2.post("/api/auth/login", json={"usuario": "mora", "clave": "otra-clave-larga-1"}).status_code == 401


def test_roles_demo_y_evaluacion_solo_admin(svc_auth):
    mora, admin = _cliente(svc_auth, "mora"), _cliente(svc_auth, "santi", CLAVE + "x")
    assert mora.post("/api/demo/reset").status_code == 403
    assert mora.get("/docs").status_code == 403
    assert mora.get("/openapi.json").status_code == 403
    assert admin.post("/api/demo/reset").status_code == 200
    assert admin.get("/openapi.json").status_code == 200


def test_post_desde_otro_sitio_se_rechaza(svc_auth):
    c = _cliente(svc_auth, "mora")
    r = c.post("/api/conversaciones", json={}, headers={"Origin": "https://otro-sitio.example"})
    assert r.status_code == 403
    assert c.post("/api/conversaciones", json={}, headers={"Origin": "http://testserver"}).status_code == 201


def test_la_auditoria_registra_quien_aprobo(svc_auth):
    c = _cliente(svc_auth, "mora")
    th = c.post("/api/conversaciones", json={"cliente_id": "CLI-02"}).json()["thread_id"]
    v = c.post(f"/api/conversaciones/{th}/mensajes", json={"texto": "Mandale un recordatorio de pago"}).json()
    c.post(f"/api/conversaciones/{th}/decision",
           json={"decision": "aprobado", "accion_hash": v["pendiente"]["accion_hash"], "actor": "otro"})
    actores = {e["actor"] for e in svc_auth.deps.db.query(
        "SELECT actor FROM auditoria WHERE thread_id = ? AND tipo = 'decision'", (th,))}
    assert actores == {"mora"}


def test_sin_auth_todo_sigue_abierto(svc):
    c = TestClient(create_app(svc))
    assert c.get("/api/clientes").status_code == 200
    assert c.get("/api/auth/yo").json() == {"auth": False, "usuario": None}
    assert c.post("/api/auth/login", json={"usuario": "x", "clave": "y"}).status_code == 404


def test_reiniciar_demo_no_borra_usuarios(svc_auth):
    svc_auth.reiniciar_demo()
    assert auth.hay_usuarios(svc_auth.deps.db)
