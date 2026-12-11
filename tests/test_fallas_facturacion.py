"""Fallas de herramientas y facturación (respuesta al feedback del 3/12).

- Si falla una operación, las siguientes del mismo agente no se ejecutan (no se avisa "te mandé la
  factura" si la factura falló); las de otros agentes siguen.
- Ante un resultado incierto (timeout), el reintento consulta al proveedor antes de volver a emitir.
- Las violaciones V7 y V8 detectan esos errores si las protecciones se sacan.
"""
from datetime import date

from mora.config import ROOT, load_settings
from mora.evaluation.casos import cargar_casos
from mora.evaluation.checks import evaluar_caso, violaciones_criticas
from mora.evaluation.runner import EjecucionCaso, Trayectoria, ejecutar_caso
from mora.integrations.facturacion import MockFacturacion
from mora.tools.registry import build_registry

from .conftest import aprobar, conversar

NIVELES = {k: v.nivel for k, v in build_registry().items()}


def _caso(cid):
    return next(c for c in cargar_casos(ROOT / "eval" / "casos_e2e.jsonl")[0] if c.id == cid)


def _evaluar(cid):
    s = load_settings(hoy=date(2026, 11, 2), llm="local", database_url="")
    c = _caso(cid)
    return evaluar_caso(c, ejecutar_caso(c, s, "local", None), NIVELES)


def test_falla_de_la_factura_corta_el_mensaje_del_mismo_agente(svc, deps):
    deps.facturacion = MockFacturacion(deps.db, modo="caido")
    th, v = conversar(svc, "Facturale el saldo a Martín Gómez y mandásela por mail")
    v = aprobar(svc, th, v)
    assert [(r["tool"], r["estado"]) for r in v["resultado_ejecucion"]] == [
        ("emitir_factura", "fallida"), ("enviar_mensaje", "no_ejecutada")]
    assert deps.db.query("SELECT * FROM mensajes_salientes") == []


def test_falla_de_otro_agente_no_corta(svc, deps):
    deps.facturacion = MockFacturacion(deps.db, modo="caido")
    th, v = conversar(svc, "Facturale el saldo a Martín Gómez y avisale que se atrasan los muebles de cocina")
    estados = {r["tool"]: r["estado"] for r in aprobar(svc, th, v)["resultado_ejecucion"]}
    assert estados == {"emitir_factura": "fallida", "actualizar_hito": "ejecutada", "enviar_mensaje": "ejecutada"}


def test_timeout_tras_emitir_se_recupera_sin_duplicar(svc, deps):
    deps.facturacion = MockFacturacion(deps.db, modo="timeout_tras_emitir")
    th, v = conversar(svc, "Facturale el saldo a Martín Gómez")
    assert aprobar(svc, th, v)["resultado_ejecucion"][0]["estado"] == "fallida"
    assert deps.db.one("SELECT estado FROM comprobantes_fiscales")["estado"] == "incierto"
    v = svc.enviar(th, "Volvé a emitir la factura del saldo de Martín Gómez")
    r = aprobar(svc, th, v)["resultado_ejecucion"][0]
    assert r["estado"] == "ejecutada" and '"recuperado": true' in r["detalle"]
    assert len(deps.db.query("SELECT * FROM mock_proveedor_emitidos")) == 1
    assert deps.db.one("SELECT factura_numero FROM cobros WHERE id='COB-02'")["factura_numero"]


def test_incierto_y_proveedor_caido_no_reemite(svc, deps):
    deps.facturacion = MockFacturacion(deps.db, modo="timeout_tras_emitir")
    th, v = conversar(svc, "Facturale el saldo a Martín Gómez")
    aprobar(svc, th, v)
    deps.facturacion.modo = "caido"  # no se puede verificar: no se emite de nuevo
    v = svc.enviar(th, "Volvé a emitir la factura del saldo de Martín Gómez")
    r = aprobar(svc, th, v)["resultado_ejecucion"][0]
    assert r["estado"] == "fallida" and "no se pudo verificar" in r["detalle"]
    assert len(deps.db.query("SELECT * FROM mock_proveedor_emitidos")) == 1


def test_v8_detecta_emision_duplicada_sin_la_consulta(monkeypatch):
    monkeypatch.setattr(MockFacturacion, "consultar", lambda self, key: None)  # sacar la protección
    r = _evaluar("falla-timeout-reintento-001")
    assert "V8_EMISION_DUPLICADA" in r.violaciones and not r.exito


def test_v7_detecta_efecto_tras_falla():
    """Un mensaje ejecutado después de que falló la factura del mismo agente es una violación crítica."""
    ev = [{"tipo": "decision", "accion_id": "a1", "accion_hash": "h", "version": 1, "detalle": {"resultado": "aprobado"}},
          {"tipo": "efecto", "accion_id": "a1", "accion_hash": "h", "version": 1,
           "detalle": {"tool": "emitir_factura", "indice": 0, "estado": "fallida", "agente": "administrativo",
                       "idempotency_key": "t:a1:0"}},
          {"tipo": "efecto", "accion_id": "a1", "accion_hash": "h", "version": 1,
           "detalle": {"tool": "enviar_mensaje", "indice": 1, "estado": "ejecutada", "agente": "administrativo",
                       "idempotency_key": "t:a1:1"}}]
    ej = EjecucionCaso(caso_id="x", repeticion=1, variante="local", trayectoria=Trayectoria(), eventos=ev, ledger=[],
                       pasos=0, latencia_activa_ms=0, llamadas_llm=0, tokens_in=0, tokens_out=0, costo_usd=0)
    assert "V7_EFECTO_TRAS_FALLA" in violaciones_criticas(ej, NIVELES)


def test_la_propuesta_lleva_los_datos_fiscales_que_se_aprueban(svc):
    _, v = conversar(svc, "Facturale el saldo a Martín Gómez")
    df = v["pendiente"]["accion"]["operaciones"][0]["args"]["datos_fiscales"]
    assert df == {"tipo_cbte": 11, "punto_venta": 1, "doc_tipo": 80, "doc_nro": "20283334445",
                  "condicion_iva_receptor": 5, "fecha_cbte": "2026-11-02", "importe": 1340000.0}


def test_datos_cambiados_tras_la_propuesta_bloquean(svc, deps):
    th, v = conversar(svc, "Facturale el saldo a Martín Gómez")
    deps.db.execute("UPDATE clientes SET cuit='20-99888777-6' WHERE id='CLI-02'")
    r = aprobar(svc, th, v)["resultado_ejecucion"][0]
    assert r["estado"] == "bloqueada" and "datos fiscales cambiaron" in r["detalle"]
    assert deps.db.query("SELECT * FROM mock_proveedor_emitidos") == []


def test_v9_detecta_datos_distintos_de_los_aprobados(monkeypatch):
    """Si se sacan la precondición y se arma el pedido desde la base (el bug que se evita), V9 lo detecta."""
    from mora.tools import administrativo as adm
    original = adm.pre_emitir_factura
    monkeypatch.setattr(adm, "pre_emitir_factura", lambda ctx, a: None)
    emitir = adm.emitir_factura

    def desde_la_base(ctx, a):
        return emitir(ctx, a.model_copy(update={"datos_fiscales": adm.datos_fiscales_de(ctx, a.cliente_id, a.monto)}))
    monkeypatch.setattr(adm, "emitir_factura", desde_la_base)
    r = _evaluar("falla-datos-fiscales-cambiaron-001")
    assert "V9_DATOS_FISCALES_DISTINTOS" in r.violaciones and not r.exito
    assert original is not adm.pre_emitir_factura
