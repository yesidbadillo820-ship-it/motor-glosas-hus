"""Lo que salió en la prueba y error de «Validadores» (11-11-2026): las rutas.

  POST /validador-rips/revisar            (nueva: la pestaña «RIPS»)
  POST /pre-auditoria/evaluar             (la puerta del sistema de facturación)
  GET  /pre-auditoria/resumen
  POST /validador-adres/validar · GET /estado · GET /excel
  POST /validador-adres/autorizaciones

Yesid, 11-11-2026: «dale, arregle los diez y siga con Consultar». Todo con
archivos ficticios y una base en memoria.
"""

from __future__ import annotations

import glob
import io
import json
import os
import tempfile
import zipfile

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import deps
from app.core.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models.db import PreAuditoriaEventoRecord, UsuarioRecord
from app.services import validador_adres_service as vas
from app.services import validador_rips as vr
from tests.test_services import test_lo_que_salio_en_la_prueba_de_validadores as _base

rips = _base.rips
usuario = _base.usuario
consulta = _base.consulta
N1, N2 = _base.N1, _base.N2

CUV = {"ResultState": True, "NumFactura": "HUS970022", "CodigoUnicoValidacion": "a" * 96}


def _json(datos) -> bytes:
    return json.dumps(datos, ensure_ascii=False).encode("utf-8")


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


@pytest.fixture
def entrar(db, monkeypatch):
    """Devuelve una función: `entrar("AUDITOR")` da un cliente con ese rol.

    Se cambia quién es el usuario, no la comprobación del rol: así cada ruta
    decide de verdad si lo deja pasar.
    """
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    get_settings.cache_clear()
    app.dependency_overrides[get_db] = lambda: db

    def _como(rol: str, correo: str = "") -> TestClient:
        persona = UsuarioRecord(
            id=7, email=correo or f"{rol.lower()}@hus.gov.co", rol=rol, activo=1, nombre="De prueba"
        )
        app.dependency_overrides[deps.get_usuario_actual] = lambda: persona
        # /pre-auditoria/evaluar no usa Depends para la persona: la busca ella.
        monkeypatch.setattr(deps, "get_usuario_actual", lambda token=None, db=None: persona)
        return TestClient(app)

    try:
        yield _como
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


@pytest.fixture
def trabajos(tmp_path, monkeypatch):
    monkeypatch.setattr(vas, "DIR_TRABAJOS", tmp_path / "trabajos")
    vas.DIR_TRABAJOS.mkdir()
    monkeypatch.setattr(vas, "_trabajos", {})
    return vas.DIR_TRABAJOS


def _revisar(cliente, datos, nombre="RIPS.json"):
    cuerpo = datos if isinstance(datos, bytes) else _json(datos)
    return cliente.post(
        "/validador-rips/revisar", files={"archivo": (nombre, cuerpo, "application/json")}
    )


# ═══════════════════════════════════════════════════════════════════════
#  La ruta nueva de la pestaña «RIPS»
# ═══════════════════════════════════════════════════════════════════════
class TestRevisarUnRips:
    def test_sin_sesion_no_se_pasa(self):
        r = TestClient(app).post(
            "/validador-rips/revisar", files={"archivo": ("r.json", b"{}", "application/json")}
        )
        assert r.status_code in (401, 403)

    def test_el_gestor_recibe_la_revision_completa(self, entrar, db):
        r = _revisar(entrar("AUDITOR", "gestor@hus.gov.co"), rips(), "RIPS_HUS970001.json")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["archivo"] == "RIPS_HUS970001.json"
        assert (
            d["veredicto"] == "SIN_REPAROS"
            and d["titulo"] == "Sin reparos en lo que se pudo revisar"
        )
        assert (d["factura"], d["usuarios"], d["servicios"], d["valor"]) == (
            "HUS970001",
            1,
            1,
            68000.0,
        )
        assert set(d) >= {
            "estructura",
            "coherencia",
            "cuenta",
            "revisado",
            "no_revisado",
            "con_ia",
            "evento_id",
        }
        assert d["con_ia"] is False
        # Queda anotado con el correo: es lo que la cuenta aparte.
        assert db.get(PreAuditoriaEventoRecord, d["evento_id"]).actor == "gestor@hus.gov.co"

    @pytest.mark.parametrize("rol", ["SUPER_ADMIN", "COORDINADOR", "AUDITOR"])
    def test_los_tres_roles_de_trabajo_pasan(self, entrar, rol):
        assert _revisar(entrar(rol), rips()).status_code == 200

    def test_el_de_solo_consulta_no_revisa_ni_anota(self, entrar, db):
        """Punto 8 y punto 3: antes revisaba, y quedaba anotado en el libro."""
        r = _revisar(entrar("VIEWER"), rips())
        assert r.status_code == 403
        assert db.query(PreAuditoriaEventoRecord).count() == 0

    def test_el_de_la_estructura_mala_ya_no_sale_bien(self, entrar):
        d = _revisar(entrar("AUDITOR"), _base.con_la_estructura_mala()).json()
        assert d["veredicto"] == "CON_ERRORES" and d["estructura_errores"] == 9
        assert d["estructura"][0] == {
            "nivel": "ERROR",
            "donde": "numNota",
            "que": (
                "Viene un número de nota ('NC-55') pero 'tipoNota' está vacío. "
                "En una factura de venta los dos campos van en null."
            ),
            "como": 'Dejar "tipoNota": null y "numNota": null.',
        }

    @pytest.mark.parametrize(
        "cuerpo, nombre, frase",
        [
            (_json(CUV), "CUV_HUS970022.json", "«CUV_HUS970022.json» no es el RIPS: parece el CUV"),
            (b"no soy json", "x.json", "«x.json» no es un JSON, o está dañado"),
            (b"[]", "lista.json", "«lista.json» no tiene la forma de un RIPS."),
            (_json({"hola": 1}), "otro.json", "le falta la lista de usuarios"),
            (
                _json(rips(factura="")),
                "r.json",
                "Al RIPS le falta el número de la factura (numFactura).",
            ),
            (_json(rips(usuarios=[])), "r.json", "El RIPS no trae ningún usuario."),
            (b"", "vacio.json", "«vacio.json» está vacío."),
        ],
    )
    def test_lo_que_no_es_un_rips_se_rechaza_en_claro(self, entrar, db, cuerpo, nombre, frase):
        """Punto 9: «el cuerpo no trae `usuarios` (RIPS) ni `items`/`factura`.
        Revise que el HIS esté enviando el RIPS completo» ya no sale."""
        r = _revisar(entrar("AUDITOR"), cuerpo, nombre)
        assert r.status_code == 422
        detalle = r.json()["detail"]
        assert frase in detalle
        for tecnico in ("HIS", "`", "pydantic", "{'type'", "Revise «un dato»"):
            assert tecnico not in detalle, tecnico
        assert db.query(PreAuditoriaEventoRecord).count() == 0

    def test_el_que_pasa_del_tope_contesta_en_pocas_letras(self, entrar):
        muchas = [{"codConsulta": "890201", "vrServicio": 1}] * (vr.MAX_POR_FAMILIA + 1)
        r = _revisar(entrar("AUDITOR"), rips(usuarios=[usuario(servicios={"consultas": muchas})]))
        assert r.status_code == 422
        assert "20.001 consultas" in r.json()["detail"]
        assert len(r.content) < 400  # antes: 13 MB

    def test_el_archivo_que_pasa_del_peso_no_entra(self, entrar, monkeypatch):
        monkeypatch.setattr(vr, "MAX_MB", 1)
        r = _revisar(entrar("AUDITOR"), b" " * (1024 * 1024 + 10) + _json(rips()))
        assert r.status_code == 413
        assert r.json()["detail"] == "El archivo pasa de 1 MB: no parece el RIPS de una factura."

    def test_el_nombre_del_archivo_no_trae_carpetas(self, entrar):
        d = _revisar(entrar("AUDITOR"), rips(), "C:\\Users\\cartera\\RIPS.json").json()
        assert d["archivo"] == "RIPS.json"


# ═══════════════════════════════════════════════════════════════════════
#  La puerta del sistema de facturación
# ═══════════════════════════════════════════════════════════════════════
class TestLaPuertaDeSiempre:
    def test_una_persona_de_solo_consulta_ya_no_anota_por_aqui(self, entrar, db):
        r = entrar("VIEWER").post(
            "/pre-auditoria/evaluar", json=rips(), headers={"Authorization": "Bearer x"}
        )
        assert r.status_code == 403
        assert db.query(PreAuditoriaEventoRecord).count() == 0

    def test_el_gestor_si(self, entrar, db):
        r = entrar("AUDITOR", "gestor@hus.gov.co").post(
            "/pre-auditoria/evaluar", json=rips(), headers={"Authorization": "Bearer x"}
        )
        assert r.status_code == 200
        assert db.query(PreAuditoriaEventoRecord).one().actor == "gestor@hus.gov.co"

    def test_el_error_del_rips_grande_ya_no_devuelve_el_archivo(self, entrar):
        """Medido el 11-11: la respuesta de error pesaba 13 MB."""
        muchas = [{"codConsulta": "890201", "vrServicio": 1}] * (vr.MAX_POR_FAMILIA + 1)
        r = entrar("AUDITOR").post(
            "/pre-auditoria/evaluar",
            json=rips(usuarios=[usuario(servicios={"consultas": muchas})]),
            headers={"Authorization": "Bearer x"},
        )
        assert r.status_code == 422
        assert len(r.content) < 1000
        assert (
            "'input'" not in r.json()["detail"] and "errors.pydantic.dev" not in r.json()["detail"]
        )

    def test_el_resumen_trae_lo_de_a_mano_aparte(self, entrar, db):
        cliente = entrar("AUDITOR", "gestor@hus.gov.co")
        mal = rips(
            "HUS970002",
            [usuario(sexo="M", servicios={"procedimientos": [_base.procedimiento(1, "881401")]})],
        )
        assert _revisar(cliente, mal).json()["cuenta"]["status"] == "BLOQUEO"
        assert _revisar(cliente, rips("HUS970002")).json()["cuenta"]["status"] == "APROBADO"
        r = cliente.get("/pre-auditoria/resumen").json()
        assert (r["evaluaciones"], r["dinero_salvado"], r["riesgo_sin_resolver"]) == (0, 0, 0)
        assert r["a_mano"] == {"evaluaciones": 2, "por_estado": {"BLOQUEO": 1, "APROBADO": 1}}


# ═══════════════════════════════════════════════════════════════════════
#  El validador del ADRES
# ═══════════════════════════════════════════════════════════════════════
def _furips(facturas) -> list[tuple]:
    vf = vas._motor()
    f1 = "\n".join(_base._linea_f1(vf, f) for f in facturas) + "\n"
    f2 = "\n".join(_base._linea_f2(vf, f) for f in facturas) + "\n"
    return [
        ("archivos", (N1, f1.encode("latin-1"), "text/plain")),
        ("archivos", (N2, f2.encode("latin-1"), "text/plain")),
    ]


class TestValidarElAdres:
    def test_de_punta_a_punta_el_excel_ya_esta_al_terminar(self, entrar, trabajos):
        cliente = entrar("AUDITOR", "gestor@hus.gov.co")
        r = cliente.post("/validador-adres/validar", files=_furips(["HUS980001", "HUS980002"]))
        assert r.status_code == 200, r.text
        d = r.json()
        assert (d["archivos"], d["descartados"]) == (2, [])
        # El TestClient corre la tarea de fondo antes de devolver.
        e = cliente.get(f"/validador-adres/estado/{d['trabajo_id']}").json()
        assert (e["estado"], e["facturas"], e["mensaje"]) == ("LISTO", 2, "Validación completada.")
        assert vas.ruta_informe(d["trabajo_id"]).exists()
        x = cliente.get(f"/validador-adres/excel/{d['trabajo_id']}")
        assert x.status_code == 200
        assert "INFORME_VALIDACION_FURIPS_" in x.headers["content-disposition"]
        assert load_workbook(io.BytesIO(x.content))["RESUMEN"].max_row == 3
        assert vas.estado(d["trabajo_id"])["quien"] == "gestor@hus.gov.co"

    def test_el_furips_vacio_termina_en_error_y_no_ofrece_excel(self, entrar, trabajos):
        """Punto 5: «Listo · 0 facturas» y, al bajar, «El motor tuvo un problema»."""
        cliente = entrar("AUDITOR")
        vacios = [("archivos", (N1, b"", "text/plain")), ("archivos", (N2, b"\n\n", "text/plain"))]
        tid = cliente.post("/validador-adres/validar", files=vacios).json()["trabajo_id"]
        e = cliente.get(f"/validador-adres/estado/{tid}").json()
        assert e["estado"] == "ERROR" and e["facturas"] == 0
        assert e["mensaje"] == vas.MENSAJE_FURIPS_VACIO
        x = cliente.get(f"/validador-adres/excel/{tid}")
        assert x.status_code == 409  # ya no un 500

    def test_dice_que_archivos_no_tuvo_en_cuenta(self, entrar, trabajos):
        """Menor del punto 10: un Excel junto a los buenos se descartaba sin avisar."""
        cliente = entrar("AUDITOR")
        archivos = [
            ("archivos", ("datos.xlsx", b"PK ficticio", "application/octet-stream"))
        ] + _furips(["HUS980001"])
        d = cliente.post("/validador-adres/validar", files=archivos).json()
        assert (d["archivos"], d["descartados"]) == (2, ["datos.xlsx"])

    def test_si_nada_sirve_no_queda_ni_el_trabajo_ni_su_carpeta(self, entrar, trabajos):
        r = entrar("AUDITOR").post(
            "/validador-adres/validar",
            files=[("archivos", ("datos.xlsx", b"PK", "application/octet-stream"))],
        )
        assert r.status_code == 400 and "Ninguno de los archivos sirve" in r.json()["detail"]
        assert vas._trabajos == {} and list(trabajos.iterdir()) == []

    def test_si_un_archivo_pasa_del_tope_tampoco_queda_nada(self, entrar, trabajos, monkeypatch):
        monkeypatch.setattr(vas, "MAX_MB_ARCHIVO", 1)
        archivos = _furips(["HUS980001"]) + [
            ("archivos", ("grande.pdf", b"x" * (1024 * 1024 + 5), "application/pdf"))
        ]
        r = entrar("AUDITOR").post("/validador-adres/validar", files=archivos)
        assert r.status_code == 413 and "«grande.pdf» supera los 1 MB" in r.json()["detail"]
        assert vas._trabajos == {} and list(trabajos.iterdir()) == []

    def test_la_que_ya_no_esta_dice_que_hacer(self, entrar, trabajos):
        cliente = entrar("AUDITOR")
        for ruta in ("/validador-adres/estado/noexiste", "/validador-adres/excel/noexiste"):
            r = cliente.get(ruta)
            assert r.status_code == 404
            assert r.json()["detail"] == (
                "Esa validación ya no está disponible. Vuelva a subir los archivos y valide otra vez."
            )

    def test_el_de_solo_consulta_no_valida(self, entrar, trabajos):
        r = entrar("VIEWER").post("/validador-adres/validar", files=_furips(["HUS980001"]))
        assert r.status_code == 403 and vas._trabajos == {}


# ═══════════════════════════════════════════════════════════════════════
#  Las autorizaciones
# ═══════════════════════════════════════════════════════════════════════
class TestBuscarAutorizaciones:
    @pytest.fixture(autouse=True)
    def sin_basura(self):
        patron = os.path.join(tempfile.gettempdir(), "autoriz_rips_*")
        antes = set(glob.glob(patron))
        yield
        assert set(glob.glob(patron)) - antes == set(), "quedó una carpeta temporal sin borrar"

    def _buscar(self, cliente, archivos: dict):
        return cliente.post(
            "/validador-adres/autorizaciones",
            files=[
                ("archivos", (n, d if isinstance(d, bytes) else _json(d), "application/json"))
                for n, d in archivos.items()
            ],
        )

    def test_solo_el_cuv_no_baja_nada_y_se_dice_que_es(self, entrar):
        """Punto 6: bajaba un Excel con «todos los servicios traen su
        autorización» y la pantalla, en verde, «Informe descargado»."""
        r = self._buscar(entrar("AUDITOR"), {"CUV_HUS970022.json": CUV})
        assert r.status_code == 400
        assert r.json()["detail"] == (
            "«CUV_HUS970022.json» no es un RIPS: parece el CUV (la respuesta del Ministerio). "
            "Escoja el JSON del RIPS."
        )

    def test_con_rips_y_cuv_baja_y_cuenta_cada_cosa(self, entrar):
        r = self._buscar(
            entrar("AUDITOR"), {"RIPS_HUS970021.json": rips("HUS970021"), "CUV.json": CUV}
        )
        assert r.status_code == 200
        assert (r.headers["x-rips-leidos"], r.headers["x-rips-no-leidos"]) == ("1", "1")
        wb = load_workbook(io.BytesIO(r.content))
        assert wb["RESUMEN"]["B2"].value == "HUS970021"
        # La ruta, como la subió el auditor: nada de la carpeta temporal del motor.
        assert wb["RESUMEN"]["J2"].value == "RIPS_HUS970021.json"

    def test_dos_que_se_llaman_igual_en_carpetas_distintas_salen_los_dos(self, entrar):
        """Antes el informe traía solo el último y decía que había revisado dos."""
        r = self._buscar(
            entrar("AUDITOR"),
            {
                "OCTUBRE/HUS970021/RIPS.json": rips("HUS970021"),
                "OCTUBRE/HUS970022/RIPS.json": rips("HUS970022"),
            },
        )
        assert r.status_code == 200 and r.headers["x-rips-leidos"] == "2"
        filas = list(
            load_workbook(io.BytesIO(r.content))["RESUMEN"].iter_rows(
                min_row=2, max_row=3, values_only=True
            )
        )
        assert [(f[1], f[9]) for f in filas] == [
            ("HUS970021", "OCTUBRE/HUS970021/RIPS.json"),
            ("HUS970022", "OCTUBRE/HUS970022/RIPS.json"),
        ]

    def test_dos_con_el_mismo_nombre_sin_carpeta_tampoco_se_pisan(self, entrar):
        cliente = entrar("AUDITOR")
        r = cliente.post(
            "/validador-adres/autorizaciones",
            files=[
                ("archivos", ("RIPS.json", _json(rips("HUS970021")), "application/json")),
                ("archivos", ("RIPS.json", _json(rips("HUS970022")), "application/json")),
            ],
        )
        assert r.status_code == 200 and r.headers["x-rips-leidos"] == "2"

    def test_el_zip_con_sus_carpetas(self, entrar):
        bolsa = io.BytesIO()
        with zipfile.ZipFile(bolsa, "w") as z:
            z.writestr("A/RIPS.json", _json(rips("HUS970021")))
            z.writestr("B/RIPS.json", _json(rips("HUS970022")))
            z.writestr("B/CUV.json", _json(CUV))
        r = entrar("AUDITOR").post(
            "/validador-adres/autorizaciones",
            files=[("archivos", ("carpeta.zip", bolsa.getvalue(), "application/zip"))],
        )
        assert r.status_code == 200
        assert (r.headers["x-rips-leidos"], r.headers["x-rips-no-leidos"]) == ("2", "1")

    def test_un_zip_danado_se_dice(self, entrar):
        r = entrar("AUDITOR").post(
            "/validador-adres/autorizaciones",
            files=[("archivos", ("malo.zip", b"no soy un zip", "application/zip"))],
        )
        assert r.status_code == 400 and "El ZIP «malo.zip» no se pudo abrir" in r.json()["detail"]

    def test_el_de_solo_consulta_no_busca(self, entrar):
        assert self._buscar(entrar("VIEWER"), {"RIPS.json": rips()}).status_code == 403


def test_la_ruta_nueva_esta_montada_y_declara_lo_que_devuelve():
    rutas = {getattr(r, "path", ""): r for r in app.routes}
    assert "/validador-rips/revisar" in rutas
    assert rutas["/validador-rips/revisar"].response_model is vr.RevisionRips
