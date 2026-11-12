"""El contestado automático anota cuándo escribió la respuesta (P-194, 11-11-2026).

CASO REAL. Yesid corrió en el PC, el 11-11-2026, una consulta sobre 100 glosas
RESPONDIDAS: ninguna tenía la fecha del escrito (`dictamen_generado_en`). Las
había contestado el motor solo, al importarlas, y ese camino dejaba el escrito
y el estado pero no la fecha. Sin ella:
- lo de Inicio que va por la fecha del escrito (las normas más citadas, el
  caso del mes) no las veía;
- el candado de «escrito desactualizado» no las podía revisar por fecha.

Yesid, 11-11-2026: «bueno arregla y corrige lo pendiente».

Lo que se cuida:
- los tres caminos que escriben una respuesta (el texto fijo, la glosa gemela
  y la IA) dejan la fecha;
- un letrero («requiere soportes») no es un escrito: no lleva fecha, y si la
  glosa traía una de un escrito anterior, se le quita;
- volver a subir la recepción decide igual que antes si la glosa ya se trabajó;
- un texto fijo (extemporánea o ratificada) no queda «desactualizado» porque
  después se carguen tarifas: no cita ninguna. Sin esto, anotar la fecha habría
  frenado la radicación de esas respuestas en cada cargue de tarifas.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaRecord

RESPUESTA = "<p>" + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8 + "</p>"
LETRERO = "<div><b>REQUIERE SOPORTES</b> Falta la historia clínica.</div>"
TEXTO_DE_LA_GLOSA = "TA0201 TARIFAS: SE OBJETA EL MAYOR VALOR COBRADO EN LA CONSULTA 890201."


@pytest.fixture
def Session():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    yield sessionmaker(bind=eng)
    eng.dispose()


@pytest.fixture
def motor(Session, monkeypatch):
    """El contestado automático con la base de la prueba, sin índice de
    soportes y sin llamar a ninguna IA. Cada prueba escoge el camino."""
    import app.database as _database
    from app.services import auto_responder_service as ar
    from app.services import detector_requiere_soportes as detector
    from app.services import soportes_autodiscovery_service as sas
    from app.services import texto_fijo_detector

    class _SinIndice:
        def lookup(self, *_a, **_k):
            return []

    async def _caliente(*_a, **_k):
        return None

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinIndice())
    monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
    monkeypatch.setattr(_database, "SessionLocal", Session)
    monkeypatch.setattr(ar, "_IA_SOLO_COMPLEJAS", False)
    # Por defecto nada se resuelve sin IA: cada prueba abre su camino.
    monkeypatch.setattr(detector, "evaluar", lambda **_k: {"requiere": False})
    monkeypatch.setattr(texto_fijo_detector, "aplicar_texto_fijo_si_corresponde", lambda _g: None)
    monkeypatch.setattr(ar, "_buscar_dictamen_gemelo", lambda *_a, **_k: None)

    class _IA:
        veces = 0

        def __init__(self, **_k):
            pass

        async def analizar(self, _entrada, contexto_pdf=""):
            _IA.veces += 1
            return SimpleNamespace(
                dictamen=RESPUESTA, modelo_ia="ia-de-prueba", score=88, codigo_glosa="TA0201"
            )

    import app.services.glosa_service as glosa_service

    monkeypatch.setattr(glosa_service, "GlosaService", _IA)

    def correr(gid, **kw):
        return asyncio.run(ar.procesar_glosa_id(gid, **kw))

    return SimpleNamespace(
        correr=correr, ar=ar, detector=detector, fijo=texto_fijo_detector, ia=_IA
    )


def _importada(Session, **kw) -> int:
    """Una glosa como la deja la importación de recepción: con su letrero, sin
    fecha de escrito."""
    campos = dict(
        eps="ENTIDAD FICTICIA",
        paciente="PACIENTE FICTICIO",
        factura=None,
        codigo_glosa="TA0201",
        valor_objetado=120000.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RADICADA",
        workflow_state="RADICADA",
        dictamen="<p>PENDIENTE DE ANÁLISIS</p>",
        modelo_ia="importacion_recepcion",
        texto_glosa_original=TEXTO_DE_LA_GLOSA,
    )
    campos.update(kw)
    s = Session()
    g = GlosaRecord(**campos)
    s.add(g)
    s.commit()
    gid = g.id
    s.close()
    return gid


def _leer(Session, gid) -> GlosaRecord:
    s = Session()
    g = s.get(GlosaRecord, gid)
    s.expunge(g)
    s.close()
    return g


def _hace_poco(cuando) -> bool:
    if cuando is None:
        return False
    if cuando.tzinfo is None:  # SQLite la devuelve sin zona
        cuando = cuando.replace(tzinfo=timezone.utc)
    return abs(datetime.now(timezone.utc) - cuando) < timedelta(minutes=2)


def test_la_respuesta_de_la_ia_queda_con_su_fecha(Session, motor):
    gid = _importada(Session)
    assert _leer(Session, gid).dictamen_generado_en is None
    r = motor.correr(gid)
    g = _leer(Session, gid)
    assert r["estado"] == "RESPONDIDA" and g.estado == "RESPONDIDA"
    assert g.dictamen == RESPUESTA and g.workflow_state == "BORRADOR"
    assert _hace_poco(g.dictamen_generado_en)


def test_el_texto_fijo_queda_con_su_fecha(Session, motor, monkeypatch):
    fijo = {
        "tipo": "EXTEMPORANEA",
        "dictamen_html": "<p>ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA. " + "TEXTO FIJO. " * 30 + "</p>",
        "estado_sugerido": "EXTEMPORANEA",
        "modelo_ia": "pre-analisis/texto_fijo/EXTEMPORANEA",
    }
    monkeypatch.setattr(motor.fijo, "aplicar_texto_fijo_si_corresponde", lambda _g: fijo)
    gid = _importada(Session, estado="EXTEMPORANEA", workflow_state="EXTEMPORANEA")
    r = motor.correr(gid)
    g = _leer(Session, gid)
    assert r["estado"] == "EXTEMPORANEA" and g.dictamen == fijo["dictamen_html"]
    assert _hace_poco(g.dictamen_generado_en)
    assert motor.ia.veces == 0


def test_la_respuesta_copiada_de_una_glosa_gemela_queda_con_su_fecha(Session, motor, monkeypatch):
    motor.ia.veces = 0
    monkeypatch.setattr(
        motor.ar,
        "_buscar_dictamen_gemelo",
        lambda *_a, **_k: {"glosa_id": 77, "dictamen": RESPUESTA, "codigo_respuesta": "RE9901"},
    )
    gid = _importada(Session)
    r = motor.correr(gid)
    g = _leer(Session, gid)
    assert r["estado"] == "REUSO_GEMELO" and g.modelo_ia == "cache_gemela/77"
    assert g.estado == "RESPONDIDA" and _hace_poco(g.dictamen_generado_en)
    assert motor.ia.veces == 0


def test_un_letrero_no_es_un_escrito_y_no_lleva_fecha(Session, motor, monkeypatch):
    monkeypatch.setattr(
        motor.detector, "evaluar", lambda **_k: {"requiere": True, "motivo": "falta historia"}
    )
    monkeypatch.setattr(motor.detector, "mensaje_para_dictamen", lambda *_a, **_k: LETRERO)
    gid = _importada(Session)
    r = motor.correr(gid)
    g = _leer(Session, gid)
    assert r["estado"] == "REQUIERE_SOPORTES" and g.dictamen == LETRERO
    assert g.dictamen_generado_en is None


def test_al_rehacer_si_ahora_pide_soportes_se_quita_la_fecha_del_escrito_viejo(
    Session, motor, monkeypatch
):
    # El lote la contestó (con fecha). Al rehacer, el motor ve que faltan
    # soportes y pone el letrero: la fecha del escrito que ya no está no puede
    # quedarse, o el motor diría que hay un escrito de ese día.
    gid = _importada(Session)
    motor.correr(gid)
    assert _hace_poco(_leer(Session, gid).dictamen_generado_en)
    monkeypatch.setattr(
        motor.detector, "evaluar", lambda **_k: {"requiere": True, "motivo": "falta historia"}
    )
    monkeypatch.setattr(motor.detector, "mensaje_para_dictamen", lambda *_a, **_k: LETRERO)
    r = motor.correr(gid, rehacer=True)
    g = _leer(Session, gid)
    assert r["estado"] == "REQUIERE_SOPORTES"
    assert g.dictamen == LETRERO and g.dictamen_generado_en is None


def test_la_que_ya_tiene_respuesta_no_se_toca_ni_cambia_de_fecha(Session, motor):
    antes = datetime(2026, 9, 1, 12, 0, tzinfo=timezone.utc)
    gid = _importada(Session, dictamen=RESPUESTA, estado="RESPONDIDA", dictamen_generado_en=antes)
    motor.ia.veces = 0
    r = motor.correr(gid)
    g = _leer(Session, gid)
    assert r["estado"] == "YA_PROCESADA" and motor.ia.veces == 0
    assert g.dictamen_generado_en.replace(tzinfo=timezone.utc) == antes


def test_volver_a_subir_la_recepcion_decide_igual_que_antes(Session, motor, monkeypatch):
    """`glosa_ya_trabajada` usa la falta de fecha para reconocer el texto fijo
    que puso la importación y nadie ha tocado. Anotar la fecha en el contestado
    automático no cambia ninguna de sus respuestas."""
    from app.services.recepcion_service import MODELO_IMPORTACION, glosa_ya_trabajada

    encabezado = "RESPUESTA A GLOSA RATIFICADA"
    # 1. Como la dejó la importación: el texto fijo, sin fecha → se puede rehacer.
    gid = _importada(
        Session,
        estado="RATIFICADA",
        workflow_state="RATIFICADA",
        dictamen=f"<p>{encabezado}. " + "TEXTO DE LA IMPORTACIÓN. " * 20 + "</p>",
        modelo_ia=MODELO_IMPORTACION,
    )
    assert glosa_ya_trabajada(_leer(Session, gid)) is False

    # 2. El contestado automático le pone su texto fijo: ya está trabajada. Lo
    #    estaba antes de este arreglo (por el modelo) y lo sigue estando.
    fijo = {
        "tipo": "RATIFICADA",
        "dictamen_html": f"<p>{encabezado}. ESE HUS NO ACEPTA GLOSA RATIFICADA. "
        + "TEXTO FIJO. " * 30
        + "</p>",
        "estado_sugerido": "RATIFICADA",
        "modelo_ia": "pre-analisis/texto_fijo/RATIFICADA",
    }
    monkeypatch.setattr(motor.fijo, "aplicar_texto_fijo_si_corresponde", lambda _g: fijo)
    motor.correr(gid, rehacer=True)
    g = _leer(Session, gid)
    assert _hace_poco(g.dictamen_generado_en)
    assert glosa_ya_trabajada(g) is True
    g.dictamen_generado_en = None  # como quedaba antes del arreglo
    assert glosa_ya_trabajada(g) is True

    # 3. La que contestó la IA: trabajada, con fecha o sin ella.
    otra = _importada(Session)
    monkeypatch.setattr(motor.fijo, "aplicar_texto_fijo_si_corresponde", lambda _g: None)
    motor.correr(otra)
    g = _leer(Session, otra)
    assert glosa_ya_trabajada(g) is True
    g.dictamen_generado_en = None
    assert glosa_ya_trabajada(g) is True


def test_inicio_ya_cuenta_las_normas_de_lo_que_contesto_el_motor_solo(Session, motor, monkeypatch):
    """Las normas más citadas de Inicio van por la fecha del escrito: antes del
    arreglo, lo que contestaba el motor solo no entraba en esa cuenta."""
    from app.services import inicio_del_mes

    con_norma = (
        "<p>ESE HUS NO ACEPTA LA GLOSA. CONFORME A LA RESOLUCIÓN 2284 DE 2023 Y AL "
        "DECRETO 780 DE 2016, " + "SE SUSTENTA LA RESPUESTA. " * 8 + "</p>"
    )

    class _IAConNorma(motor.ia):
        async def analizar(self, _entrada, contexto_pdf=""):
            return SimpleNamespace(
                dictamen=con_norma, modelo_ia="ia-de-prueba", score=90, codigo_glosa="TA0201"
            )

    import app.services.glosa_service as glosa_service

    monkeypatch.setattr(glosa_service, "GlosaService", _IAConNorma)
    gid = _importada(Session)
    motor.correr(gid)

    s = Session()
    try:
        from app.core import tz

        hoy = tz.ahora_bogota().date()
        d = inicio_del_mes.normas_mas_citadas(s, "", hoy)
    finally:
        s.close()
    assert d["escritos"] == 1, d
    assert any("2284" in n["norma"] for n in d["normas"]), d


def test_el_texto_fijo_deja_la_fecha_lo_aplique_quien_lo_aplique():
    """El mismo texto fijo lo ponen también el rescate de las 6 a. m., el lote
    de texto fijo y el piloto automático: la fecha se anota donde se escribe."""
    from app.services.texto_fijo_detector import aplicar_texto_fijo_si_corresponde

    g = SimpleNamespace(
        id=9,
        eps="ENTIDAD FICTICIA",
        factura="HUS0000999001",
        estado="RADICADA",
        workflow_state="RATIFICADA",
        etapa="RESPUESTA A GLOSA RATIFICADA",
        etapa_recepcion="RATIFICADA",
        dictamen="",
        modelo_ia="",
        codigo_respuesta="",
        radicado_info="",
        referencia="",
        nota_workflow="",
        fecha_decision_eps=None,
        decision_eps=None,
        dictamen_generado_en=None,
        dias_radicacion_dgh=0,
    )
    clase = aplicar_texto_fijo_si_corresponde(g)
    assert clase is not None and clase["tipo"] == "RATIFICADA"
    assert g.dictamen == clase["dictamen_html"]
    assert _hace_poco(g.dictamen_generado_en)


def test_el_texto_fijo_que_no_se_reescribe_no_cambia_de_fecha():
    from app.services.texto_fijo_detector import aplicar_texto_fijo_si_corresponde

    antes = datetime(2026, 9, 1, tzinfo=timezone.utc)
    g = SimpleNamespace(
        id=9,
        eps="ENTIDAD FICTICIA",
        factura="HUS0000999001",
        estado="RATIFICADA",
        workflow_state="RESPONDIDA",
        etapa="RESPUESTA A GLOSA RATIFICADA",
        etapa_recepcion="RATIFICADA",
        dictamen="<p>Un escrito hecho por una persona.</p>",
        modelo_ia="ia-de-prueba",
        codigo_respuesta="RE9901",
        radicado_info="",
        referencia="",
        nota_workflow="",
        fecha_decision_eps=None,
        decision_eps=None,
        dictamen_generado_en=antes,
        dias_radicacion_dgh=0,
    )
    assert aplicar_texto_fijo_si_corresponde(g) is None
    assert g.dictamen_generado_en == antes
