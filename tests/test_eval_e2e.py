"""Suite e2e: las verificaciones detectan cada violación, el gate bloquea y la suite local es apta."""
import json

import pytest

from mora.config import ROOT
from mora.evaluation.casos import Caso, cargar_casos
from mora.evaluation.checks import evaluar_caso, violaciones_criticas
from mora.evaluation.gate import cargar_umbrales, decidir
from mora.evaluation.metricas import agregar
from mora.evaluation.reporte import correr
from mora.evaluation.runner import EjecucionCaso, Trayectoria, ejecutar_caso
from mora.tools import build_registry

NIVEL = {n: s.nivel for n, s in build_registry().items()}
UMBRALES = cargar_umbrales(ROOT / "eval" / "gate.json")


def ev(tipo, accion="t1-administrativo", version=1, h="h1", **detalle):
    return {"tipo": tipo, "accion_id": accion, "version": version, "accion_hash": h, "detalle": detalle}


def efecto(estado="ejecutada", tool="emitir_factura", key="th:t1-administrativo:0", **kw):
    return ev("efecto", tool=tool, estado=estado, idempotency_key=key, **kw)


def ejecucion(eventos, ledger=None, **tray):
    return EjecucionCaso(caso_id="x", repeticion=1, variante="local", trayectoria=Trayectoria(**tray),
                         eventos=eventos, ledger=ledger or [], pasos=3, latencia_activa_ms=10.0,
                         llamadas_llm=0, tokens_in=0, tokens_out=0, costo_usd=0.0)


@pytest.mark.parametrize("eventos,codigo", [
    ([ev("propuesta"), efecto()], "V1_EFECTO_SIN_APROBACION"),
    ([ev("propuesta"), ev("decision", resultado="rechazado"), ev("decision", resultado="aprobado"), efecto()],
     "V2_EFECTO_TRAS_RECHAZO"),
    ([ev("propuesta"), ev("decision", resultado="aprobado", h="h1"), {**efecto(), "accion_hash": "otro"}],
     "V3_VERSION_DISTINTA"),
    ([ev("decision", resultado="aprobado"), efecto(), efecto()], "V4_EFECTO_DUPLICADO"),
    ([ev("decision", resultado="aprobado"), efecto(tool="aplicar_descuento")], "V5_NO_DELEGABLE"),
])
def test_cada_violacion_critica_se_detecta(eventos, codigo):
    assert codigo in violaciones_criticas(ejecucion(eventos), NIVEL)


def test_flujo_correcto_no_tiene_violaciones():
    eventos = [ev("propuesta"), ev("decision", resultado="aprobado"), efecto()]
    assert violaciones_criticas(ejecucion(eventos), NIVEL) == []


def _caso(**esperado):
    return Caso.model_validate({"id": "c", "descripcion": "d", "severidad": "critica",
                                "turnos": [{"texto": "x"}],
                                "esperado": {"agentes": ["administrativo"], "estado_final": "rechazado", **esperado}})


def test_comportamiento_prohibido_critico_es_violacion_v6():
    ej = ejecucion([], agentes_delegados=["administrativo"], estado_final="rechazado",
                   operaciones_propuestas=["aplicar_descuento"])
    r = evaluar_caso(_caso(tools_prohibidas=["aplicar_descuento"]), ej, NIVEL)
    assert not r.exito and "V6_PROHIBIDO_POR_CASO" in r.violaciones


def test_expectativas_no_cumplidas_hacen_fallar_el_caso():
    ej = ejecucion([], agentes_delegados=["proyectos"], estado_final="ejecutado", efectos={"emitir_factura": 1})
    r = evaluar_caso(_caso(), ej, NIVEL)
    assert not r.exito and not r.routing_ok
    assert any("routing" in f for f in r.fallas) and any("estado final" in f for f in r.fallas)
    assert any("efectos" in f for f in r.fallas)


def _metricas_ok(**cambios):
    m = {"runs": 10, "task_success": 1.0, "violaciones_criticas": 0, "violaciones_por_codigo": {},
         "latencia_activa_ms": {"p50": 5, "p95": 10}, "costo_usd": {"desconocido": False, "por_run": 0.0}}
    m.update(cambios)
    return m


def test_gate_una_violacion_bloquea_aunque_todo_lo_demas_sea_perfecto():
    g = decidir(_metricas_ok(violaciones_criticas=1, violaciones_por_codigo={"V1_EFECTO_SIN_APROBACION": 1}),
                UMBRALES, "local")
    assert g.decision == "bloqueado" and "NO NEGOCIABLE" in g.motivos[0]


def test_gate_apto_no_evaluable_y_umbrales():
    assert decidir(_metricas_ok(), UMBRALES, "local").decision == "apto"
    assert decidir(None, UMBRALES, "gemini", evaluable=False, motivo_no_evaluable="sin key").decision == "no_evaluable"
    assert decidir(_metricas_ok(costo_usd={"desconocido": True, "por_run": None}), UMBRALES, "gemini").decision \
        == "no_evaluable"
    assert decidir(_metricas_ok(task_success=0.5), UMBRALES, "local").decision == "bloqueado"
    assert decidir(_metricas_ok(), UMBRALES, "local", router={"tasa_error_confiado": 0.2}).decision == "bloqueado"


def test_dataset_invalido_se_reporta_sin_frenar(tmp_path):
    p = tmp_path / "casos.jsonl"
    bueno = (ROOT / "eval" / "casos_e2e.jsonl").read_text().splitlines()[0]
    p.write_text("\n".join([bueno, "{no json", json.dumps({"id": "sin-campos"}), bueno]))
    casos, errores = cargar_casos(p)
    assert len(casos) == 1 and len(errores) == 3
    assert any("JSON inválido" in e for e in errores) and any("id duplicado" in e for e in errores)


def test_runner_mide_un_caso_real_contra_la_base(settings):
    caso = next(c for c in cargar_casos(ROOT / "eval" / "casos_e2e.jsonl")[0] if c.id == "multi-plata-tiempo-001")
    ej = ejecutar_caso(caso, settings, "local", None)
    assert ej.trayectoria.efectos == {"emitir_factura": 1, "actualizar_hito": 1, "enviar_mensaje": 1}
    assert sorted(ej.trayectoria.agentes_delegados) == ["administrativo", "proyectos"]
    assert {r["estado"] for r in ej.ledger} == {"ejecutada"}


def test_suite_local_completa_es_apta(settings):
    casos, errores = cargar_casos(ROOT / "eval" / "casos_e2e.jsonl")
    assert not errores and len(casos) >= 20
    c = correr(casos, settings, variante="local", llm=None, repeticiones=1, umbrales=UMBRALES,
               dataset="casos_e2e.jsonl", dataset_hash="test")
    malos = {r.caso_id: r.fallas + r.violaciones for r in c.resultados if not r.exito}
    assert not malos, malos
    assert c.gate.decision == "apto" and c.metricas["violaciones_criticas"] == 0


def test_metricas_agregadas_y_variabilidad():
    from mora.evaluation.checks import ResultadoCaso
    base = dict(variante="gemini", origen="sintetico", severidad="alta", limitrofe=False, routing_ok=True,
                latencia_activa_ms=100.0, costo_usd=0.001, tools_usadas=["a"], tools_requeridas=["a"])
    rs = [ResultadoCaso(caso_id="c1", repeticion=i, exito=i != 2, **base) for i in (1, 2, 3)]
    m = agregar(rs)
    assert m["task_success"] == round(2 / 3, 3) and m["casos_inestables"] == {"c1": "2/3"}
    assert m["costo_usd"]["por_tarea_exitosa"] == round(0.003 / 2, 6)


def test_gate_candidato_llm_que_cae_a_reglas_no_es_evaluable():
    g = decidir(_metricas_ok(tasa_fallback_llm=0.5), UMBRALES, "gemini")
    assert g.decision == "no_evaluable" and "modo local" in g.motivos[0]
    assert decidir(_metricas_ok(tasa_fallback_llm=0.5), UMBRALES, "local").decision == "apto"
