"""A un régimen propio no le llega el plan de beneficios de las EPS (batería del 30-09-2026).

La batería de prueba de la IA (`tools/PROBAR_IA.cmd`, corrida por Yesid en el
PC) mostró que el Dispensario, el FOMAG y el PPL recibían lo mismo que la ARL
del caso 5 antes de su arreglo:

  B07 (Dispensario, CO0301): «CONFORME… AL PLAN DE BENEFICIOS EN SALUD Y A LA
      RESOLUCIÓN 2641 DE 2024», en 2 de 3 corridas.
  B08 (FOMAG, CO0801): «CON CARGO A LA UPC», «RESOLUCIÓN 2641 DE 2024», en 3 de 3.
  B32 (PPL, CO0801): no citó la Ley 1709 de 2014 en ninguna de las 3.

Armando otra vez el prompt real de esos casos salieron los mismos caminos que
en el caso 5: la plantilla CO-G01 del banco en modo copia, las respuestas tipo
de cobertura (BDUA, ADRES), los argumentos del PBS ante el ADRES, la T-760 en
la normativa literal y la Res. 5269 (PBS) en el AGENTE JURÍDICO. Y además: al
FOMAG y al PPL el AGENTE JURÍDICO les ordenaba el Decreto 1795 de 2000, que es
el del sistema de salud de las Fuerzas Militares.

Aprobado por Yesid el 30-09 («Regímenes especiales»). Las glosas son las de
la batería, inventadas y sin pacientes.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tests.test_services.test_la_arl_sin_el_regimen_de_salud import _prompts_del_motor

RAIZ = Path(__file__).resolve().parents[2]

GLOSA_B07 = (
    "CO0301 - SERVICIO NO CUBIERTO POR EL PLAN DE SERVICIOS DE SANIDAD MILITAR - CUPS 881602 - "
    "ECOGRAFIA DE TEJIDOS BLANDOS - Valor objetado: $ 86.200"
)
GLOSA_B08 = (
    "CO0801 - TECNOLOGIA NO INCLUIDA EN EL PLAN DE SALUD DEL MAGISTERIO - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 28.900"
)
GLOSA_B32 = (
    "CO0801 - SERVICIO NO INCLUIDO EN EL MODELO DE ATENCION EN SALUD PARA LA POBLACION PRIVADA "
    "DE LA LIBERTAD - CUPS 881302 - ECOGRAFIA DE ABDOMEN TOTAL - Valor objetado: $ 92.400"
)
# La misma glosa de una EPS: el control.
GLOSA_EPS = (
    "CO0801 - SERVICIO NO INCLUIDO EN EL PLAN DE BENEFICIOS - CUPS 902210 - HEMOGRAMA IV - "
    "Valor objetado: $ 28.900"
)

_PLAN_DE_LAS_EPS = re.compile(r"5269|2641|CON CARGO A LA UPC|\bBDUA\b", re.IGNORECASE)


# ── 1. Qué régimen tiene cada pagador ────────────────────────────────────
@pytest.mark.parametrize(
    "eps, contiene",
    [
        ("FOMAG", "MAGISTERIO"),
        ("PPL", "PRIVADA DE LA LIBERTAD"),
        ("DISPENSARIO MEDICO", "DISPENSARIO"),
        ("POLICIA NACIONAL", "POLICÍA"),
        ("POSITIVA", "RIESGOS LABORALES"),
    ],
)
def test_el_regimen_propio_es_el_del_bloque_del_prompt(eps, contiene):
    from app.services.glosa_ia_prompts import regimen_propio

    assert contiene in regimen_propio(eps, "")


def test_una_eps_no_tiene_regimen_propio():
    from app.services.glosa_ia_prompts import regimen_propio

    assert regimen_propio("FAMISANAR EPS", GLOSA_EPS) == ""


def test_que_cuenta_como_plan_de_las_eps():
    from app.services.glosa_ia_prompts import habla_del_regimen_de_salud

    assert habla_del_regimen_de_salud(
        "SERVICIO INCLUIDO EN EL PLAN DE BENEFICIOS CON CARGO A LA UPC"
    )
    assert habla_del_regimen_de_salud("VERIFICACIÓN EN LA BDUA Y EL PORTAL ADRES")
    # La Ley 100 no. 14-10-2026: la razón ya no es que el art. 168 sea el anclaje
    # de urgencias en FF.MM. (decisión de Yesid de ese día, H09: en los regímenes
    # del art. 279 no se cita, ver test_la_urgencia_en_los_regimenes_del_279.py),
    # sino que esta prueba también vale para el PPL, que no es del art. 279. El
    # art. 168 en FOMAG, el Dispensario y la Policía lo frena otra prueba.
    assert not habla_del_regimen_de_salud("ART. 168 LEY 100 DE 1993: LA URGENCIA NO REQUIERE")
    assert not habla_del_regimen_de_salud("")


# ── 2. El AGENTE JURÍDICO ────────────────────────────────────────────────
def _primarias(codigo: str, eps: str, glosa: str) -> tuple[str, str]:
    from app.services.multi_agente import agente_juridico

    r = agente_juridico(codigo, eps, "RESPUESTA A GLOSA", glosa)
    # 14-10-2026 (batería b5dd0fd1, CON-05): las normas del régimen pasaron de
    # «citar explícitamente» al marco, que se nombra sin atribuirle contenido.
    # Lo que estas pruebas cuidan —que cada régimen reciba las suyas y no el plan
    # de las EPS— se mira en las dos listas juntas.
    return " | ".join(r["normas_primarias"] + r["marco"]), " | ".join(r["evitar"])


def test_al_fomag_las_normas_del_magisterio():
    primarias, evitar = _primarias("CO0801", "FOMAG", GLOSA_B08)
    assert "Ley 91 de 1989" in primarias and "Decreto 3752 de 2003" in primarias
    assert "1795" not in primarias, "el Decreto 1795 de 2000 es el de las Fuerzas Militares"
    assert "5269" not in primarias
    assert "plan de beneficios de las EPS" in evitar and "T-760" in evitar


def test_al_ppl_la_ley_1709():
    primarias, evitar = _primarias("CO0801", "PPL", GLOSA_B32)
    assert "Ley 1709 de 2014" in primarias
    assert "1099" in primarias and "5159" in primarias, "la resolución según la fecha"
    assert "1795" not in primarias and "5269" not in primarias
    # Su bloque dice que NO se rige SOLO por el PBS: no se le prohíbe nombrarlo.
    assert "plan de beneficios" not in evitar
    assert "T-760" in evitar


@pytest.mark.parametrize("eps", ["DISPENSARIO MEDICO", "POLICIA NACIONAL", "FUERZAS MILITARES"])
def test_a_las_fuerzas_militares_y_la_policia_las_suyas(eps):
    primarias, _ = _primarias("CO0301", eps, GLOSA_B07)
    assert "Decreto 1795 de 2000" in primarias
    assert "5269" not in primarias


def test_a_una_eps_le_sigue_ordenando_lo_de_siempre():
    primarias, evitar = _primarias("CO0801", "FAMISANAR EPS", GLOSA_EPS)
    # 14-10-2026 (batería b5dd0fd1, L01): el plan de beneficios del año del
    # servicio, no la Res. 5269 de 2017, derogada desde 2018 (esta prueba fijaba
    # el defecto: N02-3 la citó porque el agente se la ordenaba).
    assert "RESOLUCIÓN 2765 DE 2025" in primarias
    assert "5269" not in primarias
    assert "1795" not in primarias and "T-760" not in evitar


# ── 3. Los ejemplos del banco HUS real ───────────────────────────────────
def test_al_fomag_no_le_llegan_las_plantillas_de_cobertura(banco_hus):
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = banco_hus()
    try:
        ejemplos = obtener_ejemplos_gold(db, "FOMAG", "CO0801", texto_glosa=GLOSA_B08)
        control = obtener_ejemplos_gold(db, "FAMISANAR EPS", "CO0801", texto_glosa=GLOSA_EPS)
    finally:
        db.close()
    assert not any(e["fuente"] == "BANCO_HUS" for e in ejemplos)
    assert any("CON CARGO A LA UPC" in e["argumento"] for e in control), "el control"


def test_las_demas_familias_siguen_con_el_banco(banco_hus):
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = banco_hus()
    try:
        # 13-10-2026 (batería 9c39ebc3, BB-1): sin la cuenta del motor solo
        # quedaban las de osteosíntesis, medicamentos, SOAT y paquete, que a
        # «TARIFA SUPERIOR» no le contestan nada y ya no se sirven. Con la cuenta
        # entra la TA-G02, que es genérica: el banco TA sigue para el Dispensario.
        ejemplos = obtener_ejemplos_gold(
            db,
            "DISPENSARIO MEDICO",
            "TA0201",
            texto_glosa="TA0201 - TARIFA SUPERIOR",
            el_motor_pone_la_cuenta=True,
        )
    finally:
        db.close()
    assert ejemplos and all(e["fuente"] == "BANCO_HUS" for e in ejemplos)


def test_de_otras_fuentes_solo_los_que_no_razonan_con_el_pbs(banco_hus):
    """Una plantilla del mismo pagador y código que habla del PBS no se sirve; la otra sí."""
    from app.models.db import PlantillaGoldRecord
    from app.services.few_shot_gold import obtener_ejemplos_gold

    relleno = " EL HOSPITAL PRESTÓ EL SERVICIO CONFORME A LA FÓRMULA DEL TRATANTE." * 5
    db = banco_hus()
    try:
        for titulo, argumento in (
            ("con PBS", "ESE HUS NO ACEPTA LA GLOSA: MEDICAMENTO INCLUIDO EN EL PBS." + relleno),
            ("sin PBS", "ESE HUS NO ACEPTA LA GLOSA: FÓRMULA DEL TRATANTE." + relleno),
        ):
            db.add(
                PlantillaGoldRecord(
                    eps="FOMAG",
                    codigo_glosa="ME0101",
                    titulo=titulo,
                    argumento=argumento,
                    activa=1,
                    usos=5,
                )
            )
        db.commit()
        ejemplos = obtener_ejemplos_gold(db, "FOMAG", "ME0101", texto_glosa="ME0101 - MEDICAMENTO")
    finally:
        db.close()
    assert [e["argumento"][:60] for e in ejemplos] == [
        "ESE HUS NO ACEPTA LA GLOSA: FÓRMULA DEL TRATANTE." + relleno[:11]
    ]


# ── 4. Lo que se arma dentro del prompt ──────────────────────────────────
def _prompt(eps: str, glosa: str, codigo: str = "CO0801") -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    return build_user_prompt(
        texto_glosa=glosa,
        contexto_pdf="",
        codigo=codigo,
        eps=eps,
        numero_factura="HUS9900800000",
        valor_objetado="$ 28.900",
    )


@pytest.mark.parametrize(
    "eps, glosa", [("FOMAG", GLOSA_B08), ("PPL", GLOSA_B32), ("DISPENSARIO MEDICO", GLOSA_B07)]
)
def test_el_prompt_de_un_regimen_propio(eps, glosa):
    prompt = _prompt(eps, glosa)
    assert "BANCO DE RESPUESTAS DEL HUS" not in prompt
    assert "PBS ANTE LA ADRES" not in prompt
    assert "Las EPS no pueden negar" not in prompt, "la ratio de la T-760"
    assert not _PLAN_DE_LAS_EPS.search(prompt.split("BLOQUE 3")[0].split("[RÉGIMEN ESPECIAL")[0])


def test_el_prompt_de_una_eps_sigue_igual():
    prompt = _prompt("FAMISANAR EPS", GLOSA_EPS)
    # 09-12-2026 (P-56, G-73): la respuesta tipo de cobertura que queda en el banco, la de la
    # BDUA, dice «OBLIGACIÓN CONTRACTUAL Y LEGAL DE PAGAR», y en una causal que no es de
    # contrato ya no se sirve, ni otra en su lugar (decisión de Yesid). Lo demás, igual.
    assert "BANCO DE RESPUESTAS DEL HUS" not in prompt
    assert "PBS ANTE LA ADRES" in prompt
    assert "Las EPS no pueden negar" in prompt


def test_en_otra_familia_solo_sale_la_respuesta_tipo_de_la_bdua():
    from app.services.banco_respuestas_hus import bloque_banco_respuestas

    propio = bloque_banco_respuestas("SO0201", max_ejemplos=2, sin_regimen_de_salud=True)
    control = bloque_banco_respuestas("SO0201", max_ejemplos=2)
    assert "BDUA" in control and "BDUA" not in propio
    assert propio.count("— EJEMPLO") == 2, "se completa con la siguiente"
    assert bloque_banco_respuestas("CO0801", sin_regimen_de_salud=True) == ""


def test_la_lista_de_soportes_pide_la_norma_de_su_regimen():
    from app.services.contexto_contractual_enriquecido import construir_contexto

    fomag = construir_contexto(eps="FOMAG", codigo_glosa="CO0801", texto_glosa=GLOSA_B08)
    lista = " | ".join(fomag.soportes_recomendados)
    assert "PBS" not in lista and "régimen especial" in lista
    eps = construir_contexto(eps="FAMISANAR EPS", codigo_glosa="CO0801", texto_glosa=GLOSA_EPS)
    assert any("PBS" in s for s in eps.soportes_recomendados)


def test_el_modulo_de_tarifas_no_manda_el_1795_al_fomag_ni_al_ppl():
    from app.services.glosa_ia_prompts import get_system_prompt

    sistema = get_system_prompt(prefijo="TA", eps="FOMAG")
    assert "SANIDAD MILITAR/PPL/FOMAG: cita Dec. 1795" not in sistema
    assert "Ley 1709/2014 (PPL)" in sistema and "Dec. 3752/2003 + Ley 91/1989 (FOMAG)" in sistema


def test_el_ppl_ya_no_recibe_la_5159_sin_la_fecha():
    """El perfil y el contexto del PPL decían «Res. 5159/2015» a secas; la 1099 de
    2026 la derogó desde junio de 2026 (lo dice el bloque de régimen)."""
    from app.services.contexto_contractual_enriquecido import _regimen_especial_texto
    from app.services.perfil_eps import perfil_para_eps

    assert "1099" in _regimen_especial_texto("PPL", {})
    perfil = perfil_para_eps("PPL") or {}
    assert "1099" in str(perfil.get("tactica_recomendada", ""))


# ── 5. De punta a punta: el prompt que recibe la IA ──────────────────────
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "eps, glosa, propia",
    [
        ("FOMAG", GLOSA_B08, "Decreto 3752 de 2003"),
        ("PPL", GLOSA_B32, "Ley 1709 de 2014"),
        ("DISPENSARIO MEDICO", GLOSA_B07, "Decreto 1795 de 2000"),
    ],
)
async def test_el_prompt_de_la_bateria(monkeypatch, banco_hus, eps, glosa, propia):
    _, user = await _prompts_del_motor(monkeypatch, banco_hus, eps, glosa)
    assert "PLANTILLA BASE" not in user
    assert "BANCO DE RESPUESTAS DEL HUS" not in user
    assert "Resolución 5269" not in user
    assert "CON CARGO A LA UPC" not in user
    assert propia in user


@pytest.mark.asyncio
async def test_los_ejemplos_del_lote_tambien_se_filtran(monkeypatch, banco_hus):
    """/glosas/generar-lote y la pantalla le pasan ejemplos al motor: los del PBS
    se quitan, los demás y la pista del gestor se quedan."""
    plantillas = json.loads(
        (RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8")
    )["plantillas"]
    co_g01 = next(p["argumento"] for p in plantillas if p["codigo_glosa"] == "CO-G01")
    # La CO-G10 (poblaciones especiales) razona con la Constitución: sirve a
    # cualquier régimen. La CO-G05 cita la T-760/2008 y la CO-G07 «los
    # afiliados al régimen contributivo o subsidiado» (ver
    # `test_las_plantillas_del_regimen_general_no_van_a_un_regimen_propio`), y
    # la CO-G03 afirma soportes, que aquí no hay (ver
    # `test_las_plantillas_que_afirman_soportes`).
    co_g10 = next(p["argumento"] for p in plantillas if p["codigo_glosa"] == "CO-G10")
    pista = "PISTA DEL GESTOR: FRASES CORTAS."
    system, _ = await _prompts_del_motor(
        monkeypatch, banco_hus, "FOMAG", GLOSA_B08, few_shots=[co_g01, co_g10], hint_gestor=pista
    )
    assert "CON CARGO A LA UPC" not in system
    assert co_g10[:80] in system
    assert pista in system


@pytest.mark.parametrize("codigo", ["CO-G05", "CO-G07"])
def test_las_plantillas_del_regimen_general_no_van_a_un_regimen_propio(codigo):
    """La T-760/2008 (el propio código la marca «régimen general — NO usar en
    FF.MM./PPL/FOMAG») y el régimen contributivo o subsidiado son del sistema de
    las EPS: un escrito para el FOMAG no se construye sobre ellos."""
    from app.services.glosa_ia_prompts import habla_del_regimen_de_salud

    plantillas = json.loads(
        (RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8")
    )["plantillas"]
    texto = next(p["argumento"] for p in plantillas if p["codigo_glosa"] == codigo)
    assert habla_del_regimen_de_salud(texto)
    co_g10 = next(p["argumento"] for p in plantillas if p["codigo_glosa"] == "CO-G10")
    assert not habla_del_regimen_de_salud(co_g10)


@pytest.mark.parametrize(
    "texto, habla",
    [
        # Razona dentro del régimen de las EPS, aunque la oración tenga un «NO».
        ("LA GESTIÓN DE SERVICIOS NO INCLUIDOS EN EL PBS ANTE LA ADRES ES DE LA EPS.", True),
        ("CONFORME A LA RESOLUCIÓN 2641 DE 2024, EL SERVICIO ESTÁ EN EL PLAN.", True),
        ("LA SENTENCIA T-760/2008 PROHÍBE FRAGMENTAR LA ATENCIÓN.", True),
        ("NO EXISTEN CARENCIAS PARA LOS AFILIADOS AL RÉGIMEN SUBSIDIADO.", True),
        # Lo que sí hay que decirle a un régimen propio.
        ("EL FOMAG NO SE RIGE POR EL PLAN DE BENEFICIOS (PBS).", False),
        ("EL SERVICIO ES AJENO AL PBS DE LAS EPS.", False),
        # Un número de radicado no es la Resolución 2641.
        ("LA GLOSA LLEGÓ CON EL RADICADO No. 2641 DEL 12-09-2026.", False),
        ("", False),
    ],
)
def test_que_razona_con_el_regimen_de_las_eps(texto, habla):
    from app.services.glosa_ia_prompts import habla_del_regimen_de_salud

    assert habla_del_regimen_de_salud(texto) is habla
