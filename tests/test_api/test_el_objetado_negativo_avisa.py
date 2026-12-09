"""P-143: un valor objetado negativo en «Analizar glosa» avisa (09-12-2026).

«Valor objetado: -$ 45.000» se analizaba como si fueran $ 45.000, sin aviso. La
importación de la recepción sí lo avisa (PN-59). Yesid, G-73: «R: de acuerdo con las
54»; lo que se propuso: avisar, como la importación. El motor no cambia la cifra.
"""

from __future__ import annotations

import pytest

from app.services.tarifas_oficiales import aviso_valor_objetado_negativo


@pytest.mark.parametrize(
    "texto",
    [
        "TA0801 Valor objetado: -$ 45.000",
        "VALOR GLOSA: $ -45.000",
        "valor objetado = -45.000",
        "VALOR OBJETADO: −$ 45.000",  # el menos de verdad, el que pega Word
    ],
)
def test_lo_negativo_avisa_y_dice_la_cifra(texto):
    aviso = aviso_valor_objetado_negativo(texto)
    assert aviso.startswith("Revise el valor objetado: la glosa lo trae negativo (-$ 45.000).")
    assert "El motor lo analiza como $ 45.000 y no cambia la cifra" in aviso


@pytest.mark.parametrize(
    "texto",
    [
        "Valor objetado: $ 45.000",
        "valor objetado ($ 45.000)",  # un paréntesis en un texto libre no es un negativo
        "TA0801 -12 días hábiles",
        "Valor objetado: -$ 0",
        "",
        None,
    ],
)
def test_lo_que_no_es_negativo_no_avisa(texto):
    assert aviso_valor_objetado_negativo(texto) == ""


def test_la_vista_previa_lo_avisa(pedir):
    r = pedir("TA0801 TARIFA. Valor objetado: -$ 45.000")
    assert r.status_code == 200, r.text
    assert "negativo (-$ 45.000)" in r.json()["aviso_valor_objetado"]


def test_la_vista_previa_sin_negativo_no_lo_dice(pedir):
    r = pedir("TA0801 TARIFA. Valor objetado: $ 45.000")
    assert r.status_code == 200, r.text
    assert "negativo" not in (r.json().get("aviso_valor_objetado") or "")


@pytest.fixture
def pedir(client):
    """El cliente de la batería, con un gestor (como `test_preview_dice_la_etapa`)."""
    from app.api import deps
    from app.main import app
    from app.models.db import UsuarioRecord

    app.dependency_overrides[deps.get_auditor_o_superior] = lambda: UsuarioRecord(
        id=992, email="gestor@hus.gov.co", rol="AUDITOR", activo=1
    )
    try:
        yield lambda texto: client.post("/analizar/preview", json={"texto": texto, "eps": ""})
    finally:
        app.dependency_overrides.pop(deps.get_auditor_o_superior, None)
