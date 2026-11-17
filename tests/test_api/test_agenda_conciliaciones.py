"""Las rutas del calendario de conciliaciones (29-10-2026, etapa 2 del plan).

La lógica se prueba en tests/test_services/test_calendario_de_conciliaciones.py.
Aquí se prueba lo que es de la ruta:
· el recorrido completo de una mesa: anotarla, verla en el mes, cambiarla,
  quitarla y recuperarla, y que cada paso quede en la auditoría;
· los permisos (P-145, lo propuso Claude): el VIEWER mira, pero no anota, ni
  cambia, ni quita, ni carga el Excel;
· la carga del cronograma por la pantalla (vista previa y confirmar), que no
  acepta otra cosa que un .xlsx;
· que lo que el motor no acepta llegue como 422 con la frase para el auditor.
"""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import AuditLogRecord, UsuarioRecord

from tests.test_services.test_calendario_de_conciliaciones import (
    MESAS_NOVIEMBRE,
    bytes_de,
    cronograma,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _cliente(db_session, rol: str):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=7, email="gestor@hus.gov.co", nombre="Gestor de Prueba", rol=rol, activo=1
    )
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def gestor(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    yield _cliente(db_session, "AUDITOR")
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_usuario_actual, None)


@pytest.fixture
def consulta(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    yield _cliente(db_session, "VIEWER")
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_usuario_actual, None)


MESA = {
    "fecha": "2026-11-18",
    "hora_inicio": "09:30",
    "entidad": "Nueva EPS",
    "tipo": "GLOSAS",
    "responsable": "Gestor Uno",
    "modalidad": "VIRTUAL",
    "enlace": "https://meet.example.org/abc",
}


def test_el_recorrido_de_una_mesa(gestor, db_session):
    r = gestor.post("/agenda-conciliaciones", json=MESA)
    assert r.status_code == 200, r.text
    mesa = r.json()
    assert mesa["entidad"] == "NUEVA EPS" and mesa["creado_por"] == "Gestor de Prueba"

    mes = gestor.get(
        "/agenda-conciliaciones", params={"desde": "2026-11-01", "hasta": "2026-11-30"}
    ).json()
    assert mes["total"] == 1 and mes["mesas"][0]["enlace"] == "https://meet.example.org/abc"

    r = gestor.patch(
        f"/agenda-conciliaciones/{mesa['id']}", json={"estado": "REALIZADA", "valor": 2500000}
    )
    assert (
        r.status_code == 200 and r.json()["estado"] == "REALIZADA" and r.json()["valor"] == 2500000
    )
    assert r.json()["hora_inicio"] == "09:30", "lo que no se manda no se toca"

    assert gestor.delete(f"/agenda-conciliaciones/{mesa['id']}").json()["quitada"] is True
    assert (
        gestor.get(
            "/agenda-conciliaciones", params={"desde": "2026-11-01", "hasta": "2026-11-30"}
        ).json()["total"]
        == 0
    )
    assert (
        gestor.patch(f"/agenda-conciliaciones/{mesa['id']}", json={"notas": "x"}).status_code == 404
    )
    assert gestor.post(f"/agenda-conciliaciones/{mesa['id']}/recuperar").json()["quitada"] is False

    acciones = [
        a.accion for a in db_session.query(AuditLogRecord).order_by(AuditLogRecord.id).all()
    ]
    assert acciones == ["AGENDA_ANOTAR", "AGENDA_CAMBIAR", "AGENDA_QUITAR", "AGENDA_RECUPERAR"]


def test_lo_que_no_se_puede_guardar_llega_con_su_frase(gestor):
    r = gestor.post("/agenda-conciliaciones", json=dict(MESA, enlace="javascript:alert(1)"))
    assert r.status_code == 422 and "https" in r.json()["detail"]
    r = gestor.post("/agenda-conciliaciones", json={"entidad": "SANITAS"})
    assert r.status_code == 422 and "fecha" in r.json()["detail"]
    r = gestor.get("/agenda-conciliaciones", params={"desde": "2026-11-30", "hasta": "2026-11-01"})
    assert r.status_code == 422


def test_sin_fechas_devuelve_el_mes_en_curso(gestor):
    r = gestor.get("/agenda-conciliaciones")
    assert r.status_code == 200
    d = r.json()
    assert d["desde"].endswith("-01") and d["desde"][:7] == d["hasta"][:7]


def test_el_viewer_mira_pero_no_cambia(gestor, db_session):
    mesa = gestor.post("/agenda-conciliaciones", json=MESA).json()
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=8, email="consulta@hus.gov.co", rol="VIEWER", activo=1
    )
    assert (
        gestor.get(
            "/agenda-conciliaciones", params={"desde": "2026-11-01", "hasta": "2026-11-30"}
        ).status_code
        == 200
    )
    assert gestor.get(f"/agenda-conciliaciones/{mesa['id']}").status_code == 200
    assert gestor.post("/agenda-conciliaciones", json=MESA).status_code == 403
    assert (
        gestor.patch(f"/agenda-conciliaciones/{mesa['id']}", json={"notas": "x"}).status_code == 403
    )
    assert gestor.delete(f"/agenda-conciliaciones/{mesa['id']}").status_code == 403
    assert (
        gestor.put("/agenda-conciliaciones/notas/2026/11", json={"texto": "x"}).status_code == 403
    )
    archivo = {"archivo": ("cronograma.xlsx", b"x", "application/octet-stream")}
    assert (
        gestor.post("/agenda-conciliaciones/importar/vista-previa", files=archivo).status_code
        == 403
    )


def test_cargar_el_cronograma_por_la_pantalla(gestor):
    contenido = bytes_de(cronograma(2026, 11, MESAS_NOVIEMBRE, notas="Traer las actas"))
    archivo = {"archivo": ("CRONOGRAMA.xlsx", io.BytesIO(contenido), "application/octet-stream")}
    previa = gestor.post("/agenda-conciliaciones/importar/vista-previa", files=archivo)
    assert previa.status_code == 200, previa.text
    assert previa.json()["total"] == 7 and previa.json()["nuevas"] == 7
    assert (
        gestor.get(
            "/agenda-conciliaciones", params={"desde": "2026-11-01", "hasta": "2026-11-30"}
        ).json()["total"]
        == 0
    )

    archivo = {"archivo": ("CRONOGRAMA.xlsx", io.BytesIO(contenido), "application/octet-stream")}
    hecho = gestor.post("/agenda-conciliaciones/importar/confirmar", files=archivo).json()
    assert hecho["cargadas"] == 7 and hecho["notas_cargadas"] == 1
    assert gestor.get("/agenda-conciliaciones/notas/2026/11").json()["texto"] == "Traer las actas"


def test_solo_acepta_el_excel(gestor):
    archivo = {"archivo": ("cronograma.pdf", b"%PDF-1.4", "application/pdf")}
    r = gestor.post("/agenda-conciliaciones/importar/vista-previa", files=archivo)
    assert r.status_code == 400 and "xlsx" in r.json()["detail"]
    archivo = {"archivo": ("cronograma.xlsx", b"no es excel", "application/octet-stream")}
    r = gestor.post("/agenda-conciliaciones/importar/vista-previa", files=archivo)
    assert r.status_code == 422 and "Excel" in r.json()["detail"]


def test_bajar_el_excel(gestor):
    gestor.post("/agenda-conciliaciones", json=MESA)
    r = gestor.get("/agenda-conciliaciones/exportar.xlsx", params={"anio": 2026})
    assert r.status_code == 200
    assert "CALENDARIO_CONCILIACIONES_2026.xlsx" in r.headers["content-disposition"]
    assert r.content[:2] == b"PK"


def test_las_entidades_para_sugerir(gestor):
    nombres = [e["nombre"] for e in gestor.get("/agenda-conciliaciones/entidades").json()]
    assert "NUEVA EPS" in nombres and "COOSALUD" in nombres


# ── 17-11-2026 (recorrido paso a paso, paso 10) ──


def test_la_mesa_sale_con_la_entidad_escogida_arriba_aunque_este_escrita_distinto(gestor):
    """La mesa se agenda con el nombre corto del catálogo («MUTUAL SER») y las
    glosas traen el largo («MUTUAL SER EPS»): con el largo escogido arriba,
    Inicio decía que no había mesas esa semana."""
    gestor.post(
        "/agenda-conciliaciones", json=MESA | {"entidad": "MUTUAL SER", "fecha": "2026-11-20"}
    )

    def de_la_semana(entidad):
        params = {"desde": "2026-11-16", "hasta": "2026-11-22", "entidad": entidad}
        return gestor.get("/agenda-conciliaciones", params=params).json()["total"]

    assert de_la_semana("MUTUAL SER EPS") == 1
    assert de_la_semana("MUTUAL SER") == 1
    assert de_la_semana("NUEVA EPS") == 0
