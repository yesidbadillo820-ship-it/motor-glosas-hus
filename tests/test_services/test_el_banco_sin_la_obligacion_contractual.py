"""P-56 (G-73, 09-12-2026): el ejemplo de cobertura del banco que habla de la «obligación
contractual».

El ejemplo CO del banco de respuestas sobre la BDUA dice «LA EPS ESTÁ EN LA OBLIGACIÓN
CONTRACTUAL Y LEGAL DE PAGAR», y le llegaba a la IA también cuando el BLOQUE 1 dice que el
contrato no aplica a la causal. Yesid, 09-12-2026: «R: de acuerdo con las 54». Quedó:
«Apartarlo en ese caso, sin poner otro». Con eso, esa glosa de cobertura no recibe ejemplos
del banco.
"""

from __future__ import annotations

from app.services.banco_respuestas_hus import BANCO_HUS, bloque_banco_respuestas

FRASE = "OBLIGACIÓN CONTRACTUAL Y LEGAL DE PAGAR"


def test_el_ejemplo_de_la_bdua_sigue_en_el_banco():
    # Control: el ejemplo no se borró; solo no se sirve cuando el contrato no aplica.
    assert any(FRASE in " ".join(e.split()) for e in BANCO_HUS["CO"])


def test_sin_el_contrato_se_aparta_y_no_se_pone_otro():
    b = bloque_banco_respuestas("CO0101", sin_el_contrato=True)
    assert FRASE not in " ".join(b.split())
    assert b == ""


def test_con_tres_ejemplos_tampoco_entra_otro_en_su_lugar():
    b = bloque_banco_respuestas("CO0101", max_ejemplos=3, sin_el_contrato=True)
    assert FRASE not in " ".join(b.split())
    assert "BDUA" not in b


def test_control_con_el_contrato_sigue_igual():
    b = bloque_banco_respuestas("CO0101")
    assert FRASE in " ".join(b.split())
