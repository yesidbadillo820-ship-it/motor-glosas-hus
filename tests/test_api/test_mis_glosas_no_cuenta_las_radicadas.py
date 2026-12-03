"""«Mis glosas» de la página de siempre no cuenta como pendiente lo ya radicado (03-12-2026).

LO QUE PASABA (visto el 25-11-2026 y dejado sin tocar). La lista decidía qué estaba
pendiente con tres estados propios: RESPONDIDA, CONCILIADA y LEVANTADA. Una glosa ya
radicada en la entidad (`RADICADA_EN_EPS`, lo que dejan «Marcar radicada» y los robots),
aceptada, anulada o archivada seguía en la pestaña «Pendientes», y con el plazo corriendo:
salía de primera, con el letrero «⚡ VENCIDA» o «Vence en 2d». Con el tope de 200, además,
le quitaba el cupo a una que sí estaba sin contestar.

LA REGLA. La misma del reloj (`motor_vencimientos.esta_en_juego`): lo que ya no compite
contra el plazo del hospital no está pendiente. El motor lo dice en cada renglón
(`pendiente`) y la página no vuelve a hacer la cuenta por su lado.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services.motor_vencimientos import ESTADOS_CERRADOS

GESTOR = "gestor@hus.com"
PAGINA = Path(__file__).resolve().parents[2] / "static" / "index.html"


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

    gestor = UsuarioRecord(id=7, email=GESTOR, rol="AUDITOR", activo=1, nombre="GESTOR UNO")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: gestor
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _glosa(n: int, estado: str = "RADICADA", flujo: str = "RADICADA", **mas) -> GlosaRecord:
    """Una glosa recibida hace 60 días: si sigue abierta, hoy está vencida."""
    datos = dict(
        eps="SALUD TOTAL",
        paciente="PACIENTE",
        factura=f"HUS{n:07d}",
        codigo_glosa="TA0201",
        valor_objetado=7_200_000.0,
        etapa="INICIAL",
        estado=estado,
        workflow_state=flujo,
        creado_en=ahora_utc(),
        fecha_recepcion=ahora_utc() - timedelta(days=60),
        dias_restantes=2,
        prioridad="VERDE",
        auditor_email=GESTOR,
    )
    datos.update(mas)
    return GlosaRecord(**datos)


def _fila(client, glosa_id: int, **consulta) -> dict:
    lista = client.get("/glosas/mis-asignaciones", params=consulta).json()
    return next(x for x in lista if x["id"] == glosa_id)


def test_la_que_sigue_abierta_esta_pendiente_y_vencida(client, db):
    db.add(_glosa(1))
    db.commit()
    fila = _fila(client, 1)
    assert fila["pendiente"] is True
    assert (fila["motivo_prioridad"], fila["prioridad"]) == ("VENCIDA", "NEGRO")


def test_la_radicada_en_la_entidad_ya_no_esta_pendiente(client, db):
    """La #9449 del 25-11: radicada, y de primera en la lista con «VENCIDA»."""
    db.add(_glosa(1, estado="REQUIERE_SOPORTES", flujo="RADICADA_EN_EPS"))
    db.commit()
    fila = _fila(client, 1)
    assert fila["pendiente"] is False
    assert fila["motivo_prioridad"] == ""
    assert fila["score_urgencia"] == 10
    assert fila["prioridad"] == "VERDE"  # el guardado: ya no se pinta con el plazo de hoy


@pytest.mark.parametrize("cerrado", sorted(ESTADOS_CERRADOS))
@pytest.mark.parametrize("donde", ["estado", "flujo"])
def test_nada_de_lo_que_el_reloj_da_por_cerrado_esta_pendiente(client, db, cerrado, donde):
    db.add(_glosa(1, **{donde: cerrado}))
    db.commit()
    fila = _fila(client, 1)
    assert fila["pendiente"] is False, cerrado
    assert (
        "VENC" not in fila["motivo_prioridad"].upper() and "Vence" not in fila["motivo_prioridad"]
    )
    assert fila["score_urgencia"] <= 10


def test_la_respondida_sigue_sin_estar_pendiente(client, db):
    db.add(_glosa(1, estado="RESPONDIDA", flujo="RESPONDIDA"))
    db.commit()
    assert _fila(client, 1)["pendiente"] is False


def test_la_ratificada_si_esta_pendiente(client, db):
    """La entidad insistió: hay que contestarle otra vez, y el plazo corre."""
    db.add(_glosa(1, estado="RATIFICADA", flujo="RADICADA"))
    db.commit()
    assert _fila(client, 1)["pendiente"] is True


def test_las_radicadas_no_le_quitan_el_cupo_a_las_abiertas(client, db):
    """Con más asignadas que el tope de 200, van primero las que faltan por contestar."""
    for n in range(1, 201):
        db.add(_glosa(n, flujo="RADICADA_EN_EPS", dias_restantes=1))
    for n in range(201, 232):
        db.add(_glosa(n, dias_restantes=50))
    db.commit()
    r = client.get("/glosas/mis-asignaciones")
    filas = r.json()
    assert r.headers["x-total-asignadas"] == "231"
    assert len(filas) == 200
    assert sum(1 for f in filas if f["pendiente"]) == 31


def test_la_copia_vieja_de_una_radicada_no_sale_en_pendientes(client, db):
    """Dos filas de la misma glosa (de antes del arreglo contra duplicados): manda la
    radicada, como ya mandaba la respondida."""
    db.add(_glosa(1, factura="HUS0000001", flujo="RADICADA_EN_EPS"))
    db.add(_glosa(2, factura="HUS0000001"))
    db.commit()
    filas = client.get("/glosas/mis-asignaciones").json()
    assert [(f["id"], f["pendiente"]) for f in filas] == [(1, False)]


def test_la_vista_de_urgentes_no_trae_la_radicada(client, db):
    db.add(_glosa(1, flujo="RADICADA_EN_EPS"))
    db.add(_glosa(2))
    db.commit()
    for vista in ("urgentes", "vencen_hoy"):
        ids = [f["id"] for f in client.get(f"/glosas/mis-asignaciones?vista={vista}").json()]
        assert ids == [2], vista
    respondidas = client.get("/glosas/mis-asignaciones?vista=respondidas").json()
    assert [f["id"] for f in respondidas] == [1]


# ── La página ya no hace la cuenta por su lado ───────────────────────────


def _cuerpo(html: str, inicio: str) -> str:
    i = html.index(inicio)
    return html[i : html.index("\n}\n", i)]


def test_la_pagina_le_pregunta_al_motor_que_esta_pendiente():
    html = PAGINA.read_text(encoding="utf-8")
    regla = _cuerpo(html, "function _misPendiente(g){")
    assert "typeof g.pendiente === 'boolean'" in regla
    for funcion in ("function _filtrarPorEstado(data){", "async function loadMisGlosas(){"):
        cuerpo = _cuerpo(html, funcion)
        assert "_misPendiente(" in cuerpo, funcion
        # La lista de los tres estados ya no se repite en cada sitio.
        assert "'RESPONDIDA','CONCILIADA','LEVANTADA'" not in cuerpo, funcion
