"""Las horas del expediente, de las versiones y de los comentarios son las de Colombia.

24-10-2026, inventario con evidencia. Estas fechas se guardan en hora universal
y sin zona (`server_default=func.now()` en SQLite, o `ahora_utc()`). Las rutas
las entregaban tal cual, «2026-10-24T16:37:00», y el navegador las leía como
hora de Colombia: un evento de las 11:37 a. m. salía a las 4:37 p. m., y uno de
las 9:10 p. m. con la fecha del día siguiente. Esa línea de tiempo es la que se
usa para responder «quién la tocó y cuándo», y va en el paquete de evidencia.

Ahora salen con su zona («…+00:00») y la pantalla las pasa sola a la hora de
Colombia, igual que ya se hacía con las mesas eliminadas.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import deps
from app.core.tz import TZ_BOGOTA
from app.database import Base, get_db
from app.main import app
from app.models.db import (
    AuditLogRecord,
    ComentarioGlosaRecord,
    DictamenVersionRecord,
    GlosaRecord,
    UsuarioRecord,
)

# 11:37 a. m. y 9:10 p. m. del 24-10-2026 en Colombia, guardadas como las
# guarda el motor: en hora universal y sin zona.
MANANA = datetime(2026, 10, 24, 16, 37)
NOCHE = datetime(2026, 10, 25, 2, 10)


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
def cliente(db):
    usuario = UsuarioRecord(id=1, email="aud@hus.gov.co", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    for d in (deps.get_auditor_o_superior, deps.get_coordinador_o_admin, deps.get_usuario_actual):
        app.dependency_overrides[d] = lambda: usuario
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _sembrar(db) -> int:
    g = GlosaRecord(
        eps="COOSALUD",
        paciente="PACIENTE",
        factura="HUS0000542497",
        codigo_glosa="TA0201",
        valor_objetado=6685,
        estado="RESPONDIDA",
        etapa="INICIAL",
        dictamen="<p>ESE HUS NO ACEPTA</p>",
        creado_en=MANANA,
        dictamen_generado_en=MANANA,
    )
    db.add(g)
    db.flush()
    db.add(
        DictamenVersionRecord(
            glosa_id=g.id, dictamen_html="<p>v1</p>", accion="CREAR", creado_en=MANANA
        )
    )
    db.add(
        ComentarioGlosaRecord(
            glosa_id=g.id,
            autor_email="aud@hus.gov.co",
            texto="Revisar el soporte",
            resuelto=1,
            resuelto_en=NOCHE,
            creado_en=NOCHE,
        )
    )
    db.add(
        AuditLogRecord(
            tabla="glosas", registro_id=g.id, accion="ACTUALIZAR_ESTADO", timestamp=NOCHE
        )
    )
    db.commit()
    return g.id


def _en_colombia(texto: str) -> datetime:
    """Lo que hace el navegador con el texto: si no trae zona, lo toma como
    hora local (la de Colombia, en el PC del hospital)."""
    dt = datetime.fromisoformat(texto)
    assert dt.utcoffset() == timedelta(0), f"sin zona: {texto}"
    return dt.astimezone(TZ_BOGOTA).replace(tzinfo=None)


ESPERADAS = {datetime(2026, 10, 24, 11, 37), datetime(2026, 10, 24, 21, 10)}


def test_el_motor_guarda_estas_fechas_en_hora_universal(db):
    """La premisa del arreglo: `func.now()` de SQLite es hora universal. Si
    fuera la del PC, ponerles la zona las correría cinco horas al revés."""
    g = GlosaRecord(eps="X", factura="HUS1", codigo_glosa="TA0201", valor_objetado=1)
    db.add(g)
    db.commit()
    db.refresh(g)
    ahora = datetime.now(timezone.utc).replace(tzinfo=None)
    assert abs(g.creado_en.replace(tzinfo=None) - ahora) < timedelta(minutes=2)


def test_la_linea_de_tiempo_del_expediente(cliente, db):
    gid = _sembrar(db)
    tl = cliente.get(f"/glosas/{gid}/expediente").json()["timeline"]
    horas = {_en_colombia(e["timestamp"]) for e in tl if e["timestamp"]}
    assert horas == ESPERADAS
    # Y siguen en orden: lo más reciente primero.
    assert tl[0]["tipo"] in ("COMENTARIO", "COMENTARIO_RESUELTO", "AUDIT_ACTUALIZAR_ESTADO")


def test_las_versiones(cliente, db):
    gid = _sembrar(db)
    (v,) = cliente.get(f"/glosas/{gid}/versiones/").json()
    assert _en_colombia(v["creado_en"]) == datetime(2026, 10, 24, 11, 37)
    d = cliente.get(f"/glosas/{gid}/versiones/{v['id']}").json()
    assert _en_colombia(d["creado_en"]) == datetime(2026, 10, 24, 11, 37)


def test_los_comentarios(cliente, db):
    gid = _sembrar(db)
    (c,) = cliente.get(f"/glosas/{gid}/comentarios/").json()
    # 9:10 p. m. del 24, no 2:10 a. m. del 25.
    assert _en_colombia(c["creado_en"]) == datetime(2026, 10, 24, 21, 10)
    assert _en_colombia(c["resuelto_en"]) == datetime(2026, 10, 24, 21, 10)


def test_el_paquete_de_evidencia(cliente, db):
    gid = _sembrar(db)
    p = cliente.get(f"/glosas/{gid}/paquete-evidencia.json").json()
    assert _en_colombia(p["glosa"]["creado_en"]) == datetime(2026, 10, 24, 11, 37)
    assert {_en_colombia(e["timestamp"]) for e in p["timeline"] if e["timestamp"]} == ESPERADAS


def test_el_panel_de_la_mesa(cliente, db):
    from tests.test_api.test_mesa_conciliacion import _abrir, _eps, _lista

    gid = _sembrar(db)
    m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
    d = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()
    assert d["glosa_id"] == gid
    assert _en_colombia(d["glosa"]["dictamen_generado_en"]) == datetime(2026, 10, 24, 11, 37)
    assert _en_colombia(d["comentarios"][0]["creado_en"]) == datetime(2026, 10, 24, 21, 10)


def test_la_mesa_pinta_la_hora_con_el_formato_unico():
    html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "c.creado_en.slice(0,16)" not in html
    assert "(c.creado_en ? ' · ' + fmtFecha(c.creado_en) : '')" in html
