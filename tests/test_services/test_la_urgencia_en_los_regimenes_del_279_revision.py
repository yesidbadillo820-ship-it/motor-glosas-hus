"""La urgencia en FOMAG, el Dispensario y la Policía: lo que encontró la revisión en
contra del 14-10-2026 (R279-01 a R279-04) sobre el arreglo de la decisión de Yesid.

La decisión (14-10-2026, hallazgo H09 de la batería b5dd0fd1). Pregunta: «FOMAG (y
los demás regímenes que el art. 279 de la Ley 100 deja por fuera de esa ley): en una
urgencia sin autorización, hoy el escrito se defiende con el art. 168 de la Ley 100.
¿Con qué se defiende?». Respuesta de Yesid: «Art. 14 de la Ley 1751 — La Ley
Estatutaria 1751 rige para todos: su art. 14 dice que la urgencia no requiere
autorización. El art. 168 de la Ley 100 deja de citarse en FOMAG y en los demás
regímenes del art. 279.»

Lo que encontró la revisión y se prueba aquí:

- R279-01. El freno dejaba pasar el art. 168 usado como fundamento. Tomaba «CONFORME
  AL ART. 168 DE LA LEY 100, NO APLICA LA EXIGENCIA DE AUTORIZACIÓN» como si dijera
  que el artículo no aplica (lo que no aplica es la autorización), y no marcaba
  ninguna oración que nombrara el art. 279 («EN VIRTUD DEL ART. 168…, SIN PERJUICIO
  DEL ART. 279…»). Tampoco reconocía «ARTÍCULOS 168 Y 177», «ARTÍCULO 168º» ni «LEY
  100 DE 1993. ARTÍCULO 168:». Ahora el freno mira cada cita, no la oración entera.
- R279-02. Al revés, marcaba escritos correctos que dicen que el art. 168 no se usa
  con otras palabras («NO SE INVOCA EN ESTE RÉGIMEN», «QUE NO RIGE PARA EL
  MAGISTERIO», «NO ES EL FUNDAMENTO», «ES INAPLICABLE», «(ART. 168) NO RIGE»), lo que
  se le atribuye a la entidad («LA ENTIDAD SE APOYA EN EL ART. 168») y el art. 168 de
  otra norma («DEL CÓDIGO GENERAL DEL PROCESO») cuando la oración nombraba la Ley 100.
- R279-03. La IA seguía recibiendo el art. 168 en tres textos fijos del system prompt
  (la norma inexistente, la urgencia sin historia clínica y la cláusula
  anti-ratificación de urgencias) y en el resumen de la familia AU del catálogo
  («(Art. 168 Ley 100/1993)», con «USA esta definición como fuente de verdad»). La
  mesa de conciliación se lo sugería al auditor para cualquier pagador. Ahora los
  textos fijos llevan la salvedad de esos regímenes; el resumen y la mesa van sin el
  art. 168 cuando el pagador es de uno de ellos.
- R279-04. En una glosa que NO es de urgencia, el art. 168 en esos regímenes pide
  segundo intento y, si la IA insiste, queda NO LISTO (antes la red lo cambiaba sin
  avisar por «las reglas generales del Sistema General de Seguridad Social en
  Salud»). Eso está pendiente de Yesid; las pruebas de abajo fijan el «mientras
  tanto», no una decisión suya.

Los escritos son de la batería b5dd0fd1 (casos inventados, sin pacientes), con las
oraciones que armó la revisión en contra.
"""

from __future__ import annotations

import asyncio

import pytest

from tests.test_services.test_la_urgencia_en_los_regimenes_del_279 import (
    _CASOS,
    CON_EL_14,
    GLOSA_N12,
    MOTIVO,
    REGIMENES_DEL_279,
    _SinExpediente,
)

GLOSA_N10 = _CASOS["N10"]["glosa"]
# La glosa de N12 con un código AU que no está en el catálogo: toma el resumen de la
# familia AU, el que trae «(Art. 168 Ley 100/1993)».
GLOSA_AU0301 = GLOSA_N12.replace("AU2302 - Procedimiento no quirúrgico", "AU0301 - Honorarios")

_ENCABEZADO_N12 = (
    "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE FALTA DE AUTORIZACIÓN, APLICADA "
    "SOBRE EL ELECTROCARDIOGRAMA DE RITMO O DE SUPERFICIE CON CÓDIGO 895100 POR VALOR "
    "OBJETADO DE $ 38.200. LA PROPIA ENTIDAD ESCRIBE EN LA GLOSA QUE EL PACIENTE INGRESÓ POR "
    "URGENCIAS. "
)
_PETICION = " POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
# R279-01 (1): el art. 168 como fundamento, con «NO APLICA» detrás.
N12_CONFORME_AL_168 = (
    _ENCABEZADO_N12 + "CONFORME AL ART. 168 DE LA LEY 100 DE 1993, NO APLICA LA EXIGENCIA DE "
    "AUTORIZACIÓN PREVIA EN LA ATENCIÓN INICIAL DE URGENCIAS." + _PETICION
)
# R279-01 (2): la oración que nombra el art. 279 y aun así usa el 168.
N12_AUNQUE_EL_279 = (
    _ENCABEZADO_N12 + "AUNQUE EL ART. 279 DE LA LEY 100 DE 1993 EXCEPTÚA A ESTE RÉGIMEN, EL "
    "ART. 168 DE LA MISMA LEY ES APLICABLE PORQUE OBLIGA A TODO PRESTADOR A ATENDER LA "
    "URGENCIA SIN CONTRATO NI ORDEN PREVIA." + _PETICION
)
# R279-02: un escrito correcto, fundado en el art. 14, que dice que el 168 no se invoca.
N12_NO_SE_INVOCA = (
    _ENCABEZADO_N12 + "EL ART. 14 DE LA LEY 1751 DE 2015 ESTABLECE QUE PARA ACCEDER A LA "
    "ATENCIÓN DE URGENCIA NO SE REQUIERE NINGÚN TIPO DE AUTORIZACIÓN ADMINISTRATIVA ENTRE EL "
    "PRESTADOR Y LA ENTIDAD. EL ART. 168 DE LA LEY 100 DE 1993 NO SE INVOCA EN ESTE RÉGIMEN, "
    "QUE ESTÁ EXCEPTUADO DE ESA LEY." + _PETICION
)
# R279-01 (3) y R279-04: el escrito real N10-1 (Policía, CO0801, no es urgencia) con
# la oración que armó la revisión.
_N10_1 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYO DIAGNÓSTICO, INTERPUESTA POR LA "
    "POLICIA NACIONAL, RESPECTO DEL ESTUDIO DE RESONANCIA MAGNÉTICA DE CEREBRO CON CUPS 883101, "
    "POR VALOR OBJETADO DE $ 640.000, DADO QUE EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA "
    "NACIONAL INCLUYE ESE PROCEDIMIENTO Y NO EXISTE FUNDAMENTO LEGAL PARA EXCLUIRLO. EN VIRTUD "
    "DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE LOS CÓDIGOS TAXATIVOS DE "
    "GLOSA Y REQUIERE PRUEBA DE EXCLUSIÓN, Y DE ACUERDO CON EL ARTÍCULO 2 DE LA LEY 1751/2015, "
    "QUE GARANTIZA EL DERECHO FUNDAMENTAL A LA SALUD, ASÍ COMO EL DECRETO 1795/2000, QUE REGULA "
    "EL SUBSISTEMA DE SALUD DE LA POLICÍA NACIONAL, SE RECHAZA LA EXCLUSIÓN DEL APOYO "
    "DIAGNÓSTICO, Y SE MANTIENE LA COBERTURA CONFORME A LA NORMATIVA VIGENTE.{extra} POR LO "
    "EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
FRASE_N10_279 = (
    "ADEMÁS, EN VIRTUD DEL ART. 168 DE LA LEY 100 DE 1993, SIN PERJUICIO DEL ART. 279 DE LA "
    "MISMA LEY, EL PRESTADOR NO REQUERÍA CONTRATO NI ORDEN PREVIA PARA ATENDER AL PACIENTE."
)
N10_CON_EL_279 = _N10_1.format(extra=" " + FRASE_N10_279)
N10_REAL = _N10_1.format(extra="")


def _freno(eps: str, texto: str, glosa: str = GLOSA_N12) -> str:
    from app.services.glosa_service import _el_168_a_un_regimen_del_279

    return _el_168_a_un_regimen_del_279(eps, glosa, texto)[1]


# ── R279-01: lo que el freno debe marcar ──────────────────────────────────
@pytest.mark.parametrize(
    "oracion",
    [
        # Las cinco redacciones de la revisión.
        "CONFORME AL ART. 168 DE LA LEY 100 DE 1993, NO APLICA LA EXIGENCIA DE AUTORIZACIÓN "
        "PREVIA EN LA ATENCIÓN INICIAL DE URGENCIAS.",
        "SEGÚN EL ARTÍCULO 168 DE LA LEY 100 DE 1993, NO SE APLICA EL REQUISITO DE AUTORIZACIÓN "
        "A LA ATENCIÓN INICIAL DE URGENCIAS.",
        "DE ACUERDO CON EL ART. 168 DE LA LEY 100/1993 NO RIGE LA AUTORIZACIÓN PREVIA PARA LA "
        "ATENCIÓN DE URGENCIAS.",
        "EN VIRTUD DEL ART. 168 DE LA LEY 100, SIN PERJUICIO DEL ART. 279, LA URGENCIA NO "
        "REQUIERE AUTORIZACIÓN.",
        "AUNQUE EL ART. 279 DE LA LEY 100 DE 1993 EXCEPTÚA A ESTE RÉGIMEN, EL ART. 168 DE LA "
        "MISMA LEY ES APLICABLE PORQUE OBLIGA A TODO PRESTADOR A ATENDER LA URGENCIA.",
        FRASE_N10_279,
        # Las formas de la cita que no reconocía.
        "CONFORME A LOS ARTÍCULOS 168 Y 177 DE LA LEY 100 DE 1993, LA URGENCIA NO REQUIERE "
        "AUTORIZACIÓN.",
        "EL ARTÍCULO 168º DE LA LEY 100 DE 1993 DISPONE QUE LA URGENCIA NO REQUIERE AUTORIZACIÓN.",
        "ASÍ LO DISPONE LA LEY 100 DE 1993. ARTÍCULO 168: LA ATENCIÓN DE URGENCIAS NO REQUIERE "
        "ORDEN PREVIA.",
        "EL ARTÍCULO 168 ESTABLECE QUE LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN "
        "FORMA OBLIGATORIA.",
        # Negaciones que no lo son.
        "EL ART. 168 DE LA LEY 100 DE 1993, NO APLICA LA EXIGENCIA DE AUTORIZACIÓN.",
        "AUNQUE EL ART. 168 DE LA LEY 100 NO APLICA DIRECTAMENTE, SU CONTENIDO ES ORIENTADOR.",
        "SI BIEN EL ART. 168 DE LA LEY 100 NO RIGE PARA EL MAGISTERIO, SE APLICA POR ANALOGÍA.",
        "EL ART. 168 DE LA LEY 100 TAMPOCO EXIGE AUTORIZACIÓN.",
        "A DIFERENCIA DE LO QUE SOSTIENE LA ENTIDAD, EL ART. 168 DE LA LEY 100 DISPONE QUE LA "
        "URGENCIA NO REQUIERE AUTORIZACIÓN.",
    ],
)
@pytest.mark.parametrize("eps", ["FOMAG", "DISPENSARIO MEDICO"])
def test_el_freno_marca_el_168_usado_como_fundamento(oracion, eps):
    assert "168" in _freno(eps, oracion)


def test_el_freno_marca_aunque_otra_oracion_diga_que_no_rige():
    """Se mira cada cita: la que lo niega no salva a la que lo usa."""
    texto = (
        "EL ART. 168 DE LA LEY 100 NO RIGE PARA EL MAGISTERIO. CONFORME AL ART. 168 DE LA LEY "
        "100, LA URGENCIA NO REQUIERE ORDEN PREVIA."
    )
    assert _freno("FOMAG", texto).startswith("CONFORME AL ART. 168")


def test_la_cita_partida_en_dos_oraciones_se_muestra_entera():
    frase = _freno("FOMAG", "LEY 100 DE 1993. ARTÍCULO 168: LA URGENCIA NO REQUIERE ORDEN.")
    assert frase.startswith("LEY 100 DE 1993. ARTÍCULO 168")


# ── R279-02: lo que el freno no debe marcar ───────────────────────────────
@pytest.mark.parametrize(
    "oracion",
    [
        "EL ART. 168 DE LA LEY 100 DE 1993 NO SE INVOCA EN ESTE RÉGIMEN, QUE ESTÁ EXCEPTUADO DE "
        "ESA LEY.",
        "LA URGENCIA NO SE DEFIENDE CON EL ART. 168 DE LA LEY 100, QUE NO RIGE PARA EL MAGISTERIO.",
        "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 NO ES EL FUNDAMENTO EN ESTE RÉGIMEN; LO ES EL "
        "ARTÍCULO 14 DE LA LEY 1751 DE 2015.",
        "AUNQUE EL ART. 168 DE LA LEY 100 NO LE SEA APLICABLE A ESTE RÉGIMEN, EL ART. 14 DE LA "
        "LEY 1751 DE 2015 LO RESUELVE.",
        "LA LEY 100 DE 1993 (ART. 168) NO RIGE PARA EL MAGISTERIO.",
        "EL ART. 168 DE LA LEY 100 ES INAPLICABLE AL MAGISTERIO.",
        "EL ART. 168 DE LA LEY 100 RESULTA INAPLICABLE.",
        "A DIFERENCIA DEL RÉGIMEN GENERAL (ART. 168 LEY 100), EN EL MAGISTERIO RIGE EL ART. 14 "
        "DE LA LEY 1751.",
        "LA ENTIDAD SE APOYA EN EL ART. 168 DE LA LEY 100 PARA EXIGIR LA AUTORIZACIÓN.",
        "LA ENTIDAD INVOCA EL ART. 168 DE LA LEY 100, QUE NO RIGE PARA EL MAGISTERIO.",
        "EL ARTÍCULO 168 DEL CÓDIGO GENERAL DEL PROCESO, EN CONCORDANCIA CON LA LEY 100, "
        "PERMITE RECHAZAR PRUEBAS.",
        "SE OBJETA CON BASE EN EL ART. 168 DEL CPACA; LA LEY 100 NO APLICA.",
        "EN ESTE RÉGIMEN NO SE INVOCA EL ART. 168 DE LA LEY 100, SINO EL ART. 14 DE LA LEY 1751 "
        "DE 2015.",
        "AL MAGISTERIO NO LE APLICA EL ART. 168 DE LA LEY 100 DE 1993.",
        "LA LEY 100 DE 1993 NO RIGE PARA EL MAGISTERIO, POR LO QUE SU ART. 168 TAMPOCO.",
        "EL ARTÍCULO 168 DE LA LEY 100, POR EXPRESA EXCLUSIÓN DEL ARTÍCULO 279 DE LA MISMA LEY, "
        "NO RIGE PARA EL MAGISTERIO.",
        "EN LUGAR DEL ART. 168 DE LA LEY 100, SE INVOCA EL ART. 14 DE LA LEY 1751 DE 2015.",
        "ASÍ LO DISPONE LA LEY 100 DE 1993. EL ARTÍCULO 168 DEL CÓDIGO GENERAL DEL PROCESO "
        "REGULA OTRA COSA.",
    ],
)
@pytest.mark.parametrize("eps", ["FOMAG", "DISPENSARIO MEDICO"])
def test_el_freno_no_marca_lo_que_no_usa_el_168(oracion, eps):
    assert _freno(eps, oracion) == ""


@pytest.mark.parametrize("eps", ["NUEVA EPS", "PPL"])
def test_control_fuera_del_279_el_freno_no_mira(eps):
    assert _freno(eps, N12_CONFORME_AL_168) == ""


def test_desde_p141_la_arl_tambien_entra():
    """09-12-2026 (P-141, G-73): «No se cita en ARL: manda MG-09». La ARL estaba en el
    control de arriba."""
    assert "168" in _freno("POSITIVA", N12_CONFORME_AL_168)


# ── El motor completo, con la IA simulada (repite el mismo escrito) ──────
def _motor(monkeypatch, eps: str, glosa: str, escrito: str):
    """(resultado, prompts de usuario) del motor con una IA falsa que siempre devuelve
    `escrito`. Como `_motor` de la prueba del 279, con la glosa como parámetro."""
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

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        usuarios.append(user)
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
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS9951201000",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, usuarios


def _pidio_el_14(usuarios: list[str]) -> bool:
    return any(
        "TU RESPUESTA ANTERIOR TUVO DEFECTOS" in u
        and "art. 14 de la Ley Estatutaria 1751 de 2015" in u
        for u in usuarios
    )


@pytest.mark.parametrize("eps", ["FOMAG", "DISPENSARIO MEDICO"])
def test_motor_conforme_al_168_no_aplica_la_exigencia_queda_no_listo(monkeypatch, eps):
    """R279-01 (1): antes salía en una llamada, sin segundo intento, y LISTO."""
    r, usuarios = _motor(monkeypatch, eps, GLOSA_N12, N12_CONFORME_AL_168)
    assert _pidio_el_14(usuarios)
    assert r.bloqueado_para_radicar and MOTIVO in (r.motivos_bloqueo or [])


@pytest.mark.parametrize("eps", ["FOMAG", "DISPENSARIO MEDICO"])
def test_motor_el_168_aplicable_aunque_nombre_el_279_queda_no_listo(monkeypatch, eps):
    """R279-01 (2): antes el segundo intento lo pedía «OBLIGA A», y salía LISTO."""
    r, usuarios = _motor(monkeypatch, eps, GLOSA_N12, N12_AUNQUE_EL_279)
    assert _pidio_el_14(usuarios)
    assert MOTIVO in (r.motivos_bloqueo or [])


@pytest.mark.parametrize("eps", ["FOMAG", "DISPENSARIO MEDICO"])
def test_motor_el_escrito_que_dice_que_el_168_no_se_invoca_sale_sin_ese_motivo(monkeypatch, eps):
    """R279-02: antes, dos llamadas y NO LISTO por un escrito correcto."""
    r, usuarios = _motor(monkeypatch, eps, GLOSA_N12, N12_NO_SE_INVOCA)
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert not _pidio_el_14(usuarios)
    assert "NO SE INVOCA EN ESTE RÉGIMEN" in (r.dictamen or "")


def test_motor_control_el_escrito_con_el_14_sigue_igual(monkeypatch):
    r, _ = _motor(monkeypatch, "FOMAG", GLOSA_N12, CON_EL_14)
    assert MOTIVO not in (r.motivos_bloqueo or [])


def test_motor_n10_policia_el_168_con_el_279_no_llega_al_papel_en_silencio(monkeypatch):
    """R279-01 (3) y R279-04. N10 es de la Policía y no es urgencia.

    2f9e0868: la red cambiaba el art. 168 por «las reglas generales del Sistema General
    de Seguridad Social en Salud» y salía LISTO. 86a357b0: la red ya no lo cambia en
    los regímenes del 279 y el freno lo dejaba pasar por nombrar el art. 279: el art.
    168 llegaba al papel y salía LISTO. Ahora el freno lo marca: segundo intento y, si
    la IA insiste, NO LISTO. Que en una glosa que no es de urgencia sea NO LISTO y no
    la red de antes es el «mientras tanto» de una pregunta abierta para Yesid
    (R279-04), no una decisión suya. El segundo intento no le ofrece el art. 14: la
    entidad no escribe que fuera una urgencia (MG-05, como el renglón del caso).
    """
    r, usuarios = _motor(monkeypatch, "POLICIA NACIONAL", GLOSA_N10, N10_CON_EL_279)
    assert not _pidio_el_14(usuarios), "no es urgencia: no se le ofrece el art. 14"
    reintento = [u for u in usuarios if "TU RESPUESTA ANTERIOR TUVO DEFECTOS" in u]
    assert reintento and "esta glosa no es de una urgencia" in reintento[0]
    assert r.bloqueado_para_radicar and MOTIVO in (r.motivos_bloqueo or [])
    assert "SISTEMA GENERAL DE SEGURIDAD SOCIAL" not in (r.dictamen or "")


def test_motor_n10_real_sin_el_168_sigue_sin_ese_motivo(monkeypatch):
    r, _ = _motor(monkeypatch, "POLICIA NACIONAL", GLOSA_N10, N10_REAL)
    assert MOTIVO not in (r.motivos_bloqueo or [])


# ── R279-03: lo que recibe la IA ──────────────────────────────────────────
def test_los_tres_textos_fijos_del_system_prompt_llevan_la_salvedad():
    from app.services.glosa_ia_prompts import SYSTEM_BASE

    plano = " ".join(SYSTEM_BASE.split())
    inexistente = plano[plano.index("NORMA QUE CITA LA ENTIDAD Y NO EXISTE") :][:900]
    assert "Dispensario, Policía y FOMAG el Art. 168 no se cita" in inexistente
    sin_hc = plano[plano.index("NETAMENTE NORMATIVO") :][:300]
    assert "FOMAG, el Art. 14 de la Ley 1751/2015 en lugar del Art. 168" in sin_hc
    clausula = plano[plano.index("• URGENCIAS: ") :][:500]
    assert "FOMAG esta cláusula no se usa con el Art. 168" in clausula
    assert "sin comillas" in inexistente and "sin comillas" in sin_hc
    assert "sin comillas" in clausula


@pytest.mark.parametrize("prefijo", ["AU", "CO", "TA", "SO", "FA", "CL"])
def test_control_el_system_prompt_sigue_igual_para_todos_los_pagadores(prefijo):
    """La salvedad es texto fijo: no rompe la caché del system prompt."""
    from app.services.glosa_ia_prompts import get_system_prompt

    p1 = get_system_prompt(prefijo=prefijo, eps="FAMISANAR EPS")
    p2 = get_system_prompt(prefijo=prefijo, eps="NUEVA EPS")
    assert p1[:2000] == p2[:2000]


def _prompt(eps: str, glosa: str, codigo: str) -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    return build_user_prompt(texto_glosa=glosa.upper(), contexto_pdf="", codigo=codigo, eps=eps)


@pytest.mark.parametrize("eps", REGIMENES_DEL_279)
def test_el_resumen_au_del_catalogo_va_sin_el_168(eps):
    p = _prompt(eps, GLOSA_AU0301, "AU0301")
    assert "Las urgencias NO requieren autorización previa." in p
    assert "(Art. 168 Ley 100/1993)" not in p


@pytest.mark.parametrize("eps", ["NUEVA EPS", "PPL"])
def test_control_a_una_eps_y_al_ppl_el_resumen_au_les_sigue_llegando_igual(eps):
    p = _prompt(eps, GLOSA_AU0301, "AU0301")
    assert "Las urgencias NO requieren autorización previa (Art. 168 Ley 100/1993)." in p


def test_quitar_el_168_entre_parentesis():
    from app.services.glosa_ia_prompts import sin_el_168_entre_parentesis

    texto = "Constancia de urgencia si aplica (Art. 168 Ley 100)"
    assert sin_el_168_entre_parentesis(texto, "MAGISTERIO") == "Constancia de urgencia si aplica"
    assert sin_el_168_entre_parentesis(texto, "") == texto
    assert sin_el_168_entre_parentesis(texto, None) == texto
    assert sin_el_168_entre_parentesis("", "MAGISTERIO") == ""
    assert sin_el_168_entre_parentesis("X (ART. 168 LEY 100/1993).", "MAGISTERIO") == "X."


class _Consulta:
    def __init__(self, registro):
        self._registro = registro

    def filter(self, *a, **k):
        return self

    def limit(self, *a, **k):
        return self

    def first(self):
        return self._registro

    def all(self):
        return []


class _Base:
    def __init__(self, registro):
        self._registro = registro

    def query(self, *a, **k):
        return _Consulta(self._registro)


def _audiencia(eps: str, codigo: str = "AU2302") -> dict:
    from types import SimpleNamespace

    from app.services.conciliador_ia import preparar_audiencia

    registro = SimpleNamespace(id=1, codigo_glosa=codigo, eps=eps, valor_objetado=38200)
    return preparar_audiencia(_Base(registro), 1)


@pytest.mark.parametrize("eps", REGIMENES_DEL_279)
def test_la_mesa_de_conciliacion_no_le_sugiere_el_168_a_esos_regimenes(eps):
    a = _audiencia(eps)
    sugerido = " ".join(c["respuesta_sugerida"] for c in a["contraargumentos"])
    assert "Art. 14 Ley 1751/2015" in sugerido
    assert not [n for n in a["normas_clave"] if "Art. 168" in n]
    assert a["normas_clave"][0].startswith("Art. 14 Ley 1751/2015")
    assert "Art. 168 Ley 100/1993:" not in sugerido


def test_control_la_mesa_de_una_eps_sigue_igual_y_la_plantilla_no_se_toca():
    antes = _audiencia("NUEVA EPS")
    _audiencia("FOMAG")
    despues = _audiencia("NUEVA EPS")
    assert antes == despues
    assert "Art. 168 Ley 100/1993 (urgencias)" in despues["normas_clave"]
    assert "Art. 168 Ley 100/1993" in despues["contraargumentos"][0]["respuesta_sugerida"]


def test_control_la_mesa_de_otra_causal_no_cambia_en_el_magisterio():
    assert (
        _audiencia("FOMAG", "TA0201")["normas_clave"]
        == _audiencia("NUEVA EPS", "TA0201")["normas_clave"]
    )
