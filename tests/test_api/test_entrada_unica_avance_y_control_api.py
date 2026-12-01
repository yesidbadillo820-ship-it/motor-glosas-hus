"""Las rutas de «Cómo va cada entidad» y del control de envíos (01-12-2026).

GET /entrada-unica/procesos/{id}/avance  y  GET /entrada-unica/control-de-envios.xlsx.
El proceso corre en el mismo hilo, sobre una base en memoria, como en
`test_entrada_unica_api.py`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import AuditLogRecord, GlosaRecord, ProcesoEntradaRecord, UsuarioRecord
from app.services import procesos_entrada
from tests.test_services.test_entrada_unica import _fila_inicial, _libro

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
VENCE = datetime(2030, 1, 31)


@pytest.fixture
def base(monkeypatch, tmp_path):
    monkeypatch.setenv("ENTRADA_UNICA_DIR", str(tmp_path / "entrada"))
    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path / "gi"))
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine)
    monkeypatch.setattr(procesos_entrada, "fabrica_sesion", fabrica)
    monkeypatch.setattr(
        procesos_entrada, "lanzar", lambda pid, contenido: procesos_entrada.correr(pid, contenido)
    )
    s = fabrica()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _usuario(rol, email):
    return UsuarioRecord(id=len(email), email=email, nombre=email.split("@")[0], rol=rol, activo=1)


GESTOR = _usuario("AUDITOR", "gestor@hus.test")
COORD = _usuario("COORDINADOR", "coord@hus.test")


@pytest.fixture
def como(base):
    from app.api.deps import get_usuario_actual
    from app.main import app

    def _cliente(usuario):
        app.dependency_overrides[get_db] = lambda: base
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        return TestClient(app)

    yield _cliente
    app.dependency_overrides.clear()


def _subir(c):
    libro = _libro(
        inicial=[
            _fila_inicial("HUS0000000001", 101, 1000, VENCE),
            _fila_inicial("HUS0000000002", 102, 2000, VENCE),
        ]
    )
    r = c.post(
        "/entrada-unica/procesos", files={"archivo": ("GLOSAS_Y_DEVOLUCIONES.xlsx", libro, XLSX)}
    )
    assert r.status_code == 202
    return r.json()["id"]


def test_como_va_cada_entidad_cuenta_en_la_base(como, base):
    c = como(COORD)
    pid = _subir(c)
    base.add(
        GlosaRecord(
            eps="MUTUAL SER EPS",
            factura="HUS0000000001",
            consecutivo_dgh="101",
            workflow_state="RADICADA_EN_EPS",
        )
    )
    base.commit()
    r = c.get(f"/entrada-unica/procesos/{pid}/avance")
    assert r.status_code == 200
    a = r.json()
    assert a["disponible"] is True and a["en_el_motor"] == 1
    (mutual,) = a["entidades"]
    assert mutual["entidad"] == "MUTUAL SER EPS" and mutual["glosas"] == 2
    assert mutual["cuentas"]["radicada"] == 1 and mutual["cuentas"]["sin_importar"] == 1
    assert a["total"]["entidad"] == "TOTAL"
    assert [g["clave"] for g in a["grupos"]][:2] == ["sin_importar", "sin_analizar"]


def test_el_avance_espera_a_que_termine_el_proceso(como, base):
    c = como(COORD)
    p = procesos_entrada.crear(
        base, usuario=COORD, archivo_nombre="LIBRO.xlsx", contenido=_libro(inicial=[])
    )
    r = c.get(f"/entrada-unica/procesos/{p.id}/avance")
    assert r.status_code == 409 and "termina" in r.json()["detail"]


def test_el_gestor_no_tiene_estas_rutas(como, base):
    pid = _subir(como(COORD))
    c = como(GESTOR)
    assert c.get(f"/entrada-unica/procesos/{pid}/avance").status_code == 403
    assert c.get("/entrada-unica/control-de-envios.xlsx").status_code == 403


def test_el_control_de_envios_baja_y_queda_en_la_auditoria(como, base):
    base.add(
        GlosaRecord(
            eps="SANITAS EPS",
            factura="HUS0000000050",
            workflow_state="RADICADA_EN_EPS",
            numero_radicado="GI-33-5784-2026",
            radicado_en=datetime(2026, 11, 30, 12, tzinfo=timezone.utc),
        )
    )
    base.commit()
    c = como(COORD)
    r = c.get("/entrada-unica/control-de-envios.xlsx")
    assert r.status_code == 200 and r.headers["content-type"] == XLSX
    assert r.headers["content-disposition"].startswith('attachment; filename="CONTROL_DE_ENVIOS_')
    ws = load_workbook(BytesIO(r.content))["ENVIOS"]
    assert ws["C2"].value == "HUS0000000050" and ws["I2"].value == "GI-33-5784-2026"
    nota = (
        base.query(AuditLogRecord).filter(AuditLogRecord.accion == "CONTROL_DE_ENVIOS_EXCEL").one()
    )
    assert nota.usuario_email == COORD.email and "1 envío(s)" in nota.detalle


def test_el_control_de_un_libro_trae_solo_sus_facturas(como, base):
    c = como(COORD)
    pid = _subir(c)
    for factura in ("HUS0000000001", "HUS0000000099"):
        base.add(
            GlosaRecord(eps="MUTUAL SER EPS", factura=factura, workflow_state="RADICADA_EN_EPS")
        )
    base.commit()
    r = c.get(f"/entrada-unica/control-de-envios.xlsx?proceso={pid}")
    assert r.status_code == 200
    codigo = base.get(ProcesoEntradaRecord, pid).codigo
    assert f'filename="CONTROL_DE_ENVIOS_{codigo}_' in r.headers["content-disposition"]
    filas = list(load_workbook(BytesIO(r.content))["ENVIOS"].iter_rows(min_row=2, values_only=True))
    assert [f[2] for f in filas] == ["HUS0000000001"]


def test_fechas_al_reves_se_dicen(como):
    r = como(COORD).get("/entrada-unica/control-de-envios.xlsx?desde=2026-12-01&hasta=2026-11-01")
    assert r.status_code == 400 and "es después de" in r.json()["detail"]
