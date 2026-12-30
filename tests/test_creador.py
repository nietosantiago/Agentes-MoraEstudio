"""Agente creador de contenido: escribe la pieza, la guarda solo con aprobación y no publica nada."""
import pytest

from mora.agents.router import rutear_por_reglas
from mora.contracts import Operacion
from mora.tools import PolicyError

from .conftest import aprobar, conversar


def _pieza(v):
    ops = v["pendiente"]["accion"]["operaciones"]
    return next(o for o in ops if o["tool"] == "guardar_pieza")


@pytest.mark.parametrize("texto,esperado", [
    ("Escribime el guion de un reel sobre cómo elegir la luz cálida", "creador"),
    ("Redactame los textos del carrusel de las oficinas Ríos, slide por slide", "creador"),
    ("Armame el calendario de posts de diciembre", "contenidos"),
    ("Necesito un reel con tips de iluminación para el viernes", "contenidos"),
])
def test_frontera_escribir_vs_planificar(texto, esperado):
    d = rutear_por_reglas(texto)
    assert d.agente == esperado and d.confianza >= 0.6


def test_escribe_la_pieza_completa_y_la_guarda_al_aprobar(svc, deps):
    th, v = conversar(svc, "Escribime los textos del carrusel de las oficinas Ríos")
    assert v["estado"] == "esperando_aprobacion" and v["delegacion"] == ["creador"]
    a = _pieza(v)["args"]
    assert a["formato"] == "carrusel" and a["obra_id"] == "OBR-03" and len(a["guion"]) >= 4
    assert a["brief_visual"] and a["variante"] and "escribime" in a["texto"].lower()  # cierra con próximo paso
    assert not deps.db.query("SELECT * FROM piezas")                 # proponer no guarda nada
    v2 = aprobar(svc, th, v)
    assert v2["estado"] == "ejecutado"
    p = deps.db.one("SELECT * FROM piezas")
    assert p["estado"] == "aprobada" and p["obra_id"] == "OBR-03"
    assert not deps.db.query("SELECT * FROM posts WHERE pieza_id IS NOT NULL")  # guardar no publica ni programa


def test_reel_trae_guion_por_escenas(svc):
    _, v = conversar(svc, "Escribime el guion de un reel sobre cómo elegir la luz cálida")
    a = _pieza(v)["args"]
    assert a["formato"] == "reel" and a["tema"] == "cómo elegir la luz cálida"
    assert a["guion"][0]["indicacion"].startswith("0-3 s")


def test_la_edicion_de_la_disenadora_queda_en_la_pieza(svc, deps):
    th, v = conversar(svc, "Escribime el guion de un reel sobre cómo elegir la luz cálida")
    nuevo = "Luz cálida sin errores: te cuento los tres pasos que uso siempre. Escribime si querés ayuda con tu casa."
    v2 = svc.decidir(th, {"decision": "modificado", "accion_hash": v["pendiente"]["accion_hash"],
                          "cambios": {"0": {"texto": nuevo}}})
    assert _pieza(v2)["args"]["texto"] == nuevo and v2["pendiente"]["accion"]["version"] == 2
    aprobar(svc, th, v2)
    assert deps.db.one("SELECT texto FROM piezas")["texto"] == nuevo


def test_escribir_y_programar_usa_la_misma_pieza(svc, deps):
    th, v = conversar(svc, "Escribime un carrusel de la casa Gómez y programalo en el calendario del viernes")
    ops = v["pendiente"]["accion"]["operaciones"]
    assert [o["tool"] for o in ops] == ["guardar_pieza", "programar_posts"]
    post, pieza = ops[1]["args"]["posts"], ops[0]["args"]
    assert len(post) == 1 and post[0]["texto"] == pieza["texto"] and post[0]["formato"] == "carrusel"
    aprobar(svc, th, v)
    p = deps.db.one("SELECT id, estado FROM piezas")
    assert p["estado"] == "programada"
    assert deps.db.one("SELECT pieza_id FROM posts WHERE pieza_id IS NOT NULL")["pieza_id"] == p["id"]


def test_permisos_del_creador(deps):
    pieza = {"formato": "foto", "pilar": "tips", "tema": "luz", "titulo": "Foto luz",
             "texto": "Un texto de prueba suficientemente largo para la pieza del estudio.",
             "brief_visual": "Foto con luz natural lateral."}
    deps.policy.validar_operacion("creador", Operacion(tool="guardar_pieza", args=pieza, descripcion="x"))
    with pytest.raises(PolicyError):  # programar es de contenidos, no del creador
        deps.policy.validar_operacion("creador", Operacion(tool="programar_posts", descripcion="x", args={"posts": []}))
    with pytest.raises(PolicyError):  # y guardar la pieza no es de contenidos
        deps.policy.validar_operacion("contenidos", Operacion(tool="guardar_pieza", args=pieza, descripcion="x"))
    with pytest.raises(PolicyError):  # sin aprobación no se ejecuta: el agente no puede llamarla directo
        deps.policy.call("creador", "guardar_pieza", deps.tool_ctx, pieza)


def test_no_muestra_obras_sin_permiso(deps):
    spec = deps.policy.registry["guardar_pieza"]
    args = {"formato": "foto", "pilar": "proyectos", "tema": "living", "titulo": "Living Gálvez",
            "texto": "Un texto de prueba suficientemente largo para la pieza del estudio.",
            "brief_visual": "Foto amplia del living con luz natural.", "obra_id": "OBR-01"}
    with pytest.raises(ValueError, match="permiso"):
        spec.precondicion(deps.tool_ctx, spec.validar(args))


def test_migracion_agrega_columna_en_base_existente(deps):
    deps.db.execute("DROP TABLE posts")
    deps.db.execute("CREATE TABLE posts (id TEXT PRIMARY KEY, fecha TEXT, red TEXT, formato TEXT, pilar TEXT, "
                    "texto TEXT, hashtags TEXT, brief_visual TEXT, obra_id TEXT, estado TEXT)")
    deps.db.init_schema()
    assert "pieza_id" in deps.db._columnas("posts")


def test_consulta_la_biblioteca_sin_proponer(svc):
    th, v = conversar(svc, "Escribime el guion de un reel sobre cómo elegir la luz cálida")
    aprobar(svc, th, v)
    _, v2 = conversar(svc, "¿Qué piezas tengo guardadas en la biblioteca?")
    assert v2["pendiente"] is None and "luz cálida" in v2["mensajes"][-1]["texto"]
