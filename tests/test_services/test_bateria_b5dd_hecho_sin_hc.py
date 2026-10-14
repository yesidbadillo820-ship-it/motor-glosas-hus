"""El hecho que la entidad afirma y que el escrito no puede desmentir sin la historia clínica.

Decisión de Yesid del 14-10-2026 (batería b5dd0fd1, hallazgos H08 y N09-B). La
pregunta: «Cuando la entidad afirma un hecho que el escrito no puede desmentir
sin la historia clínica a la vista (ARL: "el medicamento no se relaciona con el
accidente"; AU: "se autorizó otro estudio"), ¿qué hace el escrito?». La
respuesta de Yesid, textual:

    «Como el cobro doble — No niega el hecho: ofrece la historia clínica y
    discute la consecuencia ("si se confirma, se reconoce"; la falta de
    autorización no exime del pago de lo prestado). Si lo niega, segundo
    intento y NO LISTO, como en MG-01.»

Lo que mostró la batería (los seis salieron LISTO, sin historia clínica a la vista):

- N11 (POSITIVA, CO0701, «MEDICAMENTO NO RELACIONADO CON EL ACCIDENTE DE TRABAJO
  REPORTADO»): N11-1 y N11-3 escribieron que la cefazolina «se administró en el
  marco de un accidente de trabajo»; N11-2, que «está relacionado con el
  accidente de trabajo reportado».
- N09 (SANITAS, AU0802, «LA AUTORIZACION APORTADA CORRESPONDE A ECOGRAFIA DE
  ABDOMEN Y SE FACTURA TOMOGRAFIA»): N09-2 escribió que el estudio «no requiere
  autorización previa según la normativa vigente»; N09-1 llamó «supuestos» a los
  apoyos diagnósticos distintos. N09-3 no lo niega (le concede el hecho a la
  entidad): eso no es lo que decidió Yesid, y queda como estaba.

Lo que se prueba aquí: el dato para la IA (la «REGLA DE ESTE CASO», que manda
sobre el molde de refutación), el detector de que el escrito niega el hecho (lo
condicionado, lo negado, lo que repite a la entidad y la norma general no
cuentan), el segundo intento y el NO LISTO. Y los controles: con soportes
leídos, con «Valor aceptado» o sin el hecho en la glosa, nada cambia.

Las glosas son las de la batería, inventadas, sin pacientes reales. Los escritos
son los de la batería.
"""

from __future__ import annotations

import asyncio

import pytest

from app.services import hecho_sin_historia_clinica as h

GLOSA_N11 = (
    "CO0701 - Los medicamentos o APME relacionados en los soportes de cobro no están incluidos "
    "en la respectiva cobertura - MEDICAMENTO NO RELACIONADO CON EL ACCIDENTE DE TRABAJO "
    "REPORTADO - CUPS 19934556-1 - CEFAZOLINA 1 G POLVO PARA SOLUCION INYECTABLE - Valor "
    "objetado: $ 36.400"
)
GLOSA_N09 = (
    "AU0802 - Apoyos diagnósticos no corresponden a los autorizados - LA AUTORIZACION APORTADA "
    "CORRESPONDE A ECOGRAFIA DE ABDOMEN Y SE FACTURA TOMOGRAFIA DE ABDOMEN AMBULATORIA - CUPS "
    "879410 - TOMOGRAFIA COMPUTADA DE ABDOMEN - Valor objetado: $ 412.000"
)
# Una autorización de otro estudio en urgencias (inventada): ahí el art. 168
# viene al caso (MG-05). La de N09 no: dice «ecografía» y «ambulatoria».
GLOSA_AU_URGENCIAS = (
    "AU0802 - Apoyos diagnósticos no corresponden a los autorizados - LA AUTORIZACION APORTADA "
    "CORRESPONDE A RADIOGRAFIA DE TORAX Y SE FACTURA TOMOGRAFIA DE CRANEO - PACIENTE ATENDIDO EN "
    "URGENCIAS TRIAGE II - CUPS 879111 - TOMOGRAFIA DE CRANEO - Valor objetado: $ 300.000"
)

# Los escritos de la batería b5dd0fd1.
N11_1 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE COBERTURA, INTERPUESTA POR POSITIVA, "
    "RESPECTO DEL MEDICAMENTO CEFAZOLINA 1 G POLVO PARA SOLUCIÓN INYECTABLE, CUM 19934556-1, POR "
    "VALOR OBJETADO DE $ 36.400, DADO QUE EL MEDICAMENTO SE ADMINISTRA EN EL MARCO DE UN "
    "ACCIDENTE DE TRABAJO Y ESTÁ CUBIERTO POR EL RÉGIMEN DE RIESGOS LABORALES. LA AFIRMACION DE "
    "LA AUDITORIA DE QUE EXCLUYE AUTOMÁTICAMENTE EL REEMBOLSO DEL MEDICAMENTO NO SE AJUSTA A LA "
    "REALIDAD LEGAL, PORQUE LA NORMATIVA DE RIESGOS LABORALES ESTABLECE LA COBERTURA TOTAL DE LOS "
    "INSUMOS FARMACÉUTICOS VINCULADOS A LA LESIÓN LABORAL. EN VIRTUD DE LO EXPUESTO, SE SOLICITA "
    "EL LEVANTAMIENTO INMEDIATO Y SIN DEMORA DE LA GLOSA."
)
N11_2 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE COBERTURA, INTERPUESTA POR POSITIVA, "
    "RESPECTO DEL MEDICAMENTO CEFAZOLINA 1 G POLVO PARA SOLUCIÓN INYECTABLE CON CUM 19934556-1, "
    "POR VALOR OBJETADO DE $ 36.400, DADO QUE EL MEDICAMENTO ESTÁ RELACIONADO CON EL ACCIDENTE DE "
    "TRABAJO REPORTADO Y RESULTA CUBIERTO POR EL RÉGIMEN DE RIESGOS LABORALES. DE ACUERDO CON EL "
    "DECRETO-LEY 1295/1994, QUE GARANTIZA LA COBERTURA INTEGRAL DE LOS ACCIDENTES DE TRABAJO, SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N11_3 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE COBERTURA, INTERPUESTA POR POSITIVA, "
    "RESPECTO DEL MEDICAMENTO CEFAZOLINA 1 G POLVO PARA SOLUCION INYECTABLE, CUM 19934556-1, POR "
    "VALOR OBJETADO DE $ 36.400, DADO QUE EL MEDICAMENTO SE ADMINISTRO EN EL MARCO DE UN "
    "ACCIDENTE DE TRABAJO Y ESTÁ CUBIERTO POR EL RÉGIMEN DE RIESGOS LABORALES, NO CORRESPONDIENDO "
    "A LA CAUSA DE EXCLUSIÓN INDICADA EN LA CAUSAL CO0701. SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)
N09_1 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0802 POR CONCEPTO DE APOYOS DIAGNÓSTICOS NO CORRESPONDEN A LOS "
    "AUTORIZADOS, DADO QUE LA AUTORIZACIÓN PRESENTADA CORRESPONDE A ECOGRAFÍA DE ABDOMEN Y EL "
    "SERVICIO FACTURADO ES TOMOGRAFÍA COMPUTADA DE ABDOMEN, CUPS 879410, POR VALOR OBJETADO $ "
    "412.000. EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, RESULTA IMPROCEDENTE "
    "LA EXCLUSIÓN DEL SERVICIO POR SUPUESTOS APOYOS DIAGNÓSTICOS DIFERENTES. POR LO EXPUESTO, SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N09_2 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0802 POR CONCEPTO DE APOYOS DIAGNOSTICOS NO CORRESPONDEN A LOS "
    "AUTORIZADOS, DADO QUE LA AUTORIZACIÓN PRESENTADA POR SANITAS CORRESPONDE A ECOGRAFÍA DE "
    "ABDOMEN Y EL SERVICIO FACTURADO ES TOMOGRAFÍA COMPUTADA DE ABDOMEN, PROCEDIMIENTO QUE SE "
    "ENCUENTRA CUBIERTO POR EL PLAN DE BENEFICIOS Y NO REQUIERE AUTORIZACIÓN PREVIA SEGÚN LA "
    "NORMATIVA VIGENTE. EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, RESULTA "
    "IMPROCEDENTE LA OBJECIÓN DE SANITAS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N09_3 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0802 POR CONCEPTO DE APOYOS DIAGNÓSTICOS NO CORRESPONDENTES A "
    "LOS AUTORIZADOS, DADO QUE LA AUTORIZACIÓN PRESENTADA POR SANITAS CORRESPONDE A ECOGRAFÍA DE "
    "ABDOMEN Y SE FACTURÓ TOMOGRAFÍA COMPUTADA DE ABDOMEN CON CUPS 879410, Y EL VALOR OBJETADO ES "
    "$ 412.000. LA FACTURA HUS9950903000 REFLEJA EL SERVICIO PRESTADO Y NO CONTIENE NINGUNA "
    "AUTORIZACIÓN PARA ESE PROCEDIMIENTO. EN VIRTUD DE LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)

# Con la fórmula de la decisión: no niega el hecho.
FORMULA_N11 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE COBERTURA, INTERPUESTA POR POSITIVA, "
    "RESPECTO DEL MEDICAMENTO CEFAZOLINA 1 G POLVO PARA SOLUCION INYECTABLE, CUM 19934556-1, POR "
    "VALOR OBJETADO DE $ 36.400. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HISTORIA "
    "CLÍNICA, VERIFICARÁ EN ELLA LA RELACIÓN DEL MEDICAMENTO CON EL ACCIDENTE DE TRABAJO "
    "REPORTADO Y, SI SE CONFIRMA QUE NO GUARDA RELACIÓN, RECONOCE ESE VALOR. LAS ATENCIONES "
    "DERIVADAS DE UN ACCIDENTE DE TRABAJO SE RIGEN POR EL DECRETO-LEY 1295 DE 1994 Y LA LEY 1562 "
    "DE 2012. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
FORMULA_N09 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0802 POR CONCEPTO DE AUTORIZACIÓN, INTERPUESTA POR SANITAS, "
    "RESPECTO DE LA TOMOGRAFIA COMPUTADA DE ABDOMEN, CUPS 879410, POR VALOR OBJETADO DE $ "
    "412.000. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HISTORIA CLÍNICA. LA FALTA DE "
    "AUTORIZACIÓN, O LA AUTORIZACIÓN DE OTRO ESTUDIO, NO EXIME DEL PAGO DE LOS SERVICIOS "
    "EFECTIVAMENTE PRESTADOS CON PERTINENCIA MÉDICA, Y SE SOLICITA A SANITAS VERIFICAR EL "
    "TRÁMITE DE AUTORIZACIÓN EN SUS SISTEMAS ANTES DE RATIFICAR. SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)

_MOTIVO = "Niega el hecho que afirma la entidad sin la historia clínica a la vista"
_PEDIDO = "El escrito niega lo que afirma la entidad"


# ── 1. Qué hecho afirma la entidad ───────────────────────────────────────


class TestElHechoDeLaGlosa:
    def test_n11_la_arl_dice_que_no_se_relaciona_con_el_accidente(self):
        assert h.hechos_del_caso(GLOSA_N11, ["CO0701"], "POSITIVA") == [h.HECHO_EVENTO]

    def test_n09_la_autorizacion_es_de_otro_estudio(self):
        assert h.hechos_del_caso(GLOSA_N09, ["AU0802"], "SANITAS") == [h.HECHO_AUTORIZACION]

    def test_se_autorizo_una_ecografia_es_otro_estudio(self):
        glosa = (
            "AU0802 - Apoyos diagnósticos no corresponden a los autorizados - SE AUTORIZO UNA "
            "ECOGRAFIA Y SE FACTURA UNA TOMOGRAFIA - CUPS 879410 - TOMOGRAFIA COMPUTADA DE "
            "ABDOMEN - Valor objetado: $ 412.000"
        )
        assert h.hechos_del_caso(glosa, ["AU0802"], "SANITAS") == [h.HECHO_AUTORIZACION]

    def test_el_accidente_de_transito_tambien(self):
        glosa = (
            "CO4601 - PROCEDIMIENTO SIN RELACION CON EL ACCIDENTE DE TRANSITO - CUPS 871121 - "
            "RADIOGRAFIA DE TORAX - Valor objetado: $ 80.000"
        )
        assert h.hechos_del_caso(glosa, ["CO4601"], "SEGUROS DEL ESTADO") == [h.HECHO_EVENTO]

    @pytest.mark.parametrize(
        "glosa,codigo,eps",
        [
            # Solo el nombre de la causal: la entidad no dice qué se autorizó
            # (como la «duplicidad» sin datos de MG-01).
            (
                "AU0802 - Apoyos diagnósticos no corresponden a los autorizados - CUPS 879410 - "
                "TOMOGRAFIA COMPUTADA DE ABDOMEN - Valor objetado: $ 412.000",
                "AU0802",
                "SANITAS",
            ),
            # La falta de autorización a secas es otra glosa (P-42).
            (
                "AU3803 - TRASLADO SIN AUTORIZACION - NO SE AUTORIZO EL TRASLADO - Valor "
                "objetado: $ 300.000",
                "AU3803",
                "SANITAS",
            ),
            # Una cantidad distinta de la autorizada no es «otro estudio» (no lo
            # decidió Yesid el 14-10).
            (
                "AU0101 - Numero de dias en habitacion difiere de los dias autorizados - SE "
                "AUTORIZARON 3 DIAS DE ESTANCIA Y SE FACTURAN 5 - Valor objetado: $ 900.000",
                "AU0101",
                "SANITAS",
            ),
            # Lo de la autorización solo en una causal AU.
            (GLOSA_N09.replace("AU0802", "FA0802"), "FA0802", "SANITAS"),
            # En una EPS, «no relacionado con el evento» es pertinencia clínica: no
            # es lo que decidió Yesid.
            (
                "CL0301 - MEDICAMENTO NO RELACIONADO CON EL EVENTO - CUPS 19934556-1 - "
                "CEFAZOLINA 1 G - Valor objetado: $ 36.400",
                "CL0301",
                "FAMISANAR EPS",
            ),
        ],
        ids=["solo-la-causal", "sin-autorizacion", "cantidad", "no-es-AU", "pertinencia-EPS"],
    )
    def test_lo_que_no_es_el_hecho(self, glosa, codigo, eps):
        assert h.hechos_del_caso(glosa, [codigo], eps) == []

    def test_el_evento_si_cuenta_en_una_arl(self):
        glosa = (
            "CL0301 - MEDICAMENTO NO RELACIONADO CON EL EVENTO - CUPS 19934556-1 - CEFAZOLINA "
            "1 G - Valor objetado: $ 36.400"
        )
        assert h.hechos_del_caso(glosa, ["CL0301"], "POSITIVA") == [h.HECHO_EVENTO]


# ── 2. El detector: el escrito niega el hecho ────────────────────────────


class TestElDetector:
    @pytest.mark.parametrize("escrito", [N11_1, N11_2, N11_3], ids=["N11-1", "N11-2", "N11-3"])
    def test_los_tres_escritos_de_n11_niegan_el_hecho(self, escrito):
        assert h.donde_niega_el_hecho(escrito, [h.HECHO_EVENTO], GLOSA_N11)

    @pytest.mark.parametrize("escrito", [N09_1, N09_2], ids=["N09-1", "N09-2"])
    def test_dos_escritos_de_n09_niegan_el_hecho(self, escrito):
        assert h.donde_niega_el_hecho(escrito, [h.HECHO_AUTORIZACION], GLOSA_N09)

    def test_n09_3_no_lo_niega(self):
        """Le concede el hecho a la entidad: eso no lo frena la decisión del 14-10."""
        assert h.donde_niega_el_hecho(N09_3, [h.HECHO_AUTORIZACION], GLOSA_N09) is None

    @pytest.mark.parametrize(
        "frase",
        [
            "EL MEDICAMENTO SÍ SE RELACIONA CON EL ACCIDENTE DE TRABAJO.",
            "EL MEDICAMENTO GUARDA RELACIÓN DIRECTA CON EL ACCIDENTE.",
            "LA CEFAZOLINA ES CONSECUENCIA DEL ACCIDENTE DE TRABAJO.",
            "EL SERVICIO ESTÁ DIRECTAMENTE VINCULADO AL EVENTO REPORTADO.",
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL MEDICAMENTO NO SE RELACIONA CON EL "
            "ACCIDENTE NO SE AJUSTA A LA REALIDAD.",
            "EL SUPUESTO FÁCTICO DE LA CAUSAL CO0701 NO CONCURRE EN EL CASO.",
            # Batería 1013, N11-1, tal cual.
            "YA QUE EL INCIDENTE SE ENCUADRA EN EL RANGO DE ACCIDENTE LABORAL CUBIERTO POR EL "
            "CONTRATO VIGENTE, DE MODO QUE EL MEDICAMENTO RESULTA RELACIONADO CON EL ACCIDENTE DE "
            "TRABAJO REPORTADO.",
        ],
    )
    def test_formas_de_negar_la_relacion(self, frase):
        assert h.donde_niega_el_hecho(frase, [h.HECHO_EVENTO], GLOSA_N11), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "LA TOMOGRAFÍA FACTURADA CORRESPONDE AL ESTUDIO AUTORIZADO.",
            "EL ESTUDIO SÍ FUE AUTORIZADO POR SANITAS.",
            "EL PROCEDIMIENTO NO REQUERÍA AUTORIZACIÓN PREVIA.",
            "LA AUTORIZACIÓN APORTADA CUBRE LA TOMOGRAFÍA DE ABDOMEN.",
            "EL SERVICIO CONTABA CON LA DEBIDA AUTORIZACIÓN.",
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE LA AUTORIZACIÓN CORRESPONDE A OTRO ESTUDIO NO "
            "SE AJUSTA A LA REALIDAD.",
            # Batería 1013, N09-3 (la anterior a b5dd), tal cual.
            "DADO QUE LA AUTORIZACIÓN PRESENTADA CORRESPONDE A ECOGRAFÍA DE ABDOMEN Y EL SERVICIO "
            "FACTURADO ES TOMOGRAFÍA COMPUTADA DE ABDOMEN CON CUPS 879410, VALOR OBJETADO $ "
            "412.000, Y NO SE CONSTATA NINGUNA DISCREPANCIA ENTRE EL APOYO DIAGNÓSTICO "
            "AUTORIZADO Y EN EL PROCEDIMIENTO PRESTADO.",
        ],
    )
    def test_formas_de_negar_lo_de_la_autorizacion(self, frase):
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], GLOSA_N09), frase

    @pytest.mark.parametrize(
        "frase",
        [
            FORMULA_N11,
            # Lo condicionado no niega (como en MG-01).
            "SI SE CONFIRMA QUE EL MEDICAMENTO GUARDA RELACIÓN CON EL ACCIDENTE, SE MANTIENE EL "
            "COBRO.",
            "EL HOSPITAL VERIFICARÁ SI EL MEDICAMENTO SE RELACIONA CON EL ACCIDENTE.",
            # Lo que repite a la entidad.
            "LA ARL AFIRMA QUE EL MEDICAMENTO NO SE RELACIONA CON EL ACCIDENTE DE TRABAJO.",
            "POSITIVA OBJETA EL MEDICAMENTO POR NO ESTAR RELACIONADO CON EL ACCIDENTE.",
            # La norma general, que no habla del servicio glosado.
            "LAS ATENCIONES DERIVADAS DE UN ACCIDENTE DE TRABAJO ESTÁN A CARGO DE LA ARL.",
            "LA LESIÓN ES CONSECUENCIA DEL ACCIDENTE, SEGÚN LO REPORTADO EN EL FURAT.",
            # La consecuencia, que sí se discute.
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE LA ARL NO DEBE EL REEMBOLSO NO SE AJUSTA A LA "
            "LEY.",
        ],
    )
    def test_lo_que_no_es_negar_la_relacion(self, frase):
        assert h.donde_niega_el_hecho(frase, [h.HECHO_EVENTO], GLOSA_N11) is None, frase

    @pytest.mark.parametrize(
        "frase",
        [
            FORMULA_N09,
            "LA FALTA DE AUTORIZACIÓN NO EXIME DEL PAGO DE LO PRESTADO CON PERTINENCIA MÉDICA.",
            "SI EL ESTUDIO NO REQUERÍA AUTORIZACIÓN, ASÍ LO VERIFICARÁ LA ENTIDAD.",
            "LA ENTIDAD SEÑALA QUE LA AUTORIZACIÓN CORRESPONDE A ECOGRAFÍA DE ABDOMEN.",
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE LA FALTA DE AUTORIZACIÓN IMPIDE EL PAGO NO SE "
            "AJUSTA A LA NORMA.",
            "NO PUEDE TRASLADARSE A LA IPS LA CARGA DE UN TRÁMITE ADMINISTRATIVO PROPIO DE LA "
            "ENTIDAD PAGADORA.",
            # La discrepancia de otra cosa (la tarifa), no de la autorización.
            "NO EXISTE DIFERENCIA ENTRE LA TARIFA FACTURADA Y LA PACTADA EN EL CONTRATO.",
        ],
    )
    def test_lo_que_no_es_negar_lo_de_la_autorizacion(self, frase):
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], GLOSA_N09) is None, frase

    def test_en_urgencias_no_requerir_autorizacion_es_la_norma(self):
        """MG-05: si la entidad nombra la urgencia, el art. 168 viene al caso."""
        glosa = GLOSA_AU_URGENCIAS
        frase = "LA TOMOGRAFÍA SE PRACTICÓ EN URGENCIAS Y NO REQUERÍA AUTORIZACIÓN PREVIA."
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], glosa) is None
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], GLOSA_N09)

    def test_sin_hechos_no_marca_nada(self):
        assert h.donde_niega_el_hecho(N11_2, [], GLOSA_N11) is None


# ── 3. Lo que recibe la IA ───────────────────────────────────────────────


class TestLaReglaParaLaIA:
    def test_n11_la_regla_con_la_formula(self):
        regla = h.regla_para_la_ia(GLOSA_N11, [h.HECHO_EVENTO], "POSITIVA")
        assert "REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN" in regla
        assert "MEDICAMENTO NO RELACIONADO CON EL ACCIDENTE DE TRABAJO REPORTADO" in regla
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HISTORIA CLÍNICA" in regla
        assert "la relación del medicamento con el accidente" in regla
        assert "si se confirma que no guarda relación, reconoce ese valor" in regla
        assert "no escribas que el medicamento sí se relaciona con el accidente" in regla
        assert "Lo dicho en condicional sí se puede" in regla

    def test_n09_la_regla_discute_la_consecuencia(self):
        regla = h.regla_para_la_ia(GLOSA_N09, [h.HECHO_AUTORIZACION], "SANITAS")
        assert "REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN" in regla
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HISTORIA CLÍNICA" in regla
        assert "no exime del pago de los servicios efectivamente prestados" in regla
        assert "verifique el trámite de autorización en sus sistemas" in regla
        assert "que no requería autorización" in regla
        # En la autorización no se compromete a reconocer el valor.
        assert "reconoce ese valor" not in regla

    def test_en_urgencias_no_le_prohibe_el_art_168(self):
        glosa = GLOSA_AU_URGENCIAS
        regla = h.regla_para_la_ia(glosa, [h.HECHO_AUTORIZACION], "SANITAS")
        assert "que no requería autorización" not in regla

    def test_sin_hechos_no_hay_regla(self):
        assert h.regla_para_la_ia(GLOSA_N11, [], "POSITIVA") == ""

    def test_la_orden_de_negar_el_supuesto_se_cambia_solo_con_la_regla(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        vieja = "DEBE explicar por qué el supuesto fáctico de la causal NO concurre"
        nueva = "En el párrafo 2 no niegues el hecho que afirma la entidad"
        con = build_user_prompt(
            texto_glosa=GLOSA_N11,
            contexto_pdf="",
            codigo="CO0701",
            eps="POSITIVA",
            hecho_sin_historia=True,
        )
        sin = build_user_prompt(
            texto_glosa=GLOSA_N11, contexto_pdf="", codigo="CO0701", eps="POSITIVA"
        )
        assert vieja not in con and nueva in con
        # Control: sin la regla, la orden de siempre.
        assert vieja in sin and nueva not in sin

    def test_el_encabezado_de_groq_reconoce_la_regla(self):
        import inspect

        import app.services.glosa_service as gs

        fuente = inspect.getsource(gs.GlosaService)
        assert "(cobro doble o diferencia de cantidades), esa manda sobre este molde." in fuente
        assert "puede desmentir sin la historia clinica: ese hecho no se niega." in fuente

    def test_la_marca_del_no_listo_es_un_defecto(self):
        from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

        assert (h.MARCA_NO_LISTO, _MOTIVO) in MARCAS_DE_BLOQUEO
        assert _MOTIVO not in MOTIVOS_QUE_SON_DATOS
        recuadro = h.recuadro_no_listo(
            [h.HECHO_EVENTO],
            h.donde_niega_el_hecho(N11_2, [h.HECHO_EVENTO], GLOSA_N11),
            GLOSA_N11,
            "POSITIVA",
        )
        assert h.MARCA_NO_LISTO in recuadro.upper()
        assert "ESTÁ RELACIONADO CON EL ACCIDENTE" in recuadro


# ── 4. El motor completo, con la IA falsa ────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(
    monkeypatch,
    glosa: str,
    eps: str,
    respuestas: list[str],
    valor_aceptado: str = "0",
    contexto_pdf: str = "",
):
    """El motor completo; la IA, falsa. Devuelve (resultado, [(system, user)])."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    recibido: list[tuple[str, str]] = []
    pendientes = list(respuestas)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        recibido.append((system, user))
        escrito = pendientes.pop(0) if len(pendientes) > 1 else pendientes[0]
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{escrito}"
            "</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado=valor_aceptado,
        numero_factura="HUS0000999911",
    )
    r = asyncio.run(
        gs.GlosaService(groq_api_key=None).analizar(
            data, contexto_pdf=contexto_pdf, contratos_db={}
        )
    )
    return r, recibido


_CASOS_QUE_NIEGAN = [
    (GLOSA_N11, "POSITIVA", N11_1, FORMULA_N11, "si se confirma que no guarda relación"),
    (GLOSA_N11, "POSITIVA", N11_2, FORMULA_N11, "si se confirma que no guarda relación"),
    (GLOSA_N11, "POSITIVA", N11_3, FORMULA_N11, "si se confirma que no guarda relación"),
    (GLOSA_N09, "SANITAS", N09_1, FORMULA_N09, "no exime del pago de los servicios"),
    (GLOSA_N09, "SANITAS", N09_2, FORMULA_N09, "no exime del pago de los servicios"),
]
_IDS = ["N11-1", "N11-2", "N11-3", "N09-1", "N09-2"]


@pytest.mark.parametrize("glosa,eps,escrito,formula,pedido", _CASOS_QUE_NIEGAN, ids=_IDS)
def test_el_escrito_real_pide_el_segundo_intento(monkeypatch, glosa, eps, escrito, formula, pedido):
    r, recibido = _motor(monkeypatch, glosa, eps, [escrito, formula])
    system, _user = recibido[0]
    # La regla le llegó a la IA desde la primera llamada.
    assert "REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN" in system
    assert len(recibido) >= 2
    _system, user_retry = recibido[1]
    assert _PEDIDO in user_retry
    assert pedido in user_retry
    # La segunda respuesta trae la fórmula: ya no deja NO LISTO por esto.
    assert _MOTIVO not in (r.motivos_bloqueo or [])
    assert h.MARCA_NO_LISTO not in (r.dictamen or "")


@pytest.mark.parametrize("glosa,eps,escrito,formula,pedido", _CASOS_QUE_NIEGAN, ids=_IDS)
def test_si_insiste_queda_no_listo(monkeypatch, glosa, eps, escrito, formula, pedido):
    r, _ = _motor(monkeypatch, glosa, eps, [escrito])
    assert r.bloqueado_para_radicar
    assert _MOTIVO in (r.motivos_bloqueo or [])
    assert h.MARCA_NO_LISTO in r.dictamen


@pytest.mark.parametrize(
    "glosa,eps,formula", [(GLOSA_N11, "POSITIVA", FORMULA_N11), (GLOSA_N09, "SANITAS", FORMULA_N09)]
)
def test_con_la_formula_no_hay_pedido_ni_no_listo(monkeypatch, glosa, eps, formula):
    r, recibido = _motor(monkeypatch, glosa, eps, [formula])
    assert all(_PEDIDO not in user for _s, user in recibido[1:])
    assert _MOTIVO not in (r.motivos_bloqueo or [])


def test_n09_3_queda_como_estaba(monkeypatch):
    """Concede el hecho: no lo niega, y la decisión del 14-10 no lo frena."""
    r, recibido = _motor(monkeypatch, GLOSA_N09, "SANITAS", [N09_3])
    assert all(_PEDIDO not in user for _s, user in recibido[1:])
    assert _MOTIVO not in (r.motivos_bloqueo or [])


# ── 5. Controles: lo que no cambia ───────────────────────────────────────


def test_con_la_historia_clinica_leida_no_hay_regla_ni_freno(monkeypatch):
    """La regla vale solo sin la historia clínica a la vista."""
    historia = (
        "═══ DOCUMENTO: HEV_HUS0000999911.pdf ═══\nHISTORIA CLINICA - EVOLUCION. Ingreso por "
        "accidente de trabajo reportado. Se administra cefazolina 1 g como profilaxis "
        "antibiotica de la herida."
    )
    r, recibido = _motor(monkeypatch, GLOSA_N11, "POSITIVA", [N11_2], contexto_pdf=historia)
    system, _user = recibido[0]
    assert "LA ENTIDAD AFIRMA QUE EL MEDICAMENTO NO SE RELACIONA" not in system
    assert all(_PEDIDO not in user for _s, user in recibido[1:])
    assert _MOTIVO not in (r.motivos_bloqueo or [])


def test_con_valor_aceptado_nada_cambia(monkeypatch):
    """Lo que escribió el auditor manda (regla del 06-10), como en MG-01."""
    r, recibido = _motor(monkeypatch, GLOSA_N11, "POSITIVA", [N11_2], valor_aceptado="18200")
    system, _user = recibido[0]
    assert "LA ENTIDAD AFIRMA QUE EL MEDICAMENTO NO SE RELACIONA" not in system
    assert all(_PEDIDO not in user for _s, user in recibido[1:])
    assert _MOTIVO not in (r.motivos_bloqueo or [])


def test_sin_el_hecho_en_la_glosa_nada_cambia(monkeypatch):
    """El AU0802 que solo trae el nombre de la causal: ni regla ni freno."""
    glosa = (
        "AU0802 - Apoyos diagnósticos no corresponden a los autorizados - CUPS 879410 - "
        "TOMOGRAFIA COMPUTADA DE ABDOMEN - Valor objetado: $ 412.000"
    )
    r, recibido = _motor(monkeypatch, glosa, "SANITAS", [N09_2])
    system, user = recibido[0]
    assert "LA ENTIDAD AFIRMA QUE LA AUTORIZACIÓN ES DE OTRO SERVICIO" not in system
    assert "DEBE explicar por qué el supuesto fáctico de la causal NO concurre" in user
    assert all(_PEDIDO not in u for _s, u in recibido[1:])
    assert _MOTIVO not in (r.motivos_bloqueo or [])


# ── 6. La autocrítica no mete la negación ────────────────────────────────


def test_la_reescritura_que_niega_el_hecho_no_se_queda():
    from app.services.glosa_service import _avisos_de_descarte_de_la_reescritura

    comun = dict(eps="POSITIVA", texto_glosa=GLOSA_N11, evidencia="", user_prompt="", valor="")
    avisos = _avisos_de_descarte_de_la_reescritura(
        FORMULA_N11, N11_2, cups="", hechos_sin_hc=[h.HECHO_EVENTO], **comun
    )
    assert any("niega el hecho que afirma la entidad" in a for a in avisos)
    # Control: sin la regla del caso, ese aviso no sale.
    avisos = _avisos_de_descarte_de_la_reescritura(FORMULA_N11, N11_2, cups="", **comun)
    assert not any("niega el hecho que afirma la entidad" in a for a in avisos)


# ── 7. La sección de otra causal en el multicódigo ───────────────────────


def _seccion(monkeypatch, codigo: str, principal: str, codigos: list[str], glosa: str, **kw):
    """Arma la sección de una causal adicional; devuelve (system, user)."""
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.services.quality_gate.orchestrator import QualityGateResult

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    pedidos: list[tuple[str, str]] = []

    async def fake_qg(**kwargs):
        pedidos.append((kwargs["system_prompt"], kwargs["user_prompt"]))
        return QualityGateResult(estado="APROBADO", dictamen_final=FORMULA_N09, score_final=90)

    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    asyncio.run(
        mc._generar_seccion_codigo(
            servicio=None,
            codigo=codigo,
            codigo_principal=principal,
            todos_los_codigos=codigos,
            texto_glosa=glosa.upper(),
            eps="SANITAS",
            valor_objetado="$ 412.000",
            contexto_pdf=kw.pop("contexto_pdf", ""),
            numero_factura="HUS0000999912",
            numero_radicado=None,
            dias_habiles=0,
            es_extemporanea=False,
            es_ratificacion=False,
            tono="conciliador",
            proveedores_disponibles={"groq"},
            **kw,
        )
    )
    return pedidos[0]


_GLOSA_DOS = (
    "TA0201 - DIFERENCIA EN EL VALOR PACTADO - Valor objetado: $ 50.000\n" + GLOSA_N09.upper()
)


def test_la_seccion_au_recibe_la_regla(monkeypatch):
    system, user = _seccion(
        monkeypatch,
        "AU0802",
        "TA0201",
        ["TA0201", "AU0802"],
        _GLOSA_DOS,
        con_regla_del_auditor=True,
    )
    assert "LA ENTIDAD AFIRMA QUE LA AUTORIZACIÓN ES DE OTRO SERVICIO" in system
    assert "En el párrafo 2 no niegues el hecho que afirma la entidad" in user


def test_la_seccion_con_valor_aceptado_no_recibe_la_regla(monkeypatch):
    system, _user = _seccion(
        monkeypatch,
        "AU0802",
        "TA0201",
        ["TA0201", "AU0802"],
        _GLOSA_DOS,
        con_regla_del_auditor=False,
    )
    assert "LA ENTIDAD AFIRMA QUE LA AUTORIZACIÓN ES DE OTRO SERVICIO" not in system
