"""El soporte que la norma SÍ exige no se llama «no exigible» (batería 9c39ebc3, 13-10-2026).

Decisión de Yesid del 13-10-2026 (respuesta 3): «Quitar el empuje y frenar».

Lo que mostró la batería: en las glosas de soportes, la entidad pedía un
documento que el Anexo 1 de la Resolución 1885 de 2024 sí trae en la lista del
servicio, y el escrito le contestaba que no era exigible. Los tres salieron LISTO:

- N08-3 (hemograma, apoyo diagnóstico): «NO SIENDO IMPERATIVO PRESENTAR ORDEN
  MÉDICA NI RESULTADO DE HEMOGRAMA EN AUSENCIA DE REQUISITO EXPRESO». La lista de
  apoyo diagnóstico trae «Copia de la orden o prescripción facultativa» (2) y
  «Copia de los resultados o interpretación…» (3).
- N08-2: «EL RIPS Y LA FACTURA ELECTRÓNICA CONSTITUYEN LOS DOCUMENTOS EXIGIBLES».
- N23-3 (internación): «LA ENTIDAD RECLAMA DOCUMENTOS NO ESPECIFICADOS EN EL
  MANUAL ÚNICO DE GLOSAS», sobre la epicrisis, que la lista de internación trae
  (3. «Copia de la epicrisis»).

No fue solo la IA. El motor le daba esa lista en el prompt y, en el mismo
prompt, para TODA glosa SO, el argumento «LOS SOPORTES EXIGIBLES A LA IPS SON
TAXATIVAMENTE LOS SEÑALADOS… NO SIENDO ADMISIBLE EXIGIR DOCUMENTACIÓN ADICIONAL
NO PREVISTA NORMATIVAMENTE».

Lo que se espera:
1. El empuje: ese argumento sale solo si lo que pide la entidad NO está en la
   lista del anexo de ese servicio (la misma que ve la IA). Si no se sabe qué
   pide, o el servicio, queda como antes. N13 (la «HOJA DE ATENCIÓN DE
   URGENCIAS», que la lista de internación no trae) lo conserva.
2. El freno: si el escrito llama «no exigible», «adicional», «no previsto» o
   «no imperativo» a un documento de esa lista, segundo intento y, si insiste,
   NO LISTO, diciendo qué documento y que el anexo sí lo exige.

Las glosas son las de la batería, inventadas, sin pacientes reales.
"""

from __future__ import annotations

import asyncio

import pytest

from app.services import anexos_soportes as an

GLOSA_N08 = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800"
)
DOC_N08 = "ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA"
GLOSA_N13 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia u observación "
    "de urgencias - SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA RESOLUCION 3047 DE 2008: "
    "NO SE APORTA HOJA DE ATENCION DE URGENCIAS - CUPS 129A02 - INTERNACION GENERAL - Valor "
    "objetado: $ 286.000"
)
DOC_N13 = "HOJA DE ATENCION DE URGENCIAS"
GLOSA_N23 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia - NO SE "
    "EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 90.000 - "
    "SO0101 NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA $90000"
)
DOC_N23 = "EPICRISIS DE LA ESTANCIA"
GLOSA_N21 = (
    "SO0201 - Ausencia o inconsistencia en soportes que evidencian la realización de la "
    "consulta - NO SE ADJUNTA REGISTRO DE LA CONSULTA - CUPS 890202 - CONSULTA DE PRIMERA VEZ "
    "POR ESPECIALISTA - Valor objetado: $ 66.000"
)
GLOSA_MICROGUIA = (
    "SO4201 - Existe ausencia total, parcial o inconsistencia de la lista de precios - CUPS "
    "FMQ6276 - MICROGUIA CON PUNTA 0,10 - Valor objetado: $ 6.390.700 - SE OBJETA MATERIAL DE "
    "PROCEDIMIENTO NO SE EVIDENCIA FRA DE COMPRA Y COTIZACION AVALADA POR SANIDAD MILITAR PARA "
    "SU RESPECTIVO COBRO."
)

# Los escritos reales de la batería (las frases que importan, tal cual).
N08_3_REAL = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN SOPORTES "
    "QUE EVIDENCIAN LA PRÁCTICA DEL APOYO DIAGNÓSTICO, DADO QUE SE RECLAMA LA NO ADJUNCIÓN DE "
    "ORDEN MÉDICA Y DE RESULTADO DEL HEMOGRAMA PARA EL PROCEDIMIENTO FACTURADO CON CUPS 902210 "
    "Y VALOR OBJETADO $ 23.800. LA NORMATIVA VIGENTE ESTABLECE QUE LOS DOCUMENTOS REQUERIDOS "
    "SON LOS INDICADOS EN EL MANUAL ÚNICO DE GLOSAS, NO SIENDO IMPERATIVO PRESENTAR ORDEN "
    "MÉDICA NI RESULTADO DE HEMOGRAMA EN AUSENCIA DE REQUISITO EXPRESO. EN VIRTUD DE LO "
    "DISPUESTO EN EL ARTÍCULO 1 DE LA RESOLUCIÓN 1995 DE 1999, LA HISTORIA CLÍNICA CONSTITUYE "
    "DOCUMENTO DE PLENA PRUEBA MÉDICO-LEGAL; EL ARTÍCULO 3 DE LA MISMA RESOLUCIÓN REAFIRMA SU "
    "INTEGRALIDAD Y SECUENCIALIDAD, Y EL ARTÍCULO 5 DE LA RESOLUCIÓN 2284 DE 2023 PROHÍBE A LA "
    "ENTIDAD EXIGIR DOCUMENTOS ADICIONALES NO PREVISTOS EN EL MANUAL. POR LO TANTO, SE SOLICITA "
    "EL LEVANTAMIENTO DE LA GLOSA."
)
N08_2_FRASE = (
    "LA AUSENCIA DE ORDEN MÉDICA Y RESULTADO NO ES IMPOSIBLE DE COMPROBAR, PUES EL RIPS Y LA "
    "FACTURA ELECTRÓNICA CONSTITUYEN LOS DOCUMENTOS EXIGIBLES SEGÚN LA RESOLUCIÓN 1995 DE 1999, "
    "ARTÍCULO 1."
)
N08_1_FRASE = (
    "LA AFIRMACION DE LA AUDITORIA DE QUE NO SE ANEXA ORDEN MÉDICA NI RESULTADO DEL HEMOGRAMA "
    "NO SE AJUSTA A LA NORMATIVA VIGENTE, YA QUE LA RESOLUCIÓN 2284/2023 ESTABLECE QUE LOS "
    "SOPORTES REQUERIDOS SON LA FACTURA ELECTRÓNICA, EL RIPS Y LOS CUALES SE ENCUENTRAN EN EL "
    "EXPEDIENTE."
)
N23_3_FRASE = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN LA "
    "EPICRISIS QUE SOPORTA LA ESTANCIA, NO SE EVIDENCIA EPICRISIS, CUPS 129A02, INTERNACIÓN "
    "GENERAL, VALOR OBJETADO $ 90.000, DADO QUE LA ENTIDAD RECLAMA DOCUMENTOS NO ESPECIFICADOS "
    "EN EL MANUAL ÚNICO DE GLOSAS Y EL HOSPITAL PUEDE PROPORCIONAR EL RIPS Y LA FACTURA "
    "ELECTRÓNICA QUE ATESTIGUAN LA ESTANCIA, CONFORME A LO ESTABLECIDO EN LA RESOLUCIÓN "
    "2284/2023."
)
N13_3_REAL = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN LA "
    "EPICRISIS QUE SOPORTA LA ESTANCIA U OBSERVACIÓN DE URGENCIAS, INTERPUESTA POR NUEVA EPS, "
    "RESPECTO DEL SERVICIO DE INTERNACIÓN GENERAL FACTURADO CON CUPS 129A02 POR UN VALOR "
    "OBJETADO DE $ 286.000. LA AFIRMACIÓN DE LA AUDITORÍA DE QUE NO SE APORTA EPICRISIS NI "
    "HOJA DE ATENCIÓN DE URGENCIAS NO SE AJUSTA A LOS REQUISITOS LEGALMENTE ESTABLECIDOS, "
    "PORQUE LA RESOLUCIÓN 2284 DE 2023, ANEXO TÉCNICO 1, TIPIFICA LOS SOPORTES EXIGIBLES Y NO "
    "AUTORIZA EXIGIR DOCUMENTOS ADICIONALES NO PREVISTOS. SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)
# El escrito que se quiere: ofrece la orden médica y el resultado, sin afirmar
# que están y sin llamarlos adicionales.
OFRECE_LA_ORDEN = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN SOPORTES "
    "QUE EVIDENCIAN LA PRÁCTICA DEL APOYO DIAGNÓSTICO, RESPECTO DEL HEMOGRAMA IV CON CUPS "
    "902210 Y VALOR OBJETADO $ 23.800. LA ENTIDAD ECHA DE MENOS LA ORDEN MÉDICA Y EL RESULTADO "
    "DEL HEMOGRAMA: EL HOSPITAL OFRECE LA ORDEN MÉDICA Y EL RESULTADO DEL HEMOGRAMA PARA SU "
    "VERIFICACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
CLAUSULA_DEL_EMPUJE = "NO SIENDO ADMISIBLE EXIGIR DOCUMENTACIÓN ADICIONAL NO PREVISTA"
APOYO_DX = "Procedimientos de apoyo diagnóstico en la atención ambulatoria"
INTERNACION = "Servicios de internación o procedimientos quirúrgicos"


# ── 1. El dato: qué de lo que pide la entidad está en la lista del servicio ──


class TestLoQuePideYEstaEnLaLista:
    def test_n08_la_orden_y_el_resultado_estan_en_apoyo_diagnostico(self):
        exigibles = an.lo_que_pide_y_esta_en_la_lista(GLOSA_N08, DOC_N08)
        assert [(x["concepto"], x["renglon"], x["condicional"]) for x in exigibles] == [
            ("orden", 2, False),
            ("resultado", 3, False),
        ]
        assert exigibles[0]["soporte"] == "Copia de la orden o prescripción facultativa"
        assert exigibles[0]["servicio"] == APOYO_DX

    def test_n23_la_epicrisis_esta_en_internacion(self):
        exigibles = an.lo_que_pide_y_esta_en_la_lista(GLOSA_N23, DOC_N23)
        assert [(x["concepto"], x["renglon"], x["condicional"]) for x in exigibles] == [
            ("epicrisis", 3, False)
        ]
        assert exigibles[0]["soporte"] == "Copia de la epicrisis"

    def test_n13_la_hoja_de_urgencias_no_esta_en_internacion(self):
        """El caso débil del revisor: ahí el argumento del soporte adicional sí vale."""
        assert an.tipo_de_servicio(GLOSA_N13) == INTERNACION
        assert an.lo_que_pide_y_esta_en_la_lista(GLOSA_N13, DOC_N13) == []

    def test_sin_saber_el_servicio_no_se_decide(self):
        """N21: el texto no dice el servicio; la IA recibe el universo, no una lista."""
        assert an.tipo_de_servicio(GLOSA_N21) == ""
        assert an.lo_que_pide_y_esta_en_la_lista(GLOSA_N21, "REGISTRO DE LA CONSULTA") == []

    def test_sin_documento_no_se_decide(self):
        assert an.lo_que_pide_y_esta_en_la_lista(GLOSA_N08, "") == []

    @pytest.mark.parametrize(
        "documento",
        ["HISTORIA CLINICA", "AUTORIZACION DEL SERVICIO", "FRA DE COMPRA Y COTIZACION"],
    )
    def test_lo_que_no_empareja_con_seguridad_no_cuenta(self, documento):
        assert an.lo_que_pide_y_esta_en_la_lista(GLOSA_N23, documento) == []

    def test_lo_que_figura_con_si_aplica_va_condicional(self):
        exigibles = an.lo_que_pide_y_esta_en_la_lista(GLOSA_N23, "DESCRIPCION QUIRURGICA")
        assert [(x["concepto"], x["renglon"], x["condicional"]) for x in exigibles] == [
            ("descripción quirúrgica", 6, True)
        ]

    def test_la_interpretacion_dentro_de_la_epicrisis_no_es_la_epicrisis(self):
        """En internación la lectura va dentro de la epicrisis: figura, pero no sola."""
        exigibles = an.lo_que_pide_y_esta_en_la_lista(
            GLOSA_N23, "LECTURA DE LA RADIOGRAFIA DE TORAX"
        )
        assert [(x["concepto"], x["renglon"], x["condicional"]) for x in exigibles] == [
            ("resultado", 5, True)
        ]

    def test_cada_renglon_del_anexo_tiene_a_lo_sumo_un_documento_por_concepto(self):
        """El emparejador del lado del anexo, renglón por renglón (dato transcrito)."""
        epicrisis = [
            r
            for r in an.soportes_exigidos(INTERNACION)
            if an._conceptos_del_renglon(r) == {"epicrisis"}
        ]
        assert epicrisis == ["Copia de la epicrisis"]
        assert an._conceptos_del_renglon(
            "Interpretación de los procedimientos de apoyo diagnóstico en la epicrisis"
        ) == {"resultado"}


# ── 2. El empuje: el argumento del «soporte adicional» ───────────────────


class TestElArgumentoDelSoporteAdicional:
    def test_se_quita_cuando_lo_que_pide_es_exigible(self):
        from app.services.clausulas_anti_rebatimiento import clausulas_para_codigo

        cls = clausulas_para_codigo("SO0801", 2, lo_que_pide_es_exigible=True)
        assert not any(CLAUSULA_DEL_EMPUJE in c for c in cls)

    def test_sin_la_bandera_sigue_como_antes(self):
        from app.services.clausulas_anti_rebatimiento import clausulas_para_codigo

        cls = clausulas_para_codigo("SO0801", 2)
        assert any(CLAUSULA_DEL_EMPUJE in c for c in cls)

    def _user(self, glosa: str, documento: str) -> str:
        from app.services.glosa_ia_prompts import build_user_prompt

        return build_user_prompt(
            texto_glosa=glosa.upper(),
            contexto_pdf="",
            codigo=glosa.split(" ", 1)[0],
            eps="NUEVA EPS",
            documento_que_precisa=documento,
        )

    def test_n08_el_prompt_ya_no_lo_trae(self):
        assert CLAUSULA_DEL_EMPUJE not in self._user(GLOSA_N08, DOC_N08)

    def test_n23_el_prompt_ya_no_lo_trae(self):
        assert CLAUSULA_DEL_EMPUJE not in self._user(GLOSA_N23, DOC_N23)

    def test_n13_lo_conserva(self):
        """La hoja de urgencias no está en la lista de internación."""
        assert CLAUSULA_DEL_EMPUJE in self._user(GLOSA_N13, DOC_N13)

    def test_sin_documento_ya_no_se_ofrece(self):
        """09-12-2026 (P-54, G-73): «Darlo solo cuando el motor sabe que el documento no
        está». Sin el documento que pide la entidad, el motor no lo sabe. Antes esta
        prueba fijaba que sí se ofrecía («queda como hoy»)."""
        assert CLAUSULA_DEL_EMPUJE not in self._user(GLOSA_N08, "")

    def test_n21_tampoco(self):
        """P-54: la N21 no dice el servicio de forma que el motor lo reconozca, y el
        «registro de la consulta» no es un documento que el motor empareje."""
        assert CLAUSULA_DEL_EMPUJE not in self._user(GLOSA_N21, "REGISTRO DE LA CONSULTA")

    def test_la_lista_del_agente_clinico_no_se_presenta_como_la_de_la_norma(self):
        """Para el hemograma, el agente clínico lista historia clínica, RIPS y factura:
        ni la orden ni el resultado. Rotulada «que exige la norma», era la lista
        cerrada de N08-2. Lo exigible es el Anexo 1 (el bloque del system prompt)."""
        from app.services.multi_agente import orquestar_dictamen

        sin = orquestar_dictamen(
            "SO0801", "NUEVA EPS", cups="902210", servicio="HEMOGRAMA IV", sin_soportes=True
        )
        assert "Soportes que exige la norma" not in sin
        assert "ninguno a la vista: ofrécelos, no digas que están" in sin


class TestLaListaQueVeLaIA:
    def test_n08_le_dice_que_lo_que_pide_si_figura(self):
        ctx = an.contexto_para_la_ia(GLOSA_N08, documento_que_precisa=DOC_N08)
        assert "LO QUE PIDE LA ENTIDAD SÍ FIGURA EN ESTA LISTA" in ctx
        assert "«Copia de la orden o prescripción facultativa» (n.º 2)" in ctx
        assert "no escribas que es adicional, que no es exigible" in ctx

    def test_n08_sin_pedirle_precisar_lo_que_ya_preciso(self):
        ctx = an.contexto_para_la_ia(GLOSA_N08, documento_que_precisa=DOC_N08)
        assert "exige que la entidad precise CUÁL echa de menos" not in ctx
        # 14-10-2026 (batería b5dd0fd1, SM-05): esta prueba fijaba «ofrece … por su
        # nombre», y la IA copiaba esas palabras en el escrito. Ahora va la oración
        # que lo ofrece.
        # 14-10-2026 (revisión en contra, R-01): este documento trae el «NI» de la
        # negación, y la oración ya no se dicta así («…LA ORDEN MEDICA NI
        # RESULTADO…» salía en el escrito): va la orden que no se copia.
        from app.services.glosa_ia_prompts import _OFRECELO_SIN_LA_ORACION

        assert _OFRECELO_SIN_LA_ORACION in ctx
        assert f"EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA {DOC_N08}" not in ctx
        assert "por su nombre" not in ctx

    def test_lo_condicional_se_dice_condicional(self):
        ctx = an.contexto_para_la_ia(GLOSA_N23, documento_que_precisa="DESCRIPCION QUIRURGICA")
        assert "figura con una condición" in ctx
        assert "No es adicional" in ctx

    def test_sin_documento_el_bloque_queda_igual(self):
        """Control: sin lo que pide la entidad, byte a byte como antes."""
        ctx = an.contexto_para_la_ia(GLOSA_N08, documento_que_precisa="")
        assert ctx == an.contexto_para_la_ia(GLOSA_N08)
        assert "exige que la entidad precise CUÁL echa de menos" in ctx
        assert "SÍ FIGURA" not in ctx

    @pytest.mark.parametrize(
        "glosa,documento",
        [(GLOSA_N13, DOC_N13), (GLOSA_N21, "REGISTRO DE LA CONSULTA")],
        ids=["N13", "sin-servicio"],
    )
    def test_si_no_empareja_solo_cambia_el_pedido_de_precisar(self, glosa, documento):
        """Sin un emparejamiento seguro no se dice que figure, y la regla 1 (el
        soporte adicional) sigue igual. Lo único que cambia es la regla 4: la
        entidad ya precisó el documento, y se ofrece con la oración que lo nombra
        (como en el aviso de expediente vacío, primera tanda)."""
        from app.services.glosa_ia_prompts import ofrecelo_con_la_oracion

        con = an.contexto_para_la_ia(glosa, documento_que_precisa=documento)
        sin = an.contexto_para_la_ia(glosa)
        assert "SÍ FIGURA" not in con and "figura con una condición" not in con
        # 14-10-2026 (batería b5dd0fd1, SM-05): fijaba «ofrece … por su nombre»,
        # que la IA copiaba en el escrito; ahora la oración que lo ofrece.
        nueva = (
            ofrecelo_con_la_oracion(documento)
            + ". La entidad ya lo precisó, así que no le pidas precisarlo"
            # Revisión en contra del 13-10: la carga se queda (P-53).
            + " — probar la ausencia le toca a ella."
        )
        assert nueva in con
        assert con.replace(nueva, an._PIDE_QUE_PRECISE) == sin


# ── 3. El freno: el escrito que llama no exigible lo que el anexo exige ──


class TestElFreno:
    def test_n08_3_real(self):
        r = an.frase_que_lo_llama_no_exigible(N08_3_REAL, GLOSA_N08, DOC_N08)
        assert r
        assert "NO SIENDO IMPERATIVO PRESENTAR ORDEN MÉDICA" in r["frase"]

    def test_n08_2_los_documentos_exigibles_sin_la_orden(self):
        r = an.frase_que_lo_llama_no_exigible(N08_2_FRASE, GLOSA_N08, DOC_N08)
        assert r
        assert "CONSTITUYEN LOS DOCUMENTOS EXIGIBLES" in r["frase"]

    def test_n08_1_los_soportes_requeridos_sin_la_orden(self):
        assert an.frase_que_lo_llama_no_exigible(N08_1_FRASE, GLOSA_N08, DOC_N08)

    def test_n23_3_reclama_documentos_no_especificados(self):
        r = an.frase_que_lo_llama_no_exigible(N23_3_FRASE, GLOSA_N23, DOC_N23)
        assert r
        assert "RECLAMA DOCUMENTOS NO ESPECIFICADOS" in r["frase"]

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ORDEN MÉDICA NO ES EXIGIBLE PARA ESTE PROCEDIMIENTO.",
            "LA ORDEN MÉDICA Y EL RESULTADO CONSTITUYEN SOPORTES ADICIONALES.",
            "NO SE REQUIERE ORDEN MÉDICA PARA EL HEMOGRAMA.",
            "EL RESULTADO DEL HEMOGRAMA NO ESTÁ PREVISTO EN EL ANEXO TÉCNICO.",
            "LA ORDEN MÉDICA, QUE ES UN SOPORTE ADICIONAL, NO PUEDE EXIGIRSE.",
        ],
    )
    def test_las_formas_directas(self, frase):
        assert an.frase_que_lo_llama_no_exigible(frase, GLOSA_N08, DOC_N08)

    def test_n24_1_sin_fundamento_que_justifique_la_exigencia(self):
        """Batería nueva, N24-1 (SO0101): la exigencia de la epicrisis, «sin fundamento»."""
        frase = (
            "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE EPICRISIS DE LA ESTANCIA, DADO "
            "QUE LA ENTIDAD RECLAMA LA AUSENCIA DE EPICRISIS DE LA ESTANCIA PARA EL PROCEDIMIENTO "
            "FACTURADO CON CUPS 129A02 Y EL VALOR OBJETADO DE $ 200.000, SIN QUE EXISTAN "
            "FUNDAMENTOS LEGALMENTE VÁLIDOS QUE JUSTIFIQUEN DICHA EXIGENCIA."
        )
        r = an.frase_que_lo_llama_no_exigible(frase, GLOSA_N23, DOC_N23)
        assert r
        assert "JUSTIFIQUEN DICHA EXIGENCIA" in r["frase"]

    @pytest.mark.parametrize(
        "frase",
        [
            OFRECE_LA_ORDEN,
            # La regla general, sin decir que ESTE documento es adicional.
            "EL ARTÍCULO 21 DEL DECRETO 4747 DE 2007 DISPONE QUE LA ENTIDAD NO PODRÁ EXIGIR "
            "SOPORTES ADICIONALES A LOS DEFINIDOS POR EL MINISTERIO.",
            # Dice lo contrario: que no es adicional.
            "LA ORDEN MÉDICA NO ES UN SOPORTE ADICIONAL: EL ANEXO 1 LA EXIGE Y EL HOSPITAL LA "
            "OFRECE.",
            # Enumera lo exigible con lo que pide la entidad adentro.
            "LOS SOPORTES EXIGIBLES SON LA FACTURA, LA ORDEN MÉDICA, EL RESULTADO Y EL RIPS.",
            # Batería anterior, N24-1: la regla general junto a la epicrisis.
            "SE REAFIRMA QUE LA EPICRISIS ES DOCUMENTO DE PLENA PRUEBA Y QUE LA EPS NO PUEDE "
            "EXIGIR SOPORTES ADICIONALES NO PREVISTOS.",
            # Lo que no se requiere es otra cosa, en otra frase.
            "EL HOSPITAL OFRECE LA ORDEN MÉDICA Y EL RESULTADO, Y NO SE REQUIERE QUE LA ENTIDAD "
            "PRECISE NADA MÁS.",
            # «Los documentos exigibles son los del manual» no es una lista cerrada.
            "LA NORMA ESTABLECE QUE LOS DOCUMENTOS REQUERIDOS SON LOS INDICADOS EN EL ANEXO 1.",
        ],
        ids=[
            "ofrece",
            "regla-general",
            "no-es-adicional",
            "lista-completa",
            "b941-N24-1",
            "otra-frase",
            "sin-lista",
        ],
    )
    def test_no_marca_de_mas(self, frase):
        glosa, doc = (GLOSA_N23, DOC_N23) if "EPICRISIS" in frase else (GLOSA_N08, DOC_N08)
        assert an.frase_que_lo_llama_no_exigible(frase, glosa, doc) == {}

    def test_n13_3_no_se_frena(self):
        """La hoja de urgencias no está en la lista: llamarla adicional es la regla 1."""
        assert an.frase_que_lo_llama_no_exigible(N13_3_REAL, GLOSA_N13, DOC_N13) == {}

    def test_lo_condicional_no_se_frena(self):
        """«Si aplica»: decir que no aplica a este servicio es la regla 2 del prompt."""
        frase = "LA DESCRIPCIÓN QUIRÚRGICA NO ES EXIGIBLE PORQUE NO HUBO CIRUGÍA."
        assert an.frase_que_lo_llama_no_exigible(frase, GLOSA_N23, "DESCRIPCION QUIRURGICA") == {}

    def test_el_aviso_dice_que_documento_y_que_el_anexo_lo_exige(self):
        r = an.frase_que_lo_llama_no_exigible(N08_3_REAL, GLOSA_N08, DOC_N08)
        aviso = an.por_que_es_exigible(r)
        assert DOC_N08 in aviso
        assert "Anexo 1 de la Resolución 1885 de 2024" in aviso
        assert APOYO_DX in aviso
        assert "Copia de la orden o prescripción facultativa" in aviso


# ── 4. El motor completo, con la IA falsa ────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(monkeypatch, glosa: str, respuestas: list[str]):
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
        eps="NUEVA EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        numero_factura="HUS0000999931",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, recibido


MOTIVO = "Dice que no es exigible un soporte que el Anexo 1 sí exige"


def test_n08_3_si_insiste_queda_no_listo(monkeypatch):
    r, recibido = _motor(monkeypatch, GLOSA_N08, [N08_3_REAL])
    assert r.bloqueado_para_radicar
    assert MOTIVO in (r.motivos_bloqueo or [])
    # El aviso del final le dice al auditor qué documento y que el anexo lo exige.
    # Sin el «NI» de la negación de la glosa (revisión en contra del 13-10, R1-17).
    assert "ORDEN MEDICA Y RESULTADO DEL HEMOGRAMA" in r.dictamen
    assert "Copia de la orden o prescripción facultativa" in r.dictamen
    # Y hubo segundo intento, con la salida aprobada: ofrecerlo.
    assert len(recibido) >= 2
    _system, user_retry = recibido[1]
    assert "Anexo 1 de la Resolución 1885 de 2024" in user_retry
    # 14-10-2026 (batería b5dd0fd1, SM-05): fijaba «ofrécelo por su nombre», que
    # la IA copiaba en el escrito; ahora la oración que lo ofrece.
    assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD" in user_retry
    assert "por su nombre" not in user_retry.lower()


def test_n08_3_con_el_segundo_intento_bien_no_queda_por_esto(monkeypatch):
    r, recibido = _motor(monkeypatch, GLOSA_N08, [N08_3_REAL, OFRECE_LA_ORDEN])
    assert len(recibido) >= 2
    assert MOTIVO not in (r.motivos_bloqueo or [])


def test_n08_el_escrito_que_ofrece_la_orden_queda_listo(monkeypatch):
    from app.services.marcas_de_bloqueo import separar_datos_y_defectos

    r, recibido = _motor(monkeypatch, GLOSA_N08, [OFRECE_LA_ORDEN])
    assert MOTIVO not in (r.motivos_bloqueo or [])
    # Ningún defecto del escrito (lo que quede es un dato que completa el auditor),
    # y sin segundo intento.
    assert separar_datos_y_defectos(r.motivos_bloqueo)[0] == []
    assert len(recibido) == 1
    system, user = recibido[0]
    # El prompt ya no empuja y le dice que lo que pide sí figura.
    assert CLAUSULA_DEL_EMPUJE not in user
    assert "LO QUE PIDE LA ENTIDAD SÍ FIGURA EN ESTA LISTA" in system


def test_n13_conserva_el_argumento_y_no_se_frena(monkeypatch):
    r, recibido = _motor(monkeypatch, GLOSA_N13, [N13_3_REAL])
    system, user = recibido[0]
    assert CLAUSULA_DEL_EMPUJE in user
    assert "LO QUE PIDE LA ENTIDAD SÍ FIGURA EN ESTA LISTA" not in system
    assert MOTIVO not in (r.motivos_bloqueo or [])


def test_la_marca_esta_en_la_lista_del_no_listo():
    from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

    assert MOTIVO in [m for _, m in MARCAS_DE_BLOQUEO]
    assert MOTIVO not in MOTIVOS_QUE_SON_DATOS
