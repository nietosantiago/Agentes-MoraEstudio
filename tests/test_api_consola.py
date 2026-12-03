"""Contrato de la API de la consola (specs/002-consola-demo/contracts/api.md)."""
import shutil
import time

import pytest
from fastapi.testclient import TestClient

from mora.api import create_app
from mora.config import ROOT

PEDIDO = "Facturale el saldo a Martín Gómez y avisale que se atrasan los muebles de cocina"


@pytest.fixture
def client(svc, tmp_path):
    ev = tmp_path / "eval"
    (ev / "reports").mkdir(parents=True)
    for f in ("casos_e2e.jsonl", "dataset_router.jsonl", "gate.json"):
        shutil.copy(ROOT / "eval" / f, ev / f)
    return TestClient(create_app(svc, eval_dir=ev))


def _conversar(c, texto):
    th = c.post("/api/conversaciones", json={}).json()["thread_id"]
    return th, c.post(f"/api/conversaciones/{th}/mensajes", json={"texto": texto}).json()


def test_salud_live_y_ready(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json()["status"] == "ready"
    assert "/health/ready" in client.get("/openapi.json").json()["paths"]


def test_aprobar_version_vieja_es_409_y_no_cambia_el_estado(client):
    th, v = _conversar(client, "Mandale un recordatorio de pago a Gómez")
    h1 = v["pendiente"]["accion_hash"]
    v2 = client.post(f"/api/conversaciones/{th}/decision", json={
        "decision": "modificado", "accion_hash": h1,
        "cambios": {"0": {"cuerpo": "Hola Martín, te recuerdo el saldo pendiente. Gracias, Mora"}}}).json()
    r = client.post(f"/api/conversaciones/{th}/decision", json={"decision": "aprobado", "accion_hash": h1})
    assert r.status_code == 409 and "otra versión" in r.json()["detail"]
    despues = client.get(f"/api/conversaciones/{th}").json()
    assert despues["pendiente"]["accion_hash"] == v2["pendiente"]["accion_hash"]
    assert client.get("/api/salientes").json() == []
    assert client.post(f"/api/conversaciones/{th}/aclaracion", json={"agente": "proyectos"}).status_code == 409


def test_recursos_inexistentes_son_404(client):
    for ruta in ("", "/flujo", "/eventos", "/checkpoints", "/export"):
        assert client.get(f"/api/conversaciones/nope{ruta}").status_code == 404, ruta
    assert client.post("/api/conversaciones/nope/decision",
                       json={"decision": "aprobado", "accion_hash": "x"}).status_code == 404


def test_grafo_tiene_los_nodos_reales(client):
    g = client.get("/api/grafo").json()
    ids = {n["id"] for n in g["nodos"]}
    assert {"router", "consolidador", "revision", "ejecutor", "administrativo", "proyectos"} <= ids
    assert {"origen": "consolidador", "destino": "revision", "condicional": True} in g["aristas"]
    assert {e["id"] for e in g["externos"]} == {"gemini", "base_datos", "facturacion"}


def test_flujo_marca_paralelo_espera_y_fin(client):
    th, _ = _conversar(client, PEDIDO)
    f = client.get(f"/api/conversaciones/{th}/flujo").json()
    assert f["actual"] == "revision" and f["esperando"] and f["tipo_espera"] == "aprobacion"
    assert {"administrativo", "proyectos", "consolidador"} <= set(f["recorridos"])
    assert sorted(f["delegacion"]) == ["administrativo", "proyectos"]
    v = client.get(f"/api/conversaciones/{th}").json()
    client.post(f"/api/conversaciones/{th}/decision", json={"decision": "aprobado",
                                                            "accion_hash": v["pendiente"]["accion_hash"]})
    f2 = client.get(f"/api/conversaciones/{th}/flujo").json()
    assert f2["actual"] == "__end__" and not f2["esperando"]
    assert {"revision", "ejecutor", "__end__"} <= set(f2["recorridos"])
    assert "facturacion" in f2["externos_usados"]


def test_eventos_checkpoints_y_export(client):
    th, v = _conversar(client, "Facturale el saldo a Martín Gómez")
    client.post(f"/api/conversaciones/{th}/decision", json={"decision": "aprobado",
                                                            "accion_hash": v["pendiente"]["accion_hash"]})
    ev = client.get(f"/api/conversaciones/{th}/eventos").json()
    assert [e["tipo"] for e in ev] == ["propuesta", "decision", "efecto"]
    efecto = ev[-1]["detalle"]
    assert efecto["estado"] == "ejecutada" and efecto["args"]["monto"] == 1340000
    cps = client.get(f"/api/conversaciones/{th}/checkpoints").json()
    assert len(cps) > 3 and any(cp["interrupcion"] for cp in cps)
    r = client.get(f"/api/conversaciones/{th}/export")
    assert "attachment" in r.headers["content-disposition"]
    data = r.json()
    assert data["eventos"] and data["trazas"] and "GEMINI_API_KEY" not in r.text


def test_demo_reset_y_pedidos(client, deps):
    th, v = _conversar(client, "Facturale el saldo a Martín Gómez")
    client.post(f"/api/conversaciones/{th}/decision", json={"decision": "aprobado",
                                                            "accion_hash": v["pendiente"]["accion_hash"]})
    assert deps.db.one("SELECT factura_numero FROM cobros WHERE id='COB-02'")["factura_numero"]
    assert client.post("/api/demo/reset").json() == {"ok": True}
    assert deps.db.one("SELECT factura_numero FROM cobros WHERE id='COB-02'")["factura_numero"] is None
    assert client.get("/api/conversaciones").json() == []
    pedidos = client.get("/api/demo/pedidos").json()
    assert len(pedidos) >= 5 and all({"titulo", "texto", "que_muestra"} <= set(p) for p in pedidos)


def test_evaluacion_desde_la_consola(client):
    assert client.get("/api/eval/ultimo").status_code == 404
    r = client.post("/api/eval/corridas")
    assert r.status_code == 202
    cid = r.json()["id"]
    assert client.post("/api/eval/corridas").status_code == 409  # una a la vez
    for _ in range(120):
        estado = client.get(f"/api/eval/corridas/{cid}").json()
        if estado["estado"] != "en_curso":
            break
        time.sleep(0.5)
    assert estado["estado"] == "terminada", estado
    assert estado["reporte"]["gate"]["decision"] == "apto"
    ultimo = client.get("/api/eval/ultimo").json()
    assert ultimo["local"]["metricas"]["violaciones_criticas"] == 0
