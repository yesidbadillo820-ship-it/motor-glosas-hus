"""Lo cobrado y lo pactado que escribe la entidad no son lo objetado.

27-10-2026, GL-6763 (ASMET): la glosa decía «se cobra $50.000 y esta pactado en
$80.000», sin ninguna cifra rotulada como objetada. El lector tomaba el primer
«$» y el papel salía con «Valor objetado: $ 50.000» y pedía «EL DESGLOSE
ARITMÉTICO DE LOS $ 50.000 OBJETADOS». Yesid: «ayudame a corregir y dejar listo
todos estos errores».

Regla (la del 31-08: «el facturado nunca es el objetado»): la cifra rotulada como
lo cobrado y la rotulada como lo pactado se sacan del camino antes de leer lo
objetado. Si no queda otra, lo objetado queda sin leer —el papel dice «VALOR EN
EL EXPEDIENTE» y no se deja aceptar hasta que se escriba—; no se inventa una
diferencia (lo propuso Claude).
"""

from __future__ import annotations

import asyncio

import pytest

GL_6763 = (
    "se glosa mayor valor cobrado en radiografia de cadera se cobra $50.000 y esta "
    "pactado en $80.000"
)


@pytest.mark.parametrize(
    "texto, objetado",
    [
        (GL_6763, 0),
        ("TA0801 mayor valor cobrado. Se cobra $120.000 y esta pactado en $80.000", 0),
        ("se glosa mayor valor: se cobró 50 mil y está pactado en 80 mil", 0),
        # Con otra cifra, esa es la objetada.
        ("TA0801 Se cobra $120.000 y esta pactado en $80.000, mayor valor de $40.000", 40000),
        # La rotulada como objetada manda, aunque sea igual a lo cobrado.
        ("TA0801 VALOR OBJETADO $50.000 se cobra $50.000 y esta pactado en $20.000", 50000),
        # Sin la pareja, todo sigue como antes.
        ("FA0102 se cobra $35.000 de insumo incluido en estancia", 35000),
        ("TA0201 SE OBJETA MAYOR VALOR COBRADO POR $15.000, VALOR PACTADO $65.000", 15000),
        # El orden al revés de FAMISANAR: la diferencia es lo objetado.
        (
            "VALOR UNITARIO FACTURADO POR IPS $ 500,000 VALOR UNITARIO CONTRATADO "
            "279,900 SE OBJETA DIFERENCIA DE $ 220,100",
            220100,
        ),
    ],
)
def test_lo_objetado_no_es_lo_cobrado_ni_lo_pactado(texto, objetado):
    from app.api.routers.analizar import objetado_del_texto
    from app.services.glosa_service import GlosaService
    from app.utils.moneda import parse_valor_cop

    assert parse_valor_cop(GlosaService._extraer_valor(texto.upper())) == objetado
    assert objetado_del_texto(texto) == objetado


def test_el_texto_que_queda_conserva_lo_demas():
    from app.utils.parsers_glosa import sin_lo_cobrado_ni_lo_pactado

    t = sin_lo_cobrado_ni_lo_pactado(GL_6763)
    assert len(t) == len(GL_6763)
    assert "50.000" not in t and "80.000" not in t
    assert "radiografia de cadera" in t
    assert sin_lo_cobrado_ni_lo_pactado("FA0102 se cobra $35.000") == "FA0102 se cobra $35.000"
    assert sin_lo_cobrado_ni_lo_pactado("") == ""


def test_la_vista_previa_dice_lo_mismo_que_guarda_el_motor():
    from app.api.routers.analizar import preview_glosa

    r = asyncio.run(
        preview_glosa(
            request=None,
            payload={"texto": GL_6763, "eps": "ASMET SALUD"},
            current_user=None,
            db=None,
        )
    )
    assert r["valor_objetado"] == 0
    assert r["cifras_de_la_entidad"]["cobrado"] == 50000
