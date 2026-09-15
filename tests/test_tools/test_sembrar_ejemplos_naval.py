"""Las respuestas del Hospital Naval quedan de ejemplo para la IA.

15-09-2026. La factura HUS0000551353 del HOSPITAL NAVAL NIVEL III DE CARTAGENA
llegó con diez renglones, ocho por mayor valor cobrado. Se respondió haciendo la
cuenta contra el Manual Tarifario SOAT 2026, que es lo que decide una glosa de
tarifa — la lección de la mesa de pruebas del 14-09, donde diez dictámenes de dos
tandas murieron por afirmar sin exhibir.

Esas respuestas se siembran como plantillas del PAR EXACTO (entidad + código), no
en el banco genérico del HUS: el banco es por familia y sin nombre de entidad, y
meterle un texto que nombra al Hospital Naval se lo inyectaría a todas las demás
—que es justo el defecto del «contrato ajeno» que el motor ya vigila—.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import PlantillaGoldRecord

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture
def sembrador():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("sembrar_ejemplos_naval")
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


def test_en_seco_no_guarda_nada(sembrador, db):
    sembrador.sembrar(db, aplicar=False)
    assert db.query(PlantillaGoldRecord).count() == 0


def test_aplicar_siembra_las_cuatro(sembrador, db):
    sembrador.sembrar(db, aplicar=True)
    assert db.query(PlantillaGoldRecord).count() == len(sembrador.PLANTILLAS)


def test_correrlo_dos_veces_no_duplica(sembrador, db):
    sembrador.sembrar(db, aplicar=True)
    sembrador.sembrar(db, aplicar=True)
    assert db.query(PlantillaGoldRecord).count() == len(sembrador.PLANTILLAS)


def test_la_ia_las_recibe_para_esa_entidad_y_ese_codigo(sembrador, db):
    """Van al camino que SÍ las usa: obtener_few_shot busca primero el par
    exacto y no exige que la plantilla se haya usado antes."""
    from app.api.routers.plantillas_gold import obtener_few_shot

    sembrador.sembrar(db, aplicar=True)
    for p in sembrador.PLANTILLAS:
        got = obtener_few_shot(db, sembrador.ENTIDAD, p["codigo_glosa"], limite=2)
        assert got, f"la IA no recibe ejemplo para {p['codigo_glosa']}"
        assert got[0].codigo_glosa == p["codigo_glosa"]
        assert got[0].eps == sembrador.ENTIDAD


def test_la_de_los_laboratorios_no_pelea_la_tarifa_sino_la_causal(sembrador, db):
    """15-09-2026, decisión del área: los laboratorios (FA5701) NO se aceptan.

    El primer análisis recomendó aceptarlos, porque la entidad reconoció el SOAT
    pleno al centavo y se facturó por encima. El área decidió no aceptar, y hay
    con qué: la causal está mal aplicada dos veces —FA5701 es de apoyo
    TERAPÉUTICO y esos son exámenes de laboratorio (apoyo DIAGNÓSTICO), y es por
    diferencias en CANTIDADES mientras la entidad objeta VALOR—.

    Lo que esta prueba cuida es que el ejemplo defienda por la CAUSAL y no por
    la tarifa: afirmar que el valor facturado está bien sería mentir, y sería
    enseñarle a la IA justo el defecto que mató los diez dictámenes de la mesa.
    """
    fa = next(p for p in sembrador.PLANTILLAS if p["codigo_glosa"] == "FA5701")
    a = fa["argumento"].upper()
    assert "INDEBIDA APLICACION DE LA CAUSAL" in a
    assert "APOYO DIAGNOSTICO" in a and "APOYO TERAPEUTICO" in a
    assert "TAXATIVO" in a
    for mentira in (
        "EL VALOR FACTURADO CORRESPONDE A LA TARIFA",
        "SE AJUSTA A LA TARIFA",
        "COINCIDE CON LA TARIFA",
    ):
        assert mentira not in a, f"el ejemplo afirma lo que no es: {mentira}"


class TestElTextoEnsenaLoCorrecto:
    """La lección de las dos tandas: una glosa de tarifa se gana con la cuenta."""

    def test_ninguna_exige_que_la_entidad_pruebe_la_tarifa(self, sembrador):
        """El defecto de la #2840: pedirle a la entidad que pruebe la tarifa que
        el hospital ya tiene. Eso es regalarle el argumento."""
        for p in sembrador.PLANTILLAS:
            a = p["argumento"].upper()
            assert "NO HA APORTADO" not in a, p["codigo_glosa"]
            assert "NO HA ACREDITADO" not in a, p["codigo_glosa"]

    def test_ninguna_dice_soat_pleno_y_descuento_a_la_vez(self, sembrador):
        for p in sembrador.PLANTILLAS:
            a = p["argumento"].upper()
            assert not ("SOAT PLENA" in a and "MENOS CINCO POR CIENTO" in a)

    def test_todas_le_piden_a_la_entidad_mostrar_su_liquidacion(self, sembrador):
        for p in sembrador.PLANTILLAS:
            a = p["argumento"].upper()
            assert "PRECIS" in a, p["codigo_glosa"]

    def test_las_de_tarifa_nombran_las_dos_tarifas_aplicables(self, sembrador):
        """Sin contrato rigen SOAT pleno y, para lo que el manual no tarifa, la
        tarifa institucional del HUS (art. 87 del Decreto 2423 de 1996)."""
        for cod in ("FA5801", "FA0101", "FA0801"):
            a = next(p for p in sembrador.PLANTILLAS if p["codigo_glosa"] == cod)[
                "argumento"
            ].upper()
            assert "SOAT" in a
            assert "INSTITUCIONAL" in a, cod
            assert "ARTICULO 87" in a, cod

    def test_ninguna_inventa_un_numero_de_contrato(self, sembrador):
        """Esta entidad NO tiene contrato. Nombrar uno sería inventarlo."""
        for p in sembrador.PLANTILLAS:
            a = p["argumento"].upper()
            assert "CLAUSULA" not in a, p["codigo_glosa"]
            assert "DEL CONTRATO" not in a, p["codigo_glosa"]
