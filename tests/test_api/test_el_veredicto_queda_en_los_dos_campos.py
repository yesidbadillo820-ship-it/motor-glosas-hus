"""Marcar el veredicto de la EPS tiene que quedar en los DOS campos.

El motor está partido en dos mitades que preguntan lo mismo de distinta forma:

  · `estado`        — lo leen el precedente interno del puntaje de confianza,
                      el banco de argumentos ganadores (few_shot_gold) y el
                      conciliador.
  · `decision_eps`  — lo leen la plata recuperada, el tablero de gerencia, el
    `fecha_decision_eps`  ranking de gestores, el modelo que predice
                      ratificaciones y la búsqueda de precedentes del RAG.

Hasta el 14-09-2026 marcar una glosa como LEVANTADA escribía solo `estado`.
O sea: el auditor marcaba cien glosas y la pantalla de plata recuperada seguía
en cero, el tablero mostraba 0 % de éxito y el ranking de gestores salía
vacío — sin que nada avisara de que faltaba la mitad del registro.

Estas pruebas están para que no vuelva a pasar, porque el síntoma es
silencioso: todo "funciona", solo que los números se quedan quietos.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.repositories.glosa_repository import (
    ESTADOS_CON_VEREDICTO_EPS,
    GlosaRepository,
    sellar_veredicto_eps,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def usuario_auditor():
    return UsuarioRecord(id=1, email="auditor@hus.com", rol="AUDITOR", activo=1)


def _glosa(db, estado="RESPONDIDA", **extra):
    campos = {
        "eps": "COOSALUD",
        "paciente": "P",
        "codigo_glosa": "TA0201",
        "valor_objetado": 146400,
        "etapa": "INICIAL",
        "estado": estado,
        "creado_en": ahora_utc(),
    }
    campos.update(extra)
    g = GlosaRecord(**campos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


@pytest.fixture
def client(db_session, usuario_auditor):
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario_auditor
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario_auditor
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ─── El sello, por dentro ────────────────────────────────────────────────────


@pytest.mark.parametrize("estado", sorted(ESTADOS_CON_VEREDICTO_EPS))
def test_los_cuatro_veredicos_finales_se_sellan(db_session, estado):
    g = _glosa(db_session)

    sellar_veredicto_eps(g, estado)

    assert g.decision_eps == estado
    assert g.fecha_decision_eps is not None


@pytest.mark.parametrize("estado", ["RADICADA", "BORRADOR", "EN_REVISION", "RESPONDIDA"])
def test_un_estado_que_no_es_veredicto_no_se_sella(db_session, estado):
    # RESPONDIDA es "ya contestamos", no "la EPS decidió". Si se sellara, la
    # plata recuperada contaría como decidido algo que sigue en el aire.
    g = _glosa(db_session)

    sellar_veredicto_eps(g, estado)

    assert g.decision_eps is None
    assert g.fecha_decision_eps is None


def test_no_le_pisa_la_fecha_a_quien_ya_la_sabia(db_session):
    # Si la EPS decidió hace tres semanas y alguien anotó esa fecha, registrar
    # el veredicto hoy no puede moverla: el dato bueno es el de ella.
    de_verdad = ahora_utc().replace(year=2025)
    g = _glosa(db_session, fecha_decision_eps=de_verdad)

    sellar_veredicto_eps(g, "LEVANTADA")

    assert g.decision_eps == "LEVANTADA"
    # SQLite devuelve la fecha sin zona horaria; lo que importa es que sea la
    # misma que ya estaba y no la de hoy.
    guardada = g.fecha_decision_eps
    assert guardada.replace(tzinfo=None) == de_verdad.replace(tzinfo=None)
    assert guardada.year == 2025


def test_no_se_inventa_la_plata_recuperada(db_session):
    # Que la EPS levante la glosa no dice cuánta plata entró. `plata_recuperada`
    # avisa cuando falta; suponer que es el objetado sería inventarse el dato.
    g = _glosa(db_session, valor_objetado=146400)

    sellar_veredicto_eps(g, "LEVANTADA")

    assert (g.valor_recuperado or 0) == 0


def test_el_sello_aguanta_minusculas_y_espacios(db_session):
    g = _glosa(db_session)

    sellar_veredicto_eps(g, "  levantada  ")

    assert g.decision_eps == "LEVANTADA"


# ─── Por el repositorio ──────────────────────────────────────────────────────


def test_actualizar_estado_sella_el_veredicto(db_session):
    g = _glosa(db_session)
    repo = GlosaRepository(db_session)

    repo.actualizar_estado(g.id, "LEVANTADA", responsable="auditor@hus.com")

    db_session.refresh(g)
    assert g.estado == "LEVANTADA"
    assert g.decision_eps == "LEVANTADA"
    assert g.fecha_decision_eps is not None


def test_actualizar_estado_a_en_revision_no_sella(db_session):
    g = _glosa(db_session)
    repo = GlosaRepository(db_session)

    repo.actualizar_estado(g.id, "EN_REVISION")

    db_session.refresh(g)
    assert g.estado == "EN_REVISION"
    assert g.decision_eps is None


# ─── Por las dos puertas de la web ───────────────────────────────────────────


def test_patch_de_una_glosa_deja_los_dos_campos(client, db_session):
    g = _glosa(db_session)

    r = client.patch(f"/glosas/{g.id}/estado", params={"nuevo_estado": "LEVANTADA"})

    assert r.status_code == 200
    db_session.refresh(g)
    assert g.estado == "LEVANTADA"
    assert g.decision_eps == "LEVANTADA", "el tablero y la plata recuperada leen este campo"
    assert g.fecha_decision_eps is not None


def test_marcar_de_a_muchas_deja_los_dos_campos(client, db_session):
    # Es la forma en que se van a marcar las glosas viejas: de a montones.
    glosas = [_glosa(db_session) for _ in range(3)]
    ids = [g.id for g in glosas]

    r = client.post(
        "/glosas/bulk-actualizar-estado",
        json={"glosa_ids": ids, "nuevo_estado": "LEVANTADA", "nota": "mesa de pruebas"},
    )

    assert r.status_code == 200
    assert r.json()["actualizadas"] == 3
    for g in glosas:
        db_session.refresh(g)
        assert g.estado == "LEVANTADA"
        assert g.decision_eps == "LEVANTADA"
        assert g.fecha_decision_eps is not None


def test_marcar_ratificada_de_a_muchas_tambien_sella(client, db_session):
    # RATIFICADA alimenta el modelo que predice cuáles se van a ratificar y el
    # ranking de EPS más duras. Sin `decision_eps` ninguno de los dos aprende.
    g = _glosa(db_session)

    r = client.post(
        "/glosas/bulk-actualizar-estado",
        json={"glosa_ids": [g.id], "nuevo_estado": "RATIFICADA"},
    )

    assert r.status_code == 200
    db_session.refresh(g)
    assert g.decision_eps == "RATIFICADA"


def test_devolver_a_en_revision_de_a_muchas_no_sella(client, db_session):
    g = _glosa(db_session)

    r = client.post(
        "/glosas/bulk-actualizar-estado",
        json={"glosa_ids": [g.id], "nuevo_estado": "EN_REVISION"},
    )

    assert r.status_code == 200
    db_session.refresh(g)
    assert g.decision_eps is None
