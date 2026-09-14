"""Los veredictos que quedaron a medias, y las EPS escritas de varias formas.

El motor tenía 62 glosas con veredicto de la EPS marcadas ANTES del arreglo del
14-09, cuando el veredicto se anotaba en un solo campo. Para media plataforma
—plata recuperada, tablero de gerencia, ranking de gestores, búsqueda de casos
parecidos— esas glosas siguen sin decidir. Es trabajo ganado que no se ve.

Y el diagnóstico dejó ver otra cosa: «FAMISANAR» y «FAMISANAR EPS» conviviendo,
«ADRES-ACCIDENTES» con guion y sin guion. El precedente interno compara el
nombre EXACTO (`confidence_scorer.py`: `GlosaRecord.eps == eps`), así que una
glosa escrita de una forma no encuentra los casos ganados de la otra.

Lo que estas pruebas cuidan sobre todo es lo que la herramienta NO debe hacer:
ponerle a una glosa una fecha de decisión que nadie sabe, tocar veredictos que
no lo son, o unificar nombres de entidad por su cuenta.
"""

from __future__ import annotations

import importlib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base
from app.models.db import AuditLogRecord, GlosaRecord

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture(scope="module")
def san():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("sanear_veredictos")
    finally:
        sys.path.remove(str(_TOOLS))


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


def _glosa(db, **extra):
    campos = {
        "eps": "COOSALUD",
        "paciente": "P",
        "codigo_glosa": "TA0201",
        "valor_objetado": 100_000.0,
        "etapa": "INICIAL",
        "estado": "LEVANTADA",
        "creado_en": ahora_utc(),
    }
    campos.update(extra)
    g = GlosaRecord(**campos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _auditoria(db, glosa_id, estado, cuando):
    db.add(
        AuditLogRecord(
            timestamp=cuando,
            usuario_email="gestor@hus.com",
            usuario_rol="AUDITOR",
            accion="UPDATE_ESTADO",
            tabla="glosas",
            registro_id=glosa_id,
            campo="estado",
            valor_anterior="RESPONDIDA",
            valor_nuevo=estado,
        )
    )
    db.commit()


# ─── A quién alcanza el saneo ────────────────────────────────────────────────


@pytest.mark.parametrize("estado", ["LEVANTADA", "RATIFICADA", "ACEPTADA", "CONCILIADA"])
def test_encuentra_los_cuatro_veredictos_sin_sellar(san, db, estado):
    g = _glosa(db, estado=estado, decision_eps=None)

    assert [x.id for x in san._a_medias(db).all()] == [g.id]


def test_no_toca_las_que_ya_estan_completas(san, db):
    _glosa(db, estado="LEVANTADA", decision_eps="LEVANTADA")

    assert san._a_medias(db).count() == 0


@pytest.mark.parametrize("estado", ["RESPONDIDA", "RADICADA", "EXTEMPORANEA", "REQUIERE_SOPORTES"])
def test_lo_que_no_es_veredicto_se_deja_quieto(san, db, estado):
    # EXTEMPORANEA y REQUIERE_SOPORTES son etapas del trámite, no decisiones de
    # la EPS. Sellarlas diría que la entidad ya falló, y no ha fallado.
    _glosa(db, estado=estado, decision_eps=None)

    assert san._a_medias(db).count() == 0


def test_una_decision_vacia_cuenta_como_sin_sellar(san, db):
    # La cadena vacía no es lo mismo que NULL en la base, pero para el caso es
    # igual de invisible.
    g = _glosa(db, decision_eps="")

    assert [x.id for x in san._a_medias(db).all()] == [g.id]


# ─── El saneo, y sobre todo lo que NO inventa ────────────────────────────────


def test_completar_deja_el_veredicto_visible_para_todos(san, db):
    g = _glosa(db, estado="LEVANTADA", decision_eps=None)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.estado == "LEVANTADA"
    assert g.decision_eps == "LEVANTADA"


def test_la_fecha_sale_de_la_bitacora_de_auditoria(san, db):
    # Es lo más cerca de la verdad sin inventarla: no es cuándo decidió la EPS,
    # es cuándo alguien lo registró.
    cuando = datetime(2026, 8, 20, 14, 30, tzinfo=timezone.utc)
    g = _glosa(db, estado="RATIFICADA", decision_eps=None)
    _auditoria(db, g.id, "RATIFICADA", cuando)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.fecha_decision_eps.replace(tzinfo=None) == cuando.replace(tzinfo=None)


def test_sin_rastro_en_la_bitacora_la_fecha_queda_en_blanco(san, db):
    # Ponerle la de hoy diría que la EPS decidió hoy. Ponerle la de creación
    # diría que decidió antes de que le contestáramos. Las dos son mentira.
    g = _glosa(db, estado="LEVANTADA", decision_eps=None)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.decision_eps == "LEVANTADA"
    assert g.fecha_decision_eps is None


def test_si_hay_varios_registros_manda_el_ultimo(san, db):
    # Una glosa pudo pasar por RATIFICADA y volver; vale la última vez que
    # quedó en el estado que tiene hoy.
    viejo = datetime(2026, 7, 1, tzinfo=timezone.utc)
    nuevo = viejo + timedelta(days=40)
    g = _glosa(db, estado="LEVANTADA", decision_eps=None)
    _auditoria(db, g.id, "LEVANTADA", viejo)
    _auditoria(db, g.id, "LEVANTADA", nuevo)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.fecha_decision_eps.replace(tzinfo=None) == nuevo.replace(tzinfo=None)


def test_no_se_roba_la_fecha_de_otra_glosa(san, db):
    otra = _glosa(db, estado="LEVANTADA", decision_eps="LEVANTADA")
    _auditoria(db, otra.id, "LEVANTADA", datetime(2026, 5, 5, tzinfo=timezone.utc))
    g = _glosa(db, estado="LEVANTADA", decision_eps=None)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.fecha_decision_eps is None


def test_completar_no_inventa_la_plata_recuperada(san, db):
    g = _glosa(db, estado="LEVANTADA", decision_eps=None, valor_objetado=47_882_455)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert (g.valor_recuperado or 0) == 0


# ─── Nombres de entidad ──────────────────────────────────────────────────────


def test_el_mismo_pagador_con_razon_social_mas_larga_cae_junto(san):
    assert san.normalizar_eps("FAMISANAR") == san.normalizar_eps("FAMISANAR EPS")
    assert san.normalizar_eps("FAMISANAR EPS") == san.normalizar_eps("Famisanar E.P.S. S.A.S.")


def test_un_guion_de_mas_no_hace_una_entidad_nueva(san):
    assert san.normalizar_eps("ADRES-ACCIDENTES DE TRANSITO") == san.normalizar_eps(
        "ADRES ACCIDENTES DE TRANSITO"
    )


def test_las_tildes_tampoco(san):
    assert san.normalizar_eps("COMPAÑÍA MUNDIAL") == san.normalizar_eps("COMPANIA MUNDIAL")


def test_dos_pagadores_distintos_siguen_distintos(san):
    # La herramienta no puede juntar entidades por parecerse: son plata
    # distinta, contratos distintos y tarifas distintas.
    assert san.normalizar_eps("COOSALUD") != san.normalizar_eps("COMPENSAR")
    assert san.normalizar_eps("NUEVA EPS") != san.normalizar_eps("SANITAS EPS")
    assert san.normalizar_eps("AXA COLPATRIA SEGUROS S.A. SOAT UVB") != san.normalizar_eps(
        "AXA COLPATRIA SEGUROS S.A. SOAT UVT"
    )


def test_el_regimen_si_separa_la_entidad(san):
    # Corregido el 14-09 al ver la salida real. Yo había puesto el régimen como
    # palabra de relleno y eso era un error de criterio: subsidiado y
    # contributivo son contratos distintos, con tarifas que pueden diferir y
    # plata que no se mezcla. Juntarlos habría propuesto unificar lo que el
    # área tiene separado a propósito.
    assert san.normalizar_eps("ALIANZA MEDELLIN ANTIOQUIA EPS SAS SUBSIDIADO") != (
        san.normalizar_eps("ALIANZA MEDELLIN ANTIOQUIA EPS SAS CONTRIBUTIVO")
    )


def test_quitando_el_regimen_se_reconoce_al_mismo_pagador(san):
    # Para poder listarlos juntos como información, sin proponer unirlos.
    assert san._sin_regimen("PROTEGER EPS S.A.S. SUBSIDIADO") == san._sin_regimen(
        "PROTEGER EPS S.A.S. CONTRIBUTIVO"
    )


def test_el_regimen_se_informa_aparte_y_no_como_nombre_a_unificar(san, db, capsys):
    _glosa(db, eps="PROTEGER EPS S.A.S. SUBSIDIADO", estado="RESPONDIDA")
    _glosa(db, eps="PROTEGER EPS S.A.S. CONTRIBUTIVO", estado="RESPONDIDA")

    san.informe_eps(db, top=10)

    salida = capsys.readouterr().out
    assert "Ningún nombre está partido en dos" in salida
    assert "EL MISMO PAGADOR EN DOS REGÍMENES" in salida
    assert "esto NO se unifica" in salida


def test_un_nombre_vacio_no_revienta(san):
    assert san.normalizar_eps("") == ""
    assert san.normalizar_eps(None) == ""


def test_el_informe_de_eps_no_cambia_ni_un_nombre(san, db, capsys):
    # Cuál nombre es el bueno lo decide el área. La herramienta informa.
    _glosa(db, eps="FAMISANAR EPS")
    _glosa(db, eps="FAMISANAR")

    san.informe_eps(db, top=10)

    nombres = {g.eps for g in db.query(GlosaRecord).all()}
    assert nombres == {"FAMISANAR EPS", "FAMISANAR"}
    assert "FAMISANAR" in capsys.readouterr().out


def test_el_informe_dice_cuantos_casos_ganados_se_pierden(san, db, capsys):
    # Dos ganadas bajo el nombre secundario: son dos precedentes que una glosa
    # nueva escrita con el principal no va a encontrar.
    for _ in range(5):
        _glosa(db, eps="FAMISANAR EPS", estado="RESPONDIDA")
    _glosa(db, eps="FAMISANAR", estado="LEVANTADA")
    _glosa(db, eps="FAMISANAR", estado="LEVANTADA")

    san.informe_eps(db, top=10)

    assert "no alcanza a ver: 2" in capsys.readouterr().out
