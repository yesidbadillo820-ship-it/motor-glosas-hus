"""Un limpiador de citas no puede comerse una etiqueta del documento.

QUÉ PASÓ (15-09-2026, pantalla del auditor). La glosa CO0601 de $1.400 de
FAMISANAR —una jeringa desechable de 5 ml— salió con esto impreso DENTRO de la
argumentación jurídica, donde debía ir el recuadro verde:

    «…LA NORMATIVA VIGENTE APLICABLEbackground:#f0fdf4;border:2px solid
      #16a34a;border-radius:8px;padding:12px;margin-top:10px;">»

Es código de la pantalla dentro del escrito que se radica ante la EPS. Un
auditor que reciba eso no discute el fondo: devuelve el documento.

POR QUÉ. El motor neutraliza citas inventadas buscando «…ARTÍCULO N: "texto"»,
y describía el texto entrecomillado como «cualquier cosa que no sea comilla».
Cuando la IA ABRE comillas y NO LAS CIERRA —que es lo que hizo—, esa
descripción sigue de largo, atraviesa el HTML que arma el motor y cierra en la
comilla de `style="`. El reemplazo se traga el `<div style=` y deja el CSS
desnudo.

Una cita legal nunca lleva «<» ni «>»: excluirlos impide que un reemplazo cruce
una etiqueta.

Y DE PASO, EL «LA LA». El mismo reemplazo empieza por su propio artículo, así
que detrás de un «DE LA …» quedaba «DE LA LA NORMATIVA VIGENTE APLICABLE». Se
vio el 14-09 en la glosa #2761 del Dispensario ($6.898.700), repetido dos veces
en la misma frase. La limpieza que ya existía solo miraba «LA la» —mayúscula y
luego minúscula— y los dictámenes van en MAYÚSCULAS SOSTENIDAS.
"""

from __future__ import annotations

import pytest

from app.services.glosa_service import _neutralizar_alucinaciones_prompt as limpiar

# El bloque verde que el motor arma después de la argumentación.
_BLOQUE_VERDE = (
    '<div style="background:#f0fdf4;border:2px solid #16a34a;'
    'border-radius:8px;padding:12px;margin-top:10px;">'
    "<b>Servicio objetado:</b> DISPOSITIVOS MÉDICOS"
)


class TestElCasoDeLaPantalla:
    def test_el_css_no_queda_a_la_vista_del_auditor_de_la_eps(self):
        salida = limpiar(
            'SE CITAN LAS SIGUIENTES DISPOSICIONES: "ARTÍCULO 48 DE LA '
            'CONSTITUCIÓN POLÍTICA DE COLOMBIA" QUE GARANTIZA EL DERECHO '
            "FUNDAMENTAL A LA SALUD; LEY 1751 DE 2015, ARTÍCULO 2: "
            '"LA NORMATIVA VIGENTE APLICABLE' + _BLOQUE_VERDE
        )
        assert "background:#f0fdf4" not in salida or "<div style=" in salida, (
            "el CSS quedó impreso como texto del escrito"
        )

    def test_la_etiqueta_del_recuadro_llega_entera(self):
        salida = limpiar(
            'LEY 1751 DE 2015, ARTÍCULO 2: "LA COBERTURA NO SE RESTRINGE' + _BLOQUE_VERDE
        )
        assert '<div style="background:#f0fdf4' in salida
        assert "Servicio objetado" in salida


class TestNingunReemplazoCruzaUnaEtiqueta:
    @pytest.mark.parametrize(
        "cita",
        [
            'SE CITA TEXTUALMENTE LA CLÁUSULA 5 DEL CONTRATO: "EL PRESTADOR',
            'LA CLÁUSULA 7 DEL CONTRATO DICE: "LA EPS RECONOCERÁ',
            'CLÁUSULA 12 DEL CONTRATO: "LA ENTIDAD PAGARÁ EL VALOR FACTURADO',
            'ARTÍCULO 9 DEL CONTRATO DISPONE: "EL PRESTADOR FACTURARÁ CONFORME',
            'RESOLUCIÓN 2641 DE 2024, ARTÍCULO 12: "SE RECONOCE LA COBERTURA',
            'LA RESOLUCIÓN 3047 DE 2008 ESTABLECE EN SU ARTÍCULO 4: "LOS SERVICIOS',
        ],
    )
    def test_una_comilla_sin_cerrar_no_se_lleva_el_html(self, cita):
        salida = limpiar(cita + _BLOQUE_VERDE)
        assert "<div style=" in salida, f"se comió la etiqueta: {cita[:40]}"
        assert not ("background:#f0fdf4" in salida and "<div style=" not in salida)


class TestLasCitasInventadasSeSiguenNeutralizando:
    """El arreglo no puede costarle la puntería al limpiador."""

    def test_la_resolucion_inventada_se_neutraliza(self):
        salida = limpiar(
            "EN APOYO SE CITA LA RESOLUCIÓN 2641 DE 2024, ARTÍCULO 12: "
            '"SE RECONOCE LA COBERTURA DE LOS DISPOSITIVOS MÉDICOS INCLUIDOS '
            'EN EL CATÁLOGO DE SERVICIOS DE LA UPC". POR LO TANTO SE SOLICITA.'
        )
        assert "2641" not in salida
        assert "NORMATIVA VIGENTE APLICABLE" in salida

    def test_la_clausula_inventada_se_neutraliza(self):
        salida = limpiar(
            'SE CITA TEXTUALMENTE LA CLÁUSULA 5 DEL CONTRATO: "EL PRESTADOR '
            'TENDRÁ DERECHO AL PAGO INTEGRAL DE TODO LO FACTURADO SIN GLOSA".'
        )
        assert "CLÁUSULA 5" not in salida
        assert "cláusulas contractuales" in salida


class TestElArticuloDuplicado:
    """El «DE LA LA NORMATIVA» de la glosa #2761 (14-09, $6.898.700)."""

    def test_no_queda_la_la(self):
        salida = limpiar(
            "EN VIRTUD DE LA RESOLUCIÓN 2641 DE 2024, ARTÍCULO 12: "
            '"SE RECONOCE LA COBERTURA DE LOS DISPOSITIVOS INCLUIDOS EN EL '
            'CATÁLOGO DE LA UPC", SE SOLICITA EL LEVANTAMIENTO.'
        )
        assert "LA LA" not in salida
        assert "EN VIRTUD DE LA NORMATIVA VIGENTE APLICABLE" in salida

    def test_tampoco_en_minuscula_ni_mezclado(self):
        from app.services.glosa_service import _RE_ARTICULO_DUPLICADO

        for antes, despues in (
            ("de la la normativa ", "de la normativa "),
            ("DE LA la NORMATIVA ", "DE LA NORMATIVA "),
            ("EL EL PROCEDIMIENTO ", "EL PROCEDIMIENTO "),
            ("LOS LOS SERVICIOS ", "LOS SERVICIOS "),
        ):
            assert _RE_ARTICULO_DUPLICADO.sub(r"\1 ", antes) == despues, antes

    def test_no_toca_articulos_distintos(self):
        from app.services.glosa_service import _RE_ARTICULO_DUPLICADO

        intacto = "LA EL LOS SERVICIOS DE LA ENTIDAD "
        assert _RE_ARTICULO_DUPLICADO.sub(r"\1 ", intacto) == intacto


# ─── El pie de «3 normas más relevantes» ─────────────────────────────────────


class TestLaLey1438NoSeCuelaEnElPie:
    """El Art. 56 de la Ley 1438 es de PAGOS —plazos, intereses de mora— y el
    57 es del TRÁMITE de glosas. El prompt los tiene entre sus prohibiciones
    duras («salvo que el plazo SEA el argumento») y el catálogo del propio
    motor los ficha como cita frecuente pero inexacta.

    Aun así salieron en cinco dictámenes de tres tandas seguidas —#2694 y
    #2827 (soportes), #3049 y #2959 (tarifas) y la CO0601 de la pantalla del
    15-09— y en ninguno se discutían plazos. No salían en el cuerpo: salían en
    el PIE, que iba de la IA al papel con un solo filtro, el de «¿esto parece
    una norma?».
    """

    def test_el_caso_de_la_pantalla_pierde_el_articulo_56(self):
        from app.services.glosa_service import _solo_normas_citables

        pie = "LEY 1751 DE 2015 ART. 2|LEY 1438 DE 2011 ART. 56|RESOLUCIÓN 2284 DE 2023"
        salida = _solo_normas_citables(
            pie, "ESE HUS NO ACEPTA LA GLOSA POR DISPOSITIVOS MÉDICOS FACTURADOS."
        )
        assert "1438" not in salida
        assert "LEY 1751 DE 2015 ART. 2" in salida
        assert "RESOLUCIÓN 2284 DE 2023" in salida

    @pytest.mark.parametrize(
        "argumento",
        [
            "LA GLOSA SE FORMULÓ DE MANERA EXTEMPORÁNEA.",
            "LA ENTIDAD EXCEDIÓ LOS QUINCE (15) DÍAS HÁBILES.",
            "SE RECLAMAN INTERESES MORATORIOS POR EL PAGO TARDÍO.",
            "LA RESPUESTA SE DIO DENTRO DEL PLAZO LEGAL.",
            "EL TÉRMINO PARA DECIDIR YA VENCIÓ.",
        ],
    )
    def test_cuando_el_plazo_es_el_argumento_si_se_conserva(self, argumento):
        from app.services.glosa_service import _solo_normas_citables

        salida = _solo_normas_citables("LEY 1438 DE 2011 ART. 56", argumento)
        assert "1438" in salida, f"se quitó una cita legítima: {argumento}"

    @pytest.mark.parametrize(
        "renglon",
        [
            "LEY 1438 DE 2011 ART. 56",
            "LEY 1438 DE 2011 ART. 57",
            "LEY 1438/2011 ART. 56",
            "LEY 1438 DE 2011 ARTÍCULO 57",
            "LEY 1438 DE 2011 ARTS. 56",
        ],
    )
    def test_se_caza_escrito_como_se_escriba(self, renglon):
        from app.services.glosa_service import _solo_normas_citables

        assert "1438" not in _solo_normas_citables(renglon, "COBERTURA DEL SERVICIO.")

    def test_no_se_lleva_por_delante_otros_articulos_de_la_misma_ley(self):
        """El Art. 105 (autonomía profesional) sí se cita legítimamente."""
        from app.services.glosa_service import _solo_normas_citables

        salida = _solo_normas_citables("LEY 1438 DE 2011 ART. 105", "PERTINENCIA MÉDICA.")
        assert "105" in salida

    def test_si_el_pie_queda_vacio_no_se_pinta_nada(self):
        from app.services.glosa_service import _solo_normas_citables

        assert _solo_normas_citables("LEY 1438 DE 2011 ART. 56", "COBERTURA.") == ""


# ─── Frases que se quedan a medias ──────────────────────────────────────────


class TestLaPreposicionQueQuedoColgando:
    """15-09-2026. En SEIS dictámenes de las tres tandas de la mesa:

        «...POR CONCEPTO DE DIFERENCIA TARIFARIA SOBRE, INTERPUESTA POR...»
        «...DE DISPOSITIVOS MÉDICOS FACTURADOS BAJO, INTERPUESTA POR...»
        «Servicio objetado: DISPOSITIVOS MÉDICOS -»

    Sale de una plantilla «...DE {concepto} SOBRE {servicio}, ...» con el
    servicio vacío. En español ninguna preposición va pegada a una coma.
    """

    @pytest.mark.parametrize(
        "antes,despues",
        [
            (
                "POR CONCEPTO DE DIFERENCIA TARIFARIA SOBRE, INTERPUESTA POR FAMISANAR.",
                "POR CONCEPTO DE DIFERENCIA TARIFARIA, INTERPUESTA POR FAMISANAR.",
            ),
            (
                "DE DISPOSITIVOS MÉDICOS FACTURADOS BAJO, INTERPUESTA POR LA EPS.",
                "DE DISPOSITIVOS MÉDICOS FACTURADOS, INTERPUESTA POR LA EPS.",
            ),
            (
                "Servicio objetado: DISPOSITIVOS MÉDICOS -",
                "Servicio objetado: DISPOSITIVOS MÉDICOS",
            ),
            (
                "Servicio objetado: PROCEDIMIENTO QUIRÚRGICO FACTURADO BAJO",
                "Servicio objetado: PROCEDIMIENTO QUIRÚRGICO FACTURADO",
            ),
        ],
    )
    def test_los_casos_reales_quedan_limpios(self, antes, despues):
        from app.services.glosa_service import limpiar_frases_a_medias

        assert limpiar_frases_a_medias(antes) == despues

    @pytest.mark.parametrize(
        "texto",
        [
            "ESE HUS NO ACEPTA LA GLOSA Y SOLICITA EL PAGO ÍNTEGRO DE LO FACTURADO.",
            "SE APORTAN LA HISTORIA CLÍNICA, LOS RIPS Y LA FACTURA ELECTRÓNICA.",
            "EL VALOR FACTURADO, CONFORME AL MANUAL, CORRESPONDE A LA TARIFA.",
            "Servicio objetado: ASISTENCIA DEL PARTO CON O SIN EPISIORRAFIA",
            "Contrato: SIN CONTRATO PACTADO",
            "Tarifa aplicada: SOAT PLENO",
            "",
        ],
    )
    def test_no_toca_una_frase_bien_escrita(self, texto):
        from app.services.glosa_service import limpiar_frases_a_medias

        assert limpiar_frases_a_medias(texto) == texto

    def test_no_se_mete_con_el_html(self):
        """La lección de esta misma mañana: la regla del final de renglón
        borraría el «;» que cierra una declaración de CSS y dejaría el estilo
        roto dentro del escrito que lee la EPS."""
        from app.services.glosa_service import limpiar_frases_a_medias

        html = '<div style="background:#f0fdf4;border:2px solid #16a34a;padding:12px;">'
        assert limpiar_frases_a_medias(html) == html
