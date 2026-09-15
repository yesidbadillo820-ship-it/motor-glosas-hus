"""El renglón del que no se pudo leer el CUPS no puede borrar el de al lado.

15-09-2026, factura HUS0000549506. El anti-duplicado del motor existe para un
caso legítimo: el auditor abre una glosa ya respondida, le da Analizar otra vez
y en vez de crear una fila nueva se actualiza la que hay.

El hueco: la búsqueda se hacía por factura + código de glosa + etapa, y el CUPS
sólo se usaba **si se había podido leer**. Cuando no se leía —y del CUPS 120B01
no se lee—, la búsqueda encontraba la fila del concepto 21 (CUPS 881202, mismo
código TA5801) y la ACTUALIZABA:

  * el dictamen del concepto 21 quedaba reemplazado por el del 22;
  * la fila conservaba el CUPS 881202, porque `cups_servicio` sólo se pisa si
    el análisis nuevo trajo CUPS.

Resultado para el auditor: un dictamen perdido, y el que queda contesta la
glosa de otro renglón con el rótulo del primero. Son los $660.300 del 120B01.

La regla del proyecto es que no se adivina: sin CUPS no hay cómo probar que
sean el mismo servicio, así que la fila que sí tiene CUPS se deja en paz.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routers.analizar import fila_que_se_puede_reutilizar
from app.database import Base
from app.models.db import GlosaRecord

FACTURA = "HUS0000549506"
ETAPA = "GLOSA"


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


def _guardar(db, *, cups, dictamen, hace_minutos=0):
    fila = GlosaRecord(
        eps="FAMISANAR",
        factura=FACTURA,
        codigo_glosa="TA5801",
        etapa=ETAPA,
        cups_servicio=cups,
        dictamen=dictamen,
        creado_en=datetime.now(timezone.utc) - timedelta(minutes=hace_minutos),
    )
    db.add(fila)
    db.commit()
    db.refresh(fila)
    return fila


class TestLoQuePasoConLaFactura549506:
    def test_el_concepto_sin_cups_no_agarra_la_fila_del_otro(self, db):
        _guardar(db, cups="881202", dictamen="DICTAMEN DEL CONCEPTO 21")
        # El concepto 22 es el del CUPS 120B01, que el extractor no logra leer.
        assert fila_que_se_puede_reutilizar(db, FACTURA, "TA5801", ETAPA, "") is None

    def test_el_dictamen_del_concepto_21_sigue_ahi(self, db):
        veintiuno = _guardar(db, cups="881202", dictamen="DICTAMEN DEL CONCEPTO 21")
        fila_que_se_puede_reutilizar(db, FACTURA, "TA5801", ETAPA, None)
        db.refresh(veintiuno)
        assert veintiuno.dictamen == "DICTAMEN DEL CONCEPTO 21"

    def test_con_varios_renglones_guardados_tampoco_agarra_ninguno(self, db):
        _guardar(db, cups="881202", dictamen="D21", hace_minutos=9)
        _guardar(db, cups="903809", dictamen="D18", hace_minutos=6)
        _guardar(db, cups="871121", dictamen="D19", hace_minutos=3)
        assert fila_que_se_puede_reutilizar(db, FACTURA, "TA5801", ETAPA, "") is None


class TestElAntiDuplicadoSigueHaciendoLoSuyo:
    """No se rompió el caso para el que se hizo."""

    def test_reanalizar_la_misma_glosa_reutiliza_su_fila(self, db):
        suya = _guardar(db, cups="881202", dictamen="PRIMERA PASADA")
        hallada = fila_que_se_puede_reutilizar(db, FACTURA, "TA5801", ETAPA, "881202")
        assert hallada is not None and hallada.id == suya.id

    def test_dos_analisis_sin_cups_si_se_reutilizan_entre_si(self, db):
        """El caso original del anti-duplicado: la misma glosa, dos veces,
        y las dos veces sin poder leer el CUPS."""
        sin_cups = _guardar(db, cups=None, dictamen="PRIMERA PASADA")
        hallada = fila_que_se_puede_reutilizar(db, FACTURA, "TA5801", ETAPA, "")
        assert hallada is not None and hallada.id == sin_cups.id

    def test_la_cadena_vacia_cuenta_como_sin_cups(self, db):
        vacio = _guardar(db, cups="", dictamen="PRIMERA PASADA")
        hallada = fila_que_se_puede_reutilizar(db, FACTURA, "TA5801", ETAPA, None)
        assert hallada is not None and hallada.id == vacio.id

    def test_no_cruza_facturas_ni_etapas(self, db):
        _guardar(db, cups="881202", dictamen="D21")
        assert fila_que_se_puede_reutilizar(db, "HUS0000000001", "TA5801", ETAPA, "881202") is None
        assert fila_que_se_puede_reutilizar(db, FACTURA, "TA5801", "CONCILIACION", "881202") is None

    def test_sin_factura_o_sin_codigo_no_busca_nada(self, db):
        _guardar(db, cups="881202", dictamen="D21")
        assert fila_que_se_puede_reutilizar(db, "", "TA5801", ETAPA, "881202") is None
        assert fila_que_se_puede_reutilizar(db, FACTURA, "", ETAPA, "881202") is None
