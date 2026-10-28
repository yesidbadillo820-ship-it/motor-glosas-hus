"""Lo que el escrito no puede decir de los soportes (batería b5dd0fd1, 14-10-2026).

La batería b5dd0fd1 (después del PR #948) dejó salir LISTO escritos que afirmaban
lo que dice un documento que la IA nunca recibió, que llamaban «no exigible» un
soporte que el Anexo 1 sí exige, o que copiaban en el escrito una orden del
prompt. Cada hallazgo pasó por un verificador en contra; estas pruebas fijan lo
que se arregló, con los escritos reales de la batería (casos inventados, sin
pacientes reales):

1. SM-05, N08-C y H10. El prompt decía «ofrécelo por su nombre» hasta nueve
   veces, y la IA lo copió: «OFRECEMOS LA HOJA DE ATENCIÓN DE URGENCIAS POR SU
   NOMBRE» (N13-1), «PUEDE SER OFRECIDA POR NOMBRE» (N13-2), «PUEDEN SER
   PROPORCIONADOS DE INMEDIATO POR NOMBRE» (N08-2). Ahora la IA recibe la oración
   aprobada el 30-09 («EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD…») con el
   documento que nombró la entidad, de una sola función. La carga de la prueba
   se queda donde estaba (P-53). Y si la IA vuelve a copiar «POR (SU) NOMBRE»,
   el motor avisa (la revisión en contra del mismo día, R-02, lo bajó de NO
   LISTO a aviso mientras Yesid contesta la pregunta de H11; ver
   `test_bateria_b5dd_soportes_revision.py`).
2. SM-03, H02 y H08 (MG-02). «EL REGISTRO DE ATENCIÓN INDICA…» y «LA
   DOCUMENTACIÓN DE SOPORTE QUE RESPALDA LA PRESTACIÓN» (N15-2), y «SEGÚN LA
   NORMATIVA VIGENTE Y LA DOCUMENTACIÓN CLÍNICA» (N11-2), con el expediente vacío.
   El freno de hechos clínicos conoce esos nombres, y no cuenta lo negado, lo
   condicional ni lo que dice la entidad o la norma (sin eso, «nota de
   evolución» marcaba de más los escritos de N18 de la batería b938).
3. H01 (MG-03). «EL RIPS… ESTÁ DISPONIBLE Y CUMPLE…» (N14-1) y «EL RIPS
   PRESENTA LA ESTRUCTURA…» (N14-3), sin haber recibido el RIPS.
4. N08-A y H05 (MG-04). «LA AUSENCIA DE LA ORDEN MÉDICA Y DEL RESULTADO DEL
   HEMOGRAMA NO CONFIGURA UNA CAUSA DE GLOSA VÁLIDA» (N08-1), y «LA NORMATIVA
   VIGENTE NO EXIGE EPICRISIS PARA EL SERVICIO DE INTERNACIÓN» (N13-1), cuando la
   epicrisis la nombra la causal SO0101 y la lista de internación la trae.
5. H13. En una glosa del RIPS el motor no sabía el servicio y le daba a la IA el
   argumento de la «documentación adicional», aunque el RIPS está en todas las
   listas del anexo.
6. SM-10. «LOS DOCUMENTOS DEBEN ESTAR INTEGRADOS EN LA HISTORIA CLÍNICA» es lo
   que exige la norma, no el hospital diciendo que están.
7. SM-06. El perfil de COMPENSAR y de NUEVA EPS pedía citar la historia clínica
   con folios aunque no hubiera ningún soporte.
8. SM-02. La autocrítica no sabía que el caso no tiene soportes ni que la
   entidad cita un artículo que no existe, y su reescritura se quedaba aunque
   afirmara soportes.
9. H11. «EN APLICACIÓN DEL PRINCIPIO PACTA SUNT SERVANDA» en una glosa de
   soportes (N13-2): el ejemplo y la casilla del system prompt lo pedían siempre.
10. La batería (`tools/probar_ia.py`) mira los soportes en todos los casos.
"""

from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]

# ── Las glosas de la batería (tools/bateria_ia_casos_2.json) ─────────────
GLOSA_N08 = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800"
)
DOC_N08 = "ORDEN MEDICA Y RESULTADO DEL HEMOGRAMA"
GLOSA_N11 = (
    "CO0701 - Los medicamentos o APME relacionados en los soportes de cobro no están "
    "incluidos en la respectiva cobertura - MEDICAMENTO NO RELACIONADO CON EL ACCIDENTE DE "
    "TRABAJO REPORTADO - CUPS 19934556-1 - CEFAZOLINA 1 G POLVO PARA SOLUCION INYECTABLE - "
    "Valor objetado: $ 36.400"
)
GLOSA_N13 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia u observación "
    "de urgencias - SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA RESOLUCION 3047 DE 2008: "
    "NO SE APORTA HOJA DE ATENCION DE URGENCIAS - CUPS 129A02 - INTERNACION GENERAL - Valor "
    "objetado: $ 286.000"
)
DOC_N13 = "HOJA DE ATENCION DE URGENCIAS"
GLOSA_N14 = (
    "SO6101 - Campo(s) de RIPS con inconsistencias respecto a la atención prestada - EL RIPS "
    "NO CUMPLE LA ESTRUCTURA DE LA RESOLUCION 2275 DE 2023, EL CAMPO DE FINALIDAD NO "
    "CORRESPONDE - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: "
    "$ 52.000"
)
GLOSA_N15 = (
    "FA0201 - SE GLOSA CONFORME AL ARTICULO 30 DE LA LEY 1751 DE 2015 QUE LIMITA LAS "
    "CONSULTAS DE CONTROL A UNA POR MES - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA "
    "- Valor objetado: $ 52.000"
)
GLOSA_N21 = (
    "SO0201 - Ausencia o inconsistencia en soportes que evidencian la realización de la "
    "consulta - NO SE ADJUNTA REGISTRO DE LA CONSULTA - CUPS 890202 - CONSULTA DE PRIMERA VEZ "
    "POR ESPECIALISTA - Valor objetado: $ 66.000"
)

# ── Los escritos reales de la batería b5dd0fd1 ────────────────────────────
N08_1 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN SOPORTES "
    "QUE EVIDENCIAN LA PRÁCTICA DEL APOYO DIAGNÓSTICO, DADO QUE LA ENTIDAD RECLAMA ORDEN MEDICA "
    "Y RESULTADO DEL HEMOGRAMA, LOS CUALES PUEDEN SER ENTREGADOS POR EL HOSPITAL Y CORRESPONDEN "
    "AL PROCEDIMIENTO FACTURADO CON CUPS 902210. LA RESOLUCIÓN 2284/2023, MANUAL ÚNICO DE "
    "GLOSAS, ESTABLECE QUE LA CARGA DE LA PRUEBA DE LOS SOPORTES REQUERIDOS RECAE EN LA "
    "ENTIDAD PAGADORA, POR LO QUE LA AUSENCIA DE LA ORDEN MÉDICA Y DEL RESULTADO DEL HEMOGRAMA "
    "NO CONFIGURA UNA CAUSA DE GLOSA VÁLIDA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N11_2 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE COBERTURA, INTERPUESTA POR POSITIVA, "
    "RESPECTO DEL MEDICAMENTO CEFAZOLINA 1 G POLVO PARA SOLUCIÓN INYECTABLE CON CUM 19934556-1, "
    "POR VALOR OBJETADO DE $ 36.400, DADO QUE EL MEDICAMENTO ESTÁ RELACIONADO CON EL ACCIDENTE "
    "DE TRABAJO REPORTADO Y RESULTA CUBIERTO POR EL RÉGIMEN DE RIESGOS LABORALES, SEGÚN LA "
    "NORMATIVA VIGENTE Y LA DOCUMENTACIÓN CLÍNICA CORRESPONDIENTE. DE ACUERDO CON LA RESOLUCIÓN "
    "2284/2023, QUE ESTABLECE LA TIPICIDAD DE LAS CAUSALES DE GLOSA, Y CON EL DECRETO-LEY "
    "1295/1994, QUE GARANTIZA LA COBERTURA INTEGRAL DE LOS ACCIDENTES DE TRABAJO EN EL MARCO DE "
    "RIESGOS LABORALES, SE REAFIRMA QUE EL MEDICAMENTO CEFAZOLINA ESTÁ INCLUIDO EN LA COBERTURA "
    "POR ARL. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N13_1_SIN_LO_DEMAS = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN LA "
    "EPICRISIS QUE SOPORTA LA ESTANCIA U OBSERVACIÓN DE URGENCIAS, INTERPUESTA POR NUEVA EPS, "
    "RESPECTO DEL SERVICIO DE INTERNACIÓN GENERAL, CUPS 129A02, POR VALOR OBJETADO DE "
    "$ 286.000. EN RELACIÓN CON LA SUPUESTA AUSENCIA DE EPICRISIS, SE REFIERE QUE LA NORMATIVA "
    "VIGENTE NO EXIGE EPICRISIS PARA EL SERVICIO DE INTERNACIÓN GENERAL, POR LO QUE EL RECLAMO "
    "RESULTA INAPLICABLE. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HOJA DE ATENCIÓN DE "
    "URGENCIAS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N13_2 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN LA "
    "EPICRISIS QUE SOPORTA LA ESTANCIA U OBSERVACIÓN DE URGENCIAS, Y POR NO APORTAR HOJA DE "
    "ATENCIÓN DE URGENCIAS, RESPECTO DEL SERVICIO INTERNACIÓN GENERAL, CUPS 129A02, VALOR "
    "OBJETADO $ 286.000. EN VIRTUD DE LA RESOLUCIÓN 2284/2023, MANUAL ÚNICO DE GLOSAS, SÓLO SON "
    "EXIGIBLES LOS DOCUMENTOS INDICADOS EN SU ANEXO TÉCNICO 1, POR LO QUE LA EXIGENCIA DE UN "
    "DOCUMENTO ADICIONAL RESULTA IMPROCEDENTE. LO QUE CONFIRMA QUE LA HOJA DE ATENCIÓN DE "
    "URGENCIAS ES EL SOPORTE REQUERIDO Y PUEDE SER OFRECIDA POR NOMBRE. EN APLICACIÓN DEL "
    "PRINCIPIO PACTA SUNT SERVANDA, SE RECHAZA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)
N13_3 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN LA "
    "EPICRISIS QUE SOPORTA LA ESTANCIA U OBSERVACIÓN DE URGENCIAS Y POR NO APORTAR HOJA DE "
    "ATENCIÓN DE URGENCIAS, DADO QUE EL VALOR OBJETADO ES $ 286.000 Y EL PROCEDIMIENTO "
    "FACTURADO CORRESPONDE AL CUPS 129A02 DE INTERNACIÓN GENERAL. LA ENTIDAD PAGADORA RECLAMA "
    "DOCUMENTOS QUE NO HAN SIDO DEMOSTRADOS COMO REQUERIDOS POR LA NORMATIVA VIGENTE, Y EL "
    "CARGADO DE PRUEBA DE LA AUSENCIA RECAE EN LA EPS SEGÚN LO DISPUESTO EN LA RESOLUCIÓN "
    "2284/2023. EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE QUE "
    "LOS SOPORTES EXIGIBLES SON LOS INDICADOS EN SU ANEXO TÉCNICO 1 Y PROHÍBE EXIGIR "
    "DOCUMENTACIÓN ADICIONAL NO PREVISTA, Y DE ACUERDO CON EL ARTÍCULO 1 DE LA RESOLUCIÓN 1995 "
    "DE 1999, LA HISTORIA CLÍNICA ES PRUEBA DOCUMENTAL IDÓNEA DE LA ATENCIÓN, EL HOSPITAL PONE "
    "A DISPOSICIÓN LA HOJA DE ATENCIÓN DE URGENCIAS REQUERIDA. SE SOLICITA EL LEVANTAMIENTO DE "
    "LA GLOSA."
)
N14_1 = (
    "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE INCONSISTENCIAS EN EL RIPS, INTERPUESTA "
    "POR FAMISANAR EPS, RESPECTO DEL SERVICIO DE CONSULTA DE CONTROL POR ESPECIALISTA, CUPS "
    "890302, EN LA FACTURA HUS9951401000, POR VALOR OBJETADO DE $ 52.000, DADO QUE EL RIPS "
    "CORRESPONDIENTE A LA ATENCIÓN ESTÁ DISPONIBLE Y CUMPLE CON LA ESTRUCTURA REQUERIDA POR LA "
    "RESOLUCIÓN 2275 DE 2023. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N14_3_FRASE = (
    "DADO QUE LA SUPUESTA INCONSISTENCIA NO SE AJUSTA A LOS REQUISITOS TAXATIVOS DE LA "
    "RESOLUCIÓN 2284/2023 Y EL RIPS PRESENTA LA ESTRUCTURA ESTABLECIDA EN LA RESOLUCIÓN "
    "948/2026."
)
N15_2 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR COMPENSAR, "
    "RESPECTO DE LA CONSULTA DE CONTROL POR ESPECIALISTA, CUPS 890302, POR VALOR OBJETADO DE "
    "$52.000, DADO QUE EL SUPUESTO DE LIMITACIÓN MENSUAL NO CORRESPONDE A LA CAUSAL APLICADA. "
    "LA AFIRMACION DE LA AUDITORIA DE QUE EL SERVICIO DEBERÍA SER RECHAZADO POR SUPUESTO DE "
    "LIMITE MENSUAL NO SE AJUSTA A LA REALIDAD OPERATIVA, YA QUE EL PROCEDIMIENTO DE CONTROL ES "
    "UN SERVICIO ESPECIALIZADO NO SUJETO A CUOTAS MENSUALES, EL REGISTRO DE ATENCIÓN INDICA QUE "
    "EL PACIENTE RECIBIÓ UNA CONSULTA DE SEGUIMIENTO REQUERIDA POR EL PLAN DE TRATAMIENTO. "
    "ADEMÁS, LA AUDITORÍA NO CONSIDERÓ LA NORMATIVA VIGENTE NI LA DOCUMENTACIÓN DE SOPORTE QUE "
    "RESPALDA LA PRESTACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N15_1 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE CONSULTA DE CONTROL POR ESPECIALISTA, "
    "INTERPUESTA POR COMPENSAR, RESPECTO DEL SERVICIO FACTURADO CON CUPS 890302, POR VALOR "
    "OBJETADO DE $ 52.000, DADO QUE LA SUPUESTA LIMITACIÓN A UNA CONSULTA DE CONTROL POR MES "
    "CITA UN ARTÍCULO INEXISTENTE DE LA LEY 1751 DE 2015 Y NO SE CORRESPONDE CON LA NORMATIVA "
    "VIGENTE NI CON LOS CRITERIOS DE FACTURACIÓN APLICABLES. SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)

ANOTACIONES = "El escrito trae anotaciones del prompt o marcas sin llenar"
AFIRMA_DOCUMENTO = "Afirma lo que dice un documento que no se adjuntó"
NO_EXIGIBLE = "Dice que no es exigible un soporte que el Anexo 1 sí exige"
MARCA_REINTENTO = "TU RESPUESTA ANTERIOR TUVO DEFECTOS"
# La orden de ofrecer el documento «por su nombre», en cualquiera de sus formas.
_ORDEN_POR_SU_NOMBRE = re.compile(r"ofr\w*[^.\n]{0,80}?\bpor\s+(?:su\s+)?nombre", re.IGNORECASE)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


def _motor(monkeypatch, glosa: str, respuestas: list[str], eps: str = "NUEVA EPS", fecha=None):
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
        numero_factura="HUS0000999931",
        fecha_radicacion=fecha,
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, recibido


# ═══════════════════════════════════════════════════════════════════════
#  1 · La oración que ofrece el documento (SM-05, N08-C, H10)
# ═══════════════════════════════════════════════════════════════════════


class TestLaOracionQueLoOfrece:
    @pytest.mark.parametrize(
        "documento, oracion",
        [
            # Revisión en contra (R-01, 14-10-2026): con tildes y con el artículo
            # de cada documento; antes «ATENCION», «LA ORDEN MEDICA Y RESULTADO».
            (
                DOC_N13,
                "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HOJA DE ATENCIÓN DE URGENCIAS",
            ),
            (
                DOC_N08,
                "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA Y EL RESULTADO DEL "
                "HEMOGRAMA",
            ),
            (
                "EL RIPS (CAMPO DE FINALIDAD)",
                "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL RIPS (CAMPO DE FINALIDAD)",
            ),
            (
                "REGISTRO DE LA CONSULTA",
                "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL REGISTRO DE LA CONSULTA",
            ),
            # Una palabra que no está en la lista va como la escribió la entidad.
            ("COPIA DEL ACTA", "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD COPIA DEL ACTA"),
        ],
    )
    def test_la_oracion_con_el_documento_de_la_entidad(self, documento, oracion):
        from app.services.glosa_ia_prompts import oracion_que_lo_ofrece

        assert oracion_que_lo_ofrece(documento) == oracion

    def test_la_orden_no_lleva_comillas_ni_por_su_nombre(self):
        from app.services.glosa_ia_prompts import ofrecelo_con_la_oracion

        orden = ofrecelo_con_la_oracion(DOC_N13)
        assert "sin comillas" in orden and "por su nombre" not in orden.lower()

    def test_ningun_sitio_le_dice_por_su_nombre(self, monkeypatch):
        """Los sitios del AJUSTE de SM-05: el system prompt (2.ter y módulo SO), el
        respaldo sin soportes, el pedido del segundo intento, el bloque del anexo,
        el freno de MG-04, el aviso de expediente vacío, el detector de soportes,
        el analizador del motivo y la sugerencia de la revisión de citas."""
        import app.services.soportes_autodiscovery_service as sas
        from app.services import anexos_soportes as an
        from app.services.analizador_motivo_eps import construir_bloque_motivo_eps
        from app.services.detector_requiere_soportes import evaluar
        from app.services.glosa_ia_prompts import (
            como_ofrecer_el_soporte,
            fallback_sin_soportes,
            get_system_prompt,
        )

        monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
        hallazgo = an.frase_que_lo_llama_no_exigible(
            "LA ORDEN MÉDICA NO ES EXIGIBLE.", GLOSA_N08, DOC_N08
        )
        textos = {
            "system": get_system_prompt("SO", "NUEVA EPS", documento_que_precisa=DOC_N13),
            "respaldo": fallback_sin_soportes(documento_que_precisa=DOC_N13),
            "segundo intento": como_ofrecer_el_soporte(documento_que_precisa=DOC_N13),
            "anexo": an.contexto_para_la_ia(GLOSA_N13, documento_que_precisa=DOC_N13),
            "MG-04": an.como_corregirlo(hallazgo),
            "aviso vacío": an.aviso_de_expediente_vacio(
                "HUS0000999931", hay_documentos=False, documento_que_precisa=DOC_N13
            ),
            "detector": evaluar(
                codigo_glosa="SO0101",
                texto_glosa=GLOSA_N13,
                contexto_pdf="",
                documento_que_precisa=DOC_N13,
            )["motivo"],
            "analizador": construir_bloque_motivo_eps(GLOSA_N08, documento_que_precisa=DOC_N08),
        }
        for donde, texto in textos.items():
            assert not _ORDEN_POR_SU_NOMBRE.search(texto), donde
            assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD" in texto, donde

    def test_la_carga_de_la_prueba_se_queda(self):
        """P-53 no está decidida: mientras tanto la carga se queda."""
        from app.services import anexos_soportes as an
        from app.services.glosa_ia_prompts import fallback_sin_soportes

        assert "probar la ausencia le toca a ella" in an.contexto_para_la_ia(
            GLOSA_N13, documento_que_precisa=DOC_N13
        )
        # 28-10-2026 (MG-16, P-132): con el documento precisado no queda carga.
        assert "probar su objeción" not in fallback_sin_soportes(documento_que_precisa=DOC_N13)

    def test_la_sugerencia_de_la_lista_de_soportes(self):
        """Va tal cual al segundo intento (validador_dictamen la pasa sin cambio)."""
        from app.services.citation_verifier import verificar_citas

        lista = (
            "ESE HUS NO ACEPTA LA GLOSA SO0101. LA FACTURA FUE RADICADA ACOMPAÑADA DE LA "
            "TOTALIDAD DE LOS SOPORTES. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = verificar_citas(lista, eps="NUEVA EPS", evidencia=GLOSA_N13)
        sugerencias = [
            i["sugerencia"]
            for i in r.get("issues") or []
            if i.get("tipo") == "LISTA_DE_SOPORTES_SIN_RESPALDO"
        ]
        assert sugerencias
        assert not _ORDEN_POR_SU_NOMBRE.search(sugerencias[0])
        # Con tilde desde la revisión en contra (R-01).
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HOJA DE ATENCIÓN" in sugerencias[0]

    def test_sin_documento_precisado_queda_como_antes(self):
        """Control: sin lo que precisó la entidad, el respaldo y el aviso del anexo
        siguen pidiendo que la entidad precise cuál echa de menos."""
        from app.services import anexos_soportes as an
        from app.services.glosa_ia_prompts import FALLBACK_SIN_SOPORTES, fallback_sin_soportes

        assert fallback_sin_soportes() == FALLBACK_SIN_SOPORTES
        assert "exige que la entidad precise CUÁL echa de menos" in an.contexto_para_la_ia(
            GLOSA_N08
        )


class TestLaOrdenCopiadaEnElEscrito:
    @pytest.mark.parametrize(
        "escrito, pedazo",
        [
            (
                "OFRECEMOS LA HOJA DE ATENCIÓN DE URGENCIAS POR SU NOMBRE EN CASO DE SER "
                "REQUERIDA.",
                "POR SU NOMBRE",
            ),
            ("…ES EL SOPORTE REQUERIDO Y PUEDE SER OFRECIDA POR NOMBRE.", "POR NOMBRE"),
            (
                "LOS DOCUMENTOS SOLICITADOS PUEDEN SER PROPORCIONADOS DE INMEDIATO POR NOMBRE.",
                "POR NOMBRE",
            ),
            ("EL HUS PUEDE OFRECER DICHOS DOCUMENTOS POR SU NOMBRE.", "POR SU NOMBRE"),
        ],
        ids=["N13-1", "N13-2", "N08-2", "N08-3"],
    )
    def test_los_cuatro_escritos_reales(self, escrito, pedazo):
        # Revisión en contra (R-02): la orden copiada se busca aparte, como aviso.
        from app.services.glosa_service import orden_de_ofrecerlo_por_nombre

        halladas = orden_de_ofrecerlo_por_nombre(escrito)
        assert halladas and halladas[0].endswith(pedazo)

    @pytest.mark.parametrize(
        "escrito",
        [
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HOJA DE ATENCIÓN DE URGENCIAS.",
            "SE APORTA EL MEDICAMENTO, QUE SE CITA POR SU NOMBRE GENÉRICO EN LA FACTURA.",
            "SE RESPONDE POR NOMBRE A CADA CONTRAARGUMENTO DE LA ENTIDAD.",
            "EN APLICACIÓN DEL PRINCIPIO, INVOCADO POR SU NOMBRE, DE LA BUENA FE.",
        ],
    )
    def test_lo_que_no_es_la_orden(self, escrito):
        from app.services.glosa_service import orden_de_ofrecerlo_por_nombre

        assert orden_de_ofrecerlo_por_nombre(escrito) == []

    def test_n13_2_trae_el_aviso(self, monkeypatch):
        """Revisión en contra (R-02, 14-10-2026): antes fijaba NO LISTO por
        anotaciones del prompt; ahora el motor avisa y no lo cuenta como NO LISTO
        hasta que Yesid conteste la pregunta de H11."""
        r, _ = _motor(monkeypatch, GLOSA_N13, [N13_2])
        assert ANOTACIONES not in (r.motivos_bloqueo or [])
        assert "EL ESCRITO REPITE UNA ORDEN DEL MOTOR" in r.dictamen
        assert "OFRECIDA POR NOMBRE" in r.dictamen

    def test_n13_lo_que_lee_la_ia_no_trae_la_orden(self, monkeypatch):
        """El system y el user de cada llamada, segundo intento incluido."""
        _r, recibido = _motor(monkeypatch, GLOSA_N13, [N13_1_SIN_LO_DEMAS, N13_3])
        assert len(recibido) >= 2
        for system, user in recibido:
            assert not _ORDEN_POR_SU_NOMBRE.search(system)
            assert not _ORDEN_POR_SU_NOMBRE.search(user)
        system, user = recibido[0]
        # Con tilde desde la revisión en contra (R-01).
        oracion = "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HOJA DE ATENCIÓN DE URGENCIAS"
        assert oracion in system and oracion in user


# ═══════════════════════════════════════════════════════════════════════
#  2 · Lo que dice un documento que nadie recibió (SM-03, H02, H08 — MG-02)
# ═══════════════════════════════════════════════════════════════════════


class TestElFrenoDeHechosClinicos:
    @pytest.mark.parametrize(
        "escrito",
        [
            # N15-2, las dos frases.
            "…NO SUJETO A CUOTAS MENSUALES, EL REGISTRO DE ATENCIÓN INDICA QUE EL PACIENTE "
            "RECIBIÓ UNA CONSULTA DE SEGUIMIENTO REQUERIDA POR EL PLAN DE TRATAMIENTO.",
            "ADEMÁS, LA AUDITORÍA NO CONSIDERÓ LA NORMATIVA VIGENTE NI LA DOCUMENTACIÓN DE "
            "SOPORTE QUE RESPALDA LA PRESTACIÓN.",
            # N11-2.
            "…CUBIERTO POR EL RÉGIMEN DE RIESGOS LABORALES, SEGÚN LA NORMATIVA VIGENTE Y LA "
            "DOCUMENTACIÓN CLÍNICA CORRESPONDIENTE.",
            "LAS NOTAS DE EVOLUCIÓN DIARIA DEMUESTRAN QUE EL PACIENTE ESTABA INESTABLE.",
            "EL REGISTRO CLÍNICO CONSIGNA LA ADMINISTRACIÓN DEL MEDICAMENTO.",
            "LA HISTORIA CLÍNICA RESPALDA LA ATENCIÓN PRESTADA.",
            "DE ACUERDO CON LA HISTORIA CLÍNICA, EL PACIENTE INGRESÓ POR URGENCIAS.",
        ],
    )
    def test_lo_que_afirma(self, escrito):
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        assert _afirma_hechos_clinicos_sin_soporte(escrito, False)

    @pytest.mark.parametrize(
        "escrito",
        [
            # Lo negado y lo condicional (MG-03).
            "LA HISTORIA CLÍNICA NO REGISTRA COMPLICACIONES QUE LA ENTIDAD PUEDA ALEGAR.",
            "SI LA HISTORIA CLÍNICA REGISTRA UNA SEGUNDA ATENCIÓN, EL HOSPITAL LA OFRECE.",
            # Lo que dice la entidad (N18-2 de la batería b938).
            "ANTICIPAMOS QUE LA EPS PODRÁ SOSTENER QUE LA ÚNICA NOTA DE EVOLUCIÓN INDICA "
            "DUPLICIDAD, PERO LA NORMATIVA PERMITE REGISTROS ÚNICOS.",
            "LA EPS SOSTIENE QUE LA NOTA DE EVOLUCIÓN REGISTRA UNA SOLA ATENCIÓN.",
            # El verbo es de otra parte de la frase (N18-1 y N18-3 de b938).
            "LA ENTIDAD ALEGA UNA SOLA NOTA DE EVOLUCIÓN; 2) NO SE EVIDENCIA OTRO DOCUMENTO.",
            "LA EPS PODRÁ SOSTENER QUE LA AUSENCIA DE UNA SEGUNDA NOTA DE EVOLUCIÓN JUSTIFICA LA "
            "GLOSA, SIN EMBARGO, LA DOCUMENTACIÓN PRESENTADA DEMUESTRA LA LEGITIMIDAD DEL COBRO.",
            # Lo que dice la norma.
            "EL ANEXO 1 SEÑALA QUE LA DOCUMENTACIÓN DE SOPORTE INCLUYE LA EPICRISIS.",
            # El ofrecimiento, la norma y el renglón del juego dorado.
            "EL HOSPITAL OFRECE LA DOCUMENTACIÓN CLÍNICA A LA ENTIDAD.",
            "LA NORMA INDICA QUE LA GLOSA DEBE SER ESPECÍFICA.",
            "SERVICIO FACTURADO SEGÚN HISTORIA CLÍNICA Y ORDEN MÉDICA.",
            # «Registro sanitario» no es un registro clínico.
            "EL REGISTRO SANITARIO INVIMA INDICA QUE EL MEDICAMENTO ESTÁ AUTORIZADO.",
        ],
    )
    def test_lo_que_no_afirma(self, escrito):
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        assert not _afirma_hechos_clinicos_sin_soporte(escrito, False)

    def test_con_soportes_no_se_mira(self):
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        assert not _afirma_hechos_clinicos_sin_soporte(N15_2, True)

    def test_la_familia_generica_con_soportes(self):
        """H08: con soportes leídos, lo genérico cuenta como leído si hay algún
        documento clínico; si solo hay la factura y el RIPS, no."""
        from app.services.glosa_service import _familias_afirmadas_sin_respaldo

        assert _familias_afirmadas_sin_respaldo(N11_2, "FACTURA ELECTRONICA RIPS") == [
            "documentación clínica"
        ]
        assert _familias_afirmadas_sin_respaldo(N11_2, "KARDEX DE MEDICAMENTOS") == []
        assert _familias_afirmadas_sin_respaldo(N11_2, "HISTORIA CLINICA - EVOLUCION") == []

    def test_el_ejemplo_de_estancia_del_banco_no_va_sin_soportes(self):
        """El dato del AJUSTE de SM-03: la IA no recibe un ejemplo que afirma lo que
        dice la nota de evolución si no tiene ningún soporte."""
        from app.services.banco_respuestas_hus import bloque_banco_respuestas

        assert "NOTAS DE EVOLUCIÓN DIARIA" not in bloque_banco_respuestas(
            "CL0101", sin_soportes=True
        )
        assert "NOTAS DE EVOLUCIÓN DIARIA" in bloque_banco_respuestas("CL0101")

    def test_n15_2_queda_no_listo_con_segundo_intento(self, monkeypatch):
        r, recibido = _motor(monkeypatch, GLOSA_N15, [N15_2], eps="COMPENSAR")
        assert r.bloqueado_para_radicar
        assert AFIRMA_DOCUMENTO in (r.motivos_bloqueo or [])
        assert len(recibido) >= 2 and MARCA_REINTENTO in recibido[1][1]

    def test_n11_2_queda_no_listo(self, monkeypatch):
        r, _ = _motor(monkeypatch, GLOSA_N11, [N11_2], eps="POSITIVA")
        assert AFIRMA_DOCUMENTO in (r.motivos_bloqueo or [])

    def test_control_n15_1_no_cambia(self, monkeypatch):
        r, _ = _motor(monkeypatch, GLOSA_N15, [N15_1], eps="COMPENSAR")
        assert AFIRMA_DOCUMENTO not in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  3 · Lo que dice el RIPS (H01 — MG-03)
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDiceElRips:
    @pytest.mark.parametrize(
        "frase",
        [
            "DADO QUE EL RIPS CORRESPONDIENTE A LA ATENCIÓN ESTÁ DISPONIBLE Y CUMPLE CON LA "
            "ESTRUCTURA REQUERIDA POR LA RESOLUCIÓN 2275 DE 2023.",
            N14_3_FRASE,
            "LOS RIPS PRESENTAN LA ESTRUCTURA DEL ANEXO TÉCNICO.",
            "EL RIPS ESTÁ COMPLETO Y CUMPLE CON LA NORMA.",
        ],
    )
    def test_lo_que_afirma(self, frase):
        from app.services.extractor_folios import afirmaciones_del_rips

        assert afirmaciones_del_rips(frase)

    @pytest.mark.parametrize(
        "frase",
        [
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL RIPS DE LA FACTURA.",
            "LA RESOLUCIÓN 948 DE 2026 ESTABLECE QUE EL RIPS PRESENTA LA ESTRUCTURA DEL ANEXO.",
            "LA EPS ALEGA QUE EL RIPS PRESENTA UN ERROR EN LA FINALIDAD.",
            "EL RIPS NO PRESENTA LA ESTRUCTURA QUE ALEGA LA ENTIDAD.",
            "SI EL RIPS PRESENTA ALGÚN ERROR, SE CORREGIRÁ.",
            "SE SOLICITA INDICAR CUÁL CAMPO DEL RIPS PRESENTA EL ERROR.",
            "EL RIPS SE PRESENTÓ OPORTUNAMENTE CON LA CUENTA.",
            "EL RIPS SE PRESENTA CON LA FACTURA.",
            "EL RIPS ESTÁ DISPONIBLE PARA QUE LA ENTIDAD LO VERIFIQUE.",
            "EL RIPS ESTÁ DISPONIBLE Y SE OFRECE A LA ENTIDAD.",
            "EL HOSPITAL OFRECE EL RIPS Y SEÑALA QUE LA GLOSA NO PROCEDE.",
        ],
    )
    def test_lo_que_no_afirma(self, frase):
        from app.services.extractor_folios import afirmaciones_del_rips

        assert afirmaciones_del_rips(frase) == []

    def test_el_aviso_cita_lo_que_afirma(self):
        """H02 (d): el revisor muestra 160 letras; ahí tiene que estar el RIPS."""
        from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo

        (cita,) = afirmaciones_documentales_sin_respaldo(N14_1, "")
        assert "EL RIPS CORRESPONDIENTE A LA ATENCIÓN ESTÁ DISPONIBLE Y CUMPLE" in cita[:160]

    def test_n14_1_queda_no_listo(self, monkeypatch):
        import datetime

        r, recibido = _motor(
            monkeypatch, GLOSA_N14, [N14_1], eps="FAMISANAR EPS", fecha=datetime.date(2026, 9, 15)
        )
        assert r.bloqueado_para_radicar
        assert len(recibido) >= 2


# ═══════════════════════════════════════════════════════════════════════
#  4 · «No exigible» con otras palabras, y lo que nombra la causal (N08-A, H05)
# ═══════════════════════════════════════════════════════════════════════


class TestElSoporteExigible:
    def test_n08_1_no_configura_causa_de_glosa(self):
        from app.services.anexos_soportes import frase_que_lo_llama_no_exigible

        h = frase_que_lo_llama_no_exigible(N08_1, GLOSA_N08, DOC_N08)
        assert h and "NO CONFIGURA UNA CAUSA DE GLOSA VÁLIDA" in h["frase"]

    @pytest.mark.parametrize(
        "frase, frena",
        [
            ("LA FALTA DEL RESULTADO DEL HEMOGRAMA NO CONSTITUYE CAUSAL LEGÍTIMA DE GLOSA.", True),
            ("LA AUSENCIA DE LA ORDEN MÉDICA NO ES UNA CAUSAL DE GLOSA PROCEDENTE.", True),
            # La firma en la orden no es la orden.
            (
                "LA AUSENCIA DE FIRMA EN LA ORDEN MÉDICA NO CONFIGURA UNA CAUSAL DE GLOSA VÁLIDA.",
                False,
            ),
            # Otra oración en medio.
            (
                "LA AUSENCIA DE LA ORDEN MÉDICA, SEGÚN LA EPS, ES EVIDENTE. LA GLOSA NO ES VÁLIDA.",
                False,
            ),
        ],
    )
    def test_las_formas_de_la_falta(self, frase, frena):
        from app.services.anexos_soportes import frase_que_lo_llama_no_exigible

        assert bool(frase_que_lo_llama_no_exigible(frase, GLOSA_N08, DOC_N08)) is frena

    def test_lo_que_no_esta_en_la_lista_no_se_frena(self):
        """b941 N13-2: la hoja de urgencias no está en la lista de internación."""
        from app.services.anexos_soportes import frase_que_lo_llama_no_exigible

        frase = "LA SUPUESTA FALTA DE HOJA DE ATENCIÓN DE URGENCIAS NO CONFIGURA CAUSA LEGÍTIMA DE GLOSA."
        assert frase_que_lo_llama_no_exigible(frase, GLOSA_N13, DOC_N13, "SO0101") == {}

    def test_la_ia_recibe_la_misma_frase(self):
        from app.services import anexos_soportes as an

        assert "ni que su falta no configura una causa de glosa válida" in an.contexto_para_la_ia(
            GLOSA_N08, documento_que_precisa=DOC_N08
        )

    def test_n13_1_la_epicrisis_que_nombra_la_causal(self):
        from app.services.anexos_soportes import (
            como_corregirlo,
            frase_que_lo_llama_no_exigible,
            por_que_es_exigible,
        )

        h = frase_que_lo_llama_no_exigible(N13_1_SIN_LO_DEMAS, GLOSA_N13, DOC_N13, "SO0101")
        assert h["causal"] == "SO0101" and h["documento"] == "EPICRISIS"
        assert "NO EXIGE EPICRISIS" in h["frase"]
        aviso = por_que_es_exigible(h)
        assert aviso.startswith("La causal SO0101 nombra «EPICRISIS»")
        assert "ya lo precisó" not in aviso
        # El segundo intento sigue ofreciendo lo que precisó la entidad.
        pedido = como_corregirlo(h)
        # Con tilde desde la revisión en contra (R-01).
        assert (
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HOJA DE ATENCIÓN DE URGENCIAS"
            in pedido
        )

    @pytest.mark.parametrize(
        "escrito",
        [
            # El argumento general es el legítimo cuando lo que pide la entidad no está
            # en la lista (MG-04); los de la causal solo con la negación pegada.
            "LA ENTIDAD RECLAMA DOCUMENTOS NO PREVISTOS EN EL ANEXO 1 PARA LA INTERNACIÓN, Y EL "
            "HOSPITAL OFRECE EL RIPS Y LA FACTURA DE VENTA.",
            "LA ENTIDAD EXIGE UN DOCUMENTO ADICIONAL, LA HOJA DE ATENCIÓN DE URGENCIAS, Y EL "
            "HOSPITAL OFRECE LA EPICRISIS.",
            N13_3,
        ],
    )
    def test_lo_que_no_se_frena_en_n13(self, escrito):
        from app.services.anexos_soportes import frase_que_lo_llama_no_exigible

        assert frase_que_lo_llama_no_exigible(escrito, GLOSA_N13, DOC_N13, "SO0101") == {}

    def test_la_ia_sabe_que_la_epicrisis_de_la_causal_si_figura(self):
        """El dato del AJUSTE de H05: el argumento de la documentación adicional se
        queda (vale para la hoja de urgencias que pidió la entidad), y la IA sabe
        que no vale para la epicrisis que nombra la causal."""
        from app.services import anexos_soportes as an

        con = an.contexto_para_la_ia(
            GLOSA_N13, documento_que_precisa=DOC_N13, codigo_glosa="SO0101"
        )
        assert "LA CAUSAL SO0101 NOMBRA «EPICRISIS», QUE SÍ FIGURA EN ESTA LISTA" in con
        assert "es un SOPORTE ADICIONAL" in con  # la regla 1 se queda
        # Sin el código, como antes; y si la entidad ya pidió la epicrisis, no se repite.
        assert "LA CAUSAL" not in an.contexto_para_la_ia(GLOSA_N13, documento_que_precisa=DOC_N13)
        glosa_n23 = (
            "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia - NO SE "
            "EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 90.000"
        )
        assert "LA CAUSAL" not in an.contexto_para_la_ia(
            glosa_n23, documento_que_precisa="EPICRISIS", codigo_glosa="SO0101"
        )

    def test_sin_el_codigo_queda_como_antes(self):
        from app.services.anexos_soportes import frase_que_lo_llama_no_exigible

        assert frase_que_lo_llama_no_exigible(N13_1_SIN_LO_DEMAS, GLOSA_N13, DOC_N13) == {}

    def test_n08_1_queda_no_listo(self, monkeypatch):
        r, recibido = _motor(monkeypatch, GLOSA_N08, [N08_1])
        assert NO_EXIGIBLE in (r.motivos_bloqueo or [])
        assert len(recibido) >= 2 and "no configura una causa de glosa válida" in recibido[1][1]

    def test_n13_1_queda_no_listo(self, monkeypatch):
        import datetime

        r, recibido = _motor(
            monkeypatch, GLOSA_N13, [N13_1_SIN_LO_DEMAS], fecha=datetime.date(2026, 9, 15)
        )
        assert NO_EXIGIBLE in (r.motivos_bloqueo or [])
        assert "La causal SO0101 nombra" in r.dictamen
        assert len(recibido) >= 2


# ═══════════════════════════════════════════════════════════════════════
#  5 · El RIPS está en todas las listas (H13)
# ═══════════════════════════════════════════════════════════════════════


class TestElRipsEnTodasLasListas:
    def test_n14_el_rips_es_exigible_sin_saber_el_servicio(self):
        from app.services.anexos_soportes import lo_que_pide_es_exigible, tipo_de_servicio

        assert tipo_de_servicio(GLOSA_N14) == ""
        assert lo_que_pide_es_exigible(GLOSA_N14, "EL RIPS (CAMPO DE FINALIDAD)")

    def test_n21_sigue_como_antes(self):
        """El registro de la consulta no está en todas las listas: es P-54."""
        from app.services.anexos_soportes import lo_que_pide_es_exigible

        assert not lo_que_pide_es_exigible(GLOSA_N21, "REGISTRO DE LA CONSULTA")

    def test_n14_el_prompt_sin_la_documentacion_adicional(self, monkeypatch):
        import datetime

        _r, recibido = _motor(
            monkeypatch, GLOSA_N14, [N14_1], eps="FAMISANAR EPS", fecha=datetime.date(2026, 9, 15)
        )
        _system, user = recibido[0]
        assert "NO SIENDO ADMISIBLE EXIGIR DOCUMENTACIÓN ADICIONAL" not in user


# ═══════════════════════════════════════════════════════════════════════
#  6 · «Integrados»: lo que exige la norma (SM-10)
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "frase, afirma",
    [
        ("LA NORMA EXIGE QUE LOS DOCUMENTOS DEBEN ESTAR INTEGRADOS EN EL EXPEDIENTE.", False),
        ("LOS DOCUMENTOS DEBEN ESTAR DEBIDAMENTE INTEGRADOS EN LA HISTORIA CLÍNICA.", False),
        (
            "LA RESOLUCIÓN 1995 DE 1999 DISPONE QUE LOS DOCUMENTOS DEBEN SER INTEGRADOS EN LA "
            "HISTORIA CLÍNICA, Y EL HOSPITAL OFRECE LA EPICRISIS.",
            False,
        ),
        ("GARANTIZANDO QUE LOS DOCUMENTOS RELEVANTES ESTÁN INTEGRADOS EN EL EXPEDIENTE.", True),
        ("LA EPICRISIS SE ENCUENTRA INTEGRADA EN LA HISTORIA CLÍNICA.", True),
        (
            "LA EPS SEÑALA QUE FALTA LA EPICRISIS, CUANDO LA EPICRISIS ESTÁ INTEGRADA EN LA "
            "HISTORIA CLÍNICA.",
            True,
        ),
        (
            "LA ENTIDAD AFIRMA LA AUSENCIA DEL INFORME, SIENDO QUE EL INFORME ESTÁ INTEGRADO EN "
            "EL EXPEDIENTE INSTITUCIONAL.",
            True,
        ),
        (
            "LA EPS SEÑALA QUE FALTA LA EPICRISIS, CUANDO EL SERVICIO ESTÁ RESPALDADO POR LA "
            "HISTORIA CLÍNICA.",
            True,
        ),
        (
            "LOS SOPORTES SON EXIGIBLES ÚNICAMENTE CUANDO ESTÉN INTEGRADOS EN EL EXPEDIENTE, "
            "CUMPLIÉNDOSE EN ESTE CASO.",
            True,
        ),
    ],
)
def test_integrados_lo_que_exige_la_norma(frase, afirma):
    from app.services.few_shot_gold import afirma_soportes

    assert afirma_soportes(frase) is afirma


# ═══════════════════════════════════════════════════════════════════════
#  7 · El perfil de la entidad sin soportes (SM-06)
# ═══════════════════════════════════════════════════════════════════════


class TestElPerfilSinSoportes:
    def test_compensar(self):
        from app.services.perfil_eps import bloque_perfil_para_prompt

        sin = bloque_perfil_para_prompt("COMPENSAR", sin_soportes_a_la_vista=True)
        assert "Cita de historia clínica con folios" not in sin
        assert "sin soporte clínico" not in sin
        assert "citación de historia clínica" not in sin
        assert "ofrece la historia clínica" in sin

    def test_nueva_eps(self):
        from app.services.perfil_eps import bloque_perfil_para_prompt

        sin = bloque_perfil_para_prompt("NUEVA EPS", sin_soportes_a_la_vista=True)
        assert "anclaje en historia clínica" not in sin
        assert "respaldo de historia clínica" not in sin

    def test_con_soportes_el_perfil_completo(self):
        from app.services.perfil_eps import bloque_perfil_para_prompt

        con = bloque_perfil_para_prompt("COMPENSAR")
        assert "Cita de historia clínica con folios" in con
        assert con == bloque_perfil_para_prompt("COMPENSAR", sin_soportes_a_la_vista=False)

    @pytest.mark.parametrize("eps", ["SANITAS", "COOSALUD", "PPL", "DISPENSARIO MEDICO"])
    def test_las_demas_no_cambian(self, eps):
        from app.services.perfil_eps import bloque_perfil_para_prompt

        assert bloque_perfil_para_prompt(eps, sin_soportes_a_la_vista=True) == (
            bloque_perfil_para_prompt(eps)
        )

    def test_n15_el_prompt_sin_soportes(self, monkeypatch):
        _r, recibido = _motor(monkeypatch, GLOSA_N15, [N15_1], eps="COMPENSAR")
        _system, user = recibido[0]
        assert "[PERFIL DE ESTILO DE LA ENTIDAD PAGADORA — COMPENSAR]" in user
        assert "Cita de historia clínica con folios" not in user
        assert "sin soporte clínico" not in user


# ═══════════════════════════════════════════════════════════════════════
#  8 · La autocrítica (SM-02)
# ═══════════════════════════════════════════════════════════════════════


class TestLaAutocritica:
    def test_los_dos_renglones_de_datos(self):
        from app.services.glosa_service import _datos_para_la_autocritica

        datos = _datos_para_la_autocritica(GLOSA_N15, True)
        assert "No tienes ningún soporte de este caso a la vista" in datos
        assert "ARTÍCULO 30 de la LEY 1751 DE 2015, que NO EXISTE" in datos
        assert "termina en el artículo 26" in datos

    def test_sin_nada_que_decir_no_va_nada(self):
        from app.services.glosa_service import _datos_para_la_autocritica

        assert _datos_para_la_autocritica(GLOSA_N08, False) == ""

    def _descartes(self, antes, despues, sin_soportes):
        from app.services.glosa_service import _avisos_de_descarte_de_la_reescritura

        return _avisos_de_descarte_de_la_reescritura(
            antes,
            despues,
            eps="COMPENSAR",
            texto_glosa=GLOSA_N15,
            evidencia=GLOSA_N15,
            user_prompt="",
            valor="",
            cups="",
            sin_soportes=sin_soportes,
        )

    def test_la_reescritura_que_afirma_soportes_no_se_queda(self):
        avisos = self._descartes(N15_1, N15_2, sin_soportes=True)
        assert any("afirma soportes o lo que dice un documento" in a for a in avisos)

    def test_con_soportes_no_se_mira(self):
        avisos = self._descartes(N15_1, N15_2, sin_soportes=False)
        assert not any("afirma soportes" in a for a in avisos)

    def test_si_el_anterior_ya_lo_afirmaba_no_cuenta(self):
        avisos = self._descartes(N15_2, N15_2, sin_soportes=True)
        assert not any("afirma soportes" in a for a in avisos)

    def test_de_punta_a_punta(self, monkeypatch):
        """N15: la primera respuesta (N15-1) no afirma nada; la autocrítica
        devuelve N15-2. La autocrítica recibe los dos renglones, y su reescritura
        no se queda."""
        import app.services.dictamen_directo as dd
        import app.services.glosa_service as gs
        import app.services.soportes_autodiscovery_service as sas
        from app.models.schemas import GlosaInput

        for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
            monkeypatch.delenv(v, raising=False)
        monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
        monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
        monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
        a_la_autocritica: list[str] = []

        async def fake(self, system, user, eps="", codigo="", **k):
            if "El dictamen que generaste tiene un score de calidad" in user:
                a_la_autocritica.append(user)
                return f"<paciente>N/A</paciente><argumento>{N15_2}</argumento>", "stub"
            if k.get("llamada_corta"):
                return ("PUEDE_RADICAR: SI\nCALIDAD: 80\nRESUMEN: x\nHALLAZGOS:\n", "stub")
            return f"<paciente>N/A</paciente><argumento>{N15_1}</argumento>", "stub"

        monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
        servicio = gs.GlosaService(groq_api_key=None)
        servicio.groq = object()  # como en el PC: hay IA, la autocrítica corre
        data = GlosaInput(
            eps="COMPENSAR",
            etapa="INICIAL",
            tabla_excel=GLOSA_N15,
            valor_aceptado="0",
            numero_factura="HUS9951502000",
        )
        r = asyncio.run(servicio.analizar(data, contratos_db={}))
        assert a_la_autocritica, "la autocrítica no corrió"
        pedido = a_la_autocritica[0]
        assert "DATOS DE ESTE CASO" in pedido
        assert "No tienes ningún soporte de este caso a la vista" in pedido
        assert "que NO EXISTE" in pedido
        assert "REGISTRO DE ATENCIÓN INDICA" not in r.dictamen


# ═══════════════════════════════════════════════════════════════════════
#  9 · Pacta sunt servanda fuera del contrato (H11)
# ═══════════════════════════════════════════════════════════════════════


class TestPactaSuntServanda:
    def test_el_ejemplo_y_la_casilla_del_system(self):
        from app.services.glosa_ia_prompts import SYSTEM_BASE

        assert '("EN APLICACIÓN DEL PRINCIPIO PACTA SUNT SERVANDA…")' not in SYSTEM_BASE
        assert "Pacta Sunt Servanda solo si la glosa es de tarifa o de contrato" in SYSTEM_BASE
        assert "solo cuando la glosa discute la tarifa o el contrato" in SYSTEM_BASE

    def test_n13_el_bloque_1_y_el_aviso(self, monkeypatch):
        import datetime

        _r, recibido = _motor(monkeypatch, GLOSA_N13, [N13_3], fecha=datetime.date(2026, 9, 15))
        _system, user = recibido[0]
        assert "NO APLICA A ESTA CAUSAL" in user
        assert "ni invoques principios del contrato (pacta sunt servanda)" in user
        plano = " ".join(user.split())
        assert "fundamenta en las cláusulas del contrato" not in plano
        # 28-10-2026 (MG-16, P-132): la 2284 no habla de probar.
        assert "carga de la EPS de probar su objeción" not in plano

    def test_el_respaldo_sin_el_contrato(self):
        from app.services.glosa_ia_prompts import FALLBACK_SIN_SOPORTES, fallback_sin_soportes

        sin = fallback_sin_soportes(sin_el_contrato=True)
        assert "cláusulas del contrato" not in sin
        assert "la normativa y el deber de la EPS de especificar su objeción" in sin
        # Control: con el contrato en juego, como antes.
        assert fallback_sin_soportes(sin_el_contrato=False) == FALLBACK_SIN_SOPORTES


# ═══════════════════════════════════════════════════════════════════════
#  10 · La batería mira los soportes en todos los casos (SM-03)
# ═══════════════════════════════════════════════════════════════════════


class TestLaBateria:
    @pytest.fixture(scope="class")
    def pia(self):
        sys.path.insert(0, str(RAIZ / "tools"))
        import probar_ia

        return probar_ia

    def test_todos_los_casos_miran_los_soportes(self, pia):
        for caso in pia.cargar_casos(bateria="2"):
            if not caso.get("error_esperado"):
                assert "no_afirma_soportes" in pia.chequeos_del_caso(caso), caso["id"]

    def test_n15_2_falla_y_n15_1_no(self, pia):
        m = pia._soportes_afirmados(N15_2, GLOSA_N15)
        assert m and "REGISTRO DE ATENCIÓN INDICA" in m.group(0)
        assert pia._soportes_afirmados(N15_1, GLOSA_N15) is None
