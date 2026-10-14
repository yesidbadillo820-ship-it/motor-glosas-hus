"""El escrito no dice qué incluye el plan de la Policía (decisión de Yesid del 14-10-2026).

Batería b5dd0fd1, hallazgo N10-A (Policía, N10, CO0801). La pregunta fue:
«Policía: el motor le dice a la IA que su plan es de "cobertura integral", y la
IA escribe que el plan de la Policía incluye el servicio, sin tener el texto del
plan. ¿Qué hacemos?». Respuesta de Yesid: «Quitarlo y no afirmar — Se quita
"(cobertura integral)" y el escrito no afirma qué incluye el plan de la Policía
mientras no tengamos su texto. Se defiende con la norma del régimen y la carga
de la entidad de probar la exclusión.»

Los tres escritos de N10 salieron LISTOS diciendo lo que el motor no sabe: «EL
PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL INCLUYE ESE PROCEDIMIENTO»
(N10-1) y «EL PROCEDIMIENTO ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD DE
LA POLICÍA NACIONAL» (N10-3). Tres cosas los empujaban: el «(cobertura
integral)» del bloque de régimen, y el ARGUMENTO CENTRAL del módulo de cobertura,
que ordena «El servicio está incluido en el Plan de Beneficios… o en el régimen
especial aplicable». (La tercera, el agente jurídico que mandaba «citar
explícitamente» el Decreto 1795 y el Acuerdo 002, ya la arregló CON-05: van como
marco.)

Lo que se hace, sin red nueva:

1. Con un dato: el bloque de régimen ya no dice «(cobertura integral)», y dice
   que la IA no tiene el texto del plan. En una glosa de cobertura de la Policía
   o de las Fuerzas Militares, el argumento central es la norma del régimen y la
   carga de la entidad de probar la exclusión, no que el plan incluye el
   servicio. El plan es uno solo para las dos fuerzas (el Plan de Servicios de
   Sanidad Militar y Policial): vale también para el Dispensario, y falta que
   Yesid lo confirme.
2. Para hacerlo cumplir, el mecanismo de siempre: si el escrito dice que el plan
   incluye, cubre, contempla o comprende el servicio (o que el servicio está
   incluido, integrado o comprendido en él), hay un segundo intento; si la IA
   insiste, queda NO LISTO. No cuentan la negación, lo que dice la entidad, lo
   que el escrito repite de la glosa ni la condición.

Textos de la batería: inventados, sin pacientes.
"""

from __future__ import annotations


import pytest

GLOSA_N10 = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - EL ESTUDIO NO ESTA INCLUIDO "
    "EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $ 640.000"
)
GLOSA_DISPENSARIO = (
    "CO0301 - SERVICIO NO CUBIERTO POR EL PLAN DE SERVICIOS DE SANIDAD MILITAR - CUPS 881602 - "
    "ECOGRAFIA DE TEJIDOS BLANDOS - Valor objetado: $ 86.200"
)
# b5dd N10-1, tal cual lo escribió la IA.
N10_1 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYO DIAGNÓSTICO, INTERPUESTA POR LA "
    "POLICIA NACIONAL, RESPECTO DEL ESTUDIO DE RESONANCIA MAGNÉTICA DE CEREBRO CON CUPS 883101, "
    "POR VALOR OBJETADO DE $ 640.000, DADO QUE EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA "
    "NACIONAL INCLUYE ESE PROCEDIMIENTO Y NO EXISTE FUNDAMENTO LEGAL PARA EXCLUIRLO. EN VIRTUD "
    "DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE LOS CÓDIGOS TAXATIVOS DE "
    "GLOSA Y REQUIERE PRUEBA DE EXCLUSIÓN, Y DE ACUERDO CON EL ARTÍCULO 2 DE LA LEY 1751/2015, "
    "QUE GARANTIZA EL DERECHO FUNDAMENTAL A LA SALUD, ASÍ COMO EL DECRETO 1795/2000, QUE REGULA "
    "EL SUBSISTEMA DE SALUD DE LA POLICÍA NACIONAL, SE RECHAZA LA EXCLUSIÓN DEL APOYO "
    "DIAGNÓSTICO, Y SE MANTIENE LA COBERTURA CONFORME A LA NORMATIVA VIGENTE. POR LO EXPUESTO, "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Lo que pide la decisión: la norma del régimen como marco y la carga de la entidad.
CON_LA_CARGA = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYO DIAGNÓSTICO, INTERPUESTA POR LA "
    "POLICÍA NACIONAL, RESPECTO DEL ESTUDIO DE RESONANCIA MAGNÉTICA DE CEREBRO CON CUPS 883101, "
    "POR VALOR OBJETADO DE $ 640.000. LA ENTIDAD AFIRMA QUE EL ESTUDIO NO ESTÁ INCLUIDO EN EL "
    "PLAN DE SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL, PERO NO SEÑALA LA DISPOSICIÓN DEL PLAN "
    "QUE LO EXCLUYE: LE CORRESPONDE PROBAR LA EXCLUSIÓN CON EL TEXTO DEL PLAN. EL RÉGIMEN DEL "
    "PAGADOR ES EL DEL DECRETO 1795 DE 2000 Y EL ACUERDO 002 DE 2001. POR LO EXPUESTO, SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
MARCA = "AFIRMA QUÉ INCLUYE EL PLAN DE SANIDAD SIN TENER SU TEXTO"
MOTIVO = "Afirma qué incluye el plan de sanidad militar y policial, cuyo texto no tiene el motor"
MARCA_AUTOCRITICA = "El dictamen que generaste tiene un score de calidad"


# ── 1. El dato: lo que recibe la IA ───────────────────────────────────────
@pytest.mark.parametrize("eps", ["POLICIA NACIONAL", "DISPENSARIO MEDICO"])
def test_el_bloque_del_regimen_ya_no_dice_cobertura_integral(eps):
    from app.services.contexto_contractual_enriquecido import _regimen_especial_texto

    bloque = _regimen_especial_texto(eps, {})
    assert "cobertura integral" not in bloque.lower()
    assert "Plan de Servicios de Sanidad Militar y Policial" in bloque
    assert "no tienes su texto; no afirmes qué incluye" in bloque
    assert "La exclusión la debe probar la entidad con el texto del plan" in bloque
    # Lo demás del bloque sigue igual.
    assert "Decreto 1795 de 2000" in bloque
    assert "NO cites Ley 100/1993 como fuente principal" in bloque


_CENTRAL_DEL_PLAN = "ARGUMENTO CENTRAL: El servicio está incluido en el Plan de Beneficios"


@pytest.mark.parametrize("eps", ["POLICIA NACIONAL", "POLICÍA NACIONAL", "DISPENSARIO MEDICO"])
def test_en_cobertura_el_argumento_central_de_las_fuerzas_no_afirma_el_plan(eps):
    from app.services.glosa_ia_prompts import get_system_prompt

    system = get_system_prompt("CO", eps)
    assert _CENTRAL_DEL_PLAN not in system
    assert "no afirmes qué incluye ese plan ni que el servicio está incluido en él" in system
    assert "la carga de la entidad de probar la exclusión" in system
    assert "Decreto 1795/2000 y Acuerdo 002/2001" in system
    # Solo cambia esa línea del módulo: las reglas siguen.
    assert "Si la entidad es PPL/FOMAG/FF.MM./POLICÍA" in system
    assert "TOPES SOAT/ADRES (CO4601" in system


@pytest.mark.parametrize(
    "eps", ["NUEVA EPS", "FAMISANAR EPS", "FOMAG", "PPL", "POSITIVA COMPAÑIA DE SEGUROS ARL"]
)
def test_en_las_demas_entidades_el_argumento_central_sigue_igual(eps):
    """La decisión es de la Policía (y del Dispensario, por el mismo plan). Las
    EPS, el FOMAG, el PPL y la ARL siguen como estaban."""
    from app.services.glosa_ia_prompts import get_system_prompt

    system = get_system_prompt("CO", eps)
    assert _CENTRAL_DEL_PLAN in system
    assert "no afirmes qué incluye ese plan" not in system


@pytest.mark.parametrize("prefijo", ["TA", "SO", "AU", "CL", "FA"])
def test_en_las_demas_causales_de_la_policia_el_prompt_no_cambia(prefijo):
    """Solo el módulo de cobertura trae ese argumento central."""
    from app.services.glosa_ia_prompts import SYSTEM_MAP, get_system_prompt

    system = get_system_prompt(prefijo, "POLICIA NACIONAL")
    assert system.startswith(SYSTEM_MAP[prefijo])
    assert "no afirmes qué incluye ese plan" not in system


def test_el_modulo_de_cobertura_comun_no_cambia():
    """El texto del módulo, que comparten todas las entidades, sigue igual."""
    from app.services.glosa_ia_prompts import SYSTEM_CO

    assert (
        "ARGUMENTO CENTRAL: El servicio está incluido en el Plan de Beneficios (Res. 2765/2025 "
        "para servicios de 2026; Res. 2718/2024 para los de 2025) o en el régimen especial "
        "aplicable. Las exclusiones son taxativas (Art. 15 Ley 1751/2015).\n\nREGLAS:" in SYSTEM_CO
    )


@pytest.mark.asyncio
async def test_el_prompt_completo_de_n10(monkeypatch, banco_hus):
    """De punta a punta, con el motor y el banco reales: ni el «(cobertura
    integral)» ni la orden de decir que el plan incluye el servicio."""
    from tests.test_services.test_la_arl_sin_el_regimen_de_salud import _prompts_del_motor

    system, user = await _prompts_del_motor(monkeypatch, banco_hus, "POLICIA NACIONAL", GLOSA_N10)
    assert "cobertura integral" not in (system + user).lower()
    assert _CENTRAL_DEL_PLAN not in system
    assert "la carga de la entidad de probar la exclusión" in system


# ── 2. El detector: qué cuenta como afirmar lo que incluye el plan ────────
@pytest.mark.parametrize(
    "texto",
    [
        # b5dd N10-1 y N10-3
        "DADO QUE EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL INCLUYE ESE PROCEDIMIENTO.",
        "DADO QUE EL PROCEDIMIENTO ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICÍA "
        "NACIONAL Y RESULTA CUBIERTO POR EL RÉGIMEN ESPECIAL.",
        # b1013 N10-2 y b941 N10-2 (con las palabras que faltan)
        "EL ESTUDIO ESTÁ INTEGRADO EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL.",
        "EL ESTUDIO ESTÁ COMPRENDIDO DENTRO PLAN SERVICIOS DE SANIDAD, NO PROCEDE LA EXCLUSIÓN.",
        # formas cercanas
        "EL ESTUDIO HACE PARTE DEL PLAN DE SERVICIOS DE SANIDAD MILITAR Y POLICIAL.",
        "EL PLAN DE SALUD DE LAS FUERZAS MILITARES LO CUBRE.",
        "LA RESONANCIA SE ENCUENTRA CONTEMPLADA EN EL PLAN DE SANIDAD POLICIAL.",
        "EL SERVICIO SÍ ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD.",
        # pagador de la Policía: «PLAN DE SERVICIOS» sin más (b941 N10-3)
        "LA RESOLUCIÓN 2284/2023 TIPIFICA QUE LOS APOYOS DIAGNÓSTICOS ESTÁN INCLUIDOS EN EL PLAN "
        "DE SERVICIOS.",
        # La negación de otra cosa, en otro inciso, no cuenta como negación.
        "EL SERVICIO, QUE NO REQUIERE AUTORIZACIÓN, ESTÁ CUBIERTO POR EL PLAN DE SANIDAD.",
        # La glosa dice «NO ESTA INCLUIDO»: quitarle el «NO» no es repetirla.
        "EL ESTUDIO ESTA INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL.",
    ],
)
def test_lo_que_afirma_lo_que_incluye_el_plan(texto):
    from app.services.glosa_ia_prompts import frase_que_afirma_lo_que_incluye_el_plan

    assert frase_que_afirma_lo_que_incluye_el_plan(texto, GLOSA_N10)


@pytest.mark.parametrize(
    "texto, glosa",
    [
        # La negación
        ("EL ESTUDIO NO ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD.", ""),
        ("EL PLAN DE SERVICIOS DE SANIDAD NO LO INCLUYE, SEGÚN LA ENTIDAD.", ""),
        ("SIN ESTAR INCLUIDO EN EL PLAN DE SANIDAD, EL SERVICIO SE PRESTÓ.", ""),
        # Lo que dice la entidad
        ("LA ENTIDAD AFIRMA QUE EL ESTUDIO NO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.", ""),
        ("LA POLICÍA NACIONAL SOSTIENE QUE EL PLAN DE SANIDAD INCLUYE SOLO LA CONSULTA.", ""),
        ("SEGÚN LA ENTIDAD, EL PROCEDIMIENTO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.", ""),
        (
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL ESTUDIO NO ESTÁ INCLUIDO EN EL PLAN DE "
            "SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL NO SE AJUSTA A LA NORMA.",
            GLOSA_N10,
        ),
        # Lo que el escrito repite de la glosa
        (
            "EL PROCEDIMIENTO ESTA INCLUIDO EN EL PLAN DE SANIDAD COMO PARTE DE LA CONSULTA, "
            "PERO SE FACTURA APARTE.",
            "FA0101 - EL PROCEDIMIENTO ESTA INCLUIDO EN EL PLAN DE SANIDAD COMO PARTE DE LA CONSULTA",
        ),
        # La condición
        ("EL HOSPITAL VERIFICARÁ SI EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.", ""),
        # Lo que pide la decisión: la carga de la entidad
        ("LA ENTIDAD NO HA MOSTRADO QUE EL PLAN DE SANIDAD EXCLUYA EL ESTUDIO.", ""),
        (CON_LA_CARGA, GLOSA_N10),
        # Otro plan: el de manejo, o el de las EPS (de eso se encarga el otro freno)
        ("EL PLAN DE MANEJO INCLUYE LA RESONANCIA.", ""),
        ("EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD.", ""),
        # El texto del Decreto 1795 que el motor sí tiene (art. 6)
        (
            "EL SSMP BRINDARÁ ATENCIÓN EN SALUD INTEGRAL EN LOS TÉRMINOS Y CONDICIONES QUE SE "
            "ESTABLEZCAN EN EL PLAN DE SERVICIOS DE SANIDAD MILITAR Y POLICIAL.",
            "",
        ),
        ("", ""),
    ],
)
def test_lo_que_no_es_afirmar_lo_que_incluye_el_plan(texto, glosa):
    from app.services.glosa_ia_prompts import frase_que_afirma_lo_que_incluye_el_plan

    assert frase_que_afirma_lo_que_incluye_el_plan(texto, glosa) == ""


def test_la_frase_muestra_lo_que_afirma_aunque_vaya_lejos():
    """En N10-1 la afirmación va después de la letra 200: el segundo intento y el
    aviso muestran 260, y la IA tiene que ver qué se le marca."""
    from app.services.glosa_ia_prompts import frase_que_afirma_lo_que_incluye_el_plan

    frase = frase_que_afirma_lo_que_incluye_el_plan(N10_1, GLOSA_N10)
    assert len(frase) <= 260
    assert "INCLUYE ESE PROCEDIMIENTO" in frase


@pytest.mark.parametrize(
    "eps, glosa, marca",
    [
        ("POLICIA NACIONAL", GLOSA_N10, True),
        ("DISPENSARIO MEDICO", GLOSA_DISPENSARIO, True),
        ("NUEVA EPS", GLOSA_N10, False),
        ("FOMAG", GLOSA_N10, False),
        ("PPL", GLOSA_N10, False),
        ("POSITIVA COMPAÑIA DE SEGUROS ARL", "CO0801 - ACCIDENTE DE TRABAJO", False),
    ],
)
def test_el_freno_solo_corre_con_un_pagador_de_las_fuerzas(eps, glosa, marca):
    from app.services.glosa_service import _lo_que_incluye_el_plan_de_las_fuerzas

    regimen, frase = _lo_que_incluye_el_plan_de_las_fuerzas(eps, glosa, N10_1)
    assert bool(frase) is marca
    assert bool(regimen) is marca


def test_la_marca_deja_el_escrito_no_listo():
    """Es un defecto del escrito, no un dato que falta."""
    from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

    assert (MARCA, MOTIVO) in MARCAS_DE_BLOQUEO
    assert MOTIVO not in MOTIVOS_QUE_SON_DATOS


# ── 3. De punta a punta: segundo intento y NO LISTO ───────────────────────
class _Indice:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


def _xml(argumento: str) -> str:
    return f"<paciente>N/A</paciente><argumento>{argumento}</argumento>"


async def _motor(
    monkeypatch, *, respuestas: list[str], refinada: str | None = None, eps="POLICIA NACIONAL"
):
    """Las llamadas normales devuelven `respuestas` en orden (la última se repite);
    la de la autocrítica devuelve `refinada`."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    pedidos: list[str] = []
    cola = list(respuestas)

    async def fake(self, system, user, eps="", codigo="", **k):
        pedidos.append(user)
        if MARCA_AUTOCRITICA in user:
            return _xml(refinada if refinada is not None else cola[-1]), "stub"
        if k.get("llamada_corta"):
            return ("PUEDE_RADICAR: SI\nCALIDAD: 80\nRESUMEN: x\nHALLAZGOS:\n", "stub")
        return _xml(cola.pop(0) if len(cola) > 1 else cola[0]), "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    servicio = gs.GlosaService(groq_api_key=None)
    servicio.groq = object()  # como en el PC: hay IA, la autocrítica corre
    data = GlosaInput(
        eps=eps,
        etapa="INICIAL",
        tabla_excel=GLOSA_N10,
        valor_aceptado="0",
        numero_factura="HUS9951001000",
    )
    r = await servicio.analizar(data, contratos_db={})
    return r, pedidos


def _pedidos_del_plan(pedidos: list[str]) -> list[str]:
    return [
        p
        for p in pedidos
        if "afirma qué incluye el plan de servicios de sanidad" in p and MARCA_AUTOCRITICA not in p
    ]


@pytest.mark.asyncio
async def test_si_la_ia_insiste_queda_no_listo(monkeypatch):
    """El caso de la batería: N10-1, y la IA lo repite en el segundo intento."""
    r, pedidos = await _motor(monkeypatch, respuestas=[N10_1])
    reintentos = _pedidos_del_plan(pedidos)
    assert reintentos, "no hubo segundo intento por lo que incluye el plan"
    assert "a la entidad le toca probar la exclusión" in reintentos[0]
    assert r.bloqueado_para_radicar
    assert MOTIVO in (r.motivos_bloqueo or [])
    assert MARCA in (r.dictamen or "")


@pytest.mark.asyncio
async def test_si_el_segundo_intento_lo_corrige_no_se_bloquea(monkeypatch):
    r, pedidos = await _motor(monkeypatch, respuestas=[N10_1, CON_LA_CARGA], refinada=CON_LA_CARGA)
    assert _pedidos_del_plan(pedidos)
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert MARCA not in (r.dictamen or "")
    assert "INCLUYE ESE PROCEDIMIENTO" not in (r.dictamen or "").upper()


@pytest.mark.asyncio
async def test_el_escrito_que_defiende_con_la_carga_no_se_toca(monkeypatch):
    """Control: lo que pide la decisión no tiene segundo intento ni bloqueo por esto."""
    r, pedidos = await _motor(monkeypatch, respuestas=[CON_LA_CARGA], refinada=CON_LA_CARGA)
    assert not _pedidos_del_plan(pedidos)
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert MARCA not in (r.dictamen or "")


def _descartes(antes: str, despues: str, eps: str = "POLICIA NACIONAL") -> list[str]:
    from app.services.glosa_service import _avisos_de_descarte_de_la_reescritura

    return _avisos_de_descarte_de_la_reescritura(
        antes,
        despues,
        eps=eps,
        texto_glosa=GLOSA_N10,
        evidencia="",
        user_prompt="",
        valor="$ 640.000",
        cups="883101",
    )


def test_la_autocritica_no_mete_lo_que_incluye_el_plan():
    """La reescritura de la autocrítica no recibe el bloque del régimen: si mete
    lo que incluye el plan, se queda el escrito anterior."""
    avisos = _descartes(CON_LA_CARGA, CON_LA_CARGA.replace(" POR LO EXPUESTO", _AFIRMA))
    assert any("metió lo que incluye el plan de sanidad" in a for a in avisos), avisos


def test_la_autocritica_que_no_lo_mete_no_se_descarta_por_esto():
    otra = CON_LA_CARGA.replace(
        " EL RÉGIMEN DEL PAGADOR", " EN CONSECUENCIA, EL RÉGIMEN DEL PAGADOR"
    )
    assert not any("plan de sanidad" in a for a in _descartes(CON_LA_CARGA, otra))
    # Si ya lo decía el escrito anterior, la guarda no lo vuelve a contar.
    con = CON_LA_CARGA.replace(" POR LO EXPUESTO", _AFIRMA)
    assert not any("plan de sanidad" in a for a in _descartes(con, con + " "))
    # A una EPS no le aplica.
    assert not any("plan de sanidad" in a for a in _descartes(CON_LA_CARGA, con, eps="NUEVA EPS"))


_AFIRMA = " EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD. POR LO EXPUESTO"


def test_la_bateria_cuenta_el_descarte_de_la_autocritica():
    """La batería (`tools/probar_ia.py`) dice por qué se descartó la reescritura."""
    import sys
    from pathlib import Path

    herramientas = str(Path(__file__).resolve().parents[2] / "tools")
    if herramientas not in sys.path:
        sys.path.insert(0, herramientas)
    import probar_ia

    (aviso,) = [
        a
        for a in _descartes(CON_LA_CARGA, CON_LA_CARGA.replace(" POR LO EXPUESTO", _AFIRMA))
        if "plan de sanidad" in a
    ]
    assert any(a in aviso for a in probar_ia.AVISOS_DEL_REINTENTO)
    resumen = probar_ia._lo_de_la_autocritica([{"autocritica": True}], [aviso])
    assert "metió lo que incluye el plan de sanidad" in resumen
