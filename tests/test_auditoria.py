"""Registro de auditoría: evidencia completa y sin duplicados del ciclo HITL (feature 001, fase 2)."""
import pytest

from mora import auditoria
from mora.service import Conflicto

from .conftest import aprobar, conversar


def _tipos(eventos):
    return [(e["tipo"], e["version"], e["detalle"].get("resultado") or e["detalle"].get("estado")) for e in eventos]


def test_ciclo_aprobado_queda_auditado(svc, deps):
    th, v = conversar(svc, "Facturale el saldo a Martín Gómez")
    aprobar(svc, th, v)
    ev = auditoria.eventos(deps.db, th)
    assert _tipos(ev) == [("propuesta", 1, None), ("decision", 1, "aprobado"), ("efecto", 1, "ejecutada")]
    propuesta, decision, efecto = ev
    assert propuesta["accion_hash"] == decision["accion_hash"] == efecto["accion_hash"]
    assert propuesta["detalle"]["operaciones"] == ["emitir_factura"] and propuesta["actor"] == "administrativo"
    assert decision["actor"] == "disenadora"


def test_modificacion_registra_versiones_y_el_efecto_usa_la_aprobada(svc, deps):
    th, v = conversar(svc, "Mandale un recordatorio de pago a Gómez")
    v2 = svc.decidir(th, {"decision": "modificado", "accion_hash": v["pendiente"]["accion_hash"],
                          "cambios": {"0": {"cuerpo": "Hola Martín, te recuerdo el saldo pendiente. Gracias, Mora"}}})
    aprobar(svc, th, v2)
    ev = auditoria.eventos(deps.db, th)
    assert _tipos(ev) == [("propuesta", 1, None), ("decision", 1, "modificado"), ("propuesta", 2, None),
                          ("decision", 2, "aprobado"), ("efecto", 2, "ejecutada")]
    assert ev[-1]["accion_hash"] == ev[-2]["accion_hash"] != ev[0]["accion_hash"]


def test_version_vieja_y_rechazo_no_dejan_efectos(svc, deps):
    th, v = conversar(svc, "Facturale el saldo a Martín Gómez")
    with pytest.raises(Conflicto):
        svc.decidir(th, {"decision": "aprobado", "accion_hash": "hash-viejo"})
    svc.decidir(th, {"decision": "rechazado", "accion_hash": v["pendiente"]["accion_hash"]})
    ev = auditoria.eventos(deps.db, th)
    resultados = [e["detalle"].get("resultado") for e in ev if e["tipo"] == "decision"]
    assert resultados == ["desactualizada", "rechazado"]
    assert ev[1]["detalle"]["hash_recibido"] == "hash-viejo"
    assert not [e for e in ev if e["tipo"] == "efecto"]


def test_replay_del_ejecutor_no_duplica_eventos(svc, deps):
    th, v = conversar(svc, "Facturale el saldo a Martín Gómez")
    aprobar(svc, th, v)
    cfg = {"configurable": {"thread_id": th}}
    antes = next(sn for sn in svc.graph.get_state_history(cfg) if sn.next == ("ejecutor",))
    svc.graph.invoke(None, antes.config)
    svc.graph.invoke(None, antes.config)  # dos replays
    efectos = [e["detalle"]["estado"] for e in auditoria.eventos(deps.db, th) if e["tipo"] == "efecto"]
    assert efectos == ["ejecutada", "duplicada_omitida"]


def test_aclaracion_queda_auditada(svc, deps):
    th, _ = conversar(svc, "¿Cuándo?")
    svc.aclarar(th, "proyectos")
    ev = auditoria.eventos(deps.db, th)
    assert [(e["tipo"], e["detalle"]["agente_elegido"]) for e in ev] == [("aclaracion", "proyectos")]
