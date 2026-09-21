"""Cuánto pagó la entidad: el dato del que cuelga toda la cuenta de tarifas.

15-09-2026, Dispensario Médico, factura HUS0000545118. La entidad escribe:

    «SE OBJETA CONSULTA DE URGENCIAS POR MEDICINA GENERAL CUPS 890435,
     RECONOCIDA A TARIFAS SOAT UVB COD 39140 POR VALOR DE 87.400 PESOS»

El valor está ahí, escrito con todas las letras, y el motor lo leía como CERO.
El patrón que había exigía la cifra pegada a la palabra —«RECONOCIDO: $87.400»—
y en esta redacción entre medio van la tarifa y el código del SOAT.

Por qué importa más de lo que parece: sin ese dato el motor no puede comparar
lo que la entidad pagó contra lo que dice el contrato. O sea que la glosa de
tarifas —que es de las que más plata mueven— se contestaba sin saber la cifra
que la propia entidad puso por escrito.
"""

from __future__ import annotations

from app.utils.parsers_glosa import _extraer_valores_glosa

REAL = (
    "GLOSA TA0301 TARIFAS. SE OBJETA CONSULTA DE URGENCIAS POR MEDICINA "
    "GENERAL CUPS 890435, RECONOCIDA A TARIFAS SOAT UVB COD 39140 POR VALOR "
    "DE 87.400 PESOS."
)


class TestLaGlosaDelDispensario:
    def test_lee_los_87400_que_la_entidad_dice_haber_pagado(self):
        assert _extraer_valores_glosa(REAL)["reconocido"] == 87400.0

    def test_tambien_con_el_signo_de_pesos(self):
        t = "RECONOCIDA A TARIFAS SOAT POR VALOR DE $90.000."
        assert _extraer_valores_glosa(t)["reconocido"] == 90000.0

    def test_en_masculino_igual(self):
        t = "SERVICIO RECONOCIDO A TARIFA PLENA POR VALOR DE 70.107 PESOS."
        assert _extraer_valores_glosa(t)["reconocido"] == 70107.0


class TestNoSeLleveCifrasQueNoSon:
    """Lo peligroso de un patrón nuevo es que agarre de más."""

    def test_no_salta_a_la_oracion_siguiente(self):
        t = "SERVICIO RECONOCIDO. SE OBJETA POR VALOR DE 500.000."
        assert _extraer_valores_glosa(t)["reconocido"] == 0.0

    def test_no_salta_despues_de_un_punto_y_coma(self):
        t = "NO RECONOCIDO; SE FACTURA POR VALOR DE 500.000."
        assert _extraer_valores_glosa(t)["reconocido"] == 0.0

    def test_no_agarra_una_cifra_muy_lejana(self):
        """Más de 90 caracteres de por medio ya no es la misma idea."""
        t = "RECONOCIDA " + "X" * 120 + " POR VALOR DE 500.000."
        assert _extraer_valores_glosa(t)["reconocido"] == 0.0

    def test_la_redaccion_de_siempre_sigue_funcionando(self):
        t = "VALOR FACTURADO $1.500.000 RECONOCIDO: $1.200.000"
        assert _extraer_valores_glosa(t)["reconocido"] == 1200000.0
