"""La tarjeta «Dictamen ya generado» no ofrece «Marcar factura como RESPONDIDA» cuando el
motor lo va a rechazar (04-12-2026).

LO QUE PASABA (visto de paso el 03-12). Al abrir desde «Mis glosas» una glosa ya radicada
en la entidad, la tarjeta de «Analizar» ofrecía el botón verde «✅ Marcar factura como
RESPONDIDA». El motor no deja hacer ese cambio (de «radicada en la entidad» no se vuelve a
«respondida»), así que el clic terminaba en «No se pudo marcar como respondida». La
tarjeta decidía con cinco estados propios, y una glosa radicada sigue con el estado
«RADICADA» (recibida): lo que la cierra está en el flujo de trabajo, que la ruta ni
mandaba.

LA REGLA. La del propio botón: `WorkflowService.puede_transicionar`, desde el mismo estado
que mira `/workflow/{id}/transicionar`. El expediente dice si el motor dejaría pasar la
glosa a RESPONDIDA (`puede_marcarse_respondida`) y dónde está (`estado_del_flujo`). La
página solo suma eso a los estados que ya miraba.

LO QUE NO SE HIZO. Usar la regla de «Mis glosas» (`le_falta_contestar`, la del reloj). Esa
da por cerrada una glosa aceptada en parte, y a esa el motor sí la deja marcar: el botón
se habría escondido donde hoy funciona.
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
from app.services.workflow_service import TRANSICIONES_PERMITIDAS, WorkflowService

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")
CSP = (Path(__file__).resolve().parents[2] / "static" / "csp-analizar.js").read_text(
    encoding="utf-8"
)

# Los estados del flujo que el motor conoce, y unos que no tienen salida.
ESTADOS = sorted(
    {t.desde for t in TRANSICIONES_PERMITIDAS}
    | {t.hacia for t in TRANSICIONES_PERMITIDAS}
    | {"ANULADA", "ARCHIVADA", "ACEPTADA", "PARCIALMENTE_ACEPTADA", "REQUIERE_SOPORTES"}
)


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


def _glosa(db, estado: str | None, flujo: str | None) -> int:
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
    return glosa.id


def _expediente(client, db, estado: str | None, flujo: str | None) -> dict:
    r = client.get(f"/glosas/{_glosa(db, estado, flujo)}")
    assert r.status_code == 200, r.text
    return r.json()


# ── El expediente lo dice ────────────────────────────────────────────────


def test_la_que_sigue_abierta_se_puede_marcar(client, db):
    e = _expediente(client, db, "RADICADA", "RADICADA")
    assert (e["puede_marcarse_respondida"], e["estado_del_flujo"]) == (True, "Radicada")


def test_la_radicada_en_la_entidad_no(client, db):
    """El estado sigue en «RADICADA» (recibida): lo que la cierra está en el flujo."""
    e = _expediente(client, db, "RADICADA", "RADICADA_EN_EPS")
    assert e["puede_marcarse_respondida"] is False
    assert e["estado_del_flujo"] == "Radicada en la entidad"


def test_la_aceptada_en_parte_se_sigue_pudiendo_marcar(client, db):
    """Para el reloj está cerrada, y «Mis glosas» no la cuenta como pendiente. Pero el
    motor sí la deja pasar a RESPONDIDA: el botón no se le puede quitar."""
    e = _expediente(client, db, "PARCIALMENTE_ACEPTADA", "RADICADA")
    assert e["puede_marcarse_respondida"] is True


def test_sin_flujo_manda_el_estado(client, db):
    assert _expediente(client, db, "RADICADA", None)["puede_marcarse_respondida"] is True
    anulada = _expediente(client, db, "ANULADA", "")
    assert (anulada["puede_marcarse_respondida"], anulada["estado_del_flujo"]) == (False, "Anulada")


@pytest.mark.parametrize("flujo", ESTADOS)
def test_dice_lo_mismo_que_contesta_el_boton(client, db, flujo):
    """El dato del expediente contra lo que hace de verdad la ruta del botón."""
    glosa_id = _glosa(db, "RADICADA", flujo)
    dicho = client.get(f"/glosas/{glosa_id}").json()["puede_marcarse_respondida"]
    r = client.post(f"/workflow/{glosa_id}/transicionar", json={"hacia": "RESPONDIDA"})
    assert (r.status_code == 200) is dicho, (flujo, r.status_code, r.text[:200])


# ── La regla, una sola ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    "estado, flujo, desde",
    [
        ("RADICADA", "RADICADA_EN_EPS", "RADICADA_EN_EPS"),
        ("PARCIALMENTE_ACEPTADA", "RADICADA", "RADICADA"),
        ("ANULADA", "", "ANULADA"),
        ("ANULADA", None, "ANULADA"),
        (None, None, None),
    ],
)
def test_desde_que_estado_se_mueve_la_glosa(estado, flujo, desde):
    glosa = SimpleNamespace(estado=estado, workflow_state=flujo)
    assert WorkflowService.estado_actual(glosa) == desde


def test_transicionar_parte_del_mismo_estado():
    """Si alguien vuelve a escribir la cuenta dentro de `transicionar`, el expediente y el
    botón podrían dejar de decir lo mismo."""
    import inspect

    cuerpo = inspect.getsource(WorkflowService.transicionar)
    assert "estado_actual = WorkflowService.estado_actual(glosa)" in cuerpo
    assert 'getattr(glosa, "workflow_state"' not in cuerpo


def test_de_radicada_en_la_entidad_no_se_vuelve_a_respondida():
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
        _funcion("escHtml")
        + _funcion("_avisoEnVezDeMarcarRespondida")
        + f"var glosas = {json.dumps(glosas)};"
        + "console.log(JSON.stringify(glosas.map(_avisoEnVezDeMarcarRespondida)));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_la_pagina_no_ofrece_el_boton_cuando_el_motor_lo_va_a_rechazar():
    dicho = _en_node(
        [
            # Abierta: se ofrece el botón.
            {"estado": "RADICADA", "puede_marcarse_respondida": True},
            # Aceptada en parte: también, como hasta hoy.
            {"estado": "PARCIALMENTE_ACEPTADA", "puede_marcarse_respondida": True},
            # Radicada en la entidad: no, y dice dónde está.
            {
                "estado": "RADICADA",
                "puede_marcarse_respondida": False,
                "estado_del_flujo": "Radicada en la entidad",
            },
            {
                "estado": "ANULADA",
                "puede_marcarse_respondida": False,
                "estado_del_flujo": "Anulada",
            },
        ]
    )
    assert dicho == [
        "",
        "",
        "Esta glosa está en «Radicada en la entidad». Desde ahí el motor no la pasa a RESPONDIDA.",
        "Esta glosa está en «Anulada». Desde ahí el motor no la pasa a RESPONDIDA.",
    ]


def test_la_pagina_sigue_como_antes_con_lo_que_ya_miraba():
    """El aviso de siempre, letra por letra. La ratificada no ofrecía el botón y sigue sin
    ofrecerlo, aunque el motor sí la dejaría pasar. Y con una respuesta de antes, sin el
    dato del motor, la cuenta de siempre."""
    ya = "✓ Esta glosa ya está marcada como {}. No hace falta volver a marcarla."
    dicho = _en_node(
        [
            {"estado": "RESPONDIDA", "puede_marcarse_respondida": False},
            {"estado": "RATIFICADA", "puede_marcarse_respondida": True},
            {"estado": "ACEPTADA"},
            {"estado": "RADICADA", "workflow_state": "CONCILIADA"},
            {"estado": "RADICADA"},
            {"estado": "radicada", "workflow_state": "radicada_en_eps"},
            {},
        ]
    )
    assert dicho == [
        ya.format("RESPONDIDA"),
        ya.format("RATIFICADA"),
        ya.format("ACEPTADA"),
        ya.format("RADICADA"),
        "",
        "",
        "",
    ]


def test_el_nombre_del_estado_no_entra_como_codigo_de_la_pagina():
    (dicho,) = _en_node(
        [{"estado": "X", "puede_marcarse_respondida": False, "estado_del_flujo": "<b>a</b>"}]
    )
    assert "<b>" not in dicho and "&lt;b&gt;a&lt;/b&gt;" in dicho


def test_sin_nombre_del_flujo_dice_el_estado():
    (dicho,) = _en_node([{"estado": "anulada", "puede_marcarse_respondida": False}])
    assert dicho == "Esta glosa está en «ANULADA». Desde ahí el motor no la pasa a RESPONDIDA."


def test_la_tarjeta_usa_esa_funcion_y_no_su_propia_lista():
    i = HTML.index("async function responderGlosa(")
    tarjeta = HTML[i : HTML.index("\nasync function ", i + 10)]
    assert "var enVezDelBoton = _avisoEnVezDeMarcarRespondida(g);" in tarjeta
    assert "'RATIFICADA','ACEPTADA'].indexOf(estadoUp)" not in tarjeta
    # El botón sigue ahí para lo que sí se puede marcar. Desde el #1534 (CSP)
    # va por data-pa-accion, sin onclick; csp-analizar.js llama a la función.
    assert 'data-pa-accion="marcar-respondida" data-pa-dato="\' + g.id' in tarjeta
    assert "marcarFacturaRespondida(id, factura, el)" in CSP
