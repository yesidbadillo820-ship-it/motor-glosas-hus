"""13-10-2026 — Revisión en contra de la batería 9c39ebc3 (grupo «molde-plantilla»):
órdenes del mismo prompt que se contradecían.

La revisión R1 armó el prompt completo de los 26 casos de la batería, con la IA
simulada, y encontró órdenes que chocaban entre sí. Una IA que obedece las dos a
la vez escribe algo que el motor después corta, borra o deja pasar mal. Todos
los arreglos son de DATO —lo que se le dice a la IA—, sin redes nuevas.

1. EL MOLDE DEL BLOQUE 1 CONTRA LA PLANTILLA (R1-06). Sin contrato que citar, el
   BLOQUE 1 trae su propio molde: el párrafo de identificación termina en lo
   objetado y la petición es «POR LO EXPUESTO Y CON BASE EN…». La plantilla del
   banco manda copiar su encabezado y su cierre. En N01, la IA que sigue las dos
   escribe dos cierres y el motor corta el párrafo «FRENTE A LA GLOSA…»: NO
   LISTO, «Responde a otra cosa». Ahora el bloque de la plantilla anula ese
   molde, como ya anulaba el de complejidad (GL-4684, 30-09).

2. EL ART. 168 POR OTROS CAMINOS (R1-08). Decisión de Yesid del 13-10: «Una sola
   regla — Cuenta lo que escribe la entidad, en singular o plural, y no el nombre
   de la causal copiado del Manual. El prompt y la red deciden igual»
   (`el_art_168_viene_al_caso`).
   a) La CO-G02 («…CONFORME AL ARTÍCULO 168 DE LA LEY 100…») les llegaba a N01,
      N02 y N03, que no son de urgencias, con la orden de copiarla palabra por
      palabra. Ya no se sirve cuando la regla dice que no.
   b) El módulo AU le deja a la IA decidir si la glosa «menciona URGENCIAS», y
      el AU3803 se llama «… (no aplica en urgencias)». Ahora el mensaje del caso
      le dice si el art. 168 viene al caso.

3. EL AVISO MULTI-CONCEPTO QUE ERA FALSA ALARMA (R1-09). El documento que la
   entidad usa como prueba («el cargo relacionado en los soportes», «LA EPICRISIS
   REGISTRA EGRESO…», «NO TENER INDICACION EN LA HISTORIA CLINICA») contaba como
   una objeción de soportes, y el aviso pedía un «(ii) En relación con SO» con
   norma propia: contra la regla de las cantidades (N19) y contra la regla ④ de
   la plantilla (N04). En N11 el medicamento facturado contaba como otra
   objeción de una glosa de cobertura de medicamentos.

4. EL ENCABEZADO DE GROQ (R1-14). Pedía «…SOBRE EL CODIGO [CODIGO REAL]…
   FACTURADO POR [VALOR REAL]», contra el system («NO escribas "SOBRE EL CODIGO
   [X]"») y contra el BLOQUE 1 sin valor facturado. N10 escribía «FACTURADO POR
   $ 640.000», que es lo objetado.

5. EL RÓTULO «REGLA DE ESTE CASO» (R1-16). El encabezado de Groq lo nombraba a
   secas y lo llevan también el aviso sin soportes y el inventario de soportes:
   se activaba en los 23 casos. Ahora nombra el de cobro doble o cantidades.

Las glosas son las de tools/bateria_ia_casos_2.json (casos inventados, sin
pacientes). Cada arreglo tiene una prueba que fallaba con el código anterior
(ad5d5c7e) y controles de lo que no debía cambiar.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CASOS: dict[str, dict] = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text(encoding="utf-8"))[
        "casos"
    ]
}
_BANCO = {
    p["codigo_glosa"]: p["argumento"]
    for p in json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))[
        "plantillas"
    ]
}
DIA_DE_LA_BATERIA = dt.date(2026, 9, 15)
# La glosa con la que R1 probó el AU3803 sobre N09 (SANITAS).
AU3803 = (
    "AU3803 - TRASLADO ASISTENCIAL SIN AUTORIZACION (NO APLICA EN URGENCIAS) - SE OBJETA EL "
    "TRASLADO EN AMBULANCIA BASICA SIN AUTORIZACION PREVIA DE LA EPS - CUPS 601T01 - TRASLADO "
    "ASISTENCIAL BASICO - VALOR OBJETADO: $ 250.000"
)
AVISO_MULTI = "GLOSA MULTI-CONCEPTO DETECTADA"
_CITA_168 = re.compile(r"\bART(?:[ÍI]CULO|\.)?\s*168\b", re.IGNORECASE)


def _prompt(
    caso: str, glosa: str | None = None, codigo: str | None = None, eps: str | None = None, **k
) -> str:
    """El mensaje del caso tal como lo arma `build_user_prompt` para la batería.

    `eps` (14-10-2026): otra entidad para la misma glosa (ver la prueba de N12)."""
    from app.services.glosa_ia_prompts import build_user_prompt

    c = CASOS[caso]
    texto = glosa or c["glosa"]
    m = re.search(r"VALOR OBJETADO:\s*(\$?\s*[\d.,]+)", texto, re.IGNORECASE)
    return build_user_prompt(
        texto,
        "",
        codigo or c["codigos"][0],
        eps or c["eps"],
        valor_objetado=m.group(1) if m else None,
        fecha_hecho=DIA_DE_LA_BATERIA,
        **k,
    )


def _servidas(Sesion, caso: str) -> list[dict]:
    """Las plantillas que el motor le sirve a la IA en ese caso de la batería."""
    from app.services.few_shot_gold import obtener_ejemplos_gold

    c = CASOS[caso]
    db = Sesion()
    try:
        return obtener_ejemplos_gold(
            db,
            c["eps"],
            c["codigos"][0],
            texto_glosa=c["glosa"],
            fecha_hecho=DIA_DE_LA_BATERIA,
            sin_soportes=True,
        )
    finally:
        db.close()


# ═══════════════════════════════════════════════════════════════════════
#  1 · El molde del BLOQUE 1 y la plantilla (R1-06)
# ═══════════════════════════════════════════════════════════════════════


class TestElMoldeDelBloque1ConLaPlantilla:
    MOLDE = "En este caso el párrafo de identificación"
    ANULA = "ANULAN TAMBIÉN el molde del BLOQUE 1"

    def _bloque_plantilla(self, codigo: str = "CO0601", **k) -> str:
        from app.services.few_shot_gold import bloque_few_shot_para_prompt

        ejemplos = [{"argumento": _BANCO["CO-G01"], "fuente": "BANCO_HUS", "id": 1}]
        return bloque_few_shot_para_prompt(ejemplos, codigo=codigo, **k)

    def test_n01_la_plantilla_anula_el_molde_que_trae_el_bloque_1(self):
        """El prompt de N01 lleva el molde en el BLOQUE 1 y, más abajo, la
        plantilla. La plantilla dice que el molde no vale."""
        objecion = {"origen": "observacion", "producto": "CANULA NASAL PARA OXIGENO NEONATAL"}
        prompt = _prompt("N01") + self._bloque_plantilla(sin_soportes=True, objecion=objecion)
        assert self.MOLDE in prompt
        assert "«POR LO EXPUESTO Y CON BASE EN" in prompt
        assert self.ANULA in prompt
        assert prompt.index(self.MOLDE) < prompt.index(self.ANULA)
        anula = prompt[prompt.index(self.ANULA) :].split("\n", 1)[0]
        assert "«POR LO EXPUESTO Y CON BASE EN…" in anula
        assert "el encabezado y el cierre son los de la plantilla" in anula

    def test_vale_para_toda_plantilla_del_banco(self):
        """Pertinencia con soportes, sin soportes, y sin la observación."""
        for k in (
            {"codigo": "CL0701", "sin_soportes": False},
            {"codigo": "CL0701", "sin_soportes": True},
            {"codigo": "CO0801"},
        ):
            assert self.ANULA in self._bloque_plantilla(**k), k

    def test_control_lo_de_la_plantilla_que_ya_estaba_sigue(self):
        bloque = self._bloque_plantilla()
        assert "ANULAN TAMBIÉN el bloque «COMPLEJIDAD DETECTADA»" in bloque
        assert "① COPIA EL ENCABEZADO VERBATIM" in bloque
        assert "③ COPIA EL CIERRE VERBATIM" in bloque

    def test_control_sin_plantilla_el_molde_sigue_y_nada_lo_anula(self):
        """Con ejemplos de otra fuente no hay modo plantilla: el molde del BLOQUE 1
        es el que vale y nada lo anula."""
        from app.services.few_shot_gold import bloque_few_shot_para_prompt

        ejemplos = [{"argumento": _BANCO["CO-G01"], "fuente": "GOLD", "id": 1}]
        bloque = bloque_few_shot_para_prompt(ejemplos, codigo="CO0601")
        assert self.ANULA not in bloque
        assert self.MOLDE in _prompt("N01")


# ═══════════════════════════════════════════════════════════════════════
#  2 · El art. 168 por los caminos que la «una sola regla» no cubría (R1-08)
# ═══════════════════════════════════════════════════════════════════════


class TestLaPlantillaQueCitaElArt168:
    def test_n01_n02_n03_no_reciben_la_co_g02(self, banco_hus):
        """Ninguna de las tres glosas de cobertura habla de urgencias."""
        from app.services.glosa_ia_prompts import el_art_168_viene_al_caso

        for caso in ("N01", "N02", "N03"):
            assert not el_art_168_viene_al_caso(CASOS[caso]["glosa"])
            servidas = _servidas(banco_hus, caso)
            assert servidas, f"{caso}: sin plantillas no hay modo plantilla"
            assert all(e["fuente"] == "BANCO_HUS" for e in servidas)
            for e in servidas:
                assert not _CITA_168.search(e["argumento"]), f"{caso}: plantilla con el art. 168"

    def test_n01_tampoco_en_los_ejemplos_del_system(self, banco_hus):
        """El otro camino: los ejemplos que el router pone en el system prompt
        («EJEMPLOS DE RESPUESTAS GANADORAS PREVIAS»)."""
        from app.api.routers.plantillas_gold import obtener_few_shot

        c = CASOS["N01"]
        db = banco_hus()
        try:
            ejemplos = obtener_few_shot(
                db, eps=c["eps"], codigo_glosa="CO0601", limite=2, texto_glosa=c["glosa"]
            )
        finally:
            db.close()
        assert ejemplos
        for p in ejemplos:
            assert not _CITA_168.search(p.argumento or "")

    def test_la_razon_queda_dicha(self):
        from app.services.few_shot_gold import por_que_la_plantilla_no_aplica

        razon = por_que_la_plantilla_no_aplica(
            "CO-G02", "CO0601", CASOS["N01"]["glosa"], "FAMISANAR EPS", _BANCO["CO-G02"]
        )
        assert "art. 168" in razon

    def test_control_con_urgencias_la_co_g02_sigue(self):
        """Si la entidad escribe que fue urgencia, la plantilla de urgencias aplica."""
        from app.services.few_shot_gold import la_plantilla_aplica_a_la_glosa
        from app.services.glosa_ia_prompts import el_art_168_viene_al_caso

        glosa = (
            "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - PACIENTE ATENDIDO POR "
            "EL SERVICIO DE URGENCIAS SIN AUTORIZACION - CUPS 881202 - ECOCARDIOGRAMA "
            "TRANSTORACICO - Valor objetado: $ 310.000"
        )
        assert el_art_168_viene_al_caso(glosa)
        assert la_plantilla_aplica_a_la_glosa(
            "CO-G02", "CO0801", glosa, "SANITAS", _BANCO["CO-G02"]
        )

    def test_control_las_plantillas_sin_el_168_no_cambian(self):
        from app.services.few_shot_gold import por_que_la_plantilla_no_aplica

        glosa = CASOS["N01"]["glosa"]
        for codigo in ("CO-G01", "CO-G04", "CO-G05", "CO-G09"):
            assert not _CITA_168.search(_BANCO[codigo])
            assert (
                por_que_la_plantilla_no_aplica(
                    codigo, "CO0601", glosa, "FAMISANAR EPS", _BANCO[codigo]
                )
                == ""
            )

    def test_control_sin_el_texto_de_la_glosa_como_antes(self):
        from app.services.few_shot_gold import por_que_la_plantilla_no_aplica

        assert por_que_la_plantilla_no_aplica("CO-G02", "CO0601", "", "", _BANCO["CO-G02"]) == ""


class TestElCasoLeDiceSiElArt168VieneAlCaso:
    NO = "ART. 168 DE LA LEY 100 (URGENCIAS) — NO VIENE AL CASO EN ESTA GLOSA"
    SI = "ART. 168 DE LA LEY 100 (URGENCIAS) — VIENE AL CASO EN ESTA GLOSA"

    def test_au3803_el_nombre_de_la_causal_no_cuenta(self):
        """«(NO APLICA EN URGENCIAS)» es el nombre de la causal: no es urgencia."""
        prompt = _prompt("N09", glosa=AU3803, codigo="AU3803")
        assert self.NO in prompt
        assert "No cites el art. 168 de la Ley 100" in prompt
        assert self.SI not in prompt
        # El aviso no le repite el texto que no debe copiar.
        assert "NO REQUIERE CONTRATO NI ORDEN PREVIA" not in prompt.upper()

    def test_n09_autorizacion_de_un_servicio_ambulatorio(self):
        prompt = _prompt("N09")
        assert self.NO in prompt

    def test_n19_la_urgencia_solo_en_el_nombre_de_la_causal(self):
        """FA0101 «Estancia u observación de urgencias»: la glosa es de cantidades."""
        assert self.NO in _prompt("N19")

    def test_n12_la_entidad_escribe_la_urgencia(self):
        """«PACIENTE INGRESA POR URGENCIAS CON TRIAGE II»: viene al caso.

        14-10-2026: N12 es del FOMAG, y desde la decisión de Yesid de ese día (H09)
        en los regímenes del art. 279 de la Ley 100 el art. 168 no se cita: el
        renglón le dice a la IA que la urgencia va con el art. 14 de la Ley 1751.
        La regla de MG-05 (la entidad escribe la urgencia) se sigue probando con
        la misma glosa y una EPS."""
        prompt = _prompt("N12", eps="SANITAS")
        assert self.SI in prompt
        assert self.NO not in prompt
        del_fomag = _prompt("N12")
        assert self.SI not in del_fomag and self.NO not in del_fomag
        assert "art. 14 de la Ley Estatutaria 1751 de 2015" in del_fomag

    def test_control_la_misma_regla_que_la_red(self):
        from app.services.glosa_ia_prompts import dato_del_art_168, el_art_168_viene_al_caso

        for glosa, codigo in (
            (AU3803, "AU3803"),
            (CASOS["N09"]["glosa"], "AU0802"),
            (CASOS["N12"]["glosa"], "AU2302"),
            (CASOS["N19"]["glosa"], "FA0101"),
        ):
            dato = dato_del_art_168(codigo, glosa)
            assert dato
            assert (self.SI in dato) == el_art_168_viene_al_caso(glosa)

    def test_control_sin_urgencias_ni_autorizacion_no_se_dice_nada(self):
        for caso in ("N05", "N08", "N14", "N22"):
            prompt = _prompt(caso)
            assert self.NO not in prompt and self.SI not in prompt, caso


# ═══════════════════════════════════════════════════════════════════════
#  3 · El aviso multi-concepto (R1-09)
# ═══════════════════════════════════════════════════════════════════════


class TestElAvisoMultiConcepto:
    def test_n19_la_epicrisis_es_la_prueba_de_las_cantidades(self):
        assert AVISO_MULTI not in _prompt("N19")

    def test_n04_la_historia_clinica_es_la_prueba_de_la_pertinencia(self):
        assert AVISO_MULTI not in _prompt("N04")

    def test_n11_el_medicamento_es_lo_que_se_facturo(self):
        """CO0701 es la causal de los medicamentos sin cobertura."""
        assert AVISO_MULTI not in _prompt("N11")

    def test_control_la_segunda_objecion_de_verdad_sigue(self):
        """Lo que la entidad dice que falta sí es de soportes."""
        glosa = CASOS["N19"]["glosa"].replace(
            " - CUPS", ". ADEMAS NO SE ANEXA LA HISTORIA CLINICA DE LA ESTANCIA - CUPS", 1
        )
        prompt = _prompt("N19", glosa=glosa)
        assert AVISO_MULTI in prompt
        assert "SO (SOPORTES)" in prompt

    def test_control_pertinencia_y_un_soporte_que_falta(self):
        glosa = CASOS["N04"]["glosa"].replace(" - CUPS", ". NO SE ADJUNTA EPICRISIS - CUPS", 1)
        assert AVISO_MULTI in _prompt("N04", glosa=glosa)

    def test_control_medicamento_en_una_glosa_de_apoyos_diagnosticos(self):
        """El medicamento no es la materia de la causal de apoyos diagnósticos."""
        glosa = (
            "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - SE OBJETA EL "
            "MEDICAMENTO ADMINISTRADO DURANTE EL ESTUDIO - CUPS 881202 - ECOCARDIOGRAMA "
            "TRANSTORACICO - Valor objetado: $ 310.000"
        )
        prompt = _prompt("N03", glosa=glosa)
        assert AVISO_MULTI in prompt
        assert "ME (MEDICAMENTOS)" in prompt

    def test_control_dos_codigos_de_familias_distintas(self):
        glosa = (
            "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO. SO0501 - NO SE "
            "ANEXA LA ORDEN MEDICA - CUPS 890202 - CONSULTA - Valor objetado: $ 12.300"
        )
        prompt = _prompt("N16", glosa=glosa)
        assert AVISO_MULTI in prompt
        assert "TA0201 (TARIFAS)" in prompt and "SO0501 (SOPORTES)" in prompt

    def test_control_los_casos_que_no_lo_traian_siguen_sin_el(self):
        for caso in ("N01", "N02", "N05", "N08", "N13", "N24"):
            assert AVISO_MULTI not in _prompt(caso), caso


# ═══════════════════════════════════════════════════════════════════════
#  4 y 5 · El encabezado de Groq (R1-14 y R1-16)
# ═══════════════════════════════════════════════════════════════════════


class _Completions:
    def __init__(self):
        self.mensajes: list[list[dict]] = []

    async def create(self, **kwargs):
        self.mensajes.append(kwargs["messages"])

        class _Msg:
            content = "<argumento>OK</argumento>"

        class _Choice:
            message = _Msg()
            finish_reason = "stop"

        class _Resp:
            choices = [_Choice()]

        return _Resp()


def _encabezado_de_groq(monkeypatch) -> str:
    from app.services.glosa_service import GlosaService

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    svc = GlosaService(groq_api_key="gsk_prueba", anthropic_api_key=None, primary_ai="groq")
    comp = _Completions()
    svc.groq = type("G", (), {"chat": type("C", (), {"completions": comp})()})()
    asyncio.run(svc._llamar_groq_con_retry("SYSTEM DEL CASO", "USER"))
    system = comp.mensajes[0][0]["content"]
    return system[: system.index("SYSTEM DEL CASO")]


class TestElEncabezadoDeGroq:
    def test_el_p1_sin_sobre_el_codigo_ni_facturado_obligatorio(self, monkeypatch):
        enc = _encabezado_de_groq(monkeypatch)
        assert "SOBRE EL CODIGO" not in enc.upper()
        assert "FACTURADO POR [VALOR REAL]" not in enc
        assert "'ESE HUS NO ACEPTA LA GLOSA [CODIGO REAL] POR CONCEPTO DE [TIPO COMPLETO]" in enc
        assert "POR VALOR OBJETADO DE [VALOR REAL]" in enc
        assert "El valor facturado, solo si el BLOQUE 1 lo trae" in enc

    def test_control_el_system_sigue_prohibiendo_sobre_el_codigo(self):
        from app.services.glosa_ia_prompts import SYSTEM_BASE

        assert 'NO escribas "SOBRE EL CODIGO [X]"' in SYSTEM_BASE

    def test_control_el_bloque_1_sin_facturado_lo_sigue_diciendo(self):
        assert "no escribas un valor facturado ni lo iguales a lo objetado" in _prompt("N10")

    def test_la_regla_del_caso_por_su_rotulo_entero(self, monkeypatch):
        enc = _encabezado_de_groq(monkeypatch)
        assert "Si el caso trae una 'REGLA DE ESTE CASO', esa manda" not in enc
        assert (
            "Si el caso trae la 'REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN' "
            "(cobro doble o diferencia de cantidades), esa manda sobre este molde." in enc
        )

    def test_control_ese_rotulo_es_el_de_la_regla_del_cobro_doble_y_las_cantidades(self):
        """El rótulo que nombra el encabezado es el que lleva la regla; el del aviso
        sin soportes es otro."""
        from app.services.anexos_soportes import aviso_de_expediente_vacio
        from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

        regla = regla_del_caso_que_decide_el_auditor(CASOS["N19"]["glosa"], "FA0101")
        assert "REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN" in regla
        fuente = Path(aviso_de_expediente_vacio.__code__.co_filename).read_text(encoding="utf-8")
        assert "REGLA DE ESTE CASO, POR ENCIMA DE CUALQUIER OTRA INSTRUCCIÓN SOBRE SOPORTES" in (
            fuente
        )
        assert "POR ENCIMA DEL MOLDE DE REFUTACIÓN" not in fuente

    def test_control_lo_que_ya_cedia_sigue(self, monkeypatch):
        enc = _encabezado_de_groq(monkeypatch)
        assert "la plantilla manda sobre este punto y sobre el molde del punto 5" in enc
        assert "no autoriza a decir que un documento esta, reposa o consta" in enc
