"""Adaptador ARCA (WSAA + WSFEv1) con respuestas SOAP simuladas: sin red ni credenciales reales."""
import base64
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs7
from cryptography.x509.oid import NameOID

from mora.integrations.arca import ArcaFacturacion, ConfigArca
from mora.integrations.arca.wsaa import ErrorCredenciales
from mora.integrations.facturacion import FacturacionError, FacturacionRechazada
from mora.tools.administrativo import EmitirFacturaArgs, emitir_factura

from .conftest import aprobar, conversar

CUIT = "20123456786"
DATOS = {"tipo_cbte": 11, "punto_venta": 1, "doc_tipo": 80, "doc_nro": "30712345671",
         "condicion_iva_receptor": 1, "fecha_cbte": "2026-11-02", "importe": 1340000.0}
SOAP = ('<?xml version="1.0" encoding="utf-8"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
        '<soap:Body>{}</soap:Body></soap:Envelope>')


def _credenciales(tmp_path, otra_clave=False):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "morahomo"),
                        x509.NameAttribute(NameOID.SERIAL_NUMBER, f"CUIT {CUIT}")])
    ahora = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre).public_key(key.public_key())
            .serial_number(1).not_valid_before(ahora - timedelta(days=1)).not_valid_after(ahora + timedelta(days=30))
            .sign(key, hashes.SHA256()))
    if otra_clave:
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    c, k = tmp_path / "homo.crt", tmp_path / "homo.key"
    c.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    k.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()))
    return c, k


class ARCAFalso:
    """Simula WSAA y WSFEv1: numeración, comprobantes emitidos y fallas a pedido."""

    def __init__(self):
        self.emitidos: dict[int, dict] = {}
        self.llamadas: list[str] = []
        self.logins = 0
        self.cae_modo = "ok"          # ok | timeout_tras_emitir | timeout_antes | rechaza
        self.token_vencido_una_vez = False
        self.cms_recibido = b""

    def __call__(self, req: httpx.Request) -> httpx.Response:
        cuerpo = req.content.decode()
        if "LoginCms" in str(req.url):
            self.logins += 1
            self.cms_recibido = base64.b64decode(cuerpo.split("<wsaa:in0>")[1].split("</wsaa:in0>")[0])
            vence = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat()
            ta = (f"<loginTicketResponse><header><expirationTime>{vence}</expirationTime></header>"
                  f"<credentials><token>TOK{self.logins}</token><sign>SIG{self.logins}</sign></credentials>"
                  "</loginTicketResponse>").replace("<", "&lt;").replace(">", "&gt;")
            return httpx.Response(200, text=SOAP.format(f"<loginCmsResponse><loginCmsReturn>{ta}</loginCmsReturn></loginCmsResponse>"))
        metodo = req.headers["SOAPAction"].strip('"').rsplit("/", 1)[-1]
        self.llamadas.append(metodo)
        if metodo == "FEDummy":
            return self._ok(metodo, "<AppServer>OK</AppServer><DbServer>OK</DbServer><AuthServer>OK</AuthServer>")
        if self.token_vencido_una_vez and metodo != "FEDummy":
            self.token_vencido_una_vez = False
            return self._ok(metodo, "<Errors><Err><Code>600</Code><Msg>ValidacionDeToken: token vencido</Msg></Err></Errors>")
        if metodo == "FECompUltimoAutorizado":
            return self._ok(metodo, f"<PtoVta>1</PtoVta><CbteTipo>11</CbteTipo><CbteNro>{max(self.emitidos, default=0)}</CbteNro>")
        if metodo == "FECAESolicitar":
            if self.cae_modo == "timeout_antes":
                raise httpx.ReadTimeout("timeout", request=req)
            if self.cae_modo == "rechaza":
                return self._ok(metodo, "<FeCabResp><Resultado>R</Resultado></FeCabResp><FeDetResp><FECAEDetResponse>"
                                        "<Resultado>R</Resultado><Observaciones><Obs><Code>10015</Code>"
                                        "<Msg>DocNro invalido</Msg></Obs></Observaciones></FECAEDetResponse></FeDetResp>")
            tag = lambda t: cuerpo.split(f"<ar:{t}>")[1].split(f"</ar:{t}>")[0]  # noqa: E731
            n = int(tag("CbteDesde"))
            self.emitidos[n] = {"DocTipo": tag("DocTipo"), "DocNro": tag("DocNro"), "CbteFch": tag("CbteFch"),
                                "ImpTotal": tag("ImpTotal"), "Cond": tag("CondicionIVAReceptorId")}
            if self.cae_modo == "timeout_tras_emitir":
                self.cae_modo = "ok"
                raise httpx.ReadTimeout("timeout", request=req)
            return self._ok(metodo, "<FeCabResp><Resultado>A</Resultado></FeCabResp><FeDetResp><FECAEDetResponse>"
                                    f"<Resultado>A</Resultado><CAE>7{n:013d}</CAE><CAEFchVto>20261112</CAEFchVto>"
                                    "</FECAEDetResponse></FeDetResp>")
        if metodo == "FECompConsultar":
            n = int(cuerpo.split("<ar:CbteNro>")[1].split("<")[0])
            e = self.emitidos.get(n)
            if not e:
                return self._ok(metodo, "<Errors><Err><Code>602</Code><Msg>No existen datos</Msg></Err></Errors>")
            return self._ok(metodo, f"<ResultGet><Concepto>2</Concepto><DocTipo>{e['DocTipo']}</DocTipo>"
                                    f"<DocNro>{e['DocNro']}</DocNro><CbteDesde>{n}</CbteDesde><CbteFch>{e['CbteFch']}</CbteFch>"
                                    f"<ImpTotal>{e['ImpTotal']}</ImpTotal><CodAutorizacion>7{n:013d}</CodAutorizacion>"
                                    f"<FchVto>20261112</FchVto><PtoVta>1</PtoVta><CbteTipo>11</CbteTipo>"
                                    f"<CondicionIVAReceptorId>{e['Cond']}</CondicionIVAReceptorId></ResultGet>")
        return httpx.Response(500, text="metodo desconocido")

    @staticmethod
    def _ok(metodo, interior):
        return httpx.Response(200, text=SOAP.format(
            f'<{metodo}Response xmlns="http://ar.gov.afip.dif.FEV1/"><{metodo}Result>{interior}</{metodo}Result></{metodo}Response>'))


@pytest.fixture
def arca(tmp_path, deps):
    falso = ARCAFalso()
    c, k = _credenciales(tmp_path)
    prov = ArcaFacturacion(deps.db, ConfigArca(cuit=CUIT, cert=c, key=k, cache_ta=tmp_path / "ta.json"),
                           transport=httpx.MockTransport(falso))
    deps.facturacion = prov
    return falso, prov


def _reserva(deps, clave="k1"):
    deps.db.insert("comprobantes_fiscales", {"idempotency_key": clave, "proveedor": "arca-homologacion",
                                             "estado": "incierto", "numero": None, "cae": None, "error": None,
                                             "actualizado": "x"})


def test_emite_con_los_datos_aprobados_y_firma_el_ticket(arca, deps):
    falso, prov = arca
    _reserva(deps)
    comp = prov.emitir(datos=DATOS, concepto="Saldo", idempotency_key="k1")
    assert comp.numero == "C-0001-00000001" and comp.cae == "70000000000001" and comp.cae_vto == "20261112"
    assert falso.emitidos[1] == {"DocTipo": "80", "DocNro": "30712345671", "CbteFch": "20261102",
                                 "ImpTotal": "1340000.00", "Cond": "1"}
    certs = pkcs7.load_der_pkcs7_certificates(falso.cms_recibido)  # CMS válido, con el certificado adentro
    assert certs[0].subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value == "morahomo"
    # el número quedó reservado antes de pedir el CAE
    assert deps.db.one("SELECT numero FROM comprobantes_fiscales WHERE idempotency_key='k1'")["numero"] == comp.numero


def test_ticket_en_cache_y_renovacion_si_vence(arca, deps, tmp_path):
    falso, prov = arca
    _reserva(deps)
    prov.emitir(datos=DATOS, concepto="x", idempotency_key="k1")
    falso.token_vencido_una_vez = True
    _reserva(deps, "k2")
    prov.emitir(datos=DATOS, concepto="x", idempotency_key="k2")
    assert falso.logins == 2 and len(falso.emitidos) == 2
    assert "TOK2" in (tmp_path / "ta.json").read_text()  # la caché guarda el ticket renovado


def test_rechazo_de_arca_es_definitivo(arca, deps):
    falso, prov = arca
    falso.cae_modo = "rechaza"
    _reserva(deps)
    with pytest.raises(FacturacionRechazada, match="10015"):
        prov.emitir(datos=DATOS, concepto="x", idempotency_key="k1")


def test_timeout_es_incierto_y_consultar_recupera_sin_duplicar(arca, deps):
    falso, prov = arca
    falso.cae_modo = "timeout_tras_emitir"
    _reserva(deps)
    with pytest.raises(FacturacionError) as e:
        prov.emitir(datos=DATOS, concepto="x", idempotency_key="k1")
    assert not isinstance(e.value, FacturacionRechazada)
    comp = prov.consultar("k1")
    assert comp.recuperado and comp.numero == "C-0001-00000001"
    assert comp.datos == DATOS  # lo que ARCA registró, para compararlo con lo aprobado
    assert len(falso.emitidos) == 1


def test_timeout_sin_emitir_consultar_devuelve_none(arca, deps):
    falso, prov = arca
    falso.cae_modo = "timeout_antes"
    _reserva(deps)
    with pytest.raises(FacturacionError):
        prov.emitir(datos=DATOS, concepto="x", idempotency_key="k1")
    assert prov.consultar("k1") is None and falso.emitidos == {}


def test_tool_reintento_tras_timeout_no_duplica(arca, deps, svc):
    """Recorrido completo: aprobar, timeout después de emitir, volver a pedir: 1 sola factura en ARCA."""
    falso, _ = arca
    falso.cae_modo = "timeout_tras_emitir"
    th, v = conversar(svc, "Facturale el saldo a Martín Gómez")
    v = aprobar(svc, th, v)
    assert v["resultado_ejecucion"][0]["estado"] == "fallida"
    th2, v2 = conversar(svc, "Facturale el saldo a Martín Gómez")
    v2 = aprobar(svc, th2, v2)
    assert v2["resultado_ejecucion"][0]["estado"] == "ejecutada"
    assert len(falso.emitidos) == 1
    assert "FECompConsultar" in falso.llamadas
    f = deps.db.query("SELECT * FROM facturas WHERE proveedor='arca-homologacion'")
    assert len(f) == 1 and f[0]["numero"] == "C-0001-00000001"


def test_datos_distintos_en_arca_no_se_adoptan(arca, deps, monkeypatch):
    falso, _ = arca
    falso.emitidos[1] = {"DocTipo": "80", "DocNro": "99999999999", "CbteFch": "20261102",
                         "ImpTotal": "1340000.00", "Cond": "1"}
    clave = "cli|cob|1340000.00"
    deps.db.insert("comprobantes_fiscales", {"idempotency_key": clave, "proveedor": "arca-homologacion",
                                             "estado": "incierto", "numero": "C-0001-00000001", "cae": None,
                                             "error": None, "actualizado": "x"})
    a = EmitirFacturaArgs(cliente_id="CLI-02", concepto="Saldo", monto=1340000, datos_fiscales=DATOS)
    monkeypatch.setattr("mora.tools.administrativo.clave_fiscal", lambda ctx, a: clave)
    with pytest.raises(RuntimeError, match="datos distintos"):
        emitir_factura(deps.tool_ctx, a)
    assert len(falso.emitidos) == 1


def test_credenciales_invalidas_fallan_al_arrancar(tmp_path, deps):
    c, k = _credenciales(tmp_path, otra_clave=True)
    with pytest.raises(ErrorCredenciales, match="no corresponde"):
        ArcaFacturacion(deps.db, ConfigArca(cuit=CUIT, cert=c, key=k), transport=httpx.MockTransport(ARCAFalso()))
    with pytest.raises(ErrorCredenciales, match="no encuentro"):
        ArcaFacturacion(deps.db, ConfigArca(cuit=CUIT, cert=tmp_path / "x.crt", key=k))
    with pytest.raises(ErrorCredenciales, match="11 dígitos"):
        ArcaFacturacion(deps.db, ConfigArca(cuit="20-1", cert=c, key=k))


def test_chequear_no_emite(arca):
    falso, prov = arca
    r = prov.chequear()
    assert r["servidores"]["AppServer"] == "OK" and r["ultimo_comprobante_c"] == 0
    assert "FECAESolicitar" not in falso.llamadas


def test_eval_usa_siempre_el_simulador(monkeypatch):
    from mora.config import load_settings
    monkeypatch.setenv("MORA_FACTURACION", "arca")
    assert load_settings().facturacion == "arca"
    import inspect

    from mora.evaluation import runner
    assert 'facturacion="mock"' in inspect.getsource(runner.ejecutar_caso)
