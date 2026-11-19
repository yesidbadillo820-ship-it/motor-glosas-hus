"""La glosa en $0 no va a la IA hasta que tenga su valor (19-11-2026, PN-58).

Yesid, sobre P-112 (el rescate de las 6 a. m. y el botón «Retomar la IA»
podían mandar a la IA una glosa en $0, la que llega en una hoja de recepción
sin la columna del valor), escogió «Sí, saltarlas»: «No van a la IA hasta que
tengan su valor; quedan con su letrero para completarlas». Cada escrito cuesta.

Lo que se cuida aquí:
- el rescate de las 6 a. m. no la busca (ni en $0 ni sin valor);
- «Retomar la IA» no la relanza;
- la que sí tiene su valor sigue entrando, como antes;
- la glosa en $0 queda con su letrero: no se toca.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaRecord
from app.services.ia_auditora_proactiva import glosas_sin_responder
from app.services.lotes_recepcion import glosas_por_retomar
from app.services.recepcion_service import dictamen_pendiente
from tests.test_api.test_recepcion_la_pagina_no_promete_lo_que_no_hace import _importacion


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


def _glosa(db, valor, **kw) -> GlosaRecord:
    base = dict(
        eps="NUEVA EPS",
        paciente="N/A",
        factura="HUS0000549217",
        codigo_glosa="TA0201",
        valor_objetado=valor,
        estado="RADICADA",
        dictamen=dictamen_pendiente(),
        modelo_ia="importacion_recepcion",
        creado_en=datetime.now(),
        fecha_vencimiento=datetime.now() + timedelta(days=12),
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


class TestElRescateDeLas6:
    @pytest.mark.parametrize("valor", [0.0, None])
    def test_la_glosa_sin_valor_no_entra(self, db, valor):
        _glosa(db, valor)
        assert glosas_sin_responder(db, limite=50) == []

    def test_la_que_tiene_su_valor_si_entra(self, db):
        con = _glosa(db, 35_136.0)
        _glosa(db, 0.0, factura="HUS0000549218")
        assert [g.id for g in glosas_sin_responder(db, limite=50)] == [con.id]


class TestRetomarLaIA:
    def test_solo_relanza_las_que_tienen_su_valor(self, db):
        con = _glosa(db, 125_000.0)
        en_cero = _glosa(db, 0.0, factura="HUS0000549218")
        sin_valor = _glosa(db, None, factura="HUS0000549219")
        rec = _importacion([con.id, en_cero.id, sin_valor.id])
        db.add(rec)
        db.commit()

        assert glosas_por_retomar(db, rec) == [con.id]

    def test_la_glosa_en_cero_queda_con_su_letrero(self, db):
        en_cero = _glosa(db, 0.0)
        rec = _importacion([en_cero.id])
        db.add(rec)
        db.commit()

        assert glosas_por_retomar(db, rec) == []
        db.refresh(en_cero)
        assert en_cero.dictamen == dictamen_pendiente()
