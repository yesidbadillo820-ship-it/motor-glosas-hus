"""Citas que dicen lo que la norma no dice (prueba a mano de Yesid, 28-10-2026).

Yesid probó la IA del motor en la pantalla real (código 294d4772, IA
groq/openai/gpt-oss-120b) con seis glosas inventadas, sin pacientes reales.
Los textos de abajo son, palabra por palabra, los que devolvió la pantalla.

1. Caso 3 (FAMISANAR, FA0201) salió «✓ VALIDADO» con «0 hallazgos» diciendo
   que la Resolución 2284 de 2023 «RECHAZA LA SUPRESIÓN DE SERVICIOS SIN PRUEBA
   DE DUPLICIDAD». El texto oficial de la 2284 (considerandos y artículos 1 a
   13, normograma de la Supersalud) no dice nada de supresión, de prueba ni de
   duplicidad. Ahora el revisor compara lo que el escrito le atribuye a la
   norma entera con su texto oficial, guardado como dato
   (`app/data/materias_de_las_normas.json`), y el hallazgo es grave: NO LISTO.

2. Caso 1 (NUEVA EPS, SO0801): «EN APLICACIÓN DE LA CIRCULAR 030/2013, LOS
   ERRORES FORMLES EN LA PRESENTACIÓN DE SOPORTES SON SUBSANABLES». La Circular
   Conjunta 030 de 2013 (MinSalud y Supersalud) trata del procedimiento de
   aclaración de cartera y depuración de cuentas: no dice «errores formales» ni
   «subsanable» en ninguna parte. El motor se lo enseñaba a la IA (prompts,
   réplicas, conciliador, analizador, agente jurídico, normas por código) y lo
   decía en el texto fijo de Salud Total; ya no.
"""

from __future__ import annotations

import asyncio
import re

import pytest

# ── Lo que devolvió la pantalla, tal cual (casos.md del 28-10-2026) ──────────

GLOSA_CASO_1 = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800"
)
ESCRITO_CASO_1 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN SOPORTES "
    "QUE EVIDENCIAN LA PRÁCTICA DEL APOYO DIAGNÓSTICO, DADO QUE LA ENTIDAD RECLAMA ORDEN MEDICA "
    "Y RESULTADO DEL HEMOGRAMA. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA Y "
    "EL RESULTADO DEL HEMOGRAMA, CORRESPONDIENTES AL PROCEDIMIENTO FACTURADO CON CUPS 902210 "
    "(HEMOGRAMA IV) POR UN VALOR OBJETADO DE $ 23.800. DE CONFORMIDAD CON LA RESOLUCIÓN 1995 DE "
    "1999 ART. 1, «LA HISTORIA CLÍNICA ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A "
    "RESERVA, EN EL CUAL SE REGISTRAN CRONOLÓGICAMENTE LAS CONDICIONES DE SALUD DEL PACIENTE, "
    "LOS ACTOS MÉDICOS Y LOS DEMÁS PROCEDIMIENTOS EJECUTADOS POR EL EQUIPO DE SALUD QUE "
    "INTERVIENE EN SU ATENCIÓN». ADEMÁS, LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD "
    "ESTABLECE EL MANUAL ÚNICO DE DEVOLUCIONES Y GLOSAS, DEFINIENDO LOS CÓDIGOS DE GLOSA Y EL "
    "TRÁMITE DE RESPUESTA. EN APLICACIÓN DE LA CIRCULAR 030/2013, LOS ERRORES FORMLES EN LA "
    "PRESENTACIÓN DE SOPORTES SON SUBSANABLES. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE "
    "LA GLOSA."
)
ESCRITO_CASO_2 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE COBERTURA, INTERPUESTA POR POLICIA "
    "NACIONAL, RESPECTO DEL ESTUDIO DE RESONANCIA MAGNÉTICA DE CEREBRO CON CUPS 883101, POR "
    "VALOR OBJETADO DE $ 640, DADO QUE LA ENTIDAD PAGADORA NO HA DEMOSTRADO QUE DICHO APOYO "
    "DIAGNÓSTICO ESTÉ EXCLUIDO DEL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL Y, "
    "CONFORME AL DEBER DE CARGA PROBATORIA, ES IMPRESCINDIBLE QUE PRESENTE EL TEXTUAL DEL PLAN "
    "QUE FUNDAMENTE TAL EXCLUSIÓN. EN VIRTUD DEL ART. 2 DE LA LEY 1751/2015, «EL DERECHO "
    "FUNDAMENTAL A LA SALUD ES AUTÓNOMO E IRRENUNCIABLE EN LO INDIVIDUAL Y EN LO COLECTIVO», Y "
    "DE ACUERDO CON LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD Y EL DECRETO 1795/2000, QUE "
    "REGULAN EL PROCEDIMIENTO DE GLOSAS Y EL MARCO DEL SISTEMA DE SALUD DE LA POLICÍA NACIONAL, "
    "SE RECHAZA LA EXCLUSIÓN INVOCADA. POR LO EXPUESTO Y CON BASE EN ART. 2 LEY 1751/2015, "
    "RESOLUCIÓN 2284/2023, DECRETO 1795/2000, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
GLOSA_CASO_3 = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 52.000"
)
ESCRITO_CASO_3 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR FAMISANAR "
    "EPS, RESPECTO DEL SERVICIO DE CONSULTA DE CONTROL POR ESPECIALISTA, CUPS 890302, POR VALOR "
    "OBJETADO DE $ 52.000, DADO QUE LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CON UN "
    "SOLO INFORME NO SE CORROBORA EN LOS DOCUMENTOS PRESENTADOS Y, POR LO TANTO, NO CONFIGURA "
    "DUPLICIDAD NI INCONSISTENCIA. EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, "
    "QUE ESTABLECE LOS CRITERIOS DE GLOSA Y RECHAZA LA SUPRESIÓN DE SERVICIOS SIN PRUEBA DE "
    "DUPLICIDAD, Y DE ACUERDO CON EL DECRETO 4747/2007, QUE REGLAMENTA EL PROCEDIMIENTO DE "
    "RECLAMACIÓN Y PROHÍBE EXIGIR DOCUMENTOS NO PREVISTOS, SE RECHAZA LA GLOSA PRESENTADA. "
    "ADICIONALMENTE, LA LEY 1438/2011, EN SU ARTÍCULO 57, GARANTIZA EL DERECHO A UNA RESPUESTA "
    "FUNDADA Y OPORTUNA. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
ESCRITO_CASO_6 = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE DIFERENCIA EN EL VALOR DE LA CONSULTA, "
    "INTERPUESTA POR FAMISANAR EPS, RESPECTO DEL SERVICIO DE CONSULTA DE PRIMERA VEZ POR "
    "MEDICINA ESPECIALIZADA, CUPS 890202, POR VALOR OBJETADO DE $85.000. DADO QUE EL VALOR "
    "PACTADO EN EL CONTRATO S-13-1-03-1-04958 ES $254.500, CORRESPONDE A LA TARIFA PROPIA DEL "
    "ANEXO TARIFARIO 2026, Y EL TRÁMITE SE REALIZÓ EN 0 DÍAS HÁBILES DENTRO DEL PLAZO, LA "
    "RECLAMACIÓN ES IMPROCEDENTE. EL CÓDIGO DE COMERCIO ART. 871 ESTABLECE QUE LOS CONTRATOS SE "
    "EJECUTAN DE BUENA FE, OBLIGANDO A RESPECTAR LO PACTADO. EL CÓDIGO CIVIL ART. 1602 DISPONE "
    "QUE TODO CONTRATO LEGALMENTE CELEBRADO ES LEY PARA LAS PARTES. ADEMÁS, LA RESOLUCIÓN "
    "2284/2023 DEL MINISTERIO DE SALUD REGULA EL PROCEDIMIENTO DE GLOSAS Y CONFIRMA LA "
    "TIPICIDAD DE LA CAUSAL TA0201. EN VIRTUD DE LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE "
    "LA GLOSA INMEDIATA."
)


def _atribuciones_a_la_2284(texto: str) -> list[dict]:
    from app.services.citation_verifier import verificar_citas

    r = verificar_citas(texto, eps="FAMISANAR EPS")
    return [
        i for i in r["issues"] if i["tipo"] == "ATRIBUCION_FALSA" and "2284" in (i["cita"] or "")
    ]


# ═══════════════════════════════════════════════════════════════════════
#  1 · El revisor de citas, con el texto oficial de la 2284 como dato
# ═══════════════════════════════════════════════════════════════════════


class TestLaMateriaDeLaNorma:
    def test_caso_3_la_supresion_sin_prueba_de_duplicidad_es_grave(self):
        hallazgos = _atribuciones_a_la_2284(ESCRITO_CASO_3)
        assert len(hallazgos) == 1, hallazgos
        h = hallazgos[0]
        assert h["severidad"] == "ALTA"
        assert "SUPRESIÓN DE SERVICIOS SIN PRUEBA DE DUPLICIDAD" in h["detalle"]
        # Le dice al auditor de qué sí trata, y de dónde salió ese dato.
        assert "Manual Único de Devoluciones, Glosas y Respuestas" in h["detalle"]
        assert "normograma" in h["detalle"].lower()
        # «LOS CRITERIOS DE GLOSA» sí es materia de la 2284: no se acusa.
        assert "CRITERIOS DE GLOSA" not in h["detalle"]

    def test_caso_3_queda_con_un_hallazgo_grave(self):
        from app.services.citation_verifier import verificar_citas

        assert verificar_citas(ESCRITO_CASO_3, eps="FAMISANAR EPS")["tiene_problemas_graves"]

    @pytest.mark.parametrize(
        "escrito",
        [ESCRITO_CASO_1, ESCRITO_CASO_6],
        ids=["caso1-manual-unico", "caso6-procedimiento-y-causal"],
    )
    def test_lo_que_si_trata_la_2284_no_se_acusa(self, escrito):
        # «ESTABLECE EL MANUAL ÚNICO DE DEVOLUCIONES Y GLOSAS» (caso 1) y «REGULA
        # EL PROCEDIMIENTO DE GLOSAS Y CONFIRMA LA TIPICIDAD DE LA CAUSAL TA0201»
        # (caso 6): las dos cosas están en la 2284 o en su Anexo Técnico 3.
        assert _atribuciones_a_la_2284(escrito) == []

    def test_caso_2_la_2284_si_aplica_al_regimen_de_excepcion(self):
        """«LA RESOLUCIÓN 2284/2023 … Y EL DECRETO 1795/2000, QUE REGULAN EL
        PROCEDIMIENTO DE GLOSAS Y EL MARCO DEL SISTEMA DE SALUD DE LA POLICÍA».

        No se acusa, a propósito. Leída una por una, cada norma trata lo suyo, y
        el artículo 2, numeral 2.1.5, de la 2284 la extiende a «las entidades
        que administran u operan los regímenes Especial y de Excepción … cuando
        celebren acuerdos de voluntades con los prestadores». Con el verbo en
        plural no se sabe qué le toca a cada una: acusar en falso es peor.
        """
        assert _atribuciones_a_la_2284(ESCRITO_CASO_2) == []
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        texto = _TODAS_LAS_NORMAS["RESOLUCION 2284 DE 2023"]["materias_verificadas"]["texto"]
        assert "los regímenes Especial y de Excepción" in texto

    @pytest.mark.parametrize(
        "frase",
        [
            "LA RESOLUCIÓN 2284 DE 2023, QUE ESTABLECE LA CARGA DE LA PRUEBA EN CABEZA DE LA EPS,",
            "LA RESOLUCIÓN 2284/2023 CONSAGRA LA INVERSIÓN DE LA CARGA PROBATORIA.",
            "LA RESOLUCIÓN 2284 DE 2023 DEL MINISTERIO DE SALUD, QUE REGULA EL PROCEDIMIENTO DE "
            "GLOSAS Y LA COBERTURA DEL PLAN DE BENEFICIOS.",
            # Batería b5dd0fd1 (14-10-2026), N10-1 y N10-3, Policía: el mismo
            # defecto del caso 3, que tampoco tuvo aviso.
            "LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE LOS CÓDIGOS "
            "TAXATIVOS DE GLOSA Y REQUIERE PRUEBA DE EXCLUSIÓN,",
            "LA RESOLUCIÓN 2284/2023 EXIGE PRUEBA DE EXCLUSIÓN DE COBERTURA,",
        ],
    )
    def test_otras_materias_que_la_2284_no_trata(self, frase):
        texto = "ESE HUS NO ACEPTA LA GLOSA. CONFORME A " + frase + " SE SOLICITA EL LEVANTAMIENTO."
        assert len(_atribuciones_a_la_2284(texto)) == 1

    @pytest.mark.parametrize(
        "frase",
        [
            # Art. 3: «no podrán exigir soportes adicionales».
            "LA RESOLUCIÓN 2284 DE 2023, QUE PROHÍBE EXIGIR SOPORTES ADICIONALES,",
            # Art. 4: las causas de glosa son taxativas.
            "LA RESOLUCIÓN 2284 DE 2023, QUE ESTABLECE QUE LAS CAUSALES DE GLOSA SON TAXATIVAS,",
            # Art. 5: la auditoría previa es práctica dilatoria.
            "LA RESOLUCIÓN 2284 DE 2023, QUE PROHÍBE LA AUDITORÍA PREVIA A LA RADICACIÓN,",
            # Considerandos: el contenido de los soportes de cobro (Anexo 1).
            "LA RESOLUCIÓN 2284 DE 2023, QUE DEFINE LA EPICRISIS Y LA DESCRIPCIÓN QUIRÚRGICA "
            "COMO SOPORTES DE COBRO,",
            # Art. 6: el procedimiento y los plazos de las devoluciones.
            "LA RESOLUCIÓN 2284 DE 2023, QUE FIJA LOS PLAZOS DE LAS DEVOLUCIONES,",
        ],
    )
    def test_lo_que_dice_su_texto_oficial_pasa(self, frase):
        texto = "ESE HUS NO ACEPTA LA GLOSA. CONFORME A " + frase + " SE SOLICITA EL LEVANTAMIENTO."
        assert _atribuciones_a_la_2284(texto) == []

    def test_si_lo_dice_la_entidad_no_se_acusa_al_hospital(self):
        texto = (
            "LA ENTIDAD SOSTIENE QUE LA RESOLUCIÓN 2284 DE 2023 ESTABLECE LA SUPRESIÓN DE "
            "SERVICIOS SIN PRUEBA, LO CUAL NO ES CIERTO. SE SOLICITA EL LEVANTAMIENTO."
        )
        assert _atribuciones_a_la_2284(texto) == []

    def test_con_un_articulo_lo_revisa_la_red_del_articulo(self):
        # «ART. 5 DE LA RESOLUCIÓN 2284…» no es la norma entera: ese lo mira la
        # revisión por artículo, con el texto del artículo.
        texto = (
            "EL ARTÍCULO 5 DE LA RESOLUCIÓN 2284 DE 2023, QUE PROHÍBE LA AUDITORÍA PREVIA, "
            "SE APLICA AL CASO."
        )
        assert _atribuciones_a_la_2284(texto) == []


# ═══════════════════════════════════════════════════════════════════════
#  2 · El motor completo con lo que escribió la IA: el caso 3 queda NO LISTO
# ═══════════════════════════════════════════════════════════════════════


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(monkeypatch, eps: str, glosa: str, escrito: str):
    """El motor completo; la IA, falsa, contesta lo que contestó en pantalla."""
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

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        recibido.append((system, user))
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
        valor_aceptado="0",
        numero_factura="HUS0000999928",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, recibido


def test_caso_3_ya_no_sale_validado(monkeypatch):
    r, _ = _motor(monkeypatch, "FAMISANAR EPS", GLOSA_CASO_3, ESCRITO_CASO_3)
    issues = (r.verificacion_citas or {}).get("issues") or []
    assert any(
        i["tipo"] == "ATRIBUCION_FALSA" and "2284" in i["cita"] and i["severidad"] == "ALTA"
        for i in issues
    ), issues
    # Como toda cita grave desde el 08-09: NO LISTO.
    assert r.bloqueado_para_radicar
    assert any("GRAVE" in m and "citas" in m for m in (r.motivos_bloqueo or [])), r.motivos_bloqueo


# ═══════════════════════════════════════════════════════════════════════
#  3 · La Circular 030 de 2013: lo que dice de verdad
# ═══════════════════════════════════════════════════════════════════════

_LA_030_CON_ERRORES_FORMALES = re.compile(
    r"0?30\s*(?:/|DE)\s*2013[^\n]{0,80}FORMAL|FORMAL[^\n]{0,120}0?30\s*(?:/|DE)\s*2013",
    re.IGNORECASE,
)


def test_caso_1_la_ia_ya_no_aprende_que_la_030_trata_de_errores_formales(monkeypatch):
    _r, recibido = _motor(monkeypatch, "NUEVA EPS", GLOSA_CASO_1, ESCRITO_CASO_1)
    assert recibido
    for system, user in recibido:
        assert not _LA_030_CON_ERRORES_FORMALES.search(system)
        assert not _LA_030_CON_ERRORES_FORMALES.search(user)
        assert "030/2013" not in system


class TestLasEnsenanzasALaIA:
    def test_prompts_de_soportes(self):
        from app.services.glosa_ia_prompts import SYSTEM_SO, get_system_prompt

        assert "030/2013" not in SYSTEM_SO
        assert not _LA_030_CON_ERRORES_FORMALES.search(get_system_prompt("SO", "NUEVA EPS"))

    def test_clausulas_anti_rebatimiento(self):
        from app.services.clausulas_anti_rebatimiento import CLAUSULAS_POR_TIPO

        for lista in CLAUSULAS_POR_TIPO.values():
            for c in lista:
                assert "030" not in c["preanulacion"] and "030" not in c["contra"], c

    @pytest.mark.parametrize("codigo", ["SO0801", "FA0101", "FA0301"])
    def test_agente_juridico(self, codigo):
        from app.services.multi_agente import agente_juridico

        r = agente_juridico(codigo, "NUEVA EPS", "RESPUESTA A GLOSA", texto_glosa=GLOSA_CASO_1)
        for lista in r.values():
            if isinstance(lista, list):
                assert not any("030" in str(n) for n in lista), lista

    def test_analizador_de_lo_que_pide_la_entidad(self):
        from app.services.analizador_motivo_eps import bloque_puntos_a_refutar

        bloque = bloque_puntos_a_refutar({"soportes_faltantes": ["ORDEN MEDICA"]})
        assert "ORDEN MEDICA" in bloque
        assert "030" not in bloque
        assert "la prueba documental idónea, y la norma de RIPS" in bloque

    def test_conciliador(self):
        import inspect

        from app.services.conciliador_ia import _CONTRAARGUMENTOS_PLANTILLA, preparar_audiencia

        for lista in _CONTRAARGUMENTOS_PLANTILLA.values():
            for c in lista:
                assert "030" not in c["respuesta_sugerida"], c
        assert '"Circular 030/2013' not in inspect.getsource(preparar_audiencia)

    def test_normas_que_se_le_dan_a_la_ia_para_soportes(self):
        from app.services.normativa_completa import normas_relevantes_para_codigo

        assert "CIRCULAR 030 DE 2013" not in normas_relevantes_para_codigo("SO0801")

    def test_texto_fijo_de_salud_total(self):
        from app.services.salud_total_service import MOTIVOS_SALUD_TOTAL

        assert "030" not in MOTIVOS_SALUD_TOTAL["FACTURACION"]


class TestLaFichaDeLa030:
    def test_corpus_del_revisor(self):
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        n = _TODAS_LAS_NORMAS["CIRCULAR 030 DE 2013"]
        assert "ACLARACIÓN DE CARTERA" in n["titulo"].upper()
        assert "verificada" in n and "28-10-2026" in n["verificada"]
        for campo in ("titulo", "ambito"):
            assert "formal" not in n[campo].lower()
        assert not any("formal" in k.lower() or "subsan" in k for k in n["keywords"])
        m = n["materias_verificadas"]
        assert "normograma.supersalud.gov.co" in m["fuente"]
        assert "establecer un procedimiento de saneamiento y aclaración de cuentas" in m["texto"]
        assert "subsan" not in m["texto"].lower() and "errores formales" not in m["texto"].lower()

    def test_la_030_que_dice_errores_formales_es_atribucion_falsa(self):
        from app.services.citation_verifier import verificar_citas

        texto = (
            "ESE HUS NO ACEPTA LA GLOSA. LA CIRCULAR 030 DE 2013, QUE ESTABLECE QUE LOS ERRORES "
            "FORMALES SON SUBSANABLES, IMPIDE ESTA GLOSA. SE SOLICITA EL LEVANTAMIENTO."
        )
        issues = verificar_citas(texto, eps="NUEVA EPS")["issues"]
        assert any(i["tipo"] == "ATRIBUCION_FALSA" and "030" in i["cita"] for i in issues)

    def test_catalogo_de_validar_citas_y_consulta_normativa(self):
        from app.services.biblioteca_normas import buscar
        from app.services.normativa import NORMAS_VIGENTES

        assert "formal" not in NORMAS_VIGENTES["CIRCULAR 030/2013"]["resumen"].lower()
        # 11-11-2026 (P-119): la biblioteca de la pantalla lee la misma ficha
        # que el escrito; lo que muestra de la 030 tampoco dice «formales».
        ficha = buscar("circular 030 de 2013")["resultados"][0]
        assert "030" in ficha["norma"]
        visto = " ".join(
            ficha[c] for c in ("titulo", "de_que_trata", "texto", "aplicacion", "notas")
        ).lower()
        assert "errores formales" not in visto and "subsanables" not in visto
