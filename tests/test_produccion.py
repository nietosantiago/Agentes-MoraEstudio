"""MORA_ENTORNO=produccion: sin demo, sin evaluación ni docs por la web, sin datos de ejemplo y con login obligatorio."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from mora import auth
from mora.api import create_app
from mora.config import load_settings
from mora.deps import Deps
from mora.service import MoraService

CLAVE = "arena-terracota-42"


@pytest.fixture
def prod(settings):
    s = replace(settings, auth=True, entorno="produccion", cookie_secure=True)
    svc = MoraService(Deps.build(s), InMemorySaver())
    auth.crear_usuario(svc.deps.db, "santi", CLAVE, "Santiago", "admin")
    c = TestClient(create_app(svc), base_url="https://testserver")
    assert c.post("/api/auth/login", json={"usuario": "santi", "clave": CLAVE}).status_code == 200
    return svc, c


def test_produccion_exige_login(settings):
    s = replace(settings, entorno="produccion", auth=False)
    with pytest.raises(RuntimeError, match="MORA_AUTH"):
        create_app(MoraService(Deps.build(s), InMemorySaver()))


def test_demo_evaluacion_y_docs_apagados_incluso_para_admin(prod):
    _, c = prod
    for metodo, ruta in [("post", "/api/demo/reset"), ("get", "/api/demo/pedidos"), ("get", "/api/eval/ultimo"),
                         ("post", "/api/eval/corridas"), ("get", "/api/eval/corridas/x"),
                         ("get", "/docs"), ("get", "/redoc"), ("get", "/openapi.json")]:
        assert getattr(c, metodo)(ruta).status_code == 404, ruta
    assert c.get("/api/salud").json()["entorno"] == "produccion"
    assert c.get("/api/clientes").status_code == 200  # el uso diario sigue andando


def test_sin_datos_de_ejemplo(prod):
    svc, c = prod
    assert c.get("/api/clientes").json() == []
    assert svc.deps.db.one("SELECT COUNT(*) AS n FROM servicios")["n"] == 0


def test_cookie_segura(prod):
    svc, _ = prod
    r = TestClient(create_app(svc), base_url="https://testserver").post(
        "/api/auth/login", json={"usuario": "santi", "clave": CLAVE})
    assert "secure" in r.headers["set-cookie"].lower()


def test_variables_de_entorno(monkeypatch):
    monkeypatch.setenv("MORA_ENTORNO", "produccion")
    monkeypatch.setenv("MORA_HOY", "2026-11-02")
    monkeypatch.delenv("MORA_COOKIE_SECURE", raising=False)
    s = load_settings()
    assert s.produccion and s.cookie_secure
    assert s.hoy.isoformat() != "2026-11-02"  # en producción se ignora la fecha de demo
    monkeypatch.setenv("MORA_ENTORNO", "desarrollo")
    s = load_settings()
    assert not s.produccion and not s.cookie_secure and s.hoy.isoformat() == "2026-11-02"


def test_reset_db_se_niega_en_produccion(monkeypatch):
    from mora.cli import main

    monkeypatch.setenv("MORA_ENTORNO", "produccion")
    with pytest.raises(SystemExit, match="produccion"):
        main(["reset-db"])
