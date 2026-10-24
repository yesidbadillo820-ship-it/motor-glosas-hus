"""El expediente de una glosa muestra las mesas de conciliación por las que pasó.

24-10-2026, inventario con evidencia. Desde el 06-10 la única forma de conciliar
es la mesa, que guarda cada renglón enlazado a su glosa del motor. El
expediente solo leía la tabla vieja de conciliaciones: una glosa ya llevada a
la mesa salía «sin conciliaciones», y nada impedía contestarla otra vez o
llevarla a otra audiencia como si nada.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import deps
from app.database import Base, get_db
from app.main import app
from app.models.db import GlosaRecord, MesaConciliacionRecord, UsuarioRecord
from tests.test_api.test_mesa_conciliacion import _abrir, _eps, _lista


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


def _glosa(db) -> int:
    g = GlosaRecord(
        eps="COOSALUD",
        paciente="PACIENTE",
        factura="HUS0000542497",
        codigo_glosa="TA0201",
        valor_objetado=6685,
        estado="PENDIENTE",
        workflow_state="RESPONDIDA",
        etapa="OBJECION",
    )
    db.add(g)
    db.commit()
    return g.id


def _de_la_mesa(cliente, glosa_id):
    r = cliente.get(f"/glosas/{glosa_id}/expediente")
    assert r.status_code == 200, r.text
    return [x for x in r.json()["conciliaciones"] if x.get("origen") == "MESA"]


def test_la_glosa_conciliada_en_la_mesa_lo_dice_con_sus_cifras(cliente, db):
    gid = _glosa(db)
    m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
    lid = m["lineas"][0]["id"]
    r = cliente.patch(
        f"/conciliaciones/mesa/{m['id']}/linea/{lid}",
        json={"acepta_ips": "1.685", "levanta_entidad": "5.000"},
    )
    assert r.status_code == 200, r.text

    (item,) = _de_la_mesa(cliente, gid)
    assert item["mesa_id"] == m["id"]
    assert item["acta_numero"] == "710"
    assert item["resultado"] == "ABIERTA"
    assert (item["acepta_ips"], item["levanta_entidad"], item["ratificado"]) == (1685, 5000, 0)
    # La audiencia fue el 08-09: sin zona, para que la pantalla no la corra al 07.
    assert item["fecha_audiencia"].startswith("2026-09-08")
    assert "+" not in item["fecha_audiencia"] and "Z" not in item["fecha_audiencia"]

    cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar")
    (item,) = _de_la_mesa(cliente, gid)
    assert item["resultado"] == "CERRADA"


def test_la_mesa_borrada_no_cuenta(cliente, db):
    from app.models.db import MESA_ELIMINADA

    gid = _glosa(db)
    m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
    db.get(MesaConciliacionRecord, m["id"]).estado = MESA_ELIMINADA
    db.commit()
    assert _de_la_mesa(cliente, gid) == []


def test_sin_mesa_el_expediente_sigue_igual(cliente, db):
    gid = _glosa(db)
    assert _de_la_mesa(cliente, gid) == []


def test_la_pantalla_pinta_lo_que_quedo_en_la_mesa():
    html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    i = html.index("function expPintar(")
    cuerpo = html[i : html.index("\n}\n", i)]
    rama = cuerpo[cuerpo.index("x.origen === 'MESA'") :][:700]
    for texto in ("Mesa #", "Acepta IPS", "Levanta EPS", "Ratificado", "x.mesa_id"):
        assert texto in rama, texto


async def test_el_asistente_tambien_lo_sabe(cliente, db):
    """El asistente IA arma su respuesta con el mismo expediente."""
    import json

    from app.services.asistente_maestro import execute_tool_asistente

    gid = _glosa(db)
    m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
    salida = json.loads(
        await execute_tool_asistente("consultar_expediente", {"glosa_id": gid}, db, None)
    )
    (item,) = [x for x in salida["conciliaciones"] if x.get("origen") == "MESA"]
    assert item["mesa_id"] == m["id"]
