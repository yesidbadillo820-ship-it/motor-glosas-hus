"""El art. 168 de la Ley 100: el prompt y la red deciden con una sola regla.

Batería 9c39ebc3 (13-10-2026), hallazgos CIT-3 y CIT-4 (y, de fondo, BB-13 y
CIT-5). El motor tenía dos reglas distintas para la misma pregunta: ¿viene al
caso el art. 168 (la atención inicial de urgencias no requiere contrato ni
orden previa)?

- El PROMPT lo ofrecía si el texto decía «URGENCIA» en cualquier forma (plural
  incluido) o reclamaba la falta de autorización. Pero miraba también el NOMBRE
  de la causal que la entidad copia del Manual: en N19 («FA0101 - Estancia u
  observación de urgencias: el cargo relacionado en los soportes presenta
  diferencia con las cantidades facturadas - SE FACTURAN 5 DIAS DE INTERNACION
  Y LA EPICRISIS REGISTRA EGRESO AL TERCER DIA…»), una glosa de cantidades, la
  IA recibía el texto literal del artículo y el aviso «AUTORIZACION=Art. 168».
- La RED lo quitaba si no encontraba «URGENCIA» en singular: con «PACIENTE
  ATENDIDO POR EL SERVICIO DE URGENCIAS SIN AUTORIZACION» (CIT-4) o con la
  glosa del juego dorado «El paciente ingreso por urgencias…», que sí son de
  urgencias, la cita se cambiaba por «las reglas generales del sistema».

En N19 el prompt lo ofrecía y la red lo quitaba: de ahí salió la oración sin
verbo de N19-1 («…DICHA DIFERENCIA. LAS REGLAS GENERALES DEL SISTEMA GENERAL DE
SEGURIDAD SOCIAL EN SALUD. ADEMÁS…»).

Decisión de Yesid del 13-10-2026 (respuesta 4), textual: «Una sola regla —
Cuenta lo que escribe la entidad, en singular o plural, y no el nombre de la
causal copiado del Manual. El prompt y la red deciden igual.» Actualiza la del
24-09.

Cómo quedó (`el_art_168_viene_al_caso`, la usan el prompt, el agente jurídico y
la red):
- se mira lo que escribió la entidad, sin el nombre de la causal copiado del
  Manual (`catalogo_glosas.tramos_que_repiten_la_definicion`);
- viene al caso si ese texto nombra la urgencia («URGENCIA» o «URGENCIAS»,
  «URGENTE», «EMERGENCIA», triaje, shock, hemorragia, paro cardiorrespiratorio…)
  y no dice que el servicio fue ambulatorio, programado o electivo (ni las
  otras marcas de servicio no urgente que la red ya tenía);
- «sin autorización» SIN nombrar la urgencia: no se ofrece y la red lo quita.
  Es lo más prudente mientras Yesid no diga otra cosa: hasta hoy el prompt lo
  ofrecía y la red lo quitaba, así que el escrito final queda igual que antes.
  Pregunta pendiente para él (ver el informe del grupo «art168»).

Los textos son de la batería y del juego dorado: casos inventados, sin pacientes.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from app.services.catalogo_glosas import CATALOGO_COMPLETO
from app.services.glosa_ia_prompts import build_user_prompt, el_art_168_viene_al_caso
from app.services.glosa_service import _neutralizar_art_168_fuera_de_contexto
from app.services.multi_agente import agente_juridico

RAIZ = Path(__file__).resolve().parents[2]

# Lo que el motor le da a la IA cuando el art. 168 viene al caso.
TEXTO_LITERAL_DEL_168 = "La atención inicial de urgencias debe ser prestada"
VINETA_DEL_168 = "• Art. 168 Ley 100 de 1993"
AVISO_MULTICONCEPTO = "AUTORIZACION=Art. 168"
# Una cita del art. 168 para ver si la red la deja o la quita.
CITA = "SEGÚN EL ARTÍCULO 168 DE LA LEY 100 DE 1993 EL PAGO PROCEDE."

# ── Los casos ──────────────────────────────────────────────────────────────
GLOSA_N19 = (
    "FA0101 - Estancia u observación de urgencias: el cargo relacionado en los soportes presenta "
    "diferencia con las cantidades facturadas - SE FACTURAN 5 DIAS DE INTERNACION Y LA EPICRISIS "
    "REGISTRA EGRESO AL TERCER DIA - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 572.000"
)
GLOSA_N12 = (
    "AU2302 - Procedimiento no quirúrgico no corresponde al autorizado - PACIENTE INGRESA POR "
    "URGENCIAS CON TRIAGE II, SE REALIZA ELECTROCARDIOGRAMA SIN AUTORIZACION - CUPS 895100 - "
    "ELECTROCARDIOGRAMA DE RITMO O DE SUPERFICIE - Valor objetado: $ 38.200"
)
# CIT-4: la glosa armada del hallazgo.
GLOSA_CIT4 = "AU0101 - PACIENTE ATENDIDO POR EL SERVICIO DE URGENCIAS SIN AUTORIZACION"
GLOSA_ATENCION_DE_URGENCIAS = (
    "AU0101 - SE OBJETA LA ATENCIÓN DE URGENCIAS POR NO CONTAR CON AUTORIZACIÓN - CUPS 890701 - "
    "CONSULTA DE URGENCIAS - Valor objetado: $ 80.000"
)
# El caso del juego dorado (`sanitas_au0102_si_es_de_autorizacion`).
GLOSA_DORADA_URGENCIAS = (
    "AU0102 - Procedimiento realizado SIN AUTORIZACION previa de la EPS. El paciente ingreso por "
    "urgencias con cuadro de abdomen agudo. Valor objetado $12.900.000."
)
GLOSA_AMBULATORIA = (
    "AU0101 - SERVICIO AMBULATORIO PRESTADO SIN AUTORIZACION PREVIA DE LA EPS - CUPS 881302 - "
    "ECOGRAFIA DE ABDOMEN TOTAL - Valor objetado: $ 90.000"
)
GLOSA_SOLO_SIN_AUTORIZACION = "AU0101 - Servicio prestado SIN AUTORIZACION previa de la EPS."
# El control de la red que dejó el grupo «citas» (test_bateria_9c39ebc3_citas.py).
GLOSA_CONTROL_CITAS = "CL0101 - ESTANCIA NO PERTINENTE. PACIENTE INGRESA POR URGENCIA, TRIAGE II."

# Las 14 causales del catálogo cuyo NOMBRE dice «urgencias» o «ambulatorio»
# (CIT-3; la decimoquinta, «AU», es el resumen general del motor y no tiene
# número de causal, así que una entidad no la copia).
CAUSALES_CON_URGENCIAS_EN_EL_NOMBRE = [
    "AU3803",
    "AU5903",
    "CL0101",
    "FA0101",
    "FA0102",
    "FA0103",
    "FA0105",
    "FA5103",
    "SO0101",
    "SO0102",
    "SO3403",
    "SO3404",
    "SO4802",
    "TA0101",
]
COLA = " - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 100.000"


def _solo_el_nombre(codigo: str) -> str:
    """La fila como la manda la entidad, con el nombre de la causal y nada más."""
    return f"{codigo} - {CATALOGO_COMPLETO[codigo].rstrip('.')}{COLA}"


def _nombre_y_urgencias(codigo: str) -> str:
    """El nombre de la causal y, aparte, la entidad escribe que fue de urgencias."""
    return (
        f"{codigo} - {CATALOGO_COMPLETO[codigo].rstrip('.')} - PACIENTE INGRESA POR URGENCIAS{COLA}"
    )


def _red_deja(glosa: str) -> bool:
    return _neutralizar_art_168_fuera_de_contexto(CITA, texto_glosa=glosa) == CITA


def _prompt(glosa: str, codigo: str, eps: str = "SANITAS") -> str:
    return build_user_prompt(texto_glosa=glosa.upper(), contexto_pdf="", codigo=codigo, eps=eps)


def _agente_lo_da(glosa: str, codigo: str, eps: str = "SANITAS") -> bool:
    r = agente_juridico(codigo, eps, "Inicial", glosa.upper())
    return any("168" in n for n in r["normas_primarias"] + r["jurisprudencia"])


# ── 1. N19: el nombre de la causal ya no le trae el art. 168 (CIT-3) ───────
class TestN19NoLoRecibe:
    def test_la_regla_dice_que_no_viene_al_caso(self):
        assert not el_art_168_viene_al_caso(GLOSA_N19)
        assert not el_art_168_viene_al_caso(GLOSA_N19.upper())

    def test_el_prompt_no_trae_el_articulo_ni_el_aviso(self):
        p = _prompt(GLOSA_N19, "FA0101", "NUEVA EPS")
        assert TEXTO_LITERAL_DEL_168 not in p
        assert VINETA_DEL_168 not in p
        assert AVISO_MULTICONCEPTO not in p

    def test_y_la_red_lo_sigue_quitando(self):
        assert not _red_deja(GLOSA_N19)


class TestElNombreDeLaCausalNoCuenta:
    @pytest.mark.parametrize("codigo", CAUSALES_CON_URGENCIAS_EN_EL_NOMBRE)
    def test_solo_el_nombre_no_lo_trae(self, codigo):
        fila = _solo_el_nombre(codigo)
        assert not el_art_168_viene_al_caso(fila), fila
        assert not _red_deja(fila), fila

    @pytest.mark.parametrize("codigo", CAUSALES_CON_URGENCIAS_EN_EL_NOMBRE)
    def test_lo_que_escribe_la_entidad_si_cuenta(self, codigo):
        """Con el nombre de la causal Y la entidad escribiendo que fue de
        urgencias, sí viene al caso, y la red lo deja (AU5903 incluida: su
        «ambulatorio» es del nombre de la causal, no de la entidad)."""
        fila = _nombre_y_urgencias(codigo)
        assert el_art_168_viene_al_caso(fila), fila
        assert _red_deja(fila), fila

    def test_n13_la_entidad_nombra_la_hoja_de_urgencias(self):
        """N13 (SO0101): fuera del nombre de la causal, la entidad escribe «NO
        SE APORTA HOJA DE ATENCION DE URGENCIAS». Eso es lo que escribe la
        entidad, y cuenta (regla de Yesid del 13-10)."""
        glosa = (
            "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia u "
            "observación de urgencias - SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA "
            "RESOLUCION 3047 DE 2008: NO SE APORTA HOJA DE ATENCION DE URGENCIAS - CUPS 129A02 - "
            "INTERNACION GENERAL - Valor objetado: $ 286.000"
        )
        assert el_art_168_viene_al_caso(glosa)
        assert _red_deja(glosa)

    def test_si_la_entidad_sigue_escribiendo_en_el_mismo_tramo(self):
        """El control del grupo «citas»: «ESTANCIA NO PERTINENTE.» abrevia el
        nombre de la causal, pero la oración que sigue es de la entidad."""
        assert el_art_168_viene_al_caso(GLOSA_CONTROL_CITAS)
        assert _red_deja(GLOSA_CONTROL_CITAS)


# ── 2. Lo que la entidad escribe de urgencias, en singular o plural (CIT-4) ──
class TestLaUrgenciaQueEscribeLaEntidad:
    @pytest.mark.parametrize(
        "glosa",
        [GLOSA_CIT4, GLOSA_ATENCION_DE_URGENCIAS, GLOSA_DORADA_URGENCIAS],
        ids=["cit4", "atencion_de_urgencias", "juego_dorado"],
    )
    def test_se_ofrece_y_la_red_lo_deja(self, glosa):
        assert el_art_168_viene_al_caso(glosa)
        assert TEXTO_LITERAL_DEL_168 in _prompt(glosa, glosa[:6])
        assert _agente_lo_da(glosa, glosa[:6])
        assert _red_deja(glosa)

    def test_la_cita_del_cit4_queda_entera(self):
        """CIT-4: la red cambiaba «EL ARTÍCULO 168…» por «LAS REGLAS GENERALES…»
        y dejaba el texto del artículo atribuido a ellas."""
        escrito = (
            "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE «SU PRESTACIÓN NO REQUIERE "
            "CONTRATO NI ORDEN PREVIA». SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert _neutralizar_art_168_fuera_de_contexto(escrito, texto_glosa=GLOSA_CIT4) == escrito

    @pytest.mark.parametrize(
        "palabra",
        ["URGENCIA", "URGENCIAS", "urgencias", "URGENTE", "EMERGENCIA", "EMERGENCIAS"],
    )
    def test_en_singular_o_plural(self, palabra):
        glosa = f"AU0101 - SERVICIO PRESTADO EN {palabra} SIN AUTORIZACION"
        assert el_art_168_viene_al_caso(glosa)
        assert _red_deja(glosa)

    def test_n12_sigue_igual(self):
        """N12 (triage II): la entidad escribe la urgencia, y a una EPS le llega el
        artículo y la red lo deja.

        14-10-2026: esta prueba usaba la entidad del caso, el FOMAG. Desde la
        decisión de Yesid de ese día (H09: «El art. 168 de la Ley 100 deja de
        citarse en FOMAG y en los demás regímenes del art. 279») al FOMAG no le
        llega; eso lo prueba test_la_urgencia_en_los_regimenes_del_279.py. Aquí
        se sigue probando la regla de MG-05 con la misma glosa y una EPS."""
        assert el_art_168_viene_al_caso(GLOSA_N12)
        assert TEXTO_LITERAL_DEL_168 in _prompt(GLOSA_N12, "AU2302", "SANITAS")
        assert TEXTO_LITERAL_DEL_168 not in _prompt(GLOSA_N12, "AU2302", "FOMAG")
        assert _red_deja(GLOSA_N12)

    def test_plantea_no_es_autismo(self):
        """«TEA» (trastorno del espectro autista) se buscaba sin límite de
        palabra y se encontraba dentro de «PLANTEA»: la red quitaba la cita de
        una glosa de urgencias. Con una sola regla, el prompt tampoco la habría
        ofrecido."""
        glosa = "AU0101 - PACIENTE INGRESA POR URGENCIA. LA EPS PLANTEA QUE NO HUBO AUTORIZACION"
        assert el_art_168_viene_al_caso(glosa)
        assert _red_deja(glosa)

    def test_tea_como_palabra_sigue_contando(self):
        glosa = "AU0101 - TERAPIA ABA PARA NIÑO CON TEA, INGRESO POR URGENCIAS"
        assert not el_art_168_viene_al_caso(glosa)
        assert not _red_deja(glosa)


# ── 3. «Sin autorización» sin urgencias ─────────────────────────────────────
class TestSinAutorizacionSinUrgencias:
    def test_servicio_ambulatorio_ni_se_ofrece_ni_se_deja(self):
        assert not el_art_168_viene_al_caso(GLOSA_AMBULATORIA)
        p = _prompt(GLOSA_AMBULATORIA, "AU0101")
        assert TEXTO_LITERAL_DEL_168 not in p and VINETA_DEL_168 not in p
        assert not _agente_lo_da(GLOSA_AMBULATORIA, "AU0101")
        assert not _red_deja(GLOSA_AMBULATORIA)

    def test_urgencias_pero_programado_tampoco(self):
        glosa = "AU0101 - PROCEDIMIENTO PROGRAMADO, INGRESO POR URGENCIAS SIN AUTORIZACION"
        assert not el_art_168_viene_al_caso(glosa)
        assert not _red_deja(glosa)

    def test_solo_sin_autorizacion_lo_mas_prudente(self):
        """Ni urgencias ni ambulatorio: no está claro qué decidiría Yesid. Hasta
        hoy el prompt lo ofrecía (24-09) y la red lo quitaba, así que el escrito
        final no lo traía. Se aplica lo más prudente: ni se ofrece ni se deja,
        y queda la pregunta en el informe."""
        assert not el_art_168_viene_al_caso(GLOSA_SOLO_SIN_AUTORIZACION)
        assert TEXTO_LITERAL_DEL_168 not in _prompt(GLOSA_SOLO_SIN_AUTORIZACION, "AU0101")
        assert not _agente_lo_da(GLOSA_SOLO_SIN_AUTORIZACION, "AU0101")
        assert not _red_deja(GLOSA_SOLO_SIN_AUTORIZACION)

    def test_una_tarifa_no_lo_recibe(self):
        glosa = "TA0801 - Tarifa superior a la pactada. SOAT UVB vigente menos 5% segun el Anexo 3."
        assert not el_art_168_viene_al_caso(glosa)
        assert not _red_deja(glosa)


# ── 4. Los otros lugares del prompt que lo nombraban ────────────────────────
class TestLosOtrosLugaresDelPrompt:
    def test_la_segunda_objecion_sin_urgencias_no_lo_ofrece(self):
        """El bloque «ESTA GLOSA OBJETA MAS DE UNA COSA» le decía a la IA que la
        falta de autorización se resuelve con el art. 168 («la urgencia está
        exceptuada de autorización previa») aunque nadie hablara de urgencias."""
        glosa = (
            "AU0101 - SERVICIO PRESTADO SIN AUTORIZACION PREVIA. ADEMAS EL VALOR UNITARIO SUPERA "
            "EL TOPE CONTRACTUAL"
        )
        p = _prompt(glosa, "AU0101")
        assert "ESTA GLOSA OBJETA MAS DE UNA COSA" in p
        assert "EN CUANTO A LA FALTA DE AUTORIZACIÓN PREVIA: resuélvala con la norma" in p
        assert "Art. 168 Ley 100/1993 — la urgencia" not in p
        # (Queda «Constancia de urgencia si aplica (Art. 168 Ley 100)» en la
        # lista de soportes que respaldarían el caso, del aviso de expediente:
        # es un documento que se pide, no el artículo como argumento.)

    def test_la_segunda_objecion_con_urgencias_si(self):
        glosa = (
            "AU0101 - PACIENTE INGRESA POR URGENCIAS SIN AUTORIZACION PREVIA. ADEMAS EL VALOR "
            "UNITARIO SUPERA EL TOPE CONTRACTUAL"
        )
        assert "Art. 168 Ley 100/1993 — la urgencia" in _prompt(glosa, "AU0101")

    def test_el_argumento_de_urgencia_vital_solo_si_viene_al_caso(self):
        """AU3803 se llama «Traslado asistencial sin autorización (no aplica en
        urgencias)». Las cláusulas anti-rebatimiento leían «URGENCIAS» en ese
        nombre y le daban a la IA «LA AUTORIZACIÓN PREVIA NO CONSTITUYE
        REQUISITO LEGAL EN LA ATENCIÓN DE URGENCIAS (ART. 168 LEY 100/1993…)»."""
        p = _prompt(_solo_el_nombre("AU3803"), "AU3803")
        assert "ART. 168 LEY 100/1993" not in p
        assert "ART. 168 LEY 100/1993" in _prompt(GLOSA_CIT4, "AU0101")


# ── 5. Una sola regla: lo que se ofrece es lo que la red deja ───────────────
def _todas_las_glosas() -> list[str]:
    bateria = json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text("utf-8"))
    dorado = json.loads((RAIZ / "tests" / "golden" / "casos_glosas.json").read_text("utf-8"))
    return (
        [c["glosa"] for c in bateria["casos"]]
        + [c["glosa"] for c in dorado["casos_glosa"]]
        + [_solo_el_nombre(c) for c in CAUSALES_CON_URGENCIAS_EN_EL_NOMBRE]
        + [_nombre_y_urgencias(c) for c in CAUSALES_CON_URGENCIAS_EN_EL_NOMBRE]
        + [
            GLOSA_CIT4,
            GLOSA_ATENCION_DE_URGENCIAS,
            GLOSA_AMBULATORIA,
            GLOSA_SOLO_SIN_AUTORIZACION,
            GLOSA_CONTROL_CITAS,
        ]
    )


def test_el_prompt_y_la_red_deciden_igual():
    distintas = [g[:80] for g in _todas_las_glosas() if el_art_168_viene_al_caso(g) != _red_deja(g)]
    assert not distintas, distintas


# ── 6. El motor completo, con la IA falsa que cita el art. 168 ──────────────
ORACION_DEL_168 = (
    "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE «LA ATENCIÓN INICIAL DE URGENCIAS DEBE "
    "SER PRESTADA EN FORMA OBLIGATORIA POR TODAS LAS ENTIDADES PÚBLICAS Y PRIVADAS QUE PRESTEN "
    "SERVICIOS DE SALUD, A TODAS LAS PERSONAS, INDEPENDIENTEMENTE DE LA CAPACIDAD DE PAGO»."
)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


def _motor(monkeypatch, glosa: str, eps: str) -> tuple[str, str]:
    """(prompt principal que recibió la IA, escrito final)."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    recibido: dict = {}

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        if "BLOQUE 1: DATOS DEL CASO" in user and "user" not in recibido:
            recibido["user"] = user
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA POR LAS RAZONES QUE SE EXPONEN. "
            f"{ORACION_DEL_168} POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        return (
            f"<paciente>N/A</paciente><accion>REVISAR</accion><argumento>{escrito}</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="INICIAL",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS9951901000",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return recibido.get("user", ""), r.dictamen or ""


@pytest.mark.parametrize(
    "glosa,eps,viene",
    [
        (GLOSA_N19, "NUEVA EPS", False),
        (GLOSA_CIT4, "SANITAS", True),
        (GLOSA_ATENCION_DE_URGENCIAS, "SANITAS", True),
        (GLOSA_AMBULATORIA, "SANITAS", False),
        (GLOSA_SOLO_SIN_AUTORIZACION, "SANITAS", False),
    ],
    ids=["n19", "cit4_urgencias", "atencion_de_urgencias", "ambulatoria", "solo_sin_autorizacion"],
)
def test_el_motor_completo_ofrece_y_deja_lo_mismo(monkeypatch, glosa, eps, viene):
    prompt, escrito = _motor(monkeypatch, glosa, eps)
    assert prompt, "la IA falsa no recibió el prompt principal"
    assert (TEXTO_LITERAL_DEL_168 in prompt) is viene
    assert ("ARTÍCULO 168" in escrito.upper()) is viene, escrito[:600]
