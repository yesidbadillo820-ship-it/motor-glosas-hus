"""690 glosas por $137.608.356 se quedaron sin contestar y nada iba a volver.

QUÉ PASÓ (17-09-2026). Yesid importó 693 glosas de recepción al motor y
exportó el resultado. Salieron así:

    ESTADO IA     RADICADA      690
                  RESPONDIDA      3

    RESPUESTA IA  «Glosa importada desde recepción.
                   Pendiente de análisis y respuesta por el gestor asignado.»

Noventa letras, la misma frase 690 veces. $137.608.356 sin una sola respuesta,
con once glosas venciendo el 29 de septiembre y 504 el 6 de octubre.

EL LOTE QUE NO TERMINÓ. Al importar, el motor lanza el auto-respondedor sobre
las glosas nuevas. Ese lote sí distingue el relleno de una respuesta y no lo
salta. Pero corre **dentro del proceso del motor**, de a dos glosas a la vez:
693 glosas son horas. Si el motor se reinicia en el medio —un autodespliegue
basta— el lote muere y no queda rastro de por dónde iba.

EL RESCATE QUE NO PODÍA RESCATAR. Para eso existe el pre-análisis de las 6
a. m. (y el botón `POST /admin/pre-analisis`): busca glosas pendientes y las
contesta. Buscaba así:

    dictamen IS NULL  OR  dictamen = ''

Y estas glosas **tienen** dictamen: tienen el letrero. Nunca entraban. Las
únicas que necesitaban el rescate eran exactamente las que el rescate no podía
ver, y ahí se quedaban — no un día: para siempre, porque el lote de la
importación sólo corre al importar.

Es el mismo defecto de siempre en este motor, con otra cara: **un campo que
dice que hay algo donde no hay nada**. Igual que «al día» con el motor
sirviendo código viejo, e igual que «está el soporte» cuando el soporte no
prueba lo que la causal pide.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaRecord
from app.services.detector_requiere_soportes import (
    FRASES_PLACEHOLDER,
    es_placeholder,
)
from app.services.ia_auditora_proactiva import glosas_sin_responder
from app.services.recepcion_service import dictamen_pendiente

RESPUESTA_DE_VERDAD = (
    "<p>ARGUMENTACIÓN JURÍDICA</p><p>SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA "
    "GLOSA. EL VALOR FACTURADO CORRESPONDE A LA TARIFA PACTADA EN EL CONTRATO "
    "VIGENTE Y SE ENCUENTRA SOPORTADO EN LA HISTORIA CLÍNICA APORTADA.</p>"
)


@pytest.fixture
def db():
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


def _glosa(db, **kw) -> GlosaRecord:
    base = dict(
        eps="COOSALUD ENTIDAD PROMOTORA DE SALUD",
        factura="HUS0000549217",
        codigo_glosa="TA0201",
        valor_objetado=35_136.0,
        estado="RADICADA",
        creado_en=datetime.now(),
        fecha_vencimiento=datetime.now() + timedelta(days=12),
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


# ── Lo que el rescate tiene que ver ──────────────────────────────────────


def test_la_glosa_con_el_letrero_del_importador_entra_al_rescate(db):
    """La prueba que faltaba. El letrero se arma con la función de verdad."""
    g = _glosa(db, dictamen=dictamen_pendiente())
    encontradas = glosas_sin_responder(db, limite=50)
    assert [x.id for x in encontradas] == [g.id], (
        "El pre-análisis tiene que ver la glosa que el importador dejó con el "
        "letrero: es la única forma de que alguien vuelva por ella."
    )


def test_tambien_con_la_observacion_del_tecnico_pegada(db):
    """El letrero a veces lleva un aviso del técnico enganchado atrás."""
    nota = (
        '<div style="margin-top:10px"><b>⚠ Observación técnico:</b> '
        "Verificar contrato vigente</div>"
    )
    g = _glosa(db, dictamen=dictamen_pendiente(nota))
    assert [x.id for x in glosas_sin_responder(db, limite=50)] == [g.id]


def test_el_campo_vacio_y_el_nulo_siguen_entrando(db):
    """Lo que ya funcionaba tiene que seguir funcionando."""
    a = _glosa(db, dictamen=None)
    b = _glosa(db, dictamen="")
    assert {x.id for x in glosas_sin_responder(db, limite=50)} == {a.id, b.id}


def test_una_respuesta_de_verdad_no_se_vuelve_a_procesar(db):
    """Si ya hay dictamen, el rescate no lo pisa ni quema tokens de nuevo."""
    _glosa(db, dictamen=RESPUESTA_DE_VERDAD)
    assert glosas_sin_responder(db, limite=50) == []


def test_las_tres_situaciones_juntas_como_llegaron_del_cargue(db):
    """693 importadas: 690 con el letrero y 3 contestadas."""
    con_letrero = [_glosa(db, dictamen=dictamen_pendiente()).id for _ in range(690)]
    for _ in range(3):
        _glosa(db, dictamen=RESPUESTA_DE_VERDAD)
    encontradas = glosas_sin_responder(db, limite=1000)
    assert len(encontradas) == 690
    assert {x.id for x in encontradas} == set(con_letrero)


# ── Que ninguna frase del letrero se quede sin su patrón SQL ─────────────


@pytest.mark.parametrize("frase", FRASES_PLACEHOLDER)
def test_cada_frase_del_letrero_la_encuentra_la_base_de_datos(db, frase):
    """Las frases viven en Python y los patrones en SQL: se pueden separar.

    Por eso cada frase se guarda en una base de verdad y se consulta con la
    consulta de verdad — con tildes, que es donde SQL se rompe.
    """
    g = _glosa(db, dictamen=f"<div>{frase.capitalize()} y algo más.</div>")
    assert [x.id for x in glosas_sin_responder(db, limite=50)] == [g.id], (
        f"«{frase}» la reconoce Python pero no la base de datos: le falta su "
        "patrón en PATRONES_PLACEHOLDER_SQL."
    )


def test_python_y_sql_dicen_lo_mismo_del_letrero_del_importador():
    d = dictamen_pendiente()
    assert es_placeholder(d)
    assert not es_placeholder(RESPUESTA_DE_VERDAD)
    assert not es_placeholder("")
    assert not es_placeholder(None)


# ── Los demás filtros no se aflojaron ────────────────────────────────────


def test_una_glosa_ya_contestada_por_estado_no_vuelve(db):
    _glosa(db, dictamen=dictamen_pendiente(), estado="RESPONDIDA")
    _glosa(db, dictamen=dictamen_pendiente(), estado="CONCILIADA")
    assert glosas_sin_responder(db, limite=50) == []


def test_lo_viejo_de_mas_de_30_dias_no_se_reabre(db):
    _glosa(db, dictamen=dictamen_pendiente(), creado_en=datetime.now() - timedelta(days=45))
    assert glosas_sin_responder(db, limite=50) == []


def test_primero_lo_que_vence_antes(db):
    tarde = _glosa(db, dictamen=None, fecha_vencimiento=datetime.now() + timedelta(days=20))
    pronto = _glosa(db, dictamen=None, fecha_vencimiento=datetime.now() + timedelta(days=2))
    assert [x.id for x in glosas_sin_responder(db, limite=50)] == [pronto.id, tarde.id]


def test_el_limite_se_respeta(db):
    for _ in range(5):
        _glosa(db, dictamen=dictamen_pendiente())
    assert len(glosas_sin_responder(db, limite=3)) == 3
