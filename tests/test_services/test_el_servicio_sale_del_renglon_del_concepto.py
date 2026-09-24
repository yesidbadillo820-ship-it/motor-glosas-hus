"""El «Servicio objetado» sale del renglón del concepto, no de lo que escriba la IA.

24-09-2026, factura HUS0000538275, concepto CL0101 (GL-4638, $438.400). El
dictamen salió con «Servicio objetado: PROCEDIMIENTO QUIRÚRGICO», y lo objetado
era la estancia: el renglón del concepto decía «CUPS 129A02H - INTERNACION
ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - Valor objetado…». En la corrida
anterior (GL-4635) había salido bien: dependía de lo que escribiera la IA.

Por qué: el renglón «Servicio objetado» lo arma el motor desde el 01-09
(`_linea_servicio_determinista`), pero cuando no tiene un CUPS del catálogo usa
la descripción de la IA. Y el extractor de CUPS no reconoce «129A02H» —que sí
está en el catálogo del motor—; en el AU0601 de la misma factura tomó «2230»,
que es la REFERENCIA del drenaje («…SIN CONECTOR-REF: 2230»), en vez de FMQ943.

El renglón del concepto es el dato de qué se facturó, tal como lo trae la
glosa. Se lee de ahí. No es una red nueva: es la fuente que faltaba.
"""

from __future__ import annotations

from app.services.glosa_service import (
    _linea_servicio_determinista,
    _servicio_del_renglon_del_concepto,
)

# Los tres renglones, como los arma la pantalla del lote y como llegan al motor
# (en mayúsculas, que es como queda `texto_base`).
CL0101 = (
    "CL0101 - EL CARGO POR ESTANCIA SEA EN OBSERVACIÓN DE URGENCIAS O HABITACIÓN, QUE VIENE "
    "RELACIONADO EN LOS SOPORTES DE LA FACTURA DE VENTA EN SALUD NO ES PERTINENTE - CUPS "
    "129A02H - INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - VALOR OBJETADO: $ "
    "438.400 - INTERNACIÓN ADULTOS COMPLEJIDAD ALTA HABITACION MÚLTIPLE NO PERTIENENTE LA "
    "INTERNACION PROCEDIMIENTO AMBULATORIO"
)
AU0602 = (
    "AU0602 - LOS DISPOSITIVOS MÉDICOS QUE VIENEN RELACIONADOS O JUSTIFICADOS EN LOS SOPORTES "
    "DE LA FACTURA DE VENTA EN SALUD NO CORRESPONDEN A LOS AUTORIZADOS, SIN LA DEBIDA "
    "JUSTIFICACIÓN - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - VALOR OBJETADO: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)
AU0601 = (
    "AU0601 - EL NÚMERO DE DISPOSITIVOS MÉDICOS QUE VIENEN RELACIONADOS EN LA FACTURA DE VENTA "
    "EN SALUD PRESENTA DIFERENCIA CON LO AUTORIZADO, SIN LA DEBIDA JUSTIFICACIÓN - CUPS FMQ943 "
    "- DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 - VALOR OBJETADO: $ 804.000 - "
    "DRENAJE DE SILICONA NO SIEMPRE ES OBLIGATORIO NI RUTINARIO EN CIRUGÍAS PRIMARIAS SIMPLES"
)
LO_QUE_ESCRIBIO_LA_IA = "PROCEDIMIENTO QUIRÚRGICO"


class TestLosTresConceptosDeLa538275:
    def test_la_estancia_no_es_un_procedimiento_quirurgico(self):
        linea = _linea_servicio_determinista("", LO_QUE_ESCRIBIO_LA_IA, CL0101, "CL0101")
        assert linea == "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE (CUPS 129A02H)"

    def test_la_sutura_sale_con_su_nombre(self):
        """FMQ0429 no está en el catálogo: la descripción va sin el código (el
        aviso de «revise el código» se da aparte)."""
        linea = _linea_servicio_determinista("FMQ0429", LO_QUE_ESCRIBIO_LA_IA, AU0602, "AU0602")
        assert linea == "POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF PDP683G"

    def test_el_codigo_del_renglon_manda_sobre_el_extraido(self):
        """El extractor tomó «2230» (la referencia del drenaje) como si fuera el CUPS."""
        linea = _linea_servicio_determinista("2230", LO_QUE_ESCRIBIO_LA_IA, AU0601, "AU0601")
        assert linea == "DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230"


class TestElRenglon:
    def test_tambien_con_la_raya_larga_del_reanalisis(self):
        """El reanálisis del servidor arma el mismo renglón unido con « — »."""
        texto = "CL0101 — ESTANCIA — CUPS 129A02H — INTERNACION ADULTOS — Valor objetado: $438.400"
        assert _servicio_del_renglon_del_concepto(texto) == ("129A02H", "INTERNACION ADULTOS")

    def test_con_varios_renglones_se_usa_el_del_codigo_conocido(self):
        texto = (
            "TA0201 - CUPS 890201 - CONSULTA - VALOR OBJETADO: $ 50.000 - "
            "TA0201 - CUPS 129A02H - INTERNACION ADULTOS - VALOR OBJETADO: $ 438.400"
        )
        assert _servicio_del_renglon_del_concepto(texto, "129A02H") == (
            "129A02H",
            "INTERNACION ADULTOS",
        )

    def test_con_varios_renglones_y_sin_codigo_no_se_adivina(self):
        texto = (
            "TA0201 - CUPS 890201 - CONSULTA - VALOR OBJETADO: $ 50.000 - "
            "TA0201 - CUPS 129A02H - INTERNACION ADULTOS - VALOR OBJETADO: $ 438.400"
        )
        assert _servicio_del_renglon_del_concepto(texto) is None
        assert (
            _linea_servicio_determinista("", "CONSULTA MEDICA", texto, "TA0201")
            == "CONSULTA MEDICA"
        )

    def test_sin_renglon_queda_como_antes(self):
        """Una glosa pegada a mano, sin renglón de concepto: se usa lo que había."""
        texto = "LA EPS GLOSA LA ESTANCIA POR NO PERTINENTE"
        assert _servicio_del_renglon_del_concepto(texto) is None
        assert (
            _linea_servicio_determinista("", LO_QUE_ESCRIBIO_LA_IA, texto, "CL0101")
            == LO_QUE_ESCRIBIO_LA_IA
        )

    def test_un_cups_del_catalogo_sigue_saliendo_con_su_descripcion_oficial(self):
        texto = "TA0201 - TARIFA - CUPS 890201 - CONSULTA - VALOR OBJETADO: $ 50.000"
        linea = _linea_servicio_determinista("", "", texto, "TA0201")
        assert linea == "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL (CUPS 890201)"
