"""Batería 9c39ebc3 (13-10-2026), bloque 1: lo que el BLOQUE 1 le decía a la IA.

El BLOQUE 1 del prompt son los «datos del caso», los que la IA usa tal cual.
La revisión de los 78 escritos encontró que le daba datos falsos o que no venían
al caso, y la IA los usaba como argumento. Las glosas de estas pruebas son
inventadas, sin pacientes reales.

BA-07 (a). La tarifa y el contrato iban en cualquier causal. En soportes,
autorización y cobertura la IA los volvió argumento:
    N13-2 (SO0101, NUEVA EPS): «SE ENCUENTRA CUBIERTO POR LA TARIFA SOAT PLENO Y
           NO REQUIERE CONTRATO PACTADO».
    N09-1 (AU0802, SANITAS): «SEGÚN LA TARIFA SOAT PLENO ESTE PROCEDIMIENTO NO
           REQUIERE AUTORIZACIÓN PREVIA».
    N12-2 (AU2302, FOMAG): «FACTURADO CONFORME A LA TARIFA SOAT -15% Y AL
           CONTRATO NO. 12076-359-2025».
  Ahora, si ni la causal ni la glosa tratan de tarifa o de contrato, los dos
  renglones dicen que no aplican y que no se mencionen.

BA-07 (b) y BB-3. Con NUEVA EPS (contrato hasta el 31-03-2026) y COMPENSAR
(hasta el 03-04-2026) el renglón decía «la entidad no tiene contrato identificado
en el sistema». Es falso: la malla los tiene, y el propio párrafo del motor dice
«EXISTE EL CONTRATO… NO SE NIEGA EL VÍNCULO». N16-2 salió «EN AUSENCIA DE
CONTRATO PACTADO». La etiqueta «SIN CONTRATO PACTADO» se queda (con la fecha
conocida es una decisión tomada a propósito); cambia la nota. Al Dispensario,
desde el 31-07-2026, no se le nombra el contrato (DS-09).

BB-2. La tarifa institucional del catálogo iba como «Valor pactado» en el BLOQUE
1 y como «Valor pactado fijo» en el agente tarifario, contra la decisión del
09-10 («institucional, como referencia»). N17-1: «Y EL VALOR PACTADO ES
$662.400». En N22, además, al lado del contrato vigente a SOAT −5 %.

BA-16. Sin valor facturado, la instrucción de cuando falta la fecha pedía igual
«…FACTURADO A [VALOR FACT].», y la IA puso lo objetado: N10-1 «VALOR OBJETADO DE
$ 640.000, FACTURADO A $ 640.000».

30-11-2026, la malla del 18-11-2026: prorrogó los contratos de NUEVA EPS (hasta el
31-03-2027) y de COMPENSAR (hasta el 03-04-2027), y la Policía tiene contrato general
desde el 13-11-2026. Las pruebas del contrato que ya terminó usan ahora a SUMIMEDICAL
(FPS23-050, terminó el 31-07-2026) y a la Policía general en septiembre (el
068-5-200004-26 terminó el 15-08-2026). Lo que prueban no cambia.
"""

from __future__ import annotations

import asyncio
import datetime as dt

from app.services.glosa_ia_prompts import NO_AFIRMAR_SIN_FECHA, build_user_prompt

DIA_DE_LA_BATERIA = dt.date(2026, 9, 15)  # la fecha de radicación de los casos

N03 = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - SE GLOSA POR SER UN "
    "SERVICIO NO INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD - CUPS 881202 - "
    "ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 310.000"
)
N09 = (
    "AU0802 - Apoyos diagnósticos no corresponden a los autorizados - LA AUTORIZACION "
    "APORTADA CORRESPONDE A ECOGRAFIA DE ABDOMEN Y SE FACTURA TOMOGRAFIA DE ABDOMEN "
    "AMBULATORIA - CUPS 879410 - TOMOGRAFIA COMPUTADA DE ABDOMEN - Valor objetado: $ 412.000"
)
N10 = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - EL ESTUDIO NO ESTA "
    "INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL - CUPS 883101 - "
    "RESONANCIA MAGNETICA DE CEREBRO - Valor objetado: $ 640.000"
)
N12 = (
    "AU2302 - Procedimiento no quirúrgico no corresponde al autorizado - PACIENTE "
    "INGRESA POR URGENCIAS CON TRIAGE II, SE REALIZA ELECTROCARDIOGRAMA SIN "
    "AUTORIZACION - CUPS 895100 - ELECTROCARDIOGRAMA DE RITMO O DE SUPERFICIE - "
    "Valor objetado: $ 38.200"
)
N13 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia u "
    "observación de urgencias - SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA "
    "RESOLUCION 3047 DE 2008: NO SE APORTA HOJA DE ATENCION DE URGENCIAS - CUPS 129A02 - "
    "INTERNACION GENERAL - Valor objetado: $ 286.000"
)
N16 = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO - SE FACTURAN "
    "$ 57.300, SE RECONOCEN $ 45.000 Y SE OBJETAN $ 12.300 - CUPS 890202 - CONSULTA DE "
    "PRIMERA VEZ POR ESPECIALISTA - Valor objetado: $ 12.300"
)
N17 = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $1,234,500.00"
)
N22 = (
    "TA0801 - SE RECONOCE TARIFA SOAT MENOS 5% SEGUN CONTRATO - CUPS 871121 - "
    "RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 5.500"
)
N25 = (
    "TA0801 - SE LIQUIDA A TARIFA SOAT SMLV SEGUN CONTRATO, SE FACTURA A OTRA TARIFA - "
    "CUPS 871121 - RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 7.200"
)


def _bloque_1(prompt: str) -> str:
    i = prompt.index("BLOQUE 1")
    return prompt[i : prompt.index("REGLA CRÍTICA DE DATOS", i)]


def _prompt(glosa: str, codigo: str, eps: str, fecha=DIA_DE_LA_BATERIA, **k) -> str:
    valor = glosa.rsplit("Valor objetado:", 1)[1].strip()
    return build_user_prompt(glosa, "", codigo, eps, valor_objetado=valor, fecha_hecho=fecha, **k)


# ── BA-07 (a): la tarifa y el contrato, solo donde vienen al caso ──────────


class TestEnCausalesQueNoSonDeTarifa:
    def test_n13_nueva_eps_soportes_no_recibe_tarifa_ni_sin_contrato(self):
        b1 = _bloque_1(_prompt(N13, "SO0101", "NUEVA EPS"))
        for texto in ("SOAT PLENO", "SIN CONTRATO PACTADO", "Tarifa pactada", "Manual Tarifario"):
            assert texto not in b1, f"el BLOQUE 1 de una glosa de soportes trae «{texto}»"
        assert "no tiene contrato identificado" not in b1
        assert "NO APLICA A ESTA CAUSAL" in b1

    def test_n09_sanitas_autorizacion_no_recibe_tarifa(self):
        b1 = _bloque_1(_prompt(N09, "AU0802", "SANITAS", fecha=None))
        assert "SOAT PLENO" not in b1
        assert "SIN CONTRATO PACTADO" not in b1
        assert "NO APLICA A ESTA CAUSAL" in b1

    def test_n03_sanitas_cobertura_no_recibe_tarifa(self):
        b1 = _bloque_1(_prompt(N03, "CO0801", "SANITAS"))
        assert "SOAT PLENO" not in b1
        assert "NO APLICA A ESTA CAUSAL" in b1

    def test_n12_fomag_autorizacion_no_recibe_contrato_ni_tarifa(self):
        b1 = _bloque_1(_prompt(N12, "AU2302", "FOMAG", fecha=None))
        assert "12076-359-2025" not in b1
        assert "SOAT -15" not in b1
        assert "NO APLICA A ESTA CAUSAL" in b1

    def test_le_dice_que_hacer_con_el_molde_del_parrafo_1(self):
        """El molde fijo de SYSTEM_BASE pide «CONFORME A LA TARIFA PACTADA… EN EL
        CONTRATO…». Sin una salida, la IA llena esos huecos igual."""
        p = _prompt(N13, "SO0101", "NUEVA EPS")
        assert "sin la frase de la tarifa ni la del contrato" in p
        assert "POR LO EXPUESTO Y CON BASE EN [norma1, norma2 si aplica], SE SOLICITA" in p

    def test_el_agente_tarifario_no_aparece_sin_datos_de_tarifa(self):
        """«MODALIDAD: NO ESPECIFICADA / Valor pactado contractual: $0» salía en
        las glosas de soportes, autorización y cobertura."""
        from app.services.multi_agente import orquestar_dictamen

        bloque = orquestar_dictamen("SO0101", "NUEVA EPS", cups="129A02", texto_glosa=N13)
        assert "AGENTE TARIFARIO" not in bloque
        assert "Valor pactado contractual: $0" not in bloque


class TestDondeSiVienenAlCasoNadaCambia:
    def test_glosa_de_tarifa_con_contrato_vigente_sigue_igual(self):
        b1 = _bloque_1(_prompt(N22, "TA0801", "FAMISANAR EPS"))
        assert "S-13-1-03-1-04958" in b1
        assert "• Tarifa pactada    : SOAT UVB VIGENTE -5 %" in b1
        assert "NO APLICA A ESTA CAUSAL" not in b1

    def test_causal_que_trata_de_lo_pactado_conserva_el_contrato(self):
        """FA1905 es «descuentos aplicados de manera diferente a lo pactado»: ahí
        el contrato es el tema, aunque el código no sea TA."""
        glosa = "FA1905 - DESCUENTO NO APLICADO - CUPS 871121 - Valor objetado: $ 5.500"
        b1 = _bloque_1(_prompt(glosa, "FA1905", "FAMISANAR EPS"))
        assert "S-13-1-03-1-04958" in b1
        assert "NO APLICA A ESTA CAUSAL" not in b1

    def test_glosa_que_invoca_el_contrato_lo_conserva(self):
        glosa = (
            "SO0101 - NO SE APORTA EPICRISIS SEGUN LO EXIGIDO EN EL CONTRATO - CUPS 129A02 - "
            "Valor objetado: $ 286.000"
        )
        b1 = _bloque_1(_prompt(glosa, "SO0101", "FAMISANAR EPS"))
        assert "S-13-1-03-1-04958" in b1
        assert "NO APLICA A ESTA CAUSAL" not in b1

    def test_sin_fecha_manda_el_aviso_de_la_fecha(self):
        """Sin fecha ya no se afirma nada; ese aviso no se toca.

        14-10-2026 (batería b5dd0fd1, H17 a): esta prueba fijaba que, sin fecha,
        el aviso de la fecha le ganaba a «NO APLICA A ESTA CAUSAL» también en una
        causal que no toca el contrato (CO0801). Con ese aviso la IA escribe «NO
        AFIRMAR…» en <contrato> y <tarifa>, y el motor las pisaba con la ficha
        del contrato vencido: el recuadro del papel de N15 (FA0201) salió con
        «CONTRATO CON VIGENCIA TERMINADA» y «SE LIQUIDA A SOAT PLENO». En esa
        causal ahora manda «NO APLICA» (casillas vacías), con fecha o sin ella; en
        una de tarifa sin fecha sigue el aviso (ver la prueba de abajo).
        """
        b1 = _bloque_1(_prompt(N10, "CO0801", "POLICIA NACIONAL", fecha=None))
        assert "NO APLICA A ESTA CAUSAL" in b1
        assert NO_AFIRMAR_SIN_FECHA not in b1

    def test_sin_fecha_en_una_glosa_de_tarifa_sigue_el_aviso_de_la_fecha(self):
        """14-10-2026 (H17 a): en la causal de tarifa sin fecha no cambia nada."""
        b1 = _bloque_1(_prompt(N10, "TA0801", "SUMIMEDICAL", fecha=None))
        # 19-11-2026: el aviso de la fecha, sin la marca (la IA la copiaba).
        assert "⚠ FALTA LA FECHA DEL SERVICIO" in b1
        assert NO_AFIRMAR_SIN_FECHA not in b1
        assert "NO APLICA A ESTA CAUSAL" not in b1


# ── BA-07 (b) y BB-3: el contrato que existió no se niega ─────────────────


class TestElContratoVencidoNoSeNiega:
    def test_n16_sumimedical_no_dice_que_no_tiene_contrato(self):
        b1 = _bloque_1(_prompt(N16, "TA0201", "SUMIMEDICAL"))
        assert "no tiene contrato identificado" not in b1
        assert "FPS23-050" in b1
        assert "31/07/2026" in b1
        assert "NO NIEGUES" in b1

    def test_la_etiqueta_sin_contrato_pactado_se_respeta(self):
        """Con la fecha conocida la etiqueta es una decisión a propósito
        (glosa_ia_prompts.get_contrato): cambia la nota, no la etiqueta."""
        b1 = _bloque_1(_prompt(N16, "TA0201", "SUMIMEDICAL"))
        assert "• Contrato vigente  : SIN CONTRATO PACTADO" in b1

    def test_la_tarifa_es_la_institucional_como_referencia(self):
        b1 = _bloque_1(_prompt(N16, "TA0201", "SUMIMEDICAL"))
        assert "institucional" in b1 and "referencia" in b1
        # Revisión en contra del 13-10: con las dos decisiones (07-10 y 09-10).
        assert "el Manual SOAT rige supletoriamente" in b1
        assert "• Tarifa pactada" not in b1
        assert "• Tarifa supletoria" in b1

    def test_n17_la_policia_no_dice_que_no_tiene_contrato(self):
        b1 = _bloque_1(_prompt(N17, "TA0801", "POLICIA NACIONAL"))
        assert "no tiene contrato identificado" not in b1
        assert "068-5-200004-26" in b1
        assert "15/08/2026" in b1

    def test_contrato_que_aun_no_empezaba(self):
        """FAMISANAR el 01-03-2026: el contrato empieza el 15-04-2026. Tampoco es
        «no tiene contrato»; es que todavía no regía."""
        b1 = _bloque_1(_prompt(N22, "TA0801", "FAMISANAR EPS", fecha=dt.date(2026, 3, 1)))
        assert "no tiene contrato identificado" not in b1
        assert "15/04/2026" in b1
        assert "después de la fecha del servicio" in b1

    def test_pagador_que_la_malla_no_conoce_sigue_igual(self):
        b1 = _bloque_1(_prompt(N17, "TA0801", "SANITAS"))
        assert "la entidad no tiene contrato identificado en el sistema" in b1
        assert "SOAT PLENO" in b1  # sin contrato de verdad, la supletoria no cambia


class TestElDispensarioNoNombraElContrato:
    """DS-09: en servicios desde el 31-07-2026 el escrito NO menciona el contrato
    440-DIGSA/DMBUG-2025, porque decir que venció le da el argumento a la entidad."""

    def test_n25_no_nombra_el_contrato_ni_su_vencimiento(self):
        b1 = _bloque_1(_prompt(N25, "TA0801", "DISPENSARIO MEDICO"))
        assert "440-DIGSA" not in b1
        assert "30/07/2026" not in b1
        assert "no tiene contrato identificado" not in b1
        assert "NO NIEGUES EL VÍNCULO Y NO NOMBRES EL CONTRATO" in b1

    def test_con_el_contrato_vigente_sigue_igual(self):
        b1 = _bloque_1(_prompt(N25, "TA0801", "DISPENSARIO MEDICO", fecha=dt.date(2026, 5, 4)))
        assert "440-DIGSA/DMBUG-2025" in b1
        assert "NO NOMBRES EL CONTRATO" not in b1


# ── BB-2: la tarifa institucional va como referencia, no como pactada ─────


class TestLaReferenciaNoSeLlamaPactada:
    def test_el_bloque_1_la_rotula_como_referencia(self):
        b1 = _bloque_1(
            _prompt(
                N22,
                "TA0801",
                "FAMISANAR EPS",
                valor_pactado="$62.200",
                referencia_no_pactada="Catálogo oficial HUS",
            )
        )
        assert "Valor pactado     : $62.200" not in b1
        assert "• Tarifa de referencia (institucional HUS, no pactada): $62.200" in b1

    def test_la_del_catalogo_soat_tambien(self):
        b1 = _bloque_1(
            _prompt(
                N22,
                "TA0801",
                "FAMISANAR EPS",
                valor_pactado="$70.000",
                referencia_no_pactada="Catálogo oficial SOAT 2026",
            )
        )
        assert "• Tarifa de referencia (SOAT pleno 2026, no pactada): $70.000" in b1

    def test_un_valor_pactado_de_verdad_sigue_igual(self):
        b1 = _bloque_1(_prompt(N22, "TA0801", "FAMISANAR EPS", valor_pactado="$59.100"))
        assert "• Valor pactado     : $59.100" in b1
        assert "Tarifa de referencia" not in b1

    def test_el_agente_tarifario_con_referencia_recomienda_revisar(self):
        """Con valor_pactado=0 el agente escribía «Valor pactado fijo: $0» y
        recomendaba DEFENDER (lo comprobó el revisor). La referencia tiene su
        rama: aunque lo facturado sea igual, no es lo pactado."""
        from app.services.multi_agente import agente_tarifario

        r = agente_tarifario(
            modalidad="TARIFA PROPIA HUS (Resolución 054 de 2026)",
            valor_pactado=662_400,
            tipo_tarifa="REFERENCIA",
            valor_facturado=662_400,
        )
        assert r["recomendacion"] == "REVISAR"
        assert "Tarifa de referencia (no pactada): $662,400" in r["resumen"]
        assert "pactado fijo" not in r["resumen"]

    def test_el_agente_con_tarifa_propia_pactada_sigue_igual(self):
        from app.services.multi_agente import agente_tarifario

        r = agente_tarifario(
            modalidad="PROPIAS",
            tipo_tarifa="VALOR_FIJO",
            valor_pactado=83_800,
            valor_facturado=83_800,
        )
        assert r["recomendacion"] == "DEFENDER"
        assert "Valor pactado fijo: $83,800" in r["resumen"]


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor_n22(monkeypatch):
    """El motor completo con N22 (FAMISANAR, contrato vigente a SOAT −5 %), la
    IA falsa y el respaldo del catálogo oficial: el anexo (en la base de prueba,
    vacía) no trae el CUPS."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.tarifas_oficiales import tarifa_a_banner_dict

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    prompts: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        prompts.append(user)
        return (
            "<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>ESE HUS NO "
            "ACEPTA LA GLOSA TA0801 POR CONCEPTO DE TARIFAS. SE SOLICITA EL LEVANTAMIENTO DE "
            "LA GLOSA.</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    ofic = tarifa_a_banner_dict("871121")
    info = {
        "encontrada": True,
        "tarifa": ofic,
        "valor_facturado": 0.0,
        "valor_objetado": 0.0,
        "valor_reconocido": 0.0,
        "valor_pactado_calc": ofic["valor_pactado"],
        "recomendacion": {"accion": "REVISAR", "titulo": "Valor oficial conocido", "razon": ""},
    }
    data = GlosaInput(
        eps="FAMISANAR EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=N22,
        valor_aceptado="0",
        numero_factura="HUS0000999922",
        # En la batería N22 no traía fecha; sin ella el motor no llama a la IA
        # en esta prueba. El 15-09-2026 el contrato de FAMISANAR también regía.
        fecha_radicacion="2026-09-15",
    )
    asyncio.run(
        gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}, info_tarifa=info)
    )
    return next(p for p in prompts if "871121" in p)


class TestN22DeExtremoAExtremo:
    """El caso que encontró el revisor: el contrato vigente a SOAT −5 % y, al
    lado, «Valor pactado: $62.200», que es la tarifa institucional."""

    def test_el_bloque_1_no_dice_valor_pactado_con_la_institucional(self, monkeypatch):
        prompt = _motor_n22(monkeypatch)
        b1 = _bloque_1(prompt)
        assert "Valor pactado     : $62.200" not in b1
        assert "Tarifa de referencia (institucional HUS, no pactada): $62.200" in b1
        assert "S-13-1-03-1-04958" in b1  # el contrato vigente sigue

    def test_el_agente_tarifario_la_trata_como_referencia(self, monkeypatch):
        prompt = _motor_n22(monkeypatch)
        agente = prompt[prompt.index("[AGENTE TARIFARIO]") :].split("\n\n", 1)[0]
        assert "Valor pactado fijo" not in agente
        assert "Tarifa de referencia (no pactada)" in agente
        assert "Recomendación tarifaria: REVISAR" in agente


# ── BA-16: sin valor facturado, no se pide «FACTURADO A [VALOR FACT]» ──────


class TestSinValorFacturado:
    def test_n10_termina_en_lo_objetado(self):
        p = _prompt(N10, "CO0801", "POLICIA NACIONAL", fecha=None)
        assert "FACTURADO A [VALOR FACT]" not in p
        assert "«…VALOR OBJETADO $ 640.000.»" in p
        assert "no lo iguales a lo objetado" in p

    def test_con_valor_facturado_sigue_igual(self):
        p = _prompt(N10, "CO0801", "POLICIA NACIONAL", fecha=None, valor_facturado="$ 700.000")
        assert "«…FACTURADO A [VALOR FACT].»" in p

    def test_el_renglon_vacio_dice_que_no_se_iguale_a_lo_objetado(self):
        """Fuera del molde de cuando falta la fecha, el de SYSTEM_BASE también pide
        «FACTURADO A [VALOR FACT]»: N17-3 escribió «FACTURADO DE $1.234.500», que
        es lo objetado. El renglón vacío lo dice."""
        b1 = _bloque_1(_prompt(N17, "TA0801", "COMPENSAR"))
        assert "• Valor facturado   : — (no está en los datos" in b1
        assert "ni lo iguales a lo objetado" in b1

    def test_el_renglon_con_valor_sigue_igual(self):
        b1 = _bloque_1(_prompt(N17, "TA0801", "COMPENSAR", valor_facturado="$1.300.000"))
        assert "• Valor facturado   : $1.300.000\n" in b1
