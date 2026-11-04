"""Las tres rutas del informe de lo radicado en Y: (arrancar, cómo va, bajar).

08-10-2026. El informe tarda minutos en el servidor real, más de lo que
Cloudflare deja abierta una petición: por eso se arranca en segundo plano y
la pantalla pregunta cómo va. Aquí se comprueba de punta a punta, con un
servidor de juguete (números inventados), que el Excel sale y se descarga, y
que un perfil sin permiso no lo ve.
"""

from __future__ import annotations

import time
from datetime import datetime
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.models.db import Base, RadicacionCuentaRecord, UsuarioRecord
from app.services import informe_radicacion_y as svc
from app.services.soportes_autodiscovery_service import SoportesIndexer


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    raiz = tmp_path / "radicacion_2026"
    c = (
        raiz
        / "8. AGOSTO 2026 - SOPORTES RADICACION"
        / "POSITIVA"
        / "KARIN"
        / "ENV-235598-OK-C-DGH"
        / "HUS900070"
    )
    c.mkdir(parents=True)
    for n in (
        "HEV_900006037_HUS900070.pdf",
        "HUS900070.xml",
        "Rips_HUS900070.json",
        "CUV_HUS900070.json",
        "OTROS.pdf",
    ):
        (c / n).write_text("x")
    idx = SoportesIndexer(raiz=str(raiz))
    idx.rebuild()

    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    Sesion = sessionmaker(bind=motor)
    s = Sesion()
    s.add(
        RadicacionCuentaRecord(
            factura="HUS0000900070",
            envio="235598",
            valor=321_000.0,
            f_factura=datetime(2026, 8, 1),
            f_recibido=datetime(2026, 8, 5),
            entidad="POSITIVA COMPAÑIA DE SEGUROS",
        )
    )
    s.commit()

    import app.database as base_de_datos
    import app.services.soportes_autodiscovery_service as sas

    monkeypatch.setattr(base_de_datos, "SessionLocal", Sesion)
    monkeypatch.setattr(sas, "get_indexer", lambda: idx)
    monkeypatch.setattr(svc, "carpeta_informes", lambda: tmp_path / "informes")
    # En el PC del motor la carpeta real de notificaciones existe: la prueba no la lee.
    monkeypatch.setattr(svc, "carpeta_notificaciones", lambda: None)
    svc._ESTADO.update(estado="LIBRE", avance="", error=None, resumen=None)
    yield s
    s.close()


def _cliente(db, rol="AUDITOR"):
    from app.api.deps import get_usuario_actual
    from app.main import app

    u = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="A", rol=rol, activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    return app


def test_arranca_avisa_y_se_descarga(entorno):
    app = _cliente(entorno)
    try:
        with TestClient(app) as c:
            r = c.get("/radicacion-y/descargar")
            assert r.status_code == 404 and "Generar informe" in r.json()["detail"]

            r = c.post("/radicacion-y/generar")
            assert r.status_code == 200 and r.json()["estado"] in ("GENERANDO", "LISTO")
            for _ in range(100):
                e = c.get("/radicacion-y/estado").json()
                if e["estado"] != "GENERANDO":
                    break
                time.sleep(0.05)
            assert e["estado"] == "LISTO", e
            assert e["resumen"]["facturas"] == 1 and e["resumen"]["valor_radicado"] == 321_000
            assert e["resumen"]["con_nombres_malos"] == 1  # OTROS.pdf
            # El recorrido de la pantalla: radicadas → glosadas → ratificadas → devueltas.
            assert {"glosadas", "ratificadas", "glosadas_notif", "ratificadas_notif"} <= set(
                e["resumen"]
            )
            assert e["archivo"].startswith("INFORME_RADICACION_Y_")
            # 04-11-2026 (RF-10): el mismo informe deja listo el paso «Revisar»
            # de «Radicar facturas». La única factura está radicada: no entra.
            op = c.get("/radicar-facturas/opciones").json()
            assert op["hay_informe"] is True and op["entidades"] == []

            r = c.get("/radicacion-y/descargar")
            assert r.status_code == 200
            wb = load_workbook(BytesIO(r.content), read_only=True)
            filas = list(wb["POR_QUIEN"].iter_rows(values_only=True))
            # Primero el subtotal de la persona y debajo cada entidad.
            assert filas[2][:2] == ("KARIN", "(todas)")
            assert filas[3][:2] == ("KARIN", "POSITIVA COMPAÑIA DE SEGUROS")
    finally:
        app.dependency_overrides.clear()


def test_la_pantalla_nueva_trae_las_cifras_sin_facturas(entorno):
    """«Radicación y plazos» de /v2 (Yesid, 29-10-2026: «que se vea que se ha
    radicado que soporte se han enviado y de eso que se convierte en glosas»):
    las cuentas del RESUMEN del Excel, por entidad, quién y mes, y la calidad
    de los soportes. Sin números de factura ni rutas."""
    from app.models.db import GlosaRecord

    entorno.add(
        GlosaRecord(
            eps="POSITIVA",
            factura="HUS0000900070",
            codigo_glosa="SO0101",
            valor_objetado=50_000,
            estado="PENDIENTE",
        )
    )
    entorno.commit()
    app = _cliente(entorno)
    try:
        with TestClient(app) as c:
            assert c.get("/radicacion-y/pantalla").json() == {"hay": False}
            c.post("/radicacion-y/generar")
            for _ in range(100):
                if c.get("/radicacion-y/estado").json()["estado"] != "GENERANDO":
                    break
                time.sleep(0.05)
            d = c.get("/radicacion-y/pantalla").json()
            assert d["hay"] is True and d["generado_en"]
            assert d["total"]["facturas"] == 1 and d["total"]["valor"] == 321_000
            assert d["total"]["glosadas"] == 1 and d["total"]["glosado"] == 50_000
            assert d["por_entidad"][0]["nombre"] == "POSITIVA COMPAÑIA DE SEGUROS"
            assert d["por_quien"][0]["nombre"] == "KARIN"
            assert d["por_mes"][0]["facturas"] == 1
            # OTROS.pdf no cumple el Anexo 2: la factura cuenta como «con problema».
            assert d["calidad"]["con_problema"] == {
                "facturas": 1,
                "glosadas": 1,
                "devueltas": 0,
                "pct_glosadas": 1.0,
                "pct_devueltas": 0.0,
            }
            assert d["calidad"]["en_regla"]["facturas"] == 0
            assert d["codigos_glosa"] == [{"codigo": "SO0101", "facturas": 1}]
            texto = str(d)
            assert "900070" not in texto and "ENV-" not in texto
        with TestClient(_cliente(entorno, rol="VIEWER")) as c:
            assert c.get("/radicacion-y/pantalla").status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_un_perfil_de_consulta_no_lo_ve(entorno):
    app = _cliente(entorno, rol="VIEWER")
    try:
        with TestClient(app) as c:
            assert c.get("/radicacion-y/estado").status_code == 403
            assert c.post("/radicacion-y/generar").status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_el_error_se_ve_en_la_pantalla(entorno, monkeypatch):
    import app.services.soportes_autodiscovery_service as sas

    monkeypatch.setattr(sas, "get_indexer", lambda: SoportesIndexer(raiz="/no/existe/nada"))
    app = _cliente(entorno)
    try:
        with TestClient(app) as c:
            c.post("/radicacion-y/generar")
            for _ in range(100):
                e = c.get("/radicacion-y/estado").json()
                if e["estado"] != "GENERANDO":
                    break
                time.sleep(0.05)
            assert e["estado"] == "ERROR" and "vacío" in e["error"]
    finally:
        app.dependency_overrides.clear()


def test_la_pantalla_tiene_la_seccion():
    html = open("static/index.html", encoding="utf-8").read()
    assert 'id="rad-y"' in html and "function radYCargar" in html
    assert "/radicacion-y/generar" in html and "/radicacion-y/descargar" in html
    assert "radicarCargar(); radYCargar();" in html
