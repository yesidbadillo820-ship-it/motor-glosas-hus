"""Rehacer la IA de una importación, sin correo (03-11-2026).

Yesid, 03-11-2026: «quiero rehacer estas glosas pero que no les llegue al correo
a ningun gestor» y «no voy a poner a re analizar 360 facturas una por una».
Después de los arreglos del día (#1051–#1053) los escritos que la IA ya había
hecho no cambian solos.

Lo que se rehace: lo que escribió la IA del lote y nadie ha tocado. Lo que NO:
- lo que tiene una decisión (aceptado, código de respuesta, nota crédito,
  radicada: `decision_ya_tomada`);
- lo que un gestor trabajó (tiene versiones guardadas por una persona);
- lo que espera soportes o al gestor, incluida la regla del coordinador de las
  de más de $2 millones (directiva de mayo de 2026): esas se hacen en Analizar.
Antes de rehacer, el escrito de hoy queda guardado como versión. Nunca manda
correo: ni el resumen ni el Excel-respuesta.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import DictamenVersionRecord, GlosaRecord
from tests.test_api.test_recepcion_la_pagina_no_promete_lo_que_no_hace import (
    _cliente,
    _glosa,
    _importacion,
    _requiere_soportes,
)


@pytest.fixture
def Session():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    yield sessionmaker(bind=eng)
    eng.dispose()


@pytest.fixture(autouse=True)
def _registro_limpio():
    from app.services import lotes_recepcion

    lotes_recepcion._vaciar_para_pruebas()
    yield
    lotes_recepcion._vaciar_para_pruebas()


@pytest.fixture
def lanzados(monkeypatch):
    from app.services import lotes_recepcion

    hechos = []
    monkeypatch.setattr(lotes_recepcion, "_lanzar", lambda **plan: hechos.append(plan))
    return hechos


ESCRITO = "<p>" + "ESE HUS NO ACEPTA LA GLOSA, ESCRITO DEL LOTE. " * 8 + "</p>"


def _escrita(gid, **kw):
    g = _glosa(gid, ESCRITO, "RESPONDIDA", **kw)
    g.modelo_ia = "groq/openai/gpt-oss-120b [degradado]"
    g.workflow_state = "BORRADOR"
    return g


def _armar(Session):
    s = Session()
    s.add_all(
        [
            _escrita(1),
            _escrita(2),
            _escrita(3, codigo_respuesta="RE9901"),  # ya decidida
            _escrita(4),  # la trabajó un gestor
            _glosa(5, _requiere_soportes(), "REQUIERE_SOPORTES"),  # alta cuantía
            _importacion([1, 2, 3, 4, 5], estado="LISTO"),
        ]
    )
    s.add(
        DictamenVersionRecord(
            glosa_id=4,
            dictamen_html="<p>a mano</p>",
            accion="REFINAR",
            autor_email="gestor@hus.com",
        )
    )
    s.commit()
    s.close()


def test_cuantas_dice_antes_de_hacer_nada(Session, lanzados):
    _armar(Session)
    c, app = _cliente(Session)
    try:
        r = c.get("/glosas/importar-recepcion/11/rehacer-ia").json()
    finally:
        app.dependency_overrides.clear()
    assert r["glosas"] == 2 and r["minutos_aprox"] >= 1
    assert not lanzados


def test_rehace_solo_lo_de_la_ia_y_sin_correo(Session, lanzados):
    _armar(Session)
    c, app = _cliente(Session, rol="COORDINADOR")
    try:
        r = c.post("/glosas/importar-recepcion/11/rehacer-ia")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200, r.text
    assert r.json()["relanzadas"] == 2 and r.json()["manda_correo"] is False
    (plan,) = lanzados
    assert plan["ids_ia"] == [1, 2]
    assert plan["mandar_correo"] is False and plan["rehacer"] is True
    s = Session()
    # El escrito de hoy quedó guardado como versión, para poder volver a él.
    guardadas = (
        s.query(DictamenVersionRecord).filter(DictamenVersionRecord.glosa_id.in_([1, 2])).all()
    )
    assert len(guardadas) == 2 and all(v.dictamen_html == ESCRITO for v in guardadas)
    assert s.get(GlosaRecord, 1).dictamen == ESCRITO  # lo reescribe la IA, no esto
    s.close()


def test_un_auditor_no_lo_puede_lanzar(Session, lanzados):
    _armar(Session)
    c, app = _cliente(Session, rol="AUDITOR")
    try:
        assert c.post("/glosas/importar-recepcion/11/rehacer-ia").status_code == 403
    finally:
        app.dependency_overrides.clear()
    assert not lanzados


def test_el_lote_le_pasa_el_rehacer_a_cada_glosa(monkeypatch):
    import asyncio

    from app.services import auto_responder_service as ar

    vistos = []

    async def falso(gid, rehacer=False):
        vistos.append((gid, rehacer))
        return {"glosa_id": gid, "estado": "RESPONDIDA"}

    monkeypatch.setattr(ar, "procesar_glosa_id", falso)
    asyncio.run(ar.procesar_lote([1, 2], rehacer=True))
    assert sorted(vistos) == [(1, True), (2, True)]


def test_una_segunda_vez_no_cuenta_la_version_que_guardo_el_lote(Session, lanzados):
    _armar(Session)
    s = Session()
    s.add(
        DictamenVersionRecord(
            glosa_id=1, dictamen_html="<p>x</p>", accion="ANTES_DE_REHACER", autor_email="lote"
        )
    )
    s.commit()
    s.close()
    from app.services import lotes_recepcion
    from app.models.db import ImportacionRecepcionRecord

    s = Session()
    rec = s.get(ImportacionRecepcionRecord, 11)
    assert lotes_recepcion.glosas_por_rehacer(s, rec) == [1, 2]
    s.close()
