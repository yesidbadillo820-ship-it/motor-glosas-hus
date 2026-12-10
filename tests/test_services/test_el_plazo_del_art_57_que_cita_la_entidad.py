"""P-173 (G-73, 09-12-2026): el art. 57 en una glosa de soportes a tiempo.

El módulo SO decía «Si la glosa está dentro de términos, NO menciones el Art. 57», y la
regla 8.septies pide rebatir por su nombre toda norma que cite la entidad. En D24 la
entidad le atribuía al art. 57 «cinco días calendario» para amenazar con la aceptación
tácita. Yesid, 09-12-2026: «R: de acuerdo con las 54». Quedó: «Corregir el plazo (quince
días hábiles), que es lo que dice el artículo».

La frase que se le da a la IA es la del texto del artículo que tiene el motor
(`normativa_completa`, verificado contra el normograma de la Supersalud): no se inventa.
"""

from __future__ import annotations

from app.services.glosa_ia_prompts import SYSTEM_SO, get_system_prompt
from app.services.normativa_completa import _TODAS_LAS_NORMAS

FRASE = "dentro de los quince (15) días hábiles siguientes a su recepción"


def test_la_frase_es_la_del_texto_del_articulo():
    texto = _TODAS_LAS_NORMAS["LEY 1438 DE 2011"]["articulos"]["57"]["texto"]
    assert (
        f"deberá dar respuesta a las glosas presentadas por las entidades responsables del pago de servicios de salud, {FRASE}"
        in texto
    )


def test_el_modulo_de_soportes_deja_corregir_el_plazo():
    assert f"«{FRASE}»" in SYSTEM_SO
    assert "salvo que la\n  propia glosa lo cite con otro plazo para responder" in SYSTEM_SO
    assert "corrige el plazo" in SYSTEM_SO
    assert "No le atribuyas nada más" in SYSTEM_SO


def test_sin_que_la_glosa_lo_cite_sigue_sin_mencionarse():
    # Control: la regla de siempre sigue para la glosa a tiempo que no lo cita.
    assert "Si la glosa está dentro de términos, NO menciones el Art. 57 Ley 1438/2011" in SYSTEM_SO


def test_llega_al_prompt_de_una_glosa_de_soportes():
    assert FRASE in get_system_prompt("SO", "NUEVA EPS")
