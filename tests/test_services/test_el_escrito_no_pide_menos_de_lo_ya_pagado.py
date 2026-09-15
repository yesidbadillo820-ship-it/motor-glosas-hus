"""Un escrito que reclama menos de lo que ya le pagaron es un descuento firmado.

15-09-2026, Dispensario Médico, factura HUS0000545118. Las glosas TA* del DMBUG
se contestan con un texto fijo que fijó el área. Ese texto cierra así:

    «SE SOLICITA EL LEVANTAMIENTO ÍNTEGRO DE LA GLOSA Y EL RECONOCIMIENTO DEL
     VALOR PACTADO EN EL ANEXO No. 1 DEL CONTRATO 440-DIGSA/DMBUG-2025.»

El motor **nunca mira cuánto es ese valor pactado**, ni cuánto reconoció ya la
entidad. Se comprobó corriendo la misma glosa con tres tarifas de contrato
distintas —una por debajo de lo reconocido, una por encima y sin catálogo
cargado—: sale el mismo escrito, letra por letra, en los tres casos.

Mientras el contrato pague más que la entidad, pedir el valor pactado es
exactamente lo correcto. El problema es al revés: si el anexo tarifa el ítem
por debajo de lo que la entidad ya reconoció, ese cierre le está pidiendo al
pagador que pague MENOS. Y el motor no tenía forma de darse cuenta.

No se toca el texto del área: lo que se agrega es la cuenta que faltaba. Cuando
el motor tiene los dos números y la resta sale en contra, avisa y el dictamen
no sale a radicar.
"""

from __future__ import annotations

from app.services.glosa_service import (
    _MARCAS_DE_BLOQUEO,
    _pide_menos_de_lo_que_ya_le_pagaron,
)

GLOSA = (
    "SE OBJETA CONSULTA DE URGENCIAS POR MEDICINA GENERAL CUPS 890435, "
    "RECONOCIDA A TARIFAS SOAT UVB COD 39140 POR VALOR DE 87.400 PESOS."
)


class TestLaCuentaQueFaltaba:
    def test_avisa_cuando_el_contrato_paga_menos(self):
        menos, pact, recon = _pide_menos_de_lo_que_ya_le_pagaron(
            {"valor_pactado_calc": 67972.0, "valor_reconocido": 87400.0}, GLOSA
        )
        assert menos is True
        assert recon - pact == 19428.0

    def test_no_avisa_cuando_el_contrato_paga_mas(self):
        """Que es el caso normal, y en el que el texto del área tiene razón."""
        menos, _, _ = _pide_menos_de_lo_que_ya_le_pagaron(
            {"valor_pactado_calc": 200000.0, "valor_reconocido": 87400.0}, GLOSA
        )
        assert menos is False

    def test_si_pagan_igual_no_hay_nada_que_avisar(self):
        menos, _, _ = _pide_menos_de_lo_que_ya_le_pagaron(
            {"valor_pactado_calc": 87400.0, "valor_reconocido": 87400.0}, GLOSA
        )
        assert menos is False


class TestSinLosDosNumerosNoSeAfirmaNada:
    """La regla del proyecto: sin evidencia, el motor se calla."""

    def test_sin_tarifa_del_contrato_no_acusa(self):
        menos, _, _ = _pide_menos_de_lo_que_ya_le_pagaron({"valor_reconocido": 87400.0}, GLOSA)
        assert menos is False

    def test_sin_catalogo_ni_glosa_no_acusa(self):
        menos, pact, recon = _pide_menos_de_lo_que_ya_le_pagaron({}, "GLOSA SIN CIFRAS")
        assert menos is False and pact == 0.0 and recon == 0.0

    def test_info_tarifa_en_none_no_revienta(self):
        assert _pide_menos_de_lo_que_ya_le_pagaron(None, "") == (False, 0.0, 0.0)


class TestElReconocidoSeRescataDeLaGlosa:
    """Si el catálogo no trae lo reconocido, se lee de lo que escribió la EPS."""

    def test_lo_saca_del_texto_cuando_el_catalogo_no_lo_tiene(self):
        menos, pact, recon = _pide_menos_de_lo_que_ya_le_pagaron(
            {"valor_pactado_calc": 67972.0}, GLOSA
        )
        assert recon == 87400.0
        assert menos is True


class TestNoSaleARadicar:
    def test_es_una_marca_que_bloquea(self):
        assert "EL ESCRITO PIDE MENOS PLATA DE LA QUE LA ENTIDAD YA RECONOCIÓ" in [
            m for m, _ in _MARCAS_DE_BLOQUEO
        ]
