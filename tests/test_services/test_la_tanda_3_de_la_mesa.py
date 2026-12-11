"""Los cinco defectos que sacó la tercera tanda de la mesa de pruebas.

15-09-2026. Se volvieron a analizar tres glosas ya perdidas (#3049 cesárea,
#2827 epicrisis neonatal, #2694 microguía del Dispensario) y los dictámenes
salieron con cinco defectos NUEVOS, ninguno de la IA: los cinco los puso el
propio motor al limpiar el escrito. Cada uno tiene acá su prueba con el texto
real que salió en pantalla.
"""

from app.services.glosa_service import (
    _FRASES_DE_RELLENO,
    _colapsar_repeticiones,
    _quitar_frase_mutilada,
    _sin_la_voz_del_motor,
)
from app.services.subconceptos_glosa import (
    auditar_subconceptos_respondidos,
    detectar_subconceptos,
)


class TestElRevisorNoLeeLoQueEscribioElMotor:
    """#3049 — el sello marcó «cita literal falsa» sobre un aviso del motor."""

    AVISO = (
        '<div style="background:#fee2e2;border-left:4px solid #dc2626;padding:16px;">'
        '<h4 style="color:#991b1b;">EL ESCRITO CONTRADICE LA TARIFA PACTADA QUE '
        "TIENE EL MOTOR</h4>"
        "<p>La argumentación se apoya en la norma de los servicios SIN tarifa "
        "asignada teniendo pactada «SOAT UVB VIGENTE -5 % (servicios CUPS) / "
        "VALOR FIJO (medicamentos y suministros)». Corrija antes de radicar.</p>"
        "</div>"
    )
    ARGUMENTO = (
        '<div style="padding:20px"><p>ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE '
        "DIFERENCIA TARIFARIA. SE SOLICITA EL LEVANTAMIENTO.</p></div>"
    )

    def test_el_aviso_del_motor_no_llega_al_revisor(self):
        limpio = _sin_la_voz_del_motor(self.ARGUMENTO + self.AVISO)
        assert "SOAT UVB VIGENTE -5 %" not in limpio

    def test_el_escrito_del_hospital_queda_intacto(self):
        limpio = _sin_la_voz_del_motor(self.ARGUMENTO + self.AVISO)
        assert "ESE HUS NO ACEPTA GLOSA" in limpio
        assert "SE SOLICITA EL LEVANTAMIENTO" in limpio

    def test_la_cita_deja_de_salir_como_hallazgo_grave(self):
        from app.services.citation_verifier import verificar_citas

        antes = verificar_citas(self.ARGUMENTO + self.AVISO, eps="FAMISANAR EPS")
        despues = verificar_citas(
            _sin_la_voz_del_motor(self.ARGUMENTO + self.AVISO), eps="FAMISANAR EPS"
        )
        assert any(i["tipo"] == "CITA_LITERAL_FALSA" for i in antes.get("issues", []))
        assert not [i for i in despues.get("issues", []) if i["tipo"] == "CITA_LITERAL_FALSA"]

    def test_los_avisos_en_texto_plano_tambien_se_descuentan(self):
        texto = "ESE HUS NO ACEPTA LA GLOSA.\n⛔ NO RADICAR TODAVÍA: falta el soporte.\n"
        assert "NO RADICAR TODAVÍA" not in _sin_la_voz_del_motor(texto)
        assert "ESE HUS NO ACEPTA LA GLOSA" in _sin_la_voz_del_motor(texto)

    def test_un_dictamen_sin_avisos_no_se_toca(self):
        assert _sin_la_voz_del_motor(self.ARGUMENTO) == self.ARGUMENTO

    def test_ninguna_llamada_al_revisor_lee_el_dictamen_crudo(self):
        """La red vale si está enchufada en TODAS las revisiones, no en una."""
        import re
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        assert not re.findall(r"_vc\(\s*dictamen\b", fuente)
        # 13-10-2026 (batería 9c39ebc3, CIT-1): el texto revisado se guarda en
        # `_texto_revisado` para saber si el escrito cambió después y repetir
        # la revisión. Cada llamada recibe ese texto o el mismo cálculo, y ese
        # texto siempre sale de `_sin_la_voz_del_motor`.
        llamadas = re.findall(r"_vc\(\s*([^,]+),", fuente)
        assert len(llamadas) >= 4, llamadas
        assert set(llamadas) <= {"_sin_la_voz_del_motor(dictamen)", "_texto_revisado"}, llamadas
        # 10-12-2026 (Fase 2 de la auditoría): recibir de vuelta el texto revisado de una etapa
        # (`_etapa7.texto_revisado`, `_etapa11["_texto_revisado"]`) no es guardarlo otra vez.
        guardados = re.findall(r"\b_texto_revisado = (?!None\b)(?!_etapa\d+[.\[])([^\n]+)", fuente)
        assert guardados and set(guardados) == {"_sin_la_voz_del_motor(dictamen)"}, guardados


class TestElRellenoNoSeRepiteTresVeces:
    """#2694 — «LA NORMATIVA VIGENTE APLICABLE» salió enumerada tres veces."""

    def test_el_caso_real_queda_con_una_sola(self):
        salio = (
            "Y DE ACUERDO CON LA NORMATIVA VIGENTE APLICABLE, LA NORMATIVA VIGENTE "
            "APLICABLE, Y LA NORMATIVA VIGENTE APLICABLE, SE SOLICITA EL LEVANTAMIENTO."
        )
        assert _colapsar_repeticiones(salio, _FRASES_DE_RELLENO) == (
            "Y DE ACUERDO CON LA NORMATIVA VIGENTE APLICABLE, SE SOLICITA EL LEVANTAMIENTO."
        )

    def test_tambien_cuando_las_separa_una_preposicion(self):
        salio = "EN VIRTUD DE LA NORMATIVA VIGENTE APLICABLE, DE LA NORMATIVA VIGENTE APLICABLE, SE SOLICITA."
        assert _colapsar_repeticiones(salio, _FRASES_DE_RELLENO) == (
            "EN VIRTUD DE LA NORMATIVA VIGENTE APLICABLE, SE SOLICITA."
        )

    def test_una_sola_vez_no_se_toca(self):
        bueno = "SE APLICA LA NORMATIVA VIGENTE APLICABLE Y SE SOLICITA EL LEVANTAMIENTO."
        assert _colapsar_repeticiones(bueno, _FRASES_DE_RELLENO) == bueno

    def test_no_toca_lo_que_escribio_el_modelo(self):
        """Solo colapsa las frases que inyecta el motor, no cualquier repetición."""
        texto = "LA FACTURA ELECTRÓNICA, LA FACTURA ELECTRÓNICA Y LA FACTURA ELECTRÓNICA."
        assert _colapsar_repeticiones(texto, _FRASES_DE_RELLENO) == texto

    def test_las_frases_de_relleno_se_sacan_de_las_propias_tablas(self):
        assert "LA NORMATIVA VIGENTE APLICABLE" in _FRASES_DE_RELLENO
        assert all(len(f) >= 15 for f in _FRASES_DE_RELLENO)


class TestLaFraseQueQuedoPartida:
    """#3049 — «…AL PRESENTE SERVICIO.OS A LA UVB MENOS CINCO POR CIENTO.»"""

    def test_el_caso_real_pierde_la_oracion_mutilada(self):
        salio = (
            "LO CUAL ES APLICABLE AL PRESENTE SERVICIO.OS A LA UVB MENOS CINCO "
            "POR CIENTO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert _quitar_frase_mutilada(salio) == (
            "LO CUAL ES APLICABLE AL PRESENTE SERVICIO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_no_se_inventa_lo_que_decia_la_frase(self):
        """Se borra, no se completa: adivinar el texto sería inventar."""
        salio = "EL VALOR ES CORRECTO.OS A LA TARIFA PACTADA. FIN."
        assert "TARIFA PACTADA" not in _quitar_frase_mutilada(salio)

    def test_las_abreviaturas_no_se_tocan(self):
        for bueno in (
            "LA SOCIEDAD S.A.S. RADICÓ LA FACTURA. SE SOLICITA EL LEVANTAMIENTO.",
            "EL PROVEEDOR DE EE.UU. ENVIÓ EL MATERIAL. SE SOLICITA.",
        ):
            assert _quitar_frase_mutilada(bueno) == bueno

    def test_el_articulo_con_numero_no_se_toca(self):
        bueno = "SEGÚN EL ART.87 DEL DECRETO 2423 DE 1996. SE SOLICITA."
        assert _quitar_frase_mutilada(bueno) == bueno

    def test_un_espacio_que_falta_no_es_una_mutilacion(self):
        """«CORRECTO.LA ENTIDAD» es un espacio perdido: borrar sería perder texto."""
        bueno = "EL VALOR FACTURADO ES CORRECTO.LA ENTIDAD NO LO DISCUTE. SE SOLICITA."
        assert _quitar_frase_mutilada(bueno) == bueno

    def test_no_cruza_una_etiqueta(self):
        html = '<div style="padding:12px;background:#fff">TEXTO NORMAL.</div>'
        assert _quitar_frase_mutilada(html) == html

    def test_esta_enchufada_antes_de_armar_el_dictamen(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        assert "argumento = _quitar_frase_mutilada(argumento)" in fuente


class TestElLetreroDeNormasDiceLaVerdad:
    """#2827 — el título anunciaba «3 normas» y debajo había dos."""

    def test_el_numero_se_cuenta_sobre_lo_que_quedo(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        assert "FUNDAMENTO NORMATIVO — 3 normas más relevantes" not in fuente
        assert '_n_normas = len([x for x in normas_clave.split("|") if x.strip()])' in fuente

    def test_con_una_sola_norma_el_letrero_va_en_singular(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        assert '"1 norma relevante para este caso"' in fuente


class TestNoSeMarcaComoMudoUnConceptoQueSiSeRespondio:
    """#2694 — el letrero rojo señalaba el único concepto que el escrito sí
    respondía, y de paso le quitaba 8 puntos al dictamen."""

    GLOSA = (
        "SO4201 - Existe ausencia total, parcial o inconsistencia de la lista de "
        'precios - CUPS FMQ6276 - MICROGUIA CON PUNTA 0,10 - 14 REGULAR 0.014" X '
        "200 CM - Valor objetado: $ 6.390.700 - SE OBJETA MATERIAL DE PROCEDIMIENTO "
        "NO SE EVIDENCIA FRA DE COMPRA Y COTIZACION AVALADA POR SANIDAD MILITAR "
        "PARA SU RESPECTIVO COBRO."
    )

    def test_el_dictamen_que_si_responde_no_se_marca(self):
        subs = detectar_subconceptos(self.GLOSA)
        assert len(subs) >= 2
        dictamen = (
            "ESE HUS NO ACEPTA LA GLOSA POR AUSENCIA O INCONSISTENCIA DE LISTA DE "
            "PRECIOS Y FALTA DE FACTURA DE COMPRA Y COTIZACIÓN, RESPECTO DEL "
            "PROCEDIMIENTO CON CÓDIGO FMQ6276. SE SOLICITA EL LEVANTAMIENTO."
        )
        assert auditar_subconceptos_respondidos(dictamen, subs) == (True, [])

    def test_el_codigo_del_renglon_vale_como_respuesta(self):
        """Si el escrito nombra el código objetado, está hablando de ese renglón.

        Sin esta señal, el vocabulario cerrado dejaba el concepto principal como
        «sin responder» porque el dictamen dijo «procedimiento» donde la entidad
        había dicho «material». El otro concepto —la cotización— sí queda
        marcado, y debe quedar: de eso el escrito no dice nada.
        """
        subs = detectar_subconceptos(self.GLOSA)
        solo_codigo = (
            "ESE HUS NO ACEPTA LA GLOSA RESPECTO DEL CÓDIGO FMQ6276. LA ENTIDAD NO "
            "PRECISÓ QUÉ DOCUMENTO ECHA DE MENOS."
        )
        _ok, omitidos = auditar_subconceptos_respondidos(solo_codigo, subs)
        assert not [o for o in omitidos if "lista de precios" in o.lower()]
        assert [o for o in omitidos if "COTIZACION" in o]

    def test_el_dictamen_mudo_sigue_marcandose(self):
        """La red no puede ablandarse: callar un concepto es regalarlo."""
        subs = detectar_subconceptos(self.GLOSA)
        mudo = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO."
        ok, omitidos = auditar_subconceptos_respondidos(mudo, subs)
        assert not ok
        assert len(omitidos) == len(subs)

    def test_el_vocabulario_de_soportes_quedo_cubierto(self):
        from app.services.subconceptos_glosa import _RE_PALABRAS_RESUMEN

        for palabra in (
            "LISTA DE PRECIOS",
            "FACTURA DE COMPRA",
            "EPICRISIS",
            "HISTORIA CLÍNICA",
            "DESCRIPCIÓN QUIRÚRGICA",
            "REGISTRO DE ANESTESIA",
            "ORDEN MÉDICA",
            "SOPORTES",
            "RIPS",
        ):
            assert _RE_PALABRAS_RESUMEN.search(palabra), palabra
