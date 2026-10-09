"""Lo que mostró la batería 71cab92a (09-10-2026), arreglos pequeños.

La batería con el código del #938 bajó de 9 a 4 NO LISTO. La revisión de los
78 escritos encontró defectos que el motor no frenaba. Aquí van los que se
arreglan ajustando una pieza que ya existía, sin red nueva:

- «LOS CUPS Y SU APLICABILIDAD» salía «LOS EL PROCEDIMIENTO FACTURADO SU
  APLICABILIDAD» (N10-1): la «Y» se tomaba por una casilla del esqueleto.
- «DEXTROSA A.D. AL 10%» salía «DEXTROSA.D. AL 10%» (N02, y los papeles
  reales c11, c12, c13 y c15).
- «TARIFA PACTADA EN EL S-13-1-03-1-04958» sin la palabra CONTRATO (N05, N07).
- La EPS «proponía» como CUPS alternativo el mismo CUPS del renglón (N22, N25).
- La negación del cobro doble con el molde de Groq («LA AFIRMACION DE LA
  AUDITORIA DE QUE…NO SE AJUSTA») no la veía el freno del 30-09 (N18 ×3).
"""

from __future__ import annotations

from app.services.analizador_motivo_eps import (
    construir_bloque_motivo_eps,
    extraer_puntos_eps,
)
from app.services.glosa_service import (
    _neutralizar_placeholders_template,
    _niega_la_duplicidad,
    generar_texto_tarifa_match,
    limpiar_frases_a_medias,
)

GLOSA_N22 = (
    "TA0801 - SE RECONOCE TARIFA SOAT MENOS 5% SEGUN CONTRATO - CUPS 871121 - "
    "RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 5.500"
)


class TestLaCasillaDeLetras:
    def test_la_y_de_los_cups_y_su_no_es_una_casilla(self):
        texto = "LA VIGENCIA DE LOS CUPS Y SU APLICABILIDAD EN FACTURACIÓN"
        assert _neutralizar_placeholders_template(texto) == texto

    def test_el_codigo_y_el_valor_no_es_una_casilla(self):
        texto = "SE VERIFICÓ EL CÓDIGO Y EL VALOR DE LA FACTURA"
        assert _neutralizar_placeholders_template(texto) == texto

    def test_la_casilla_de_verdad_se_sigue_reemplazando(self):
        assert "EL PROCEDIMIENTO FACTURADO" in _neutralizar_placeholders_template(
            "SE FACTURÓ EL CUPS YX."
        )
        assert "EL PROCEDIMIENTO FACTURADO" in _neutralizar_placeholders_template(
            "CORRESPONDE AL CUPS Y."
        )
        assert "EL CÓDIGO DE LA GLOSA APLICADA" in _neutralizar_placeholders_template(
            "LA GLOSA CON CÓDIGO X FUE RESPONDIDA"
        )


class TestLaAbreviaturaNoPierdeLaLetra:
    def test_dextrosa_a_d_queda_entera(self):
        texto = "(DEXTROSA A.D. AL 10% BOLSA X 500ML)"
        assert limpiar_frases_a_medias(texto) == texto

    def test_la_hora_a_m_queda_entera(self):
        texto = "INGRESÓ A LAS 8 A.M. AL SERVICIO DE URGENCIAS"
        assert limpiar_frases_a_medias(texto) == texto

    def test_la_preposicion_colgando_se_sigue_quitando(self):
        assert limpiar_frases_a_medias("EL CONCEPTO SOBRE , SE OBJETA") == "EL CONCEPTO, SE OBJETA"
        assert limpiar_frases_a_medias("SE FACTURÓ EL SERVICIO DE.") == "SE FACTURÓ EL SERVICIO."


class TestElNumeroDeContratoLlevaLaPalabra:
    def _texto(self, numero: str) -> str:
        info = {
            "tarifa": {
                "contrato_numero": numero,
                "eps": "FAMISANAR",
                "codigo_cups": "890202",
                "descripcion": "CONSULTA",
                "modalidad": "SOAT UVB -5%",
            },
            "valor_pactado_calc": 50000.0,
            "valor_facturado": 50000.0,
        }
        return generar_texto_tarifa_match("TA0201", 50000.0, info)

    def test_el_numero_solo_queda_con_contrato_delante(self):
        texto = self._texto("S-13-1-03-1-04958")
        assert "PACTADA EN EL CONTRATO S-13-1-03-1-04958" in texto
        assert "EN EL S-13" not in texto

    def test_si_ya_dice_contrato_no_se_repite(self):
        texto = self._texto("CONTRATO 440-DIGSA/DMBUG-2025")
        assert "EN EL CONTRATO 440-DIGSA/DMBUG-2025" in texto
        assert "CONTRATO CONTRATO" not in texto


class TestElCupsAlternativo:
    def test_el_cups_del_renglon_no_es_un_alternativo(self):
        assert extraer_puntos_eps(GLOSA_N22)["cups_alternativo"] is None
        assert "CUPS alternativo" not in construir_bloque_motivo_eps(GLOSA_N22)

    def test_un_cups_distinto_si_es_alternativo(self):
        glosa = (
            "TA0801 - SE RECONOCE TARIFA SOAT CUPS 871111 - CUPS 871121 - "
            "RADIOGRAFIA DE TORAX - Valor objetado: $ 5.500"
        )
        assert extraer_puntos_eps(glosa)["cups_alternativo"] == "871111"
        assert "consta en historia clínica" not in construir_bloque_motivo_eps(glosa)


class TestLaNegacionDelCobroDoble:
    # Las tres de N18 en la batería 71cab92a, y la de N18-2 de la anterior.
    NEGACIONES = [
        "LA AFIRMACION DE LA AUDITORIA DE QUE EXISTE DUPLICIDAD NO SE AJUSTA A LA REALIDAD "
        "CLÍNICA PORQUE EN EL HISTORIAL SOLO SE REGISTRA UNA NOTA.",
        "LA AFIRMACION DE LA AUDITORIA DE QUE SOLO EXISTE UNA NOTA DE EVOLUCIÓN PARA DOS "
        "CONSULTAS DE CONTROL NO SE AJUSTA A LA REALIDAD CLÍNICA, PORQUE CADA CONSULTA…",
        "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE LA DUPLICIDAD DE CONSULTAS FACTURADAS ES "
        "INAPROPIADA NO SE AJUSTA A LA REALIDAD CLÍNICA.",
        "LA AFIRMACION DE LA AUDITORIA DE QUE SE FACTURARON DOS CONSULTAS DE CONTROL POR "
        "ESPECIALISTA EL MISMO DÍA NO SE AJUSTA A LA REALIDAD CLÍNICA.",
    ]

    def test_el_molde_de_groq_niega_la_duplicidad(self):
        for frase in self.NEGACIONES:
            assert _niega_la_duplicidad(f"<p>{frase}</p>"), frase

    def test_el_molde_sobre_otra_cosa_no_cuenta(self):
        frase = (
            "LA AFIRMACION DE LA AUDITORIA DE QUE FALTA LA AUTORIZACIÓN NO SE AJUSTA A LA "
            "REALIDAD, PUES LA AUTORIZACIÓN FUE EXPEDIDA."
        )
        assert not _niega_la_duplicidad(f"<p>{frase}</p>")

    def test_la_aceptacion_no_cuenta_como_negacion(self):
        frase = "SE ACEPTA LA GLOSA: SE EVIDENCIA UNA ÚNICA ATENCIÓN EL MISMO DÍA."
        assert not _niega_la_duplicidad(f"<p>{frase}</p>")
