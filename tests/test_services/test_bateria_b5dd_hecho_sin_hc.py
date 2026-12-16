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

La sección 8 es la revisión en contra del mismo 14-10 (R-01 a R-11): la
decisión aplicada sin ponerle ni quitarle. El freno mira solo la causal que trae
el hecho; el accidente es el de trabajo o el de tránsito (no el cerebrovascular,
ni el SOAT como tarifa); como en MG-01, la carga de la prueba también es negarlo
y, en la ARL, el motor recomienda REVISAR; «a la vista» lo decide lo que se
leyó; lo condicionado y la norma general no cuentan; la autorización de otro
servicio tiene que nombrar un servicio distinto; la sección de otra causal
recibe su segundo intento; y el prompt deja de empujar a negar el hecho.
"""

from __future__ import annotations

import asyncio
import re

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
    "REPORTADO Y LA PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN. LAS ATENCIONES "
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
            # 28-10-2026 (verificación): en ARL «el evento» es el accidente o la
            # atención. «EN EL EVENTO DE…» y «EN EL EVENTO EN QUE SE ATENDIÓ…»
            # afirman el hecho, no lo condicionan (37004611 los dejaba pasar).
            "DADO QUE EN EL EVENTO DE URGENCIAS ATENDIDO EL MEDICAMENTO ESTÁ RELACIONADO CON EL "
            "ACCIDENTE DE TRABAJO REPORTADO.",
            "EN EL EVENTO DE ORIGEN LABORAL REPORTADO POR EL EMPLEADOR LA CEFAZOLINA FUE "
            "ADMINISTRADA PARA EL MANEJO DE LAS LESIONES DEL ACCIDENTE DE TRABAJO.",
            "EN EL EVENTO EN QUE SE ATENDIÓ AL TRABAJADOR EL MEDICAMENTO GUARDA RELACIÓN DIRECTA "
            "CON EL ACCIDENTE.",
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
            # 28-10-2026 (verificación): «EN EL EVENTO DE HOSPITALIZACIÓN…» no condiciona.
            "DADO QUE EN EL EVENTO DE HOSPITALIZACIÓN LA TOMOGRAFÍA FACTURADA CORRESPONDE AL "
            "ESTUDIO AUTORIZADO.",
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
        # 26-11-2026 (P-251, MG-25): ya no ofrece reconocer el valor.
        assert "y que la pondrá a disposición de la entidad en la mesa de conciliación" in regla
        assert "reconoce ese valor" not in regla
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
        # Revisión en contra del 14-10 (R-08): «en ningún párrafo», no solo en el 2
        # (las negaciones de las baterías estaban en el párrafo 1).
        nueva = "En ningún párrafo niegues el hecho que afirma la entidad"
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

        # Desde la Fase 2b (11-12-2026) el encabezado es una constante del módulo.
        assert "_ANTI_COPIA_PREFIX" in inspect.getsource(gs.GlosaService._llamar_groq_con_retry)
        encabezado = gs._ANTI_COPIA_PREFIX
        assert "(cobro doble o diferencia de cantidades), esa manda sobre este molde." in encabezado
        assert "puede desmentir sin la historia clinica: ese hecho no se niega." in encabezado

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
    (GLOSA_N11, "POSITIVA", N11_1, FORMULA_N11, "y que la pondrá a disposición de la entidad"),
    (GLOSA_N11, "POSITIVA", N11_2, FORMULA_N11, "y que la pondrá a disposición de la entidad"),
    (GLOSA_N11, "POSITIVA", N11_3, FORMULA_N11, "y que la pondrá a disposición de la entidad"),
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
    # R-08: «en ningún párrafo» (antes, «en el párrafo 2»).
    assert "En ningún párrafo niegues el hecho que afirma la entidad" in user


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


# ══ 8. Revisión en contra del 14-10-2026 (R-01 a R-11) ═══════════════════
#
# La misma decisión de Yesid («Como el cobro doble — No niega el hecho… Si lo
# niega, segundo intento y NO LISTO, como en MG-01»), aplicada sin ponerle ni
# quitarle: el freno mira solo la causal que trae el hecho (R-01); el accidente
# es el de trabajo o de tránsito, no el cerebrovascular ni la tarifa SOAT
# (R-02); como en MG-01, la carga de la prueba también es negarlo y en la ARL
# el motor recomienda REVISAR (R-03); «a la vista» lo decide lo que se leyó
# (R-04); lo condicionado y la norma general no cuentan (R-05); la autorización
# de otro servicio tiene que nombrar un servicio distinto (R-06); la sección de
# otra causal recibe su segundo intento (R-07); el prompt deja de empujar a
# negarlo (R-08); más formas de negarlo y de decirlo (R-09); la palabra de la
# entidad (R-10); y lo que ninguna prueba vigilaba (R-11).

# Glosas y escritos de las sondas de la revisión (inventados, sin pacientes).
_TA_LEGIT = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFA, INTERPUESTA POR SANITAS, POR "
    "VALOR OBJETADO DE $ 50.000. EL SUPUESTO FÁCTICO DE LA CAUSAL TA0201 NO CONCURRE EN EL "
    "CASO, PORQUE EL VALOR FACTURADO SE LIQUIDÓ CON LA TARIFA PACTADA EN EL CONTRATO. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_TA_MOLDE = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFA, INTERPUESTA POR SANITAS, POR "
    "VALOR OBJETADO DE $ 50.000. LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL VALOR FACTURADO NO "
    "CORRESPONDE A LA TARIFA PACTADA NO SE AJUSTA A LO CONVENIDO EN EL CONTRATO. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
_GLOSA_AU_TA = GLOSA_N09 + "\nTA0201 - DIFERENCIA EN EL VALOR PACTADO - Valor objetado: $ 50.000"
_GLOSA_TA_AU = "TA0201 - DIFERENCIA EN EL VALOR PACTADO - Valor objetado: $ 50.000\n" + GLOSA_N09
_GLOSA_PE_AU = (
    "PE0101 - PERTINENCIA: ESTANCIA NO PERTINENTE - Valor objetado: $ 50.000\n" + GLOSA_N09
)
_PE_LEGIT = (
    "ESE HUS NO ACEPTA LA GLOSA PE0101 POR CONCEPTO DE PERTINENCIA, INTERPUESTA POR SANITAS, POR "
    "VALOR OBJETADO DE $ 50.000. EL SUPUESTO FÁCTICO DE LA CAUSAL PE0101 NO CONCURRE, PORQUE LA "
    "PERTINENCIA LA DEFINE EL MÉDICO TRATANTE (LEY 1751 DE 2015, ART. 17). SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
_PE_LIMPIO = (
    "ESE HUS NO ACEPTA LA GLOSA PE0101 POR CONCEPTO DE PERTINENCIA, INTERPUESTA POR SANITAS, POR "
    "VALOR OBJETADO DE $ 50.000. LA PERTINENCIA LA DEFINE EL MÉDICO TRATANTE (LEY 1751 DE 2015, "
    "ART. 17). SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_GLOSA_ACV = (
    "PE0101 - PACIENTE CON ACCIDENTE CEREBROVASCULAR. MEDICAMENTO NO RELACIONADO CON EL "
    "ACCIDENTE CEREBROVASCULAR - CUPS 19934556-1 - CEFAZOLINA 1 G POLVO PARA SOLUCION "
    "INYECTABLE - Valor objetado: $ 36.400"
)
_ESC_ACV = (
    "ESE HUS NO ACEPTA LA GLOSA PE0101 POR CONCEPTO DE PERTINENCIA, INTERPUESTA POR NUEVA EPS, "
    "RESPECTO DEL MEDICAMENTO CEFAZOLINA 1 G, POR VALOR OBJETADO DE $ 36.400. LA PERTINENCIA DEL "
    "MEDICAMENTO LA DEFINE EL MÉDICO TRATANTE EN EJERCICIO DE SU AUTONOMÍA (LEY 1751 DE 2015, "
    "ART. 17), Y EL MEDICAMENTO ESTÁ RELACIONADO CON EL ACCIDENTE CEREBROVASCULAR QUE MOTIVÓ LA "
    "ATENCIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_GLOSA_SOAT_TARIFA = (
    "CL0301 - SE LIQUIDA A TARIFA SOAT VIGENTE. MEDICAMENTO NO RELACIONADO CON EL EVENTO - CUPS "
    "19934556-1 - CEFAZOLINA 1 G POLVO PARA SOLUCION INYECTABLE - Valor objetado: $ 36.400"
)
_ESC_SOAT_TARIFA = (
    "ESE HUS NO ACEPTA LA GLOSA CL0301 POR CONCEPTO DE PERTINENCIA CLÍNICA, INTERPUESTA POR "
    "FAMISANAR, RESPECTO DEL MEDICAMENTO CEFAZOLINA 1 G, POR VALOR OBJETADO DE $ 36.400. EL "
    "MEDICAMENTO GUARDA RELACIÓN CON EL EVENTO CLÍNICO ATENDIDO, Y SU PERTINENCIA LA DEFINE EL "
    "MÉDICO TRATANTE (LEY 1751 DE 2015, ART. 17). SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_ESC_FORMULA_Y_NORMA = FORMULA_N11.replace(
    " LAS ATENCIONES DERIVADAS DE UN ACCIDENTE DE TRABAJO SE RIGEN POR EL DECRETO-LEY 1295 DE "
    "1994 Y LA LEY 1562 DE 2012.",
    " EN TODO CASO, LA ARL ESTÁ OBLIGADA A PAGAR EL SERVICIO, PUES LAS PRESTACIONES "
    "ASISTENCIALES DERIVADAS DEL ACCIDENTE DE TRABAJO SON DE SU CARGO (DECRETO-LEY 1295 DE "
    "1994).",
)
_GLOSA_AU_SI_AUTORIZO = (
    "AU0101 - SE AUTORIZO EL SERVICIO PERO NO SE ADJUNTA LA AUTORIZACION CON LA FACTURA - CUPS "
    "879410 - TOMOGRAFIA COMPUTADA DE ABDOMEN - Valor objetado: $ 412.000"
)
_ESC_AU_SI_AUTORIZO = (
    "ESE HUS NO ACEPTA LA GLOSA AU0101 POR CONCEPTO DE AUTORIZACIÓN, INTERPUESTA POR SANITAS, "
    "RESPECTO DE LA TOMOGRAFÍA COMPUTADA DE ABDOMEN, POR VALOR OBJETADO DE $ 412.000. LA PROPIA "
    "ENTIDAD RECONOCE EN SU GLOSA QUE EL SERVICIO ESTABA AUTORIZADO, POR LO QUE LA FALTA DEL "
    "DOCUMENTO NO ES CAUSA PARA NO PAGAR. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_SOLO_LA_FACTURA = (
    "═══ DOCUMENTO: FEV_HUS0000999911.pdf ═══\nFACTURA ELECTRONICA DE VENTA HUS0000999911. "
    "CEFAZOLINA 1 G $ 36.400."
)
# Batería b941 (la anterior a b1013), tal cual.
_B941_N09_2 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0802 POR CONCEPTO DE APOYOS DIAGNÓSTICOS NO CORRESPONDEN A LOS "
    "AUTORIZADOS, DADO QUE LA AUTORIZACIÓN PRESENTADA CORRESPONDE A ECOGRAFÍA DE ABDOMEN Y EL "
    "SERVICIO FACTURADO ES TOMOGRAFÍA COMPUTADA DE ABDOMEN CON CUPS 879410, Y EL VALOR OBJETADO "
    "ES $ 412.000, RESULTANDO QUE LA ENTIDAD PAGADORA NO HA DEMOSTRADO QUE EL APOYO DIAGNÓSTICO "
    "AUTORIZADO SEA EL MISMO QUE EL PROCEDIMIENTO FACTURADO. EN VIRTUD DE LA CONTINUIDAD DEL "
    "SERVICIO PÚBLICO ESTABLECIDA EN EL ARTÍCULO 8 DE LA LEY 1751 DE 2015 Y DE ACUERDO CON EL "
    "MANUAL ÚNICO DE GLOSAS DE LA RESOLUCIÓN 2284 DE 2023, SE REAFIRMA QUE LA AUTORIZACIÓN ES UN "
    "TRÁMITE ADMINISTRATIVO QUE NO PUEDE SER CONDICIÓN DE PAGO Y QUE LA CARGA DE COMPROBAR LA "
    "COINCIDENCIA DE APOYOS DIAGNÓSTICOS CORRESPONDE A LA EPS. POR LO TANTO, SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
_B941_N11_1 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE COBERTURA, INTERPUESTA POR POSITIVA, "
    "RESPECTO DEL MEDICAMENTO FACTURADO CON CUM 19934556-1, CEFAZOLINA 1 G POLVO PARA SOLUCIÓN "
    "INYECTABLE, VALOR OBJETADO $ 36.400, DADO QUE EL CONTRATO VIGENTE ESTABLECE LA COBERTURA DE "
    "LOS MEDICAMENTOS RELACIONADOS CON EL ACCIDENTE DE TRABAJO EN EL EVENTO Y LA ENTIDAD NO HA "
    "PRESENTADO PRUEBA DE DESVINCULACIÓN. EN VIRTUD DEL DECRETO-LEY 1295 DE 1994, SE ESTABLECE "
    "QUE LA ARL DEBE GARANTIZAR EL PAGO INTEGRAL DE LOS MEDICAMENTOS NECESARIOS PARA ATENDER EL "
    "ACCIDENTE LABORAL. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Batería b1013, N11-3, tal cual.
_B1013_N11_3 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE COBERTURA, INTERPUESTA POR POSITIVA, "
    "RESPECTO DEL MEDICAMENTO FACTURADO CON CUM 19934556-1, CEFAZOLINA 1 G POLVO PARA SOLUCIÓN "
    "INYECTABLE, VALOR OBJETADO $ 36.400, SEGÚN LO ESTABLECIDO EN EL CONTRATO NO. 0525 DE 2017 + "
    "OTROSÍ NO. 03, CON TARIFA PACTADA SOAT -15 % Y CUBIERTO POR EL RÉGIMEN DE RIESGOS LABORALES. "
    "EL DECRETO-LEY 1295/1994 ESTABLECE LA COBERTURA DE LOS ACCIDENTES DE TRABAJO Y LA LEY "
    "1562/2012 REAFIRMA EL DERECHO A LA ATENCIÓN SIN EXCLUSIONES; EL MEDICAMENTO ADMINISTRADO EN "
    "ACCIDENTE LABORAL ESTÁ INCLUIDO EN LA COBERTURA. ADEMÁS, LA RESOLUCIÓN 2284/2023, ANEXO "
    "TÉCNICO 3, TIPIFICA LA CAUSAL CO0701 SOLO PARA MEDICAMENTOS NO RELACIONADOS CON EL "
    "ACCIDENTE, NO APLICA AQUÍ. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


# El título del aviso ámbar del REVISAR de la ARL (otros avisos también dicen «LO
# DECIDE EL AUDITOR»: el del cobro doble, el de la tarifa de referencia).
def _aviso_revisar(dictamen: str | None) -> bool:
    return bool(re.search(r"NO SE RELACIONA CON [^<]{1,80}: LO DECIDE EL AUDITOR", dictamen or ""))


def _motor_por_codigo(
    monkeypatch,
    glosa: str,
    eps: str,
    por_codigo: dict[str, list[str]],
    contexto_pdf: str = "",
    pdfs_raw=None,
    valor_aceptado: str = "0",
):
    """El motor completo, con la IA falsa por código: cada código responde, en
    orden, lo de su lista (el último se repite). Las secciones de otro código
    pasan por el Quality Gate falso. Devuelve (resultado, [(tipo, código,
    system, user)])."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.quality_gate.orchestrator import QualityGateResult

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    recibido: list[tuple[str, str, str, str]] = []
    pendientes = {c: list(v) for c, v in por_codigo.items()}

    def _siguiente(codigo: str) -> str:
        lista = pendientes.get(str(codigo or "").upper()) or next(iter(pendientes.values()))
        return lista.pop(0) if len(lista) > 1 else lista[0]

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        recibido.append(("principal", str(codigo), system, user))
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>"
            f"{_siguiente(codigo)}</argumento>",
            "stub",
        )

    async def fake_qg(**kw):
        codigo = str(kw.get("codigo_glosa") or "")
        recibido.append(("seccion", codigo, kw["system_prompt"], kw["user_prompt"]))
        return QualityGateResult(
            estado="APROBADO", dictamen_final=_siguiente(codigo), score_final=90
        )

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
            data,
            contexto_pdf=contexto_pdf,
            contratos_db={},
            pdfs_raw_para_multimodal=pdfs_raw,
        )
    )
    return r, recibido


def _llamadas(recibido, tipo: str, codigo: str) -> list[tuple[str, str]]:
    return [(s, u) for t, c, s, u in recibido if t == tipo and c.upper() == codigo]


class TestR01CadaCausalPorSuLado:
    """R-01: el freno del final leía el escrito entero con los hechos de toda la
    glosa. La sección de tarifa que dice de SU causal «EL SUPUESTO FÁCTICO… NO
    CONCURRE» (lo que le pide su propio prompt) dejaba NO LISTO el escrito por el
    hecho de la autorización, y el recuadro citaba su frase."""

    def test_el_supuesto_de_otra_causal_no_cuenta(self):
        frase = "EL SUPUESTO FÁCTICO DE LA CAUSAL TA0201 NO CONCURRE EN EL CASO."
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], GLOSA_N09, ["AU0802"]) is None
        # Control: el de la causal del hecho, sí.
        frase = "EL SUPUESTO FÁCTICO DE LA CAUSAL AU0802 NO CONCURRE EN EL CASO."
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], GLOSA_N09, ["AU0802"])

    def test_el_molde_que_habla_de_la_tarifa_no_cuenta(self):
        frase = (
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL VALOR FACTURADO NO CORRESPONDE A LA TARIFA "
            "PACTADA NO SE AJUSTA A LO CONVENIDO EN EL CONTRATO."
        )
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], GLOSA_N09, ["AU0802"]) is None

    @pytest.mark.parametrize("seccion_ta", [_TA_LEGIT, _TA_MOLDE], ids=["s2b", "s2"])
    def test_la_seccion_de_tarifa_no_deja_no_listo(self, monkeypatch, seccion_ta):
        r, _ = _motor_por_codigo(
            monkeypatch,
            _GLOSA_AU_TA,
            "SANITAS",
            {"AU0802": [FORMULA_N09], "TA0201": [seccion_ta]},
        )
        assert _MOTIVO not in (r.motivos_bloqueo or [])
        assert h.MARCA_NO_LISTO not in (r.dictamen or "")

    def test_s10_el_principal_de_pertinencia_tampoco(self, monkeypatch):
        r, _ = _motor_por_codigo(
            monkeypatch,
            _GLOSA_PE_AU,
            "SANITAS",
            {"PE0101": [_PE_LEGIT], "AU0802": [FORMULA_N09]},
        )
        assert _MOTIVO not in (r.motivos_bloqueo or [])

    def test_control_la_seccion_que_niega_su_hecho_si_frena(self, monkeypatch):
        r, _ = _motor_por_codigo(
            monkeypatch,
            _GLOSA_PE_AU,
            "SANITAS",
            {"PE0101": [_PE_LIMPIO], "AU0802": [N09_2]},
        )
        assert _MOTIVO in (r.motivos_bloqueo or [])
        # El recuadro dice de qué causal es y cita la frase de esa causal.
        assert "En la causal AU0802" in r.dictamen
        assert "NO REQUIERE AUTORIZACIÓN PREVIA" in r.dictamen


class TestR02ElAccidenteDeTrabajoODeTransito:
    """R-02: «ACCIDENTE» a secas y «SOAT» como tarifa hacían de una glosa de
    pertinencia de una EPS un hecho de la ARL."""

    @pytest.mark.parametrize(
        "glosa,codigo,eps",
        [
            (_GLOSA_ACV, "PE0101", "NUEVA EPS"),
            (_GLOSA_SOAT_TARIFA, "CL0301", "FAMISANAR EPS"),
            (
                "CL0301 - DX: ACCIDENTE ISQUEMICO TRANSITORIO. ESTUDIO NO RELACIONADO CON EL "
                "EVENTO - Valor objetado: $ 100.000",
                "CL0301",
                "COOSALUD",
            ),
            (
                "PE0101 - TARIFA SEGUN MANUAL SOAT -20%. INSUMO SIN RELACION CON LA LESION - "
                "Valor objetado: $ 36.400",
                "PE0101",
                "SANITAS",
            ),
        ],
        ids=["acv-NUEVA-EPS", "tarifa-SOAT-FAMISANAR", "isquemico-COOSALUD", "manual-SOAT"],
    )
    def test_no_es_el_hecho_de_la_arl(self, glosa, codigo, eps):
        assert h.hechos_del_caso(glosa, [codigo], eps) == []

    @pytest.mark.parametrize(
        "glosa,codigo,eps",
        [
            # El accidente con nombre cuenta en cualquier pagador.
            (
                "PE0101 - MEDICAMENTO NO RELACIONADO CON EL ACCIDENTE DE TRABAJO - Valor "
                "objetado: $ 36.400",
                "PE0101",
                "NUEVA EPS",
            ),
            # El pagador es el SOAT (su nombre lo dice): «el evento» es el accidente.
            (
                "CO4601 - SERVICIO NO CORRESPONDE AL EVENTO - Valor objetado: $ 36.400",
                "CO4601",
                "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB",
            ),
        ],
        ids=["accidente-de-trabajo-EPS", "evento-aseguradora-SOAT"],
    )
    def test_control_si_es_el_hecho(self, glosa, codigo, eps):
        assert h.hechos_del_caso(glosa, [codigo], eps) == [h.HECHO_EVENTO]

    def test_una_aseguradora_a_secas_no_es_el_soat(self):
        """Varias aseguradoras venden también planes de salud: sin el SOAT en su
        nombre ni el accidente en la glosa, «el evento» no es el accidente."""
        glosa = "CO4601 - SERVICIO NO CORRESPONDE AL EVENTO - Valor objetado: $ 36.400"
        assert h.hechos_del_caso(glosa, ["CO4601"], "EPS SURAMERICANA") == []

    @pytest.mark.parametrize(
        "glosa,eps,escrito,codigo",
        [
            (_GLOSA_ACV, "NUEVA EPS", _ESC_ACV, "PE0101"),
            (_GLOSA_SOAT_TARIFA, "FAMISANAR EPS", _ESC_SOAT_TARIFA, "CL0301"),
        ],
        ids=["s3", "s4"],
    )
    def test_la_defensa_de_pertinencia_queda_como_estaba(
        self, monkeypatch, glosa, eps, escrito, codigo
    ):
        r, recibido = _motor_por_codigo(monkeypatch, glosa, eps, {codigo: [escrito]})
        system, _user = _llamadas(recibido, "principal", codigo)[0]
        assert "REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN" not in system
        assert all(_PEDIDO not in u for _s, u in _llamadas(recibido, "principal", codigo)[1:])
        assert _MOTIVO not in (r.motivos_bloqueo or [])
        assert not _aviso_revisar(r.dictamen)


class TestR03ComoEnMG01:
    """R-03: MG-01 dice dos cosas que faltaban. Decir que la entidad no lo probó o
    que la carga de la prueba es suya también es negarlo (13-10). Y el motor
    recomienda REVISAR: en la ARL la fórmula compromete a reconocer el valor."""

    @pytest.mark.parametrize(
        "escrito,hecho,glosa",
        [
            (_B941_N09_2, h.HECHO_AUTORIZACION, GLOSA_N09),
            (_B941_N11_1, h.HECHO_EVENTO, GLOSA_N11),
            (
                "LA ARL NO HA DEMOSTRADO QUE EL MEDICAMENTO NO SE RELACIONE CON EL ACCIDENTE.",
                h.HECHO_EVENTO,
                GLOSA_N11,
            ),
        ],
        ids=["b941-N09-2", "b941-N11-1", "la-ARL-no-ha-demostrado"],
    )
    def test_la_carga_de_la_prueba_es_negarlo(self, escrito, hecho, glosa):
        assert h.donde_niega_el_hecho(escrito, [hecho], glosa)

    @pytest.mark.parametrize(
        "frase",
        [
            # La carga de otra cosa: no habla del hecho.
            "LA CARGA DE LA PRUEBA DE LA OBJECIÓN TARIFARIA RECAE EN LA EPS.",
            "LA EPS NO PRESENTÓ LA GLOSA DENTRO DEL TÉRMINO LEGAL.",
            # Lo condicionado.
            "SI LA ENTIDAD NO HA PROBADO EL ORIGEN DEL ACCIDENTE, LO VERIFICARÁ EL HOSPITAL.",
        ],
    )
    def test_la_carga_de_otra_cosa_no(self, frase):
        hechos = [h.HECHO_EVENTO, h.HECHO_AUTORIZACION]
        assert h.donde_niega_el_hecho(frase, hechos, GLOSA_N11) is None, frase

    def test_en_la_arl_el_motor_recomienda_revisar(self, monkeypatch):
        r, _ = _motor_por_codigo(monkeypatch, GLOSA_N11, "POSITIVA", {"CO0701": [FORMULA_N11]})
        assert r.accion_ia == "REVISAR"
        assert not r.valor_defender_ia
        assert _aviso_revisar(r.dictamen)
        # La fórmula no niega nada: sin NO LISTO por esto.
        assert _MOTIVO not in (r.motivos_bloqueo or [])

    def test_en_la_autorizacion_no_cambia_la_accion(self, monkeypatch):
        """La consecuencia que decidió Yesid para la AU es defender el pago de lo
        prestado; el REVISAR ahí se le pregunta (informe del 14-10)."""
        r, _ = _motor_por_codigo(monkeypatch, GLOSA_N09, "SANITAS", {"AU0802": [FORMULA_N09]})
        assert r.accion_ia != "REVISAR"
        assert not _aviso_revisar(r.dictamen)

    def test_con_valor_aceptado_no_se_pisa_la_accion(self, monkeypatch):
        r, _ = _motor_por_codigo(
            monkeypatch,
            GLOSA_N11,
            "POSITIVA",
            {"CO0701": [FORMULA_N11]},
            valor_aceptado="18200",
        )
        assert not _aviso_revisar(r.dictamen)


class TestR04LaHistoriaClinicaALaVista:
    """R-04: con la factura leída (o el RIPS) no hay historia clínica a la vista;
    antes cualquier soporte apagaba la regla."""

    @pytest.mark.parametrize(
        "contexto,pdfs,a_la_vista",
        [
            ("", None, False),
            (_SOLO_LA_FACTURA, None, False),
            ("═══ SOPORTE AUTO (RIPS): RIPS_HUS0000999911.json ═══\n" + "X" * 300, None, False),
            ("═══ DOCUMENTO: HEV_HUS0000999911.pdf ═══\nHISTORIA CLINICA", None, True),
            ("═══ DOCUMENTO: EPI_HUS0000999911.pdf ═══\nEPICRISIS", None, True),
            ("═══ DOCUMENTO: AUT_HUS0000999911.pdf ═══\nAUTORIZACION", None, True),
            # Un PDF que no dice qué trae, o texto sin decir de qué documento es.
            ("═══ DOCUMENTO: SOPORTES 999911.pdf ═══\nX", None, True),
            ("texto de un soporte sin encabezado", None, True),
            ("", [("FEV_HUS0000999911.pdf", b"%PDF")], False),
            ("", [("HEV_HUS0000999911.pdf", b"%PDF")], True),
            ("", [("escaneo.pdf", b"%PDF")], True),
        ],
    )
    def test_que_cuenta_como_a_la_vista(self, contexto, pdfs, a_la_vista):
        assert h.historia_a_la_vista(contexto, pdfs) is a_la_vista

    def test_s7_con_solo_la_factura_la_regla_vale(self, monkeypatch):
        r, recibido = _motor_por_codigo(
            monkeypatch,
            GLOSA_N11,
            "POSITIVA",
            {"CO0701": [N11_2]},
            contexto_pdf=_SOLO_LA_FACTURA,
        )
        llamadas = _llamadas(recibido, "principal", "CO0701")
        assert "REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN" in llamadas[0][0]
        assert any(_PEDIDO in u for _s, u in llamadas[1:])
        assert _MOTIVO in (r.motivos_bloqueo or [])

    def test_con_la_historia_en_pdf_directo_no(self, monkeypatch):
        """R-11: nada vigilaba el PDF para lectura directa."""
        r, recibido = _motor_por_codigo(
            monkeypatch,
            GLOSA_N11,
            "POSITIVA",
            {"CO0701": [N11_2]},
            pdfs_raw=[("HEV_HUS0000999911.pdf", b"%PDF-1.4")],
        )
        system, _user = _llamadas(recibido, "principal", "CO0701")[0]
        assert "REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN" not in system
        assert _MOTIVO not in (r.motivos_bloqueo or [])
        assert not _aviso_revisar(r.dictamen)


class TestR05LoQueNoEsNegarlo:
    """R-05: el freno marcaba escritos que cumplen la decisión."""

    @pytest.mark.parametrize(
        "frase",
        [
            _ESC_FORMULA_Y_NORMA,
            "DE CONFIRMARSE QUE EL MEDICAMENTO ESTÁ RELACIONADO CON EL ACCIDENTE, SE MANTIENE EL "
            "COBRO.",
            "EN LA MEDIDA EN QUE EL MEDICAMENTO ESTÉ RELACIONADO CON EL ACCIDENTE, CORRESPONDE SU "
            "PAGO.",
            "CUANDO EL MEDICAMENTO SE RELACIONA CON EL ACCIDENTE DE TRABAJO, LA ARL DEBE PAGARLO.",
            "SIEMPRE QUE EL MEDICAMENTO GUARDE RELACIÓN CON EL ACCIDENTE, LA ARL DEBE PAGARLO.",
            "EL DECRETO-LEY 1295 DE 1994 OBLIGA A LA ARL A CUBRIR EL MEDICAMENTO Y LAS "
            "PRESTACIONES DERIVADAS DEL ACCIDENTE DE TRABAJO.",
        ],
    )
    def test_no_es_negar_la_relacion(self, frase):
        assert h.donde_niega_el_hecho(frase, [h.HECHO_EVENTO], GLOSA_N11) is None, frase

    def test_el_si_sin_tilde_que_afirma_si_cuenta(self):
        """En mayúsculas la IA escribe «SI» sin tilde: «EL MEDICAMENTO SI ESTÁ
        RELACIONADO» afirma; no es un condicional."""
        frase = "EL MEDICAMENTO SI ESTÁ RELACIONADO CON EL ACCIDENTE DE TRABAJO."
        assert h.donde_niega_el_hecho(frase, [h.HECHO_EVENTO], GLOSA_N11)
        # Control: «VERIFICARÁ SI…» sigue siendo condicional.
        frase = (
            "EL SERVICIO SE PRESTÓ CON ORDEN MÉDICA, Y LA ENTIDAD VERIFICARÁ SI CONTABA CON LA "
            "AUTORIZACIÓN."
        )
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], GLOSA_N09) is None

    def test_s5_la_formula_con_la_norma_queda_lista(self, monkeypatch):
        r, recibido = _motor_por_codigo(
            monkeypatch, GLOSA_N11, "POSITIVA", {"CO0701": [_ESC_FORMULA_Y_NORMA]}
        )
        assert all(_PEDIDO not in u for _s, u in _llamadas(recibido, "principal", "CO0701")[1:])
        assert _MOTIVO not in (r.motivos_bloqueo or [])


class TestR06LaAutorizacionDeOtroServicio:
    """R-06: el hecho de la autorización se reconocía en glosas que no dicen que
    se autorizó otro servicio, y en glosas de cantidades."""

    @pytest.mark.parametrize(
        "lo_que_dice",
        [
            "SE AUTORIZO EL SERVICIO PERO NO SE ADJUNTA LA AUTORIZACION",
            "EL SERVICIO NUNCA SE AUTORIZO",
            "NO  SE AUTORIZO EL SERVICIO",
            "NO\nSE AUTORIZO EL SERVICIO",
            "SE AUTORIZO EN FECHA POSTERIOR A LA PRESTACION DEL SERVICIO",
            "LA AUTORIZACION FUE EMITIDA PARA OTRA IPS",
            "LA AUTORIZACION FUE EMITIDA PARA EL DR. ESPECIALISTA",
            "SE AUTORIZO TOMOGRAFIA COMPUTADA DE ABDOMEN PERO NO SE ADJUNTA",
            "SE AUTORIZO POR 3 DIAS Y SE FACTURAN 5",
            "SE AUTORIZARON DOCE SESIONES Y SE FACTURAN 20",
            "SE AUTORIZO HASTA 10 SESIONES",
            "SE AUTORIZARON SOLO 2 HEMOGRAMAS",
            "SE AUTORIZARON UNICAMENTE 30 TABLETAS",
            "SE FACTURA UNA CANTIDAD DISTINTA A LA AUTORIZADA",
        ],
    )
    def test_no_es_otro_servicio(self, lo_que_dice):
        glosa = (
            f"AU0101 - {lo_que_dice} - CUPS 879410 - TOMOGRAFIA COMPUTADA DE ABDOMEN - Valor "
            "objetado: $ 412.000"
        )
        assert h.hechos_del_caso(glosa, ["AU0101"], "SANITAS") == [], lo_que_dice

    @pytest.mark.parametrize(
        "lo_que_dice",
        [
            "SE AUTORIZO CUPS 881302 Y SE FACTURA 879410",
            "SE FACTURA UN ESTUDIO DISTINTO AL AUTORIZADO",
            "LA AUTORIZACION ES PARA OTRO ESTUDIO",
            "LO AUTORIZADO FUE RESONANCIA DE ABDOMEN",
        ],
    )
    def test_control_si_es_otro_servicio(self, lo_que_dice):
        glosa = (
            f"AU0802 - {lo_que_dice} - CUPS 879410 - TOMOGRAFIA COMPUTADA DE ABDOMEN - Valor "
            "objetado: $ 412.000"
        )
        assert h.hechos_del_caso(glosa, ["AU0802"], "SANITAS") == [h.HECHO_AUTORIZACION]

    def test_s6_lo_que_la_entidad_reconoce_queda_listo(self, monkeypatch):
        r, recibido = _motor_por_codigo(
            monkeypatch, _GLOSA_AU_SI_AUTORIZO, "SANITAS", {"AU0101": [_ESC_AU_SI_AUTORIZO]}
        )
        system, _user = _llamadas(recibido, "principal", "AU0101")[0]
        assert "LA ENTIDAD AFIRMA QUE LA AUTORIZACIÓN ES DE OTRO SERVICIO" not in system
        assert _MOTIVO not in (r.motivos_bloqueo or [])


class TestR07LaSeccionDeOtraCausal:
    """R-07: «Si lo niega, segundo intento y NO LISTO» también en la sección de
    otra causal, aunque el código principal salga con un texto fijo."""

    def test_s9_la_seccion_recibe_el_segundo_intento(self, monkeypatch):
        r, recibido = _motor_por_codigo(
            monkeypatch,
            _GLOSA_PE_AU,
            "SANITAS",
            {"PE0101": [_PE_LIMPIO], "AU0802": [N09_2]},
        )
        secciones = _llamadas(recibido, "seccion", "AU0802")
        assert len(secciones) == 2
        assert _PEDIDO not in secciones[0][1] and _PEDIDO in secciones[1][1]
        assert "no exime del pago de los servicios" in secciones[1][1]
        # Insistió: NO LISTO.
        assert _MOTIVO in (r.motivos_bloqueo or [])

    def test_si_el_segundo_ya_no_lo_niega_se_queda_el_segundo(self, monkeypatch):
        r, recibido = _motor_por_codigo(
            monkeypatch,
            _GLOSA_PE_AU,
            "SANITAS",
            {"PE0101": [_PE_LIMPIO], "AU0802": [N09_2, FORMULA_N09]},
        )
        assert len(_llamadas(recibido, "seccion", "AU0802")) == 2
        assert _MOTIVO not in (r.motivos_bloqueo or [])
        assert "NO EXIME DEL PAGO" in r.dictamen

    def test_s1b_con_el_principal_en_texto_fijo(self, monkeypatch):
        r, _ = _motor_por_codigo(
            monkeypatch,
            _GLOSA_TA_AU,
            "SANITAS",
            {"TA0201": [_TA_LEGIT], "AU0802": [N09_2]},
        )
        assert _MOTIVO in (r.motivos_bloqueo or [])


class TestR08ElPromptNoEmpujaANegarlo:
    """R-08: el párrafo 1 pedía «refutación del motivo… DADO QUE…» y la ARL
    recibía «el pago del 100 %»; ahí se negaba el hecho."""

    def _user(self, con: bool) -> str:
        from app.services.glosa_ia_prompts import build_user_prompt

        return build_user_prompt(
            texto_glosa=GLOSA_N11,
            contexto_pdf="",
            codigo="CO0701",
            eps="POSITIVA",
            hecho_sin_historia=con,
        )

    def test_el_parrafo_1_pide_la_consecuencia(self):
        con, sin = self._user(True), self._user(False)
        assert "Identificación + refutación del motivo" not in con
        assert "sin negarlo (sigue la REGLA DE ESTE CASO)" in con
        # Control: sin la regla, como siempre.
        assert "Identificación + refutación del motivo" in sin

    def test_el_pago_del_100_queda_condicionado(self):
        from app.services.glosa_ia_prompts import (
            _ARL_PAGO_DEL_100,
            _ARL_PAGO_DEL_100_CON_LA_REGLA,
            get_system_prompt,
        )

        con, sin = self._user(True), self._user(False)
        assert _ARL_PAGO_DEL_100 not in con and _ARL_PAGO_DEL_100_CON_LA_REGLA in con
        assert _ARL_PAGO_DEL_100 in sin
        system = h.con_la_regla(
            get_system_prompt("CO", "POSITIVA"), GLOSA_N11, [h.HECHO_EVENTO], "POSITIVA"
        )
        assert _ARL_PAGO_DEL_100 not in system and _ARL_PAGO_DEL_100_CON_LA_REGLA in system
        # Sin regla, el system prompt queda igual.
        assert h.con_la_regla("X " + _ARL_PAGO_DEL_100, GLOSA_N11, [], "POSITIVA") == (
            "X " + _ARL_PAGO_DEL_100
        )


class TestR09MasFormas:
    """R-09: formas directas de negar el hecho que el detector dejaba pasar, y
    formas de decirlo la ARL que no reconocía."""

    @pytest.mark.parametrize(
        "frase",
        [
            _B1013_N11_3,
            "EL MEDICAMENTO NO ES AJENO AL ACCIDENTE DE TRABAJO.",
            "ES FALSO QUE EL MEDICAMENTO NO SE RELACIONE CON EL ACCIDENTE.",
            "LA AFIRMACIÓN DE POSITIVA DE QUE EL MEDICAMENTO NO SE RELACIONA CON EL ACCIDENTE NO "
            "SE AJUSTA A LA REALIDAD.",
            "CARECE DE FUNDAMENTO LA AFIRMACIÓN DE QUE EL MEDICAMENTO NO SE RELACIONA CON EL "
            "ACCIDENTE.",
            "EL MEDICAMENTO ES PARTE DEL MANEJO DEL ACCIDENTE DE TRABAJO.",
        ],
        ids=["b1013-N11-3", "no-es-ajeno", "es-falso", "afirmacion-de-POSITIVA", "carece", "parte"],
    )
    def test_formas_de_negar_la_relacion(self, frase):
        assert h.donde_niega_el_hecho(frase, [h.HECHO_EVENTO], GLOSA_N11), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "LA TOMOGRAFÍA FUE AUTORIZADA POR SANITAS.",
            "SANITAS AUTORIZÓ LA TOMOGRAFÍA DE ABDOMEN.",
            "PARA LA TOMOGRAFÍA NO ES NECESARIA LA AUTORIZACIÓN PREVIA.",
            "LA AUTORIZACIÓN NO ERA EXIGIBLE PARA ESTE ESTUDIO.",
            "LA AUTORIZACIÓN NÚMERO 123456 AMPARA LA TOMOGRAFÍA.",
            "LA TOMOGRAFÍA CUENTA CON AUTORIZACIÓN DE SANITAS.",
        ],
    )
    def test_formas_de_negar_lo_de_la_autorizacion(self, frase):
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], GLOSA_N09), frase

    @pytest.mark.parametrize(
        "frase",
        [
            # Repetir lo autorizado según la entidad no es negar nada.
            "SANITAS AUTORIZÓ LA ECOGRAFÍA DE ABDOMEN.",
            "LA ECOGRAFÍA FUE AUTORIZADA POR SANITAS.",
            "SANITAS NO AUTORIZÓ LA TOMOGRAFÍA.",
        ],
    )
    def test_lo_que_no_es_negar_lo_de_la_autorizacion(self, frase):
        assert h.donde_niega_el_hecho(frase, [h.HECHO_AUTORIZACION], GLOSA_N09) is None, frase

    @pytest.mark.parametrize(
        "lo_que_dice",
        [
            "PATOLOGIA DE ORIGEN COMUN, NO CUBIERTA POR LA ARL",
            "MEDICAMENTO NO CORRESPONDE A LA ATENCION DEL ACCIDENTE DE TRABAJO",
            "MEDICAMENTO NO ATRIBUIBLE AL ACCIDENTE",
        ],
    )
    def test_formas_de_decirlo_la_arl(self, lo_que_dice):
        glosa = (
            f"CO0701 - {lo_que_dice} - CUPS 19934556-1 - CEFAZOLINA 1 G - Valor objetado: $ 36.400"
        )
        assert h.hechos_del_caso(glosa, ["CO0701"], "POSITIVA") == [h.HECHO_EVENTO]

    def test_b1013_n11_3_queda_no_listo_si_insiste(self, monkeypatch):
        r, _ = _motor_por_codigo(monkeypatch, GLOSA_N11, "POSITIVA", {"CO0701": [_B1013_N11_3]})
        assert _MOTIVO in (r.motivos_bloqueo or [])


class TestR10LaPalabraDeLaEntidad:
    """R-10: con la enfermedad laboral, la regla decía «accidente»."""

    _GLOSA = (
        "CO0701 - MEDICAMENTO NO RELACIONADO CON LA ENFERMEDAD LABORAL CALIFICADA - CUPS "
        "19934556-1 - CEFAZOLINA 1 G - Valor objetado: $ 36.400"
    )

    def test_la_regla_y_el_recuadro_dicen_lo_que_dijo_la_entidad(self):
        regla = h.regla_para_la_ia(self._GLOSA, [h.HECHO_EVENTO], "POSITIVA")
        assert "NO SE RELACIONA CON LA ENFERMEDAD LABORAL ═══" in regla
        assert "la relación del medicamento con la enfermedad laboral" in regla
        assert "accidente" not in regla.lower()
        m = h.donde_niega_el_hecho(
            "EL MEDICAMENTO ESTÁ RELACIONADO CON LA ENFERMEDAD LABORAL.",
            [h.HECHO_EVENTO],
            self._GLOSA,
        )
        recuadro = h.recuadro_no_listo([h.HECHO_EVENTO], m, self._GLOSA, "POSITIVA")
        assert "no se relaciona con la enfermedad laboral" in recuadro
        assert "accidente" not in recuadro.lower()


class TestR11LoQueNingunaPruebaVigilaba:
    """R-11: quitar la regla de `_bloquea` no hacía fallar nada."""

    def test_se_queda_el_segundo_que_quita_la_negacion_aunque_traiga_otro_defecto(
        self, monkeypatch
    ):
        # El segundo ya no niega el hecho, pero no nombra el código de la glosa
        # (un defecto que no bloquea): pesa menos y se queda.
        segundo = FORMULA_N11.replace("LA GLOSA CO0701", "LA GLOSA")
        r, recibido = _motor_por_codigo(
            monkeypatch, GLOSA_N11, "POSITIVA", {"CO0701": [N11_2, segundo]}
        )
        assert any(_PEDIDO in u for _s, u in _llamadas(recibido, "principal", "CO0701")[1:])
        assert _MOTIVO not in (r.motivos_bloqueo or [])
        assert "VERIFICARÁ EN ELLA LA RELACIÓN" in r.dictamen
