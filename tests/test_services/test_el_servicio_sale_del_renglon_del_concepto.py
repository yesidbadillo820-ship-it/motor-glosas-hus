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
        """27-11-2026: 129A02H es el código propio del HUS; el CUPS es 129A02
        (`test_el_codigo_propio_del_hus_no_es_un_cups.py`)."""
        linea = _linea_servicio_determinista("", LO_QUE_ESCRIBIO_LA_IA, CL0101, "CL0101")
        assert linea == (
            "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE "
            "(CUPS 129A02; CÓDIGO PROPIO DEL HUS 129A02H)"
        )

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


class TestLoQueCazoLaRevision:
    """Revisión adversarial corta del 24-09 (noche) sobre el primer arreglo."""

    def test_la_observacion_de_la_eps_no_sale_como_servicio(self):
        """En los conceptos vinculados del reanálisis, la observación va ANTES del
        «Valor objetado»: la descripción es un solo tramo."""
        texto = (
            "AU0602 — LOS DISPOSITIVOS MÉDICOS … — VALOR OBJETADO: $85.000 — CUPS FMQ0429 — "
            "POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF PDP683G — POLICLIOXANONA "
            "INCLUIDA DENTRO DE LOS MATERIALES DEL PROCEDIMIENTO LA SUTURA — VALOR OBJETADO: $85.000"
        )
        linea = _linea_servicio_determinista("FMQ0429", "SUTURA POLIDIOXANONA 3-0", texto, "AU0602")
        assert "INCLUIDA DENTRO DE LOS MATERIALES" not in linea, linea

    def test_una_palabra_no_es_un_codigo(self):
        texto = (
            "CO0101 - EL CUPS REPORTADO - NO COINCIDE CON EL PROCEDIMIENTO REALIZADO 890701 - "
            "VALOR OBJETADO $ 50.000"
        )
        linea = _linea_servicio_determinista("890701", "CONSULTA DE URGENCIAS", texto, "CO0101")
        assert linea == "CONSULTA DE URGENCIAS POR MEDICINA GENERAL (CUPS 890701)", linea

    def test_un_nombre_corto_no_se_vuelve_no_especificado(self):
        texto = (
            "SO0601 - SOPORTES - CUPS FMQ0001 - OXIGENO - VALOR OBJETADO: $ 12.000 - "
            "NO SE EVIDENCIA SOPORTE"
        )
        linea = _linea_servicio_determinista(
            "FMQ0001", "OXIGENO MEDICINAL POR HORA", texto, "SO0601"
        )
        assert linea == "OXIGENO MEDICINAL POR HORA", linea

    def test_un_cups_del_catalogo_no_lo_reemplaza_otro_codigo(self):
        texto = "TA0201 - TARIFA - CUPS FMQ0001 - OXIGENO POR HORA - VALOR OBJETADO: $ 12.000"
        linea = _linea_servicio_determinista("890201", "", texto, "TA0201")
        assert linea == "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL (CUPS 890201)", linea


class TestElAvisoDeConceptosSinResponder:
    """El renglón «Servicio objetado» copia la descripción de la glosa. Si el
    aviso de «conceptos SIN responder» lo mira, cree contestado lo que el
    argumento no contestó (revisión corta del 24-09)."""

    GLOSA = (
        "SO0601 - AUSENCIA DE SOPORTES - CUPS FMQ0001 - OXIGENO POR HORA EN HOSPITALIZACION - "
        "VALOR OBJETADO: $ 120.000 - NO SE EVIDENCIA ORDEN MEDICA. ADICIONALMENTE SE GLOSA EL "
        "OXIGENO COBRADO POR HORA Y NO POR JORNADA"
    )

    def test_el_renglon_del_servicio_haria_creer_contestada_la_objecion(self):
        """El mecanismo, para que se entienda por qué el aviso no lo mira."""
        from app.services.glosa_service import GlosaService
        from app.services.subconceptos_glosa import (
            auditar_subconceptos_respondidos,
            detectar_subconceptos,
        )

        subs = detectar_subconceptos(self.GLOSA)
        html = GlosaService.__new__(GlosaService)._generar_dictamen_html(
            codigo="SO0601",
            valor="$120.000",
            cod_res="RE9901",
            desc_res="GLOSA NO ACEPTADA",
            argumento=(
                "ESE HUS NO ACEPTA LA GLOSA SO0601. LA ORDEN MÉDICA OBRA EN LA HISTORIA "
                "CLÍNICA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
            ),
            eps="DISPENSARIO MEDICO",
            tipo="SOPORTES",
            servicio="OXIGENO POR HORA EN HOSPITALIZACION",
        )
        assert auditar_subconceptos_respondidos(html, subs) == (True, [])
        import re

        sin_servicio = re.sub(r"<b>\s*Servicio objetado:\s*</b>[^<]*", "", html, flags=re.I)
        ok, omitidos = auditar_subconceptos_respondidos(sin_servicio, subs)
        assert not ok and any("OXIGENO COBRADO POR HORA" in o for o in omitidos)

    def test_el_aviso_se_calcula_sin_el_renglon_del_servicio(self):
        from pathlib import Path

        fuente = (
            Path(__file__).resolve().parents[2] / "app" / "services" / "glosa_service.py"
        ).read_text(encoding="utf-8")
        assert "auditar_subconceptos_respondidos(_sin_servicio, _subs)" in fuente
        assert "auditar_subconceptos_respondidos(dictamen, _subs)" not in fuente
