"""Alta de clientes y obras desde la consola: validación y uso inmediato por los agentes."""
from fastapi.testclient import TestClient

from mora.api import create_app
from mora.datos import cuit_valido

from .conftest import conversar


def test_cuit_valido():
    assert cuit_valido("30-71222333-9") and not cuit_valido("20-28333444-5") and not cuit_valido("123")


def test_alta_de_cliente_y_obra(svc):
    c = TestClient(create_app(svc))
    r = c.post("/api/clientes", json={"nombre": "Lucía Ferreyra", "email": "lucia@example.com",
                                      "canal_preferido": "email", "ciudad": "Paraná"})
    assert r.status_code == 201 and r.json()["id"] == "CLI-04" and r.json()["cuit"] == ""
    r = c.post("/api/obras", json={"cliente_id": "CLI-04", "nombre": "Dormitorio principal", "etapa": "diseno",
                                   "inicio": "2026-12-01", "entrega_prevista": "2027-02-15"})
    assert r.status_code == 201 and r.json()["id"].startswith("OBR-")
    assert any(o["cliente"] == "Lucía Ferreyra" for o in c.get("/api/obras").json())
    assert any(x["id"] == "CLI-04" for x in c.get("/api/clientes").json())


def test_validaciones(svc):
    c = TestClient(create_app(svc))
    casos = [
        ({"nombre": "X Y", "email": "no-es-mail"}, 422),
        ({"nombre": "X Y", "email": "x@y.com", "cuit": "20-28333444-5"}, 422),            # dígito verificador
        ({"nombre": "X Y", "email": "x@y.com", "condicion_iva": "monotributo"}, 422),      # falta CUIT
        ({"nombre": "X Y", "canal_preferido": "whatsapp"}, 422),                           # falta teléfono
        ({"nombre": "Martín Gómez", "email": "m@g.com"}, 409),                             # duplicado
        ({"nombre": "Otro", "email": "o@g.com", "cuit": "30-71222333-9",
          "condicion_iva": "responsable_inscripto"}, 409),                                 # CUIT repetido
    ]
    for body, esperado in casos:
        assert c.post("/api/clientes", json=body).status_code == esperado, body
    assert c.post("/api/obras", json={"cliente_id": "CLI-99", "nombre": "Obra"}).status_code == 409
    assert c.post("/api/obras", json={"cliente_id": "CLI-01", "nombre": "Obra", "inicio": "2026-12-10",
                                      "entrega_prevista": "2026-12-01"}).status_code == 422


def test_cliente_nuevo_se_puede_facturar(svc):
    c = TestClient(create_app(svc))
    c.post("/api/clientes", json={"nombre": "Lucía Ferreyra", "email": "lucia@example.com", "cuit": "27-30111222-5",
                                  "condicion_iva": "monotributo"})
    _, v = conversar(svc, "Facturale $50.000 a Lucía Ferreyra por una asesoría")
    df = v["pendiente"]["accion"]["operaciones"][0]["args"]["datos_fiscales"]
    assert df["doc_tipo"] == 80 and df["doc_nro"] == "27301112225" and df["condicion_iva_receptor"] == 6
