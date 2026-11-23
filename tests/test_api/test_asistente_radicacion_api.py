"""Las rutas del asistente de «Radicación y plazos» (17-11-2026, RF-16).

Lo que la pantalla le pregunta al motor: qué hay que resolver, cuáles son las
facturas de cada cosa (con filtros, por páginas y en Excel) y cómo está una
factura, documento por documento. Y la parte que las conecta con el proceso
real: el informe de lo radicado en Y:, al terminar, deja guardado el detalle
(Yesid: «No declares una funcionalidad terminada si solamente existe el botón o
la interfaz y todavía no está conectada al proceso real»).

Servidor de carpetas inventado: el de
`tests/test_services/test_asistente_radicacion.py`.
"""

from __future__ import annotations

import time
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import asistente_radicacion as asi
from app.services import informe_radicacion_y as svc
from tests.test_services.test_asistente_radicacion import armar_servidor


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    s = armar_servidor(tmp_path_factory.mktemp("asistente_api"))
    yield s
    s["db"].close()


def _app(db, rol="AUDITOR"):
    from app.api.deps import get_usuario_actual
    from app.main import app

    u = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="A", rol=rol, activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    return app


@pytest.fixture
def cliente(servidor, monkeypatch):
    import app.services.soportes_autodiscovery_service as sas

    monkeypatch.setattr(sas, "get_indexer", lambda: servidor["indice"])
    monkeypatch.setattr(svc, "carpeta_informes", lambda: servidor["destino"].parent)
    app = _app(servidor["db"])
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_lo_que_hay_que_resolver(cliente):
    d = cliente.get("/radicacion-y/asistente").json()
    assert d["hay"] is True and d["facturas_del_informe"] == 15
    assert d["informe_dias"] == 0 and d["generado_en"] and d["indice_construido"]
    assert [g["titulo"] for g in d["grupos"]] == [
        "Se puede resolver ya",
        "Necesita una decisión suya",
        "Para revisar",
        "Depende de Facturación",
        "Para saber",
    ]
    lista = d["grupos"][0]["hallazgos"][0]
    assert lista["codigo"] == asi.LISTA and lista["frase"] == "Hay 2 facturas listas para radicar"
    assert set(lista) == {
        "codigo",
        "frase",
        "corto",
        "facturas",
        "valor",
        "que_pasa",
        "que_hacer",
        "donde_se_busco",
        "desglose",
        "ya_marcadas",
    }
    # 17-11-2026: cuántas marcó ya el radicador en el paso 3. Aquí, ninguna.
    assert lista["ya_marcadas"] == 0
    # Aquí van solo las cuentas: las facturas se piden aparte.
    assert "HUS9100" not in str(d)


def test_las_facturas_de_un_hallazgo(cliente):
    d = cliente.get("/radicacion-y/asistente/facturas", params={"hallazgo": asi.LISTA}).json()
    assert d["hay"] is True and d["total"] == 2 and d["todas"] == 2
    assert sorted(f["factura"] for f in d["filas"]) == ["HUS910001", "HUS910014"]
    assert d["frase"] == "Hay 2 facturas listas para radicar" and d["donde_se_busco"]


def test_los_filtros_y_el_desglose(cliente):
    pedir = lambda **p: cliente.get(  # noqa: E731
        "/radicacion-y/asistente/facturas", params={"hallazgo": asi.FALTA_EN_NET22} | p
    ).json()
    assert pedir()["total"] == 2
    assert [f["factura"] for f in pedir(que="El RIPS", estado="RADICADA")["filas"]] == ["HUS910005"]
    assert [f["factura"] for f in pedir(buscar="HUS0000910009")["filas"]] == ["HUS910009"]
    assert [f["factura"] for f in pedir(buscar="coosalud")["filas"]] == ["HUS910009"]
    assert pedir(mes="2026-01")["total"] == 0
    dos = pedir(tam=1, pagina=2)
    assert (dos["pagina"], dos["tam"], len(dos["filas"]), dos["total"]) == (2, 1, 1, 2)


@pytest.mark.parametrize(
    "parametros",
    [
        {"hallazgo": "INVENTADO"},
        {},
        {"hallazgo": asi.LISTA, "mes": "noviembre"},
        {"hallazgo": asi.LISTA, "tam": asi.TOPE_PAGINA + 1},
        {"hallazgo": asi.LISTA, "pagina": 0},
        {"hallazgo": asi.LISTA, "buscar": "x" * 81},
    ],
)
def test_lo_mal_pedido_se_rechaza(cliente, parametros):
    assert cliente.get("/radicacion-y/asistente/facturas", params=parametros).status_code == 422


def test_el_listado_se_baja_en_excel(cliente):
    r = cliente.get(
        "/radicacion-y/asistente/facturas/excel",
        params={"hallazgo": asi.MAL_NOMBRADOS},
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert 'filename="FACTURAS_MAL_NOMBRADOS_' in r.headers["content-disposition"]
    libro = load_workbook(BytesIO(r.content))
    assert libro.sheetnames == ["FACTURAS", "DOCUMENTOS", "LEAME"]
    assert libro["FACTURAS"].max_row == 4  # el encabezado y las tres facturas


def test_el_excel_respeta_los_filtros(cliente):
    r = cliente.get(
        "/radicacion-y/asistente/facturas/excel",
        params={"hallazgo": asi.FALTA_EN_NET22, "estado": "RADICADA"},
    )
    filas = list(load_workbook(BytesIO(r.content))["FACTURAS"].iter_rows(values_only=True))
    assert [f[1] for f in filas[1:]] == ["HUS910005"]


def test_una_factura_documento_por_documento(cliente):
    d = cliente.get("/radicacion-y/asistente/factura/HUS0000910002").json()
    assert d["factura"] == "HUS910002"
    assert d["paquete"]["estado"] == asi.PAQUETE_INCOMPLETO
    orden = next(x for x in d["documentos"] if x["nombre"] == "ORDEN MEDICA HUS910002.pdf")
    assert orden["estado"] == asi.MAL_NOMBRADO
    assert orden["nombre_esperado"] == "OPF_900006037_HUS910002.pdf"
    assert orden["carpeta"].endswith("HUS910002") and orden["ruta"] and orden["por_que"]
    assert d["del_informe"]["entidad"] and d["leido_en"]
    assert {o["que"] for o in d["obligatorios"]} == {"XML de la factura", "RIPS", "CUV"}


def test_una_factura_que_no_esta_en_el_informe_tambien_se_puede_mirar(cliente):
    d = cliente.get("/radicacion-y/asistente/factura/777777").json()
    assert d["del_informe"] is None and d["documentos"] == []
    assert d["paquete"]["estado"] == asi.PAQUETE_SIN_ARCHIVOS


def test_lo_que_no_es_un_numero_de_factura(cliente):
    r = cliente.get("/radicacion-y/asistente/factura/sin-numero")
    assert r.status_code == 422 and "no es un número de factura" in r.json()["detail"]


def test_mirar_los_pdf_es_aparte(cliente):
    d = cliente.get("/radicacion-y/asistente/factura/910002").json()
    assert d["pdf_mirados"] is False and d["pdf_sin_reconocer"] == 3
    d = cliente.get("/radicacion-y/asistente/factura/910002", params={"mirar_pdf": "true"}).json()
    assert d["pdf_mirados"] is True
    # Los de la prueba no son PDF de verdad: se dice que no se pudieron leer.
    pista = next(x for x in d["documentos"] if x["nombre"] == "HUS910002.pdf")[
        "pista_por_contenido"
    ]
    assert "No tiene texto que se pueda leer" in pista


@pytest.mark.parametrize(
    "ruta",
    [
        "/radicacion-y/asistente",
        f"/radicacion-y/asistente/facturas?hallazgo={asi.LISTA}",
        f"/radicacion-y/asistente/facturas/excel?hallazgo={asi.LISTA}",
        "/radicacion-y/asistente/factura/910001",
    ],
)
def test_el_perfil_de_consulta_no_las_ve(servidor, ruta):
    app = _app(servidor["db"], rol="VIEWER")
    try:
        with TestClient(app) as c:
            assert c.get(ruta).status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_sin_informe_lo_dice_y_no_falla(servidor, monkeypatch, tmp_path):
    monkeypatch.setattr(svc, "carpeta_informes", lambda: tmp_path / "vacia")
    app = _app(servidor["db"])
    try:
        with TestClient(app) as c:
            d = c.get("/radicacion-y/asistente").json()
            assert d["hay"] is False and d["grupos"] == [] and d["generado_en"] is None
            d = c.get("/radicacion-y/asistente/facturas", params={"hallazgo": asi.LISTA}).json()
            assert d["hay"] is False and d["filas"] == []
            r = c.get("/radicacion-y/asistente/facturas/excel", params={"hallazgo": asi.LISTA})
            assert r.status_code == 404 and "actualice el informe" in r.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_el_informe_deja_guardado_el_detalle_al_terminar(servidor, monkeypatch, tmp_path):
    """De punta a punta: «Actualizar el informe» → el asistente tiene con qué
    trabajar. Es lo que conecta la pantalla nueva con el proceso de verdad."""
    import app.database as base_de_datos
    import app.services.soportes_autodiscovery_service as sas

    informes = tmp_path / "informes"
    monkeypatch.setattr(base_de_datos, "SessionLocal", lambda: servidor["db"])
    monkeypatch.setattr(servidor["db"], "close", lambda: None)  # la comparten las pruebas
    monkeypatch.setattr(sas, "get_indexer", lambda: servidor["indice"])
    monkeypatch.setattr(svc, "carpeta_informes", lambda: informes)
    monkeypatch.setattr(svc, "carpeta_notificaciones", lambda: None)
    svc._ESTADO.update(estado="LIBRE", avance="", error=None, resumen=None)
    app = _app(servidor["db"])
    try:
        with TestClient(app) as c:
            assert c.get("/radicacion-y/asistente").json()["hay"] is False
            assert c.post("/radicacion-y/generar").status_code == 200
            for _ in range(200):
                e = c.get("/radicacion-y/estado").json()
                if e["estado"] != "GENERANDO":
                    break
                time.sleep(0.05)
            assert e["estado"] == "LISTO", e
            assert (informes / asi.ARCHIVO).is_file()
            d = c.get("/radicacion-y/asistente").json()
            assert d["hay"] is True and d["facturas_del_informe"] >= 12
            codigos = {h["codigo"] for g in d["grupos"] for h in g["hallazgos"]}
            # Los que no dependen del día en que corra la prueba (aquí el informe
            # cuenta los días hábiles hasta hoy, como en el PC).
            assert {asi.MAL_NOMBRADOS, asi.SIN_EVIDENCIA, asi.POR_ACLARAR} <= codigos
            # Y la misma pregunta de siempre sigue contestando.
            assert c.get("/radicacion-y/pantalla").json()["hay"] is True
    finally:
        app.dependency_overrides.clear()


def test_si_el_detalle_no_se_puede_guardar_el_informe_igual_sale(servidor, monkeypatch, tmp_path):
    """El Excel y las cifras no dependen del asistente."""
    import app.database as base_de_datos
    import app.services.soportes_autodiscovery_service as sas

    def falla(_datos, _destino=None):
        raise RuntimeError("disco lleno")

    monkeypatch.setattr(asi, "guardar", falla)
    monkeypatch.setattr(base_de_datos, "SessionLocal", lambda: servidor["db"])
    monkeypatch.setattr(servidor["db"], "close", lambda: None)
    monkeypatch.setattr(sas, "get_indexer", lambda: servidor["indice"])
    monkeypatch.setattr(svc, "carpeta_informes", lambda: tmp_path / "informes")
    monkeypatch.setattr(svc, "carpeta_notificaciones", lambda: None)
    svc._ESTADO.update(estado="LIBRE", avance="", error=None, resumen=None)
    app = _app(servidor["db"])
    try:
        with TestClient(app) as c:
            c.post("/radicacion-y/generar")
            for _ in range(200):
                e = c.get("/radicacion-y/estado").json()
                if e["estado"] != "GENERANDO":
                    break
                time.sleep(0.05)
            assert e["estado"] == "LISTO", e
            assert c.get("/radicacion-y/descargar").status_code == 200
            assert c.get("/radicacion-y/asistente").json()["hay"] is False
    finally:
        app.dependency_overrides.clear()
