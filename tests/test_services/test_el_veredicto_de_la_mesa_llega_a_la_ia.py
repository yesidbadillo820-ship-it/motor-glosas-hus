"""El veredicto del auditor tiene que llegar al texto que la IA escribe.

14-09-2026. La mesa de pruebas nació para que el motor aprendiera de glosas
calificadas por el auditor. Se midió si de verdad aprendía, y no: en las cinco
familias que tienen banco fijo del HUS —TA tarifas, SO soportes, CO cobertura,
FA facturación y CL clínico— el banco tiene prelación absoluta y se quedaba con
los DOS cupos de ejemplos del prompt. El dictamen que el auditor aprobó no
llegaba nunca.

Dicho de otro modo: se podían calificar tres semanas de tarifas y concluir, con
razón aparente, que la IA no aprende.

Estas pruebas cuidan las tres compuertas que hubo que abrir, en orden:

  1. que marcar LEVANTADA en la mesa deje plantilla aunque no haya plata
     anotada (en la mesa nadie ha pagado todavía: exigir la cifra era obligar
     a inventarla);
  2. que quepa un ejemplo más detrás del banco;
  3. y que ese cupo lo ocupe el caso concreto.

La prelación del banco NO se toca: es decisión del 21-may-2026, tomada porque
las plantillas curadas viejas traían citas inventadas. El banco sigue primero y
sigue completo.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base
from app.models.db import GlosaRecord, PlantillaGoldRecord
from app.services.few_shot_gold import obtener_ejemplos_gold

_TOOLS = Path(__file__).resolve().parents[2] / "tools"

# 09-10-2026 (batería 71cab92a): el dictamen aprobado trae su cuenta («citó el
# anexo con la liquidación», dice la nota de la mesa). Sin la cifra, «corresponde
# exactamente a la tarifa pactada» es lo que el freno de la tarifa bloquea, y el
# selector ya no sirve como ejemplo un escrito que el freno bloquearía.
_DICTAMEN = (
    "<h4>ARGUMENTACIÓN JURÍDICA</h4> ESE HUS NO ACEPTA LA GLOSA TA0801 por "
    "cuanto el valor facturado corresponde exactamente a la tarifa pactada en "
    "el anexo tarifario del contrato S-13-1-03-1-04958, liquidada a 90,57 UVB "
    "vigentes menos el cinco por ciento. Se adjunta la liquidación renglón por "
    "renglón y se solicita el levantamiento total de la glosa."
)


@pytest.fixture
def mesa():
    sys.path.insert(0, str(_TOOLS))
    try:
        import importlib

        yield importlib.import_module("mesa_de_pruebas")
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
    # El banco fijo del HUS para la familia TA, como está sembrado en el motor.
    for i, tema in ((1, "TARIFAS"), (2, "DIFERENCIA TARIFARIA")):
        s.add(
            PlantillaGoldRecord(
                eps="GENERICO",
                codigo_glosa=f"TA-G0{i}",
                tipo="TA",
                titulo=f"Banco HUS TA {i}",
                argumento=f"ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE {tema}. " * 12,
                usos=9,
                activa=1,
                creado_en=ahora_utc(),
            )
        )
    s.commit()
    try:
        yield s
    finally:
        s.close()


def _glosa_de_tarifa(db) -> GlosaRecord:
    g = GlosaRecord(
        eps="FAMISANAR EPS",
        paciente="P",
        factura="HUS0000549272",
        codigo_glosa="TA0801",
        valor_objetado=1_042_000.0,
        etapa="INICIAL",
        estado="RESPONDIDA",
        dictamen=_DICTAMEN,
        creado_en=ahora_utc(),
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _fuentes(db) -> list[str]:
    return [e["fuente"] for e in obtener_ejemplos_gold(db, "FAMISANAR EPS", "TA0801")]


def test_sin_veredicto_la_ia_solo_ve_el_banco(db):
    assert _fuentes(db) == ["BANCO_HUS", "BANCO_HUS"]


def test_al_levantar_en_la_mesa_el_dictamen_aprobado_llega_a_la_ia(mesa, db):
    g = _glosa_de_tarifa(db)

    mesa.marcar(db, [g.id], "LEVANTADA", "citó el anexo con la liquidación", None)

    fuentes = _fuentes(db)
    assert len(fuentes) == 3, f"el caso concreto no entró: {fuentes}"
    assert fuentes[:2] == ["BANCO_HUS", "BANCO_HUS"], "el banco sigue primero y completo"
    assert fuentes[2] in ("HISTORICO", "GOLD"), fuentes


def test_el_banco_no_pierde_su_prelacion_absoluta(mesa, db):
    """Lo que se abrió es un cupo más, no la puerta de adelante."""
    g = _glosa_de_tarifa(db)
    mesa.marcar(db, [g.id], "LEVANTADA", "", None)

    ejemplos = obtener_ejemplos_gold(db, "FAMISANAR EPS", "TA0801")

    assert ejemplos[0]["fuente"] == "BANCO_HUS"
    assert ejemplos[1]["fuente"] == "BANCO_HUS"


def test_el_texto_que_llega_es_el_que_el_auditor_aprobo(mesa, db):
    g = _glosa_de_tarifa(db)
    mesa.marcar(db, [g.id], "LEVANTADA", "", None)

    ejemplos = obtener_ejemplos_gold(db, "FAMISANAR EPS", "TA0801")

    assert "S-13-1-03-1-04958" in ejemplos[2]["argumento"], (
        "llegó un ejemplo, pero no es el dictamen que se calificó"
    )


def test_ratificar_no_le_mete_a_la_ia_un_escrito_que_perdio(mesa, db):
    g = _glosa_de_tarifa(db)

    mesa.marcar(db, [g.id], "RATIFICADA", "no convenció", None)

    assert _fuentes(db) == ["BANCO_HUS", "BANCO_HUS"]
