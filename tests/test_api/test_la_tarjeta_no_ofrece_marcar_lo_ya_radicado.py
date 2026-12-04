"""La tarjeta «Dictamen ya generado» no ofrece «Marcar factura como RESPONDIDA» en lo ya
radicado (04-12-2026).

LO QUE PASABA (visto de paso el 03-12). Al abrir desde «Mis glosas» una glosa ya radicada
en la entidad, la tarjeta de «Analizar» ofrecía el botón verde «✅ Marcar factura como
RESPONDIDA». El motor no deja hacer ese cambio (de «radicada en la entidad» no se vuelve a
«respondida»), así que el botón solo llevaba a un error. La tarjeta decidía con cinco
estados propios, y una glosa radicada sigue con el estado «RADICADA» (recibida): lo que la
cierra está en el flujo de trabajo, que la ruta ni siquiera mandaba.

LA REGLA. La misma de «Mis glosas» (`le_falta_contestar`, 03-12): el motor dice en el
expediente si a la glosa todavía le falta contestar (`pendiente`) y, si no, cómo quedó
(`cerrada_como`). La página no vuelve a hacer la cuenta por su lado: solo suma eso a los
estados que ya miraba.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.repositories.glosa_repository import (
    ESTADOS_YA_NO_PENDIENTES,
    le_falta_contestar,
    por_que_ya_no_falta_contestar,
)
from app.services.mando_ejecutivo import nombre_del_estado

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


@pytest.fixture
def db():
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


@pytest.fixture
def client(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    gestor = UsuarioRecord(id=7, email="gestor@hus.com", rol="AUDITOR", activo=1, nombre="GESTOR")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: gestor
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _expediente(client, db, estado: str, flujo: str) -> dict:
    glosa = GlosaRecord(
        eps="SALUD TOTAL",
        paciente="PACIENTE",
        factura="HUS0000990001",
        codigo_glosa="TA0201",
        valor_objetado=120_000.0,
        etapa="INICIAL",
        estado=estado,
        workflow_state=flujo,
        creado_en=ahora_utc(),
        dictamen="<p>ESCRITO</p>",
    )
    db.add(glosa)
    db.commit()
    r = client.get(f"/glosas/{glosa.id}")
    assert r.status_code == 200, r.text
    return r.json()


# ── El expediente lo dice ────────────────────────────────────────────────


def test_la_que_sigue_abierta_esta_pendiente(client, db):
    e = _expediente(client, db, "RADICADA", "RADICADA")
    assert (e["pendiente"], e["cerrada_como"]) == (True, None)


def test_la_radicada_en_la_entidad_ya_no(client, db):
    """El estado sigue en «RADICADA» (recibida): lo que la cierra está en el flujo."""
    e = _expediente(client, db, "RADICADA", "RADICADA_EN_EPS")
    assert (e["pendiente"], e["cerrada_como"]) == (False, "Radicada en la entidad")


@pytest.mark.parametrize("cerrado", ESTADOS_YA_NO_PENDIENTES)
@pytest.mark.parametrize("donde", ["estado", "flujo"])
def test_nada_de_lo_que_mis_glosas_da_por_cerrado_esta_pendiente(client, db, cerrado, donde):
    estado, flujo = (cerrado, "RADICADA") if donde == "estado" else ("RADICADA", cerrado)
    e = _expediente(client, db, estado, flujo)
    assert e["pendiente"] is False
    assert e["cerrada_como"] == nombre_del_estado(cerrado)


def test_la_ratificada_sigue_pendiente_para_el_motor(client, db):
    """La entidad la ratificó: hay que contestarla otra vez. La tarjeta no le ofrece el
    botón desde antes (su propia lista), y eso no cambia; pero el motor no la da por
    cerrada."""
    e = _expediente(client, db, "RATIFICADA", "RATIFICADA")
    assert (e["pendiente"], e["cerrada_como"]) == (True, None)


# ── La regla, una sola ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    "estado, flujo, por_que",
    [
        ("RADICADA", "RADICADA", ""),
        ("RADICADA", "", ""),
        ("", "", ""),
        (None, None, ""),
        ("RESPONDIDA", "RADICADA", "RESPONDIDA"),
        ("RADICADA", "RADICADA_EN_EPS", "RADICADA_EN_EPS"),
        ("respondida", " radicada_en_eps ", "RESPONDIDA"),  # primero el estado
        ("REQUIERE_SOPORTES", "anulada", "ANULADA"),
        ("RATIFICADA", "RESPONDIDA", "RESPONDIDA"),
    ],
)
def test_por_que_ya_no_falta_contestar(estado, flujo, por_que):
    glosa = SimpleNamespace(estado=estado, workflow_state=flujo)
    assert por_que_ya_no_falta_contestar(glosa) == por_que
    # Nunca dice otra cosa que `le_falta_contestar`.
    assert bool(por_que) == (not le_falta_contestar(glosa))


def test_el_motor_no_deja_pasar_de_radicada_en_la_entidad_a_respondida():
    """Por eso el botón no se ofrece: el clic terminaba en «No se pudo marcar»."""
    from app.services.workflow_service import TRANSICIONES_PERMITIDAS

    desde_radicada = {t.hacia for t in TRANSICIONES_PERMITIDAS if t.desde == "RADICADA_EN_EPS"}
    assert desde_radicada and "RESPONDIDA" not in desde_radicada


# ── La página ────────────────────────────────────────────────────────────


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _en_node(glosas: list[dict]) -> list[str]:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _funcion("_yaNoSeMarcaRespondida")
        + f"var glosas = {json.dumps(glosas)};"
        + "console.log(JSON.stringify(glosas.map(_yaNoSeMarcaRespondida)));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_la_pagina_no_ofrece_el_boton_en_lo_que_el_motor_da_por_cerrado():
    dicho = _en_node(
        [
            # Abierta: se ofrece el botón.
            {"estado": "RADICADA", "pendiente": True, "cerrada_como": None},
            # Radicada en la entidad: no, y dice cómo quedó.
            {"estado": "RADICADA", "pendiente": False, "cerrada_como": "Radicada en la entidad"},
            {"estado": "ANULADA", "pendiente": False, "cerrada_como": "Anulada"},
            # Respondida: no, como siempre; ahora con el nombre que manda el motor.
            {"estado": "RESPONDIDA", "pendiente": False, "cerrada_como": "Respondida"},
        ]
    )
    assert dicho == ["", "Radicada en la entidad", "Anulada", "Respondida"]


def test_la_pagina_sigue_como_antes_con_lo_que_ya_miraba():
    """La ratificada y la aceptada no ofrecían el botón, y siguen sin ofrecerlo aunque el
    motor diga que la ratificada está pendiente. Y con una respuesta de antes, sin el
    dato del motor, la cuenta de siempre."""
    dicho = _en_node(
        [
            {"estado": "RATIFICADA", "pendiente": True, "cerrada_como": None},
            {"estado": "ACEPTADA"},
            {"estado": "RESPONDIDA"},
            {"estado": "RADICADA", "workflow_state": "CONCILIADA"},
            {"estado": "RADICADA"},
            {"estado": "radicada", "workflow_state": "radicada_en_eps"},
            {},
        ]
    )
    assert dicho == ["RATIFICADA", "ACEPTADA", "RESPONDIDA", "RADICADA", "", "", ""]


def test_la_tarjeta_usa_esa_funcion_y_no_su_propia_lista():
    i = HTML.index("async function responderGlosa(")
    tarjeta = HTML[i : HTML.index("\nasync function ", i + 10)]
    assert "var yaCerrada = _yaNoSeMarcaRespondida(g);" in tarjeta
    assert "'RATIFICADA','ACEPTADA'].indexOf(estadoUp)" not in tarjeta
    # El botón sigue ahí para lo que sí se puede marcar.
    assert "marcarFacturaRespondida(' + g.id" in tarjeta
    assert "✓ Esta glosa ya está marcada como ' + yaCerrada + '." in tarjeta
