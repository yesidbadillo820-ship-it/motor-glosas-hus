"""El defecto de fondo: el motor no contestaba la glosa, contestaba el tipo de glosa.

15-09-2026, señalado por el auditor después de seis tandas de la mesa de pruebas:

    «la respuesta del motor es meramente normativa, mil normas mil resoluciones,
     pero no me dice nada que realmente ayude a levantar la glosa... siempre se va
     por otra cosa en vez de ir al punto.»

El caso que lo prueba:

    Glosa:    «SE OBJETA TRASLADO EN AMBULANCIA SIN SOPORTE DE RESOLUCIÓN INTERNA
               DE TARIFAS PRESENTADA EN FACTURA»
    Dictamen: 196 palabras, SIETE resoluciones, tres menciones a la historia
              clínica —que la entidad nunca nombró— y CERO menciones al traslado,
              a la ambulancia o a las tarifas. Sello ✓ VALIDADO, 85%, riesgo BAJO.

Por eso el bucle de correcciones no terminaba: cada malla cazaba una mentira del
escrito, y ninguna miraba si el escrito contestaba la pregunta. Un dictamen puede
tener las normas bien, las citas verificadas y el sello verde, y perder la glosa
igual — la entidad da por no contestado lo que no le nombran, y descuenta sin
entrar al fondo.
"""

from pathlib import Path

from app.services.lo_que_pide_la_entidad import (
    aviso_de_que_no_contesto,
    el_escrito_contesta,
    instruccion_para_la_ia,
    lo_que_echa_de_menos,
)

GLOSA_AMBULANCIA = (
    "SO4201 Existe ausencia total, parcial o inconsistencia de la lista de precios - "
    "SE OBJETA TRASLADO EN AMBULANCIA SIN SOPORTE DE RESOLUCION INTERNA DE TARIFAS "
    "PRESENTADA EN FACTURA"
)
DICTAMEN_QUE_SALIO = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA AUSENCIA DE SOPORTE EN HISTORIA "
    "CLINICA, DADO QUE LA HISTORIA CLINICA INTEGRAL DEL USUARIO FUE EFECTIVAMENTE "
    "REMITIDA COMO PARTE DE LOS SOPORTES DE LA CUENTA DE COBRO, EN CUMPLIMIENTO DE LA "
    "RESOLUCION 1995 DE 1999, DE LA RESOLUCION 839 DE 2017 Y DEL ANEXO TECNICO NO. 5 DE "
    "LA RESOLUCION 3047 DE 2008. LA HISTORIA CLINICA CONSTITUYE UN DOCUMENTO UNICO E "
    "INDIVISIBLE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO INTEGRO."
)


class TestSeLeeLoQueLaEntidadPide:
    """Con las palabras de ella. No se interpreta ni se traduce."""

    def test_el_caso_de_la_ambulancia(self):
        r = lo_que_echa_de_menos(GLOSA_AMBULANCIA)
        assert r["objeto"] == "RESOLUCION INTERNA DE TARIFAS PRESENTADA EN FACTURA"
        assert "TARIFAS" in r["claves"] and "INTERNA" in r["claves"]

    def test_la_microguia_del_dispensario(self):
        r = lo_que_echa_de_menos(
            "SO4201 - CUPS FMQ6276 - Valor objetado: $ 6.390.700 - SE OBJETA MATERIAL DE "
            "PROCEDIMIENTO NO SE EVIDENCIA FRA DE COMPRA Y COTIZACION AVALADA POR SANIDAD "
            "MILITAR PARA SU RESPECTIVO COBRO."
        )
        assert "COTIZACION" in r["claves"]
        assert "SANIDAD" in r["claves"]

    def test_la_epicrisis_neonatal(self):
        """El corte tiene que parar antes del código y del valor."""
        r = lo_que_echa_de_menos(
            "SO0101 1418936 Existe ausencia total, parcial o inconsistencia en la epicrisis "
            "que soporta la estancia u observación de urgencias 105M01 INTERNACION EN UNIDAD "
            "DE CUIDADO INTERMEDIO NEONATAL $ 4.638.000"
        )
        assert r["objeto"] == "epicrisis que soporta la estancia u observación de urgencias"
        assert "EPICRISIS" in r["claves"]
        assert "105M01" not in r["objeto"]
        assert "$" not in r["objeto"]

    def test_la_incubadora_por_mayor_valor_cobrado(self):
        r = lo_que_echa_de_menos(
            "TA5801 SE REALIZA OBJECIÓN POR MAYOR VALOR COBRADO DE ACUERDO A TARIFA "
            "CONTRATADA CON EPS FAMISANAR PARA EL SERVICIO INTERNACION EN UNIDAD DE CUIDADO "
            "BASICO NEONATAL CÓDIGO 120B01 SE RECONOCE LO AUTORIZADO"
        )
        assert "TARIFA" in r["claves"]
        assert "SE RECONOCE" not in r["objeto"]

    def test_la_jeringa_sin_cobertura(self):
        r = lo_que_echa_de_menos(
            "CO0601 Los dispositivos médicos que vienen relacionados o justificados en los "
            "soportes de cobro no están incluidos en la respectiva cobertura SERVICIO SIN "
            "COBERTURA FMQ0178-5 JERINGA DESECHABLE 10 ML"
        )
        assert r["claves"] == ["COBERTURA"]


class TestCuandoNoSeSabeNoSeInventa:
    """Regla 6 del proyecto. Sin fórmula reconocible el motor sigue como antes."""

    def test_una_glosa_de_tarifa_generica_no_produce_reclamo(self):
        """Esa la cubre la red de la liquidación, no esta. Un reclamo débil acá
        sería un bloqueo falso."""
        assert not lo_que_echa_de_menos(
            "TA5801 Los cargos por procedimientos quirúrgicos presentan diferencias con los "
            "valores pactados o establecidos por la norma 740001 CESAREA $ 1.980.300"
        )

    def test_texto_vacio(self):
        assert lo_que_echa_de_menos("") == {}
        assert lo_que_echa_de_menos(None) == {}

    def test_sin_reclamo_no_se_exige_nada(self):
        assert el_escrito_contesta("cualquier cosa", {})

    def test_sin_reclamo_no_hay_aviso(self):
        assert aviso_de_que_no_contesto({}) == ""
        assert instruccion_para_la_ia({}) == ""


class TestElEscritoQueSeFuePorOtroLadoSeDetiene:
    def test_el_dictamen_real_de_la_ambulancia_queda_bloqueado(self):
        r = lo_que_echa_de_menos(GLOSA_AMBULANCIA)
        assert not el_escrito_contesta(DICTAMEN_QUE_SALIO, r)

    def test_un_escrito_que_va_al_punto_pasa(self):
        r = lo_que_echa_de_menos(GLOSA_AMBULANCIA)
        bueno = (
            "ESE HUS NO ACEPTA LA GLOSA SO4201. LA ENTIDAD ECHA DE MENOS LA RESOLUCIÓN "
            "INTERNA DE TARIFAS DEL TRASLADO EN AMBULANCIA; ESA RESOLUCIÓN SE APORTA CON "
            "ESTA RESPUESTA."
        )
        assert el_escrito_contesta(bueno, r)

    def test_citar_siete_normas_no_cuenta_como_contestar(self):
        """Las palabras de relleno del oficio no prueban que se fue al punto."""
        r = lo_que_echa_de_menos(GLOSA_AMBULANCIA)
        puro_derecho = (
            "EN VIRTUD DE LA RESOLUCIÓN 1995 DE 1999, LA RESOLUCIÓN 2284 DE 2023 Y EL "
            "DECRETO 4747 DE 2007, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA SOBRE LA "
            "FACTURA Y EL RECONOCIMIENTO DEL VALOR DEL SERVICIO."
        )
        assert not el_escrito_contesta(puro_derecho, r)

    def test_basta_con_que_nombre_una_de_las_claves(self):
        """El listón es bajo a propósito: caza al que se fue por otro lado, no
        califica la redacción."""
        r = lo_que_echa_de_menos(GLOSA_AMBULANCIA)
        assert el_escrito_contesta("EL HOSPITAL APORTA SUS TARIFAS INSTITUCIONALES.", r)

    def test_el_aviso_nombra_lo_que_la_entidad_pidio(self):
        r = lo_que_echa_de_menos(GLOSA_AMBULANCIA)
        aviso = aviso_de_que_no_contesto(r)
        assert "RESOLUCION INTERNA DE TARIFAS" in aviso
        assert "Refinar con IA" in aviso


class TestLaInstruccionQueLeLlegaALaIA:
    def test_le_dice_que_citar_normas_no_es_contestar(self):
        texto = instruccion_para_la_ia(lo_que_echa_de_menos(GLOSA_AMBULANCIA))
        assert "Citar normas NO es contestar" in texto
        assert "RESOLUCION INTERNA DE TARIFAS" in texto

    def test_le_dice_que_ofrezca_el_documento_si_no_esta(self):
        texto = instruccion_para_la_ia(lo_que_echa_de_menos(GLOSA_AMBULANCIA))
        assert "decilo y ofrecelo" in texto


class TestEstaEnchufadoDeVerdad:
    FUENTE = Path("app/services/glosa_service.py").read_text(encoding="utf-8")

    def test_va_de_ultimas_en_el_prompt(self):
        # 09-10-2026: `texto_ia` es la glosa entera, o el tramo del código
        # principal cuando los demás códigos tienen su propia sección.
        i_reclamo = self.FUENTE.index("_reclamo = lo_que_echa_de_menos(texto_ia)")
        i_user = self.FUENTE.index("user_prompt = build_user_prompt(")
        assert i_reclamo < i_user
        # 04-11-2026 (MG-19): con el texto de la glosa, para la regla de la
        # consulta de control (`regla_de_la_consulta_de_control`).
        assert "instruccion_para_la_ia(_reclamo, texto_ia" in self.FUENTE

    def test_es_una_marca_que_bloquea(self):
        from app.services.glosa_service import _MARCAS_DE_BLOQUEO

        assert "EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ" in [
            m for m, _ in _MARCAS_DE_BLOQUEO
        ]

    def test_el_freno_corre_sobre_el_dictamen_armado(self):
        assert "_reclamo_eps = lo_que_echa_de_menos(" in self.FUENTE
        assert "not el_escrito_contesta(" in self.FUENTE


class TestElPromptNoSeContradiceASiMismo:
    """El motor le ordenaba a la IA la fórmula que él mismo prohíbe.

    La regla 8 del prompt dice, con todas las letras, «NO escribas SOBRE EL
    CODIGO [X]». Dos mil seiscientas líneas más abajo, el bloque de complejidad
    BAJA le entregaba a la IA el molde «...POR CONCEPTO DE [X] SOBRE [CÓDIGO]...».
    La IA obedecía la orden más cercana al caso, escribía el «SOBRE» huérfano, y
    el motor lo borraba después con una red de limpieza. Seis dictámenes de la
    mesa salieron con la frase coja por esta contradicción.
    """

    FUENTE = Path("app/services/glosa_ia_prompts.py").read_text(encoding="utf-8")

    def test_ya_no_ordena_el_sobre_que_prohibe(self):
        assert "SOBRE [CÓDIGO]... DADO QUE" not in self.FUENTE

    def test_la_prohibicion_viaja_con_el_molde(self):
        # 06-10-2026 (GL-4962): el molde lleva el código real de la glosa en vez
        # del marcador, y la prohibición va con él («NO escribas 'SOBRE TA0201'»).
        bloque = self.FUENTE[self.FUENTE.index("COMPLEJIDAD DETECTADA: BAJA") :][:1200]
        assert "NO escribas 'SOBRE {_codigo_del_ejemplo(codigo)}'" in bloque


class TestP1NombraLoQueLaEntidadPidio:
    """«[TIPO]» es la etiqueta del catálogo, no lo que preguntaron.

    El molde de P1 mandaba identificar la glosa por su TIPO —soportes, tarifas,
    pertinencia—. Esa etiqueta es la que llevó al motor a contestar «presunta
    ausencia de soporte en historia clínica» cuando le pidieron una resolución
    interna de tarifas: las dos son glosas de soportes, y el molde no distinguía.
    """

    FUENTE = Path("app/services/glosa_ia_prompts.py").read_text(encoding="utf-8")

    def test_p1_advierte_que_el_tipo_no_es_la_pregunta(self):
        p1 = self.FUENTE[self.FUENTE.index("P1 IDENTIFICACIÓN + EVIDENCIA") :][:2200]
        assert "Esa etiqueta NO es lo que" in p1
        assert "CON LAS PALABRAS DE ELLA" in p1

    def test_p1_trae_el_caso_de_la_ambulancia_como_ejemplo(self):
        p1 = self.FUENTE[self.FUENTE.index("P1 IDENTIFICACIÓN + EVIDENCIA") :][:2200]
        assert "RESOLUCIÓN INTERNA DE TARIFAS" in p1
        assert "PRESUNTA AUSENCIA DE SOPORTE EN HISTORIA CLÍNICA" in p1

    def test_la_orden_va_antes_de_las_normas(self):
        p1 = self.FUENTE[self.FUENTE.index("P1 IDENTIFICACIÓN + EVIDENCIA") :][:2200]
        assert "ANTES de cualquier" in p1
