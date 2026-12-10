"""La urgencia en FOMAG, el Dispensario y la Policía: el art. 14 de la Ley 1751, no el
art. 168 de la Ley 100 (decisión de Yesid del 14-10-2026).

La pregunta (hallazgo H09 de la batería b5dd0fd1): «FOMAG (y los demás regímenes
que el art. 279 de la Ley 100 deja por fuera de esa ley): en una urgencia sin
autorización, hoy el escrito se defiende con el art. 168 de la Ley 100. ¿Con qué se
defiende?»

La respuesta de Yesid: «Art. 14 de la Ley 1751 — La Ley Estatutaria 1751 rige para
todos: su art. 14 dice que la urgencia no requiere autorización. El art. 168 de la
Ley 100 deja de citarse en FOMAG y en los demás regímenes del art. 279.»

Lo que se prueba aquí:

- Qué regímenes son del art. 279 para el motor: el Magisterio (FOMAG), y las
  Fuerzas Militares y la Policía (el Dispensario y la Policía). El PPL y las ARL
  no lo son, y con ellos no cambia nada.
- El prompt (MG-05: «el prompt y la red deciden igual»): en esos regímenes el user
  prompt ya no le ofrece el art. 168 (texto literal, renglón del caso, argumento
  preparado, aviso de expediente, agente jurídico; desde la revisión en contra del
  14-10, R279-03, tampoco el resumen de la familia AU del catálogo), y en una
  urgencia le da el art. 14 de la Ley 1751, sin comillas: el motor no tiene su texto
  literal (en el corpus solo están los arts. 1, 2, 15 y 17 de esa ley, y en el
  repositorio no hay una fuente de la que cargarlo). El system prompt es el mismo
  para todos los pagadores y sí nombra el art. 168: en la regla de FF.MM. del módulo
  AU, para decir que en esos regímenes no se cita; en el caso (A) del módulo AU y en
  tres textos comunes (norma inexistente, urgencia sin historia clínica, cláusula
  anti-ratificación de urgencias), con la salvedad de esos regímenes, y en la regla
  de los migrantes no afiliados, que es otro tema. Eso se prueba en
  `test_la_urgencia_en_los_regimenes_del_279_revision.py`.
- La red del art. 168: en esos regímenes no reescribe la cita. Su frase de
  reemplazo («las reglas generales del Sistema General de Seguridad Social en
  Salud») es justo el sistema del que el art. 279 los deja por fuera.
- El freno: si la IA cita el art. 168 de todos modos, segundo intento con el art.
  14 de la Ley 1751 y, si insiste, NO LISTO (como MG-01).
- La lista fija de «citas inventadas» ya no borra la oración con «ART. 14 DE LA
  LEY 1751», y el revisor de citas no lo marca como atribución falsa.

Los escritos de N12 son los de la batería b5dd0fd1 (caso inventado, sin
pacientes).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_CASOS = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text(encoding="utf-8"))[
        "casos"
    ]
}
GLOSA_N12 = _CASOS["N12"]["glosa"]
# Una glosa de autorización que no es de urgencias (como la de N09).
GLOSA_AMBULATORIA = (
    "AU0802 - Apoyos diagnósticos no corresponden a los autorizados - LA AUTORIZACION "
    "APORTADA CORRESPONDE A ECOGRAFIA DE ABDOMEN Y SE FACTURA TOMOGRAFIA DE ABDOMEN "
    "AMBULATORIA - CUPS 879410 - TOMOGRAFIA COMPUTADA DE ABDOMEN - Valor objetado: $ 250.000"
)

# Los tres escritos de N12 de la batería b5dd0fd1, tal como los devolvió la IA.
N12_1 = (
    "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE AUTORIZACIÓN, INTERPUESTA POR FOMAG, "
    "RESPECTO DEL ELECTROCARDIOGRAMA DE RITMO O DE SUPERFICIE FACTURADO CON CUPS 895100, POR "
    "VALOR OBJETADO DE $ 38.200. LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL PROCEDIMIENTO NO "
    "QUIRÚRGICO NO CORRESPONDE AL AUTORIZADO NO SE AJUSTA A LA NORMATIVA VIGENTE, YA QUE LA "
    "ATENCIÓN DE URGENCIAS NO REQUIERE AUTORIZACIÓN PREVIA Y LA CIRCULAR EXTERNA 004/2025 DE "
    "FOMAG CONFIRMA QUE LOS DOCENTES NO DEBEN PRESENTAR AUTORIZACIÓN PARA PROCEDIMIENTOS "
    "MÉDICOS. EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD Y PROTECCIÓN "
    "SOCIAL, EL ARTÍCULO 168 DE LA LEY 100 DE 1993 «LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER "
    "PRESTADA EN FORMA OBLIGATORIA … SU PRESTACIÓN NO REQUIERE CONTRATO NI ORDEN PREVIA», Y LA "
    "LEY 91 DE 1989 ESTABLECE EL DERECHO A LA COBERTURA DE LOS BENEFICIARIOS DEL MAGISTERIO. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N12_2 = (
    "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE FALTA DE AUTORIZACIÓN PREVIA, DADO QUE "
    "EL PACIENTE INGRESÓ POR URGENCIAS CON TRIAGE II Y SE REALIZÓ UN ELECTROCARDIOGRAMA DE "
    "RITMO O DE SUPERFICIE FACTURADO CON CUPS 895100, CON UN VALOR OBJETADO DE $ 38.200, "
    "RESULTANDO INAPLICABLE LA EXIGENCIA DE AUTORIZACIÓN EN EL MARCO DE LA ATENCIÓN INICIAL DE "
    "URGENCIAS. EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD Y DE LO "
    "ESTABLECIDO EN EL ARTÍCULO 168 DE LA LEY 100 DE 1993, SE REAFIRMA QUE LA ATENCIÓN INICIAL "
    "DE URGENCIAS NO REQUIERE AUTORIZACIÓN PREVIA. ADEMÁS, EL DECRETO 3752 DE 2003, QUE REGULA "
    "EL PLAN DE SALUD DEL MAGISTERIO, CONFIRMA QUE LOS DOCENTES Y SUS BENEFICIARIOS NO ESTÁN "
    "SUJETOS A TRÁMITES DE AUTORIZACIÓN ADICIONALES. POR LO EXPUESTO, SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
N12_3 = (
    "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE AUTORIZACIÓN PREVIA REQUERIDA, DADO QUE "
    "EL PACIENTE INGRESÓ POR URGENCIAS CON TRIAGE II Y SE REALIZÓ UN ELECTROCARDIOGRAMA DE "
    "RITMO O DE SUPERFICIE CUPS 895100, EL CUAL NO REQUIERE AUTORIZACIÓN PREVIA SEGÚN LA "
    "NORMATIVA VIGENTE. EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD Y "
    "PROTECCIÓN SOCIAL, QUE ESTABLECE LAS CAUSALES DE GLOSA Y PROHÍBE EXIGIR AUTORIZACIONES "
    "PREVIAS EN URGENCIAS; Y DE ACUERDO CON EL ARTÍCULO 168 DE LA LEY 100 DE 1993, QUE DISPONE "
    "QUE LA ATENCIÓN INICIAL DE URGENCIAS SE PRESTA SIN CONTRATO NI ORDEN PREVIA; ASÍ COMO CON "
    "EL DECRETO 3752 DE 2003, QUE REGLAMENTA EL PLAN DE SALUD DEL MAGISTERIO Y NO IMPLICA "
    "REQUISITOS DE AUTORIZACIÓN ADICIONAL. POR LO EXPUESTO Y CON BASE EN RESOLUCIÓN 2284/2023, "
    "ARTÍCULO 168 LEY 100 DE 1993, DECRETO 3752 DE 2003, SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)
# Lo que pide la decisión: la urgencia con el art. 14 de la Ley 1751, sin comillas.
# Con «ART.» a propósito: es la forma que la lista fija borraba.
CON_EL_14 = (
    "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE AUTORIZACIÓN, INTERPUESTA POR FOMAG, "
    "RESPECTO DEL ELECTROCARDIOGRAMA DE RITMO O DE SUPERFICIE FACTURADO CON CUPS 895100, POR "
    "VALOR OBJETADO DE $ 38.200. LA PROPIA GLOSA DICE QUE EL SERVICIO SE PRESTÓ EN LA ATENCIÓN "
    "DE URGENCIAS, Y LA ATENCIÓN DE URGENCIA NO REQUIERE AUTORIZACIÓN: ASÍ LO DISPONE EL ART. "
    "14 DE LA LEY 1751 DE 2015, LEY ESTATUTARIA QUE RIGE PARA TODOS LOS REGÍMENES, INCLUIDO EL "
    "DEL MAGISTERIO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
FRASE_DEL_14 = "ASÍ LO DISPONE EL ART. 14 DE LA LEY 1751 DE 2015"
MOTIVO = "Cita el art. 168 de la Ley 100 a un régimen que el art. 279 deja por fuera de esa ley"
REGIMENES_DEL_279 = ("FOMAG", "DISPENSARIO MEDICO", "POLICIA NACIONAL")


# ── 1. Qué regímenes son del art. 279 ─────────────────────────────────────
@pytest.mark.parametrize(
    "eps, contiene",
    [
        ("FOMAG", "MAGISTERIO"),
        ("DISPENSARIO MEDICO", "DISPENSARIO"),
        ("DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA", "DISPENSARIO"),
        ("POLICIA NACIONAL", "POLIC"),
        ("POLICÍA NACIONAL", "POLIC"),
    ],
)
def test_son_del_279(eps, contiene):
    from app.services.glosa_ia_prompts import regimen_del_art_279

    assert contiene in regimen_del_art_279(eps, GLOSA_N12)


@pytest.mark.parametrize("eps", ["PPL", "POSITIVA", "ARL SURA", "NUEVA EPS", "FAMISANAR EPS"])
def test_control_el_ppl_las_arl_y_las_eps_no_son_del_279(eps):
    from app.services.glosa_ia_prompts import regimen_del_art_279

    assert regimen_del_art_279(eps, GLOSA_N12) == ""


def test_control_la_previsora_del_soat_no_es_el_magisterio():
    from app.services.glosa_ia_prompts import regimen_del_art_279

    assert regimen_del_art_279("LA PREVISORA S.A.", "ACCIDENTE DE TRANSITO - SOAT") == ""


# ── 2. La regla: el art. 168 no viene al caso en esos regímenes ───────────
def test_el_168_no_viene_al_caso_en_el_magisterio_aunque_sea_urgencia():
    from app.services.glosa_ia_prompts import (
        el_art_168_viene_al_caso,
        la_urgencia_viene_al_caso,
        regimen_del_art_279,
    )

    regimen = regimen_del_art_279("FOMAG", GLOSA_N12)
    assert not el_art_168_viene_al_caso(GLOSA_N12, regimen)
    assert la_urgencia_viene_al_caso(GLOSA_N12), "la urgencia sí viene al caso"


def test_control_sin_regimen_o_en_el_ppl_sigue_como_antes():
    from app.services.glosa_ia_prompts import el_art_168_viene_al_caso, regimen_propio

    assert el_art_168_viene_al_caso(GLOSA_N12)
    assert el_art_168_viene_al_caso(GLOSA_N12, regimen_propio("PPL", GLOSA_N12))
    assert el_art_168_viene_al_caso(GLOSA_N12, "")


# ── 3. El prompt ───────────────────────────────────────────────────────────
def _prompt(eps: str, glosa: str = GLOSA_N12, codigo: str = "AU2302") -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    return build_user_prompt(texto_glosa=glosa.upper(), contexto_pdf="", codigo=codigo, eps=eps)


@pytest.mark.parametrize("eps", REGIMENES_DEL_279)
def test_el_prompt_no_le_da_el_168_y_le_da_el_14(eps):
    p = _prompt(eps)
    assert "Art. 168 Ley 100 de 1993: «" not in p, "el texto literal del 168"
    assert "VIENE AL CASO EN ESTA GLOSA]" not in p.replace("NO VIENE AL CASO", "")
    assert "(ART. 168 LEY 100/1993)" not in p, "el argumento preparado que cita el 168"
    assert "(Art. 168 Ley 100)" not in p, "el aviso de expediente"
    assert "art. 14 de la Ley Estatutaria 1751 de 2015" in p
    # Sin comillas: el motor no tiene el texto literal del art. 14.
    assert "sin comillas" in p


@pytest.mark.parametrize("eps", ["NUEVA EPS", "PPL"])
def test_control_a_una_eps_y_al_ppl_les_sigue_llegando_el_168(eps):
    p = _prompt(eps)
    assert "Art. 168 Ley 100 de 1993: «" in p
    assert "[ART. 168 DE LA LEY 100 (URGENCIAS) — VIENE AL CASO EN ESTA GLOSA]" in p
    assert "art. 14 de la Ley Estatutaria 1751 de 2015" not in p


def test_sin_urgencia_en_el_magisterio_ni_el_168_ni_el_14():
    p = _prompt("FOMAG", GLOSA_AMBULATORIA, "AU0802")
    assert "Art. 168 Ley 100 de 1993: «" not in p
    assert "NO VIENE AL CASO EN ESTA GLOSA]" in p
    assert "art. 279 de la Ley 100" in p
    assert "art. 14 de la Ley Estatutaria 1751" not in p


def test_el_modulo_au_ya_no_dice_que_el_anclaje_de_ffmm_es_el_168():
    from app.services.glosa_ia_prompts import SYSTEM_AU

    assert "El anclaje de urgencias es el Art. 168" not in SYSTEM_AU
    assert "Art. 279 de la Ley 100/1993" in SYSTEM_AU
    assert "Art. 14 de la Ley Estatutaria 1751 de 2015" in SYSTEM_AU


def test_el_art_14_de_la_ley_1751_no_esta_en_el_corpus_con_texto():
    """Si un día se carga, hay que quitar «sin comillas» del prompt (MG-08)."""
    from app.services.normativa_completa import LEYES

    assert "14" not in LEYES["LEY 1751 DE 2015"]["articulos"]


# ── 4. El agente jurídico ──────────────────────────────────────────────────
def _agente(eps: str, glosa: str = GLOSA_N12, codigo: str = "AU2302") -> str:
    from app.services.multi_agente import agente_juridico

    r = agente_juridico(codigo, eps, "Inicial", glosa.upper())
    return " | ".join(r["normas_primarias"] + r["jurisprudencia"])


@pytest.mark.parametrize("eps", REGIMENES_DEL_279)
def test_el_agente_juridico_da_el_14_y_no_el_168(eps):
    normas = _agente(eps)
    assert "168" not in normas
    assert "Art. 14 Ley 1751 de 2015" in normas


@pytest.mark.parametrize("eps", ["NUEVA EPS", "PPL"])
def test_control_el_agente_juridico_de_una_eps_y_del_ppl(eps):
    normas = _agente(eps)
    assert "Art. 168 Ley 100 de 1993" in normas
    assert "1751" not in normas


def test_control_la_arl_sigue_sin_el_168():
    assert "168" not in _agente("POSITIVA")


def test_el_agente_sin_urgencia_en_el_magisterio_no_da_ninguno():
    normas = _agente("FOMAG", GLOSA_AMBULATORIA, "AU0802")
    assert "168" not in normas and "1751" not in normas


# ── 5. La red del art. 168 ─────────────────────────────────────────────────
def _red(escrito: str, glosa: str, eps):
    from app.services.glosa_service import _neutralizar_art_168_fuera_de_contexto

    return _neutralizar_art_168_fuera_de_contexto(escrito, texto_glosa=glosa, eps=eps)


@pytest.mark.parametrize("escrito", [N12_1, N12_2, N12_3])
def test_la_red_no_reescribe_el_168_en_el_magisterio(escrito):
    assert _red(escrito, GLOSA_N12, "FOMAG") == escrito


def test_la_red_tampoco_pone_las_reglas_del_sgsss_sin_urgencia_en_el_dispensario():
    cita = "SEGÚN EL ARTÍCULO 168 DE LA LEY 100 DE 1993 EL PAGO PROCEDE."
    salida = _red(cita, GLOSA_AMBULATORIA, "DISPENSARIO MEDICO")
    assert "SISTEMA GENERAL DE SEGURIDAD SOCIAL" not in salida
    assert salida == cita


def test_control_la_red_de_una_eps_sigue_como_antes():
    cita = "SEGÚN EL ARTÍCULO 168 DE LA LEY 100 DE 1993 EL PAGO PROCEDE."
    assert "LAS REGLAS GENERALES DEL SISTEMA" in _red(cita, GLOSA_AMBULATORIA, "NUEVA EPS")
    assert _red(N12_2, GLOSA_N12, "NUEVA EPS") == N12_2
    assert _red(N12_2, GLOSA_N12, None) == N12_2


def test_la_red_quita_el_renglon_del_fundamento_en_el_magisterio():
    from app.services.glosa_service import _neutralizar_art_168_fuera_de_contexto

    html = (
        '<div><div style="x">FUNDAMENTO NORMATIVO — 2 normas más relevantes para este '
        'caso:</div><div style="y">ART. 168 LEY 100 DE 1993<br>DECRETO 3752 DE 2003</div></div>'
    )
    salida = _neutralizar_art_168_fuera_de_contexto(html, texto_glosa=GLOSA_N12, eps="FOMAG")
    assert "168" not in salida and "DECRETO 3752 DE 2003" in salida


# ── 6. El freno ────────────────────────────────────────────────────────────
def _freno(eps: str, texto: str, glosa: str = GLOSA_N12) -> tuple[str, str]:
    from app.services.glosa_service import _el_168_a_un_regimen_del_279

    return _el_168_a_un_regimen_del_279(eps, glosa, texto)


@pytest.mark.parametrize("escrito", [N12_1, N12_2, N12_3])
@pytest.mark.parametrize("eps", REGIMENES_DEL_279)
def test_el_freno_marca_los_tres_escritos_de_n12(escrito, eps):
    regimen, frase = _freno(eps, escrito)
    assert regimen and "168" in frase[:260], frase


@pytest.mark.parametrize("eps", ["NUEVA EPS", "PPL"])
def test_control_el_freno_no_marca_a_una_eps_ni_al_ppl(eps):
    assert _freno(eps, N12_2) == ("", "")


def test_desde_p141_el_freno_marca_a_la_arl():
    """09-12-2026 (P-141, G-73). Yesid: «No se cita en ARL: manda MG-09, que es la regla
    de esas entidades». Antes la ARL estaba en el control de arriba."""
    from app.services.glosa_service import REGIMEN_ARL_SIN_EL_168

    regimen, frase = _freno("POSITIVA", N12_2)
    assert regimen == REGIMEN_ARL_SIN_EL_168
    assert "168" in frase[:260], frase


def test_control_el_freno_no_marca_el_escrito_con_el_14():
    assert _freno("FOMAG", CON_EL_14) == ("", "")


@pytest.mark.parametrize(
    "oracion",
    [
        "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 NO RIGE PARA EL MAGISTERIO.",
        "EL ART. 168 DE LA LEY 100 NO LE APLICA A ESTE RÉGIMEN.",
        "EL ARTÍCULO 279 DE LA LEY 100 EXCEPTÚA AL MAGISTERIO, POR LO QUE SU ARTÍCULO 168 NO "
        "SE INVOCA.",
    ],
)
def test_control_decir_que_el_168_no_le_aplica_no_es_citarlo(oracion):
    assert _freno("FOMAG", oracion) == ("", "")


def test_el_freno_si_marca_cuando_lo_que_no_aplica_es_la_autorizacion():
    oracion = "CONFORME AL ART. 168 DE LA LEY 100 DE 1993, LA AUTORIZACIÓN NO APLICA EN URGENCIAS."
    assert _freno("FOMAG", oracion)[1]


def test_la_marca_es_un_defecto_y_no_un_dato_que_falta():
    from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

    assert MOTIVO in dict((m, t) for t, m in MARCAS_DE_BLOQUEO)
    assert MOTIVO not in MOTIVOS_QUE_SON_DATOS


def test_la_autocritica_no_puede_meter_el_168():
    from app.services.glosa_service import _avisos_de_descarte_de_la_reescritura

    def _avisos(antes: str, despues: str, eps: str) -> list[str]:
        return _avisos_de_descarte_de_la_reescritura(
            antes,
            despues,
            eps=eps,
            texto_glosa=GLOSA_N12,
            evidencia=None,
            user_prompt="",
            valor="",
            cups="",
        )

    assert any("art. 168" in a for a in _avisos(CON_EL_14, N12_2, "FOMAG"))
    assert not any("art. 168" in a for a in _avisos(CON_EL_14, N12_2, "NUEVA EPS"))
    assert not any("art. 168" in a for a in _avisos(N12_1, N12_2, "FOMAG")), (
        "si ya lo citaba, lo marca el freno, no la autocrítica"
    )


# ── 7. La lista fija de citas inventadas y el revisor de citas ────────────
def test_la_lista_fija_ya_no_borra_el_art_14_de_la_ley_1751():
    from app.services.dictamen_postprocesor import quitar_parrafos_con_citas_inventadas

    assert quitar_parrafos_con_citas_inventadas(CON_EL_14) == CON_EL_14


def test_control_la_lista_fija_sigue_con_los_demas():
    from app.services.dictamen_postprocesor import quitar_parrafos_con_citas_inventadas

    texto = CON_EL_14.replace(" SE SOLICITA", " EL ART. 1 DE LA LEY 1751 LO REAFIRMA. SE SOLICITA")
    salida = quitar_parrafos_con_citas_inventadas(texto)
    assert "ART. 1 DE LA LEY 1751" not in salida and FRASE_DEL_14 in salida


@pytest.mark.parametrize(
    "oracion",
    [
        FRASE_DEL_14 + ".",
        "EL ARTÍCULO 14 DE LA LEY 1751 DE 2015 ESTABLECE QUE LA ATENCIÓN DE URGENCIA NO "
        "REQUIERE AUTORIZACIÓN.",
        "LA LEY 1751 DE 2015, EN SU ARTÍCULO 14, DISPONE QUE LA URGENCIA NO REQUIERE AUTORIZACIÓN.",
        "CONFORME AL ARTÍCULO 14 DE LA LEY ESTATUTARIA 1751 DE 2015, LA URGENCIA NO REQUIERE "
        "AUTORIZACIÓN.",
    ],
)
def test_el_revisor_no_marca_el_14_como_atribucion_falsa(oracion):
    from app.services.citation_verifier import verificar_citas

    issues = verificar_citas(oracion, eps="FOMAG")["issues"]
    assert not [i for i in issues if i["tipo"] == "ATRIBUCION_FALSA"], issues
    assert not [i for i in issues if i["severidad"] == "ALTA"], issues


# ── 8. El motor completo, con la IA simulada ──────────────────────────────
_SISTEMAS: list[str] = []


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


def _motor(monkeypatch, eps: str, respuestas: list[str], few_shots=None):
    """(resultado, prompts de usuario) del motor con la IA falsa, para la glosa de N12.

    Los ejemplos van en el system prompt: los de cada llamada quedan en `_SISTEMAS`."""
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
    usuarios: list[str] = []
    _SISTEMAS.clear()
    pendientes = list(respuestas)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        usuarios.append(user)
        _SISTEMAS.append(system)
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
        etapa="INICIAL",
        tabla_excel=GLOSA_N12,
        valor_aceptado="0",
        numero_factura="HUS9951201000",
    )
    r = asyncio.run(
        gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}, few_shots=few_shots)
    )
    return r, usuarios


@pytest.mark.parametrize("eps", REGIMENES_DEL_279)
def test_si_la_ia_insiste_con_el_168_queda_no_listo(monkeypatch, eps):
    r, usuarios = _motor(monkeypatch, eps, [N12_2])
    assert r.bloqueado_para_radicar
    assert MOTIVO in (r.motivos_bloqueo or [])
    reintento = [u for u in usuarios if "TU RESPUESTA ANTERIOR TUVO DEFECTOS" in u]
    assert reintento, "se le pidió un segundo intento"
    assert "art. 14 de la Ley Estatutaria 1751 de 2015" in reintento[0]
    # La red no lo reescribió: el escrito que ve el auditor dice lo que dijo la IA.
    assert "SISTEMA GENERAL DE SEGURIDAD SOCIAL" not in (r.dictamen or "")


def test_si_el_segundo_intento_trae_el_14_sale_sin_ese_motivo(monkeypatch):
    r, _ = _motor(monkeypatch, "FOMAG", [N12_2, CON_EL_14])
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert FRASE_DEL_14 in (r.dictamen or "")
    assert "ARTÍCULO 168" not in (r.dictamen or "")


def test_el_escrito_con_el_14_sale_sin_ese_motivo_y_con_la_oracion(monkeypatch):
    r, _ = _motor(monkeypatch, "FOMAG", [CON_EL_14])
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert FRASE_DEL_14 in (r.dictamen or ""), "la lista fija ya no la borra"
    graves = [
        i
        for i in ((r.verificacion_citas or {}).get("issues") or [])
        if str(i.get("severidad")).upper() == "ALTA"
    ]
    assert not graves, graves


def test_control_a_una_eps_el_168_de_urgencias_le_sigue_saliendo_listo(monkeypatch):
    r, _ = _motor(monkeypatch, "NUEVA EPS", [N12_2.replace("FOMAG", "NUEVA EPS")])
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert "ARTÍCULO 168 DE LA LEY 100" in (r.dictamen or "")


def test_los_ejemplos_que_citan_el_168_no_le_llegan_al_magisterio(monkeypatch):
    ejemplo = "EJEMPLO DE PRUEBA: LA URGENCIA NO REQUIERE AUTORIZACIÓN (ART. 168 LEY 100/1993)."
    otro = "EJEMPLO DE PRUEBA SIN ESA NORMA: LA ENTIDAD DEBE PRECISAR SU OBJECIÓN."
    _motor(monkeypatch, "FOMAG", [CON_EL_14], few_shots=[ejemplo, otro])
    assert ejemplo not in _SISTEMAS[0] and otro in _SISTEMAS[0]
    _motor(monkeypatch, "NUEVA EPS", [CON_EL_14], few_shots=[ejemplo, otro])
    assert ejemplo in _SISTEMAS[0], "control: a una EPS sí le llega"


# ── 9. Las plantillas del banco ────────────────────────────────────────────
def test_la_plantilla_que_cita_el_168_no_se_le_sirve_al_magisterio():
    from app.services.few_shot_gold import _cita_el_168_sin_venir_al_caso

    plantilla = "CONFORME AL ARTÍCULO 168 DE LA LEY 100 DE 1993, LA URGENCIA NO REQUIERE ORDEN."
    assert _cita_el_168_sin_venir_al_caso(plantilla, GLOSA_N12, "FOMAG")
    assert not _cita_el_168_sin_venir_al_caso(plantilla, GLOSA_N12, "NUEVA EPS")
    assert not _cita_el_168_sin_venir_al_caso(plantilla, GLOSA_N12), "sin entidad, como antes"
