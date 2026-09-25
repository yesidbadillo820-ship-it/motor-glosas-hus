"""Artículos que la IA cita sin que el motor tenga su texto.

25-09-2026, lote de la HUS0000538275 (GL-4642 a GL-4647, DISPENSARIO MEDICO).
En cada corrida la IA citó artículos que el motor no tiene —«LEY 100 DE 1993,
ARTÍCULO 48», «DECRETO 1795 DE 2000, ARTÍCULO 5 / 12 / 2», «RESOLUCIÓN
2284/2023, ART. 1 / 12»— y les atribuyó lo que le convenía; en el CL0101 hasta
afirmó que la Res. 2284 no incluye la pertinencia entre las causales.

Decisión de Yesid: «que la IA cite número de artículo solo cuando el motor le
entrega su texto». Al ir a hacerlo apareció que esa regla YA existía (la 1.bis
del prompt, del 03-09) y que la IA no la cumple. Dos cosas, sin redes nuevas:

1. **El verificador de citas no veía la mitad.** Solo reconocía «el artículo 2
   DEL Decreto 1795 de 2000». En el otro orden, «el Decreto 1795 de 2000,
   artículo 12», la norma quedaba en blanco, la cita no se revisaba y la
   pantalla decía «0 hallazgos». Ahora lee los dos órdenes, y todo artículo
   que el motor no tiene sale marcado para el auditor (sin borrar nada).
2. **El prompt del Dispensario empujaba al revés:** presentaba el Decreto
   1795/2000 y el Acuerdo 002/2001 como «pilares argumentales» sin entregar el
   texto de ningún artículo. Ahora dice, al lado de la norma, que se citan por
   su nombre, sin número de artículo.
"""

from __future__ import annotations

import pytest

from app.services.citation_verifier import verificar_citas
from app.services.glosa_ia_prompts import build_user_prompt, get_system_prompt


def _no_verificables(texto: str) -> list[str]:
    return [
        i["cita"]
        for i in verificar_citas(texto)["issues"]
        if i["tipo"] == "ARTICULO_NO_VERIFICABLE"
    ]


class TestElVerificadorLeeLosDosOrdenes:
    @pytest.mark.parametrize(
        "texto,marcados",
        [
            # GL-4645 (AU0601), tal como salió.
            (
                "CUMPLIENDO CON LO ESTABLECIDO EN LA LEY 1438 DE 2011, ARTÍCULO 56, EN EL "
                "DECRETO 1795 DE 2000, ARTÍCULO 12, Y EN LA RESOLUCIÓN 2284/2023, SE REAFIRMA.",
                ["Art. 12 DECRETO 1795/2000"],
            ),
            # GL-4643 (AU0602): con quién la expidió en medio.
            (
                "ADEMÁS, LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, ART. 1, DISPONE QUE "
                "SÓLO SE GLOSAN DISPOSITIVOS NO AUTORIZADOS; EL DECRETO 1795 DE 2000, ART. 5, "
                "RECONOCE LA POLICLIOXANONA 3.0 COMO MATERIAL AUTORIZADO.",
                ["Art. 1 RESOLUCIÓN 2284/2023", "Art. 5 DECRETO 1795/2000"],
            ),
            # GL-4642 (AU0601).
            (
                "EN VIRTUD DE LO DISPUESTO EN LA LEY 100 DE 1993, ARTÍCULO 48, EL DECRETO 1795 "
                "DE 2000, ARTÍCULO 5, Y LA RESOLUCIÓN 2284 DE 2023, ARTÍCULO 12, SE REAFIRMA.",
                [
                    "Art. 48 LEY 100/1993",
                    "Art. 5 DECRETO 1795/2000",
                    "Art. 12 RESOLUCIÓN 2284/2023",
                ],
            ),
        ],
    )
    def test_la_norma_antes_que_el_articulo(self, texto, marcados):
        assert sorted(_no_verificables(texto)) == sorted(marcados)

    def test_el_orden_de_siempre_sigue_igual(self):
        """GL-4647 (CL0101): esta forma ya se marcaba."""
        texto = "AL ARTÍCULO 2 DEL DECRETO 1795 DE 2000, QUE ESTABLECE LA COBERTURA INTEGRAL."
        assert _no_verificables(texto) == ["Art. 2 DECRETO 1795/2000"]

    def test_lo_que_el_motor_si_tiene_no_se_marca(self):
        texto = "LA RESOLUCIÓN 2284 DE 2023, ARTÍCULO 5, Y LA LEY 100 DE 1993, ARTÍCULO 168."
        assert _no_verificables(texto) == []

    def test_la_misma_cita_en_los_dos_ordenes_cuenta_una_vez(self):
        texto = (
            "EL ARTÍCULO 12 DEL DECRETO 1795 DE 2000 LO DICE. EL DECRETO 1795 DE 2000, "
            "ARTÍCULO 12, LO REPITE."
        )
        assert _no_verificables(texto) == ["Art. 12 DECRETO 1795/2000"]

    @pytest.mark.parametrize(
        "texto",
        [
            # Un punto de por medio: son dos oraciones.
            "LO REGULA LA LEY 100 DE 1993. ARTÍCULO 48 DEL REGLAMENTO INTERNO.",
            # Otra norma en medio: el artículo es de la Ley 23, en el orden de siempre.
            "LA LEY 1751 DE 2015 Y EL ARTÍCULO 34 DE LA LEY 23 DE 1981 LO RESPALDAN.",
            # Un artículo del contrato no es de una norma.
            "LA CLÁUSULA DEL CONTRATO, ARTÍCULO 12, LO DICE.",
        ],
    )
    def test_no_empareja_lo_que_no_va_junto(self, texto):
        assert _no_verificables(texto) == []

    def test_no_borra_nada(self):
        """Es un aviso para el auditor: de ninguna norma está la lista completa
        de artículos, así que nunca se afirma que el artículo no existe."""
        issues = verificar_citas("EL DECRETO 1795 DE 2000, ARTÍCULO 12, LO DICE.")["issues"]
        assert [i["severidad"] for i in issues] == ["BAJA"]


class TestElPromptDelDispensario:
    GLOSA = "AU0602 - dispositivos no autorizados - Valor objetado: $ 85.000"

    def _prompts(self, eps):
        return get_system_prompt(prefijo="AU", eps=eps) + build_user_prompt(
            texto_glosa=self.GLOSA, contexto_pdf="", codigo="AU0602", eps=eps
        )

    def test_el_decreto_se_cita_por_su_nombre(self):
        prompt = self._prompts("DISPENSARIO MEDICO")
        assert "SIN número de artículo" in prompt
        assert "pilares argumentales" not in prompt

    def test_la_regla_general_sigue_ahi(self):
        assert "PROHIBIDO CITAR NÚMEROS DE ARTÍCULO" in self._prompts("DISPENSARIO MEDICO")

    def test_otras_entidades_no_cambian(self):
        assert "SIN número de artículo" not in self._prompts("NUEVA EPS")
