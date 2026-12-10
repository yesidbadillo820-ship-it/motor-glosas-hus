"""Caso 5 de la prueba del auditor (30-09-2026): a una ARL no le llega el régimen de salud.

POSITIVA, accidente de trabajo, una glosa con dos causales:

    CO0801 - Servicio no incluido en el plan de beneficios - … ACCIDENTE DE TRABAJO …
    FA0801 - SE FACTURAN 2 RADIOGRAFIAS DE TORAX …

El escrito del CO0801 salió defendiendo con el plan de beneficios, la
Resolución 2641 de 2024 y la Ley 100 —el marco de las EPS, no el de riesgos
laborales—, con citas «textuales» inventadas. La regla ARL del prompt sí
llegaba. Lo que pasaba es que, en el mismo prompt, otras partes del motor le
ordenaban lo contrario (comprobado con el prompt real del caso):

1. el AGENTE JURÍDICO mandaba «citar explícitamente» la Res. 5269/2017 (PBS);
2. tres plantillas del banco HUS en modo «copia palabra por palabra»: la CO-G01
   (plan de beneficios con cargo a la UPC, Res. 2641/2024), la CO-G02 (art. 168
   de la Ley 100) y la CO-G03;
3. dos respuestas tipo del banco que razonan con la BDUA, el ADRES y el pago
   global de la EPS;
4. la lista de soportes pedía anexar la «norma de inclusión PBS».

El router ya no le servía ejemplos a una ARL desde el 05-08
(`analizar._obtener_few_shots`); estos caminos no tenían esa política. Ahora
la tienen. A una EPS le sigue llegando todo como antes.

La glosa es la del caso de prueba, sin paciente real.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]

GLOSA_CASO5 = (
    "CO0801 - Servicio no incluido en el plan de beneficios - CUPS 871121 - RADIOGRAFIA DE "
    "TORAX - ACCIDENTE DE TRABAJO - Valor objetado: $ 86.750. FA0801 - SE FACTURAN 2 "
    "RADIOGRAFIAS DE TORAX CUPS 871121 EL MISMO DIA Y A LA MISMA HORA, SOLO HAY UN REPORTE DE "
    "LECTURA - Valor objetado: $ 86.750"
)
# La misma glosa de una EPS: sin el accidente de trabajo.
GLOSA_EPS = GLOSA_CASO5.replace(" - ACCIDENTE DE TRABAJO", "")
URGENCIA_ARL = (
    "AU0101 - Servicio prestado sin autorización - atención inicial de urgencias - "
    "ACCIDENTE DE TRABAJO - Valor objetado: $ 120.000"
)

# Lo que el escrito del caso 5 copió del régimen de salud.
_REGIMEN_DE_SALUD = re.compile(
    r"5269|2641|\bPBS\b|plan de beneficios|con cargo a la UPC", re.IGNORECASE
)


# ── 1. El AGENTE JURÍDICO ─────────────────────────────────────────────────
def test_a_una_arl_no_le_ordena_citar_el_plan_de_beneficios():
    from app.services.multi_agente import agente_juridico

    jur = agente_juridico("CO0801", "POSITIVA", "RESPUESTA A GLOSA", GLOSA_CASO5)
    primarias = " | ".join(jur["normas_primarias"])
    assert not _REGIMEN_DE_SALUD.search(primarias), primarias
    # Las del bloque ARL del prompt (`REGIMEN_ESPECIAL`), nada nuevo.
    assert "Decreto-Ley 1295 de 1994" in primarias
    assert "Ley 1562 de 2012" in primarias


def test_a_una_eps_le_sigue_ordenando_lo_de_siempre():
    from app.services.multi_agente import agente_juridico

    jur = agente_juridico("CO0801", "FAMISANAR EPS", "RESPUESTA A GLOSA", GLOSA_EPS)
    primarias = " | ".join(jur["normas_primarias"])
    # 14-10-2026 (batería b5dd0fd1, L01): el plan de beneficios del año del
    # servicio; la Res. 5269 de 2017 está derogada desde 2018 y esta prueba la
    # exigía (N02-3 la citó porque el agente se la ordenaba).
    assert "RESOLUCIÓN 2765 DE 2025" in primarias
    assert "5269" not in primarias
    assert "1295" not in primarias


def test_la_arl_se_reconoce_tambien_por_el_texto_de_la_glosa():
    """Si la entidad escogida no tiene nombre de ARL, manda el texto."""
    from app.services.multi_agente import agente_juridico

    jur = agente_juridico("CO0801", "ASEGURADORA DE PRUEBA", "RESPUESTA A GLOSA", GLOSA_CASO5)
    primarias = " | ".join(jur["normas_primarias"])
    assert "Decreto-Ley 1295 de 1994" in primarias
    assert not _REGIMEN_DE_SALUD.search(primarias)


def test_a_una_arl_no_le_ordena_el_art_168():
    """La regla ARL del prompt prohíbe el art. 168 de la Ley 100 como fundamento."""
    from app.services.multi_agente import agente_juridico

    jur = agente_juridico("AU0101", "POSITIVA", "RESPUESTA A GLOSA", URGENCIA_ARL)
    assert not any("168" in n for n in jur["normas_primarias"] + jur["jurisprudencia"])
    # A una EPS, con la misma urgencia, sí (la decisión del 24-09).
    jur_eps = agente_juridico(
        "AU0101",
        "FAMISANAR EPS",
        "RESPUESTA A GLOSA",
        URGENCIA_ARL.replace(" - ACCIDENTE DE TRABAJO", ""),
    )
    assert any("168" in n for n in jur_eps["normas_primarias"])


def test_la_prohibicion_no_le_pone_delante_ninguna_resolucion():
    """05-08-2026: una prohibición que nombraba la Res. 2641/2024 terminó citada
    en el dictamen. Una prohibición que enumera es una lista de sugerencias."""
    from app.services.multi_agente import orquestar_dictamen

    bloque = orquestar_dictamen(
        codigo_glosa="CO0801",
        eps="POSITIVA",
        etapa="RESPUESTA A GLOSA",
        texto_glosa=GLOSA_CASO5,
    )
    citar = bloque.split("Normas PRIMARIAS")[1].split("NO CITES")[0]
    no_cites = bloque.split("NO CITES")[1].split("[AGENTE CLÍNICO]")[0]
    assert not _REGIMEN_DE_SALUD.search(citar), citar
    assert "plan de beneficios" in no_cites
    assert not re.search(r"\d{3,4}", no_cites), no_cites


# ── 2. Los ejemplos: el banco HUS real, en una base en memoria (`banco_hus`, conftest) ──


def test_a_una_eps_el_banco_le_sirve_las_plantillas_de_cobertura(banco_hus):
    """El control: sin esto, la prueba de la ARL no probaría nada."""
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = banco_hus()
    try:
        ejemplos = obtener_ejemplos_gold(db, "FAMISANAR EPS", "CO0801", texto_glosa=GLOSA_EPS)
    finally:
        db.close()
    assert ejemplos and all(e["fuente"] == "BANCO_HUS" for e in ejemplos)
    # La CO-G01, la que el escrito del caso 5 copió.
    assert any("CON CARGO A LA UPC" in e["argumento"] for e in ejemplos)


def test_a_una_arl_no_le_sirve_ningun_ejemplo(banco_hus):
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = banco_hus()
    try:
        assert obtener_ejemplos_gold(db, "POSITIVA", "CO0801", texto_glosa=GLOSA_CASO5) == []
        # Tampoco con otro nombre, si el texto dice que es un accidente de trabajo.
        assert (
            obtener_ejemplos_gold(db, "ASEGURADORA DE PRUEBA", "CO0801", texto_glosa=GLOSA_CASO5)
            == []
        )
    finally:
        db.close()


# ── 3. Las respuestas tipo del banco, dentro del prompt ──────────────────
def _prompt(eps: str, glosa: str) -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    return build_user_prompt(
        texto_glosa=glosa,
        contexto_pdf="",
        codigo="CO0801",
        eps=eps,
        numero_factura="HUS0000999905",
        valor_objetado="$ 86.750",
    )


def test_a_una_arl_no_le_llegan_las_respuestas_tipo():
    from app.services.glosa_ia_prompts import build_user_prompt

    assert "BANCO DE RESPUESTAS DEL HUS" not in _prompt("POSITIVA", GLOSA_CASO5)
    # 09-12-2026 (P-56, G-73): a una EPS, en cobertura, tampoco ya: la respuesta tipo que
    # quedaba (la de la BDUA) dice «OBLIGACIÓN CONTRACTUAL Y LEGAL DE PAGAR» y la causal no
    # es de contrato («Apartarlo en ese caso, sin poner otro»). El control de que el camino
    # sigue vivo para una EPS va con una glosa de soportes.
    assert "BANCO DE RESPUESTAS DEL HUS" not in _prompt("FAMISANAR EPS", GLOSA_EPS)
    soportes = build_user_prompt(
        texto_glosa="SO0201 - NO SE ANEXA LA HOJA DE GASTOS - Valor objetado: $ 86.750",
        contexto_pdf="",
        codigo="SO0201",
        eps="FAMISANAR EPS",
        numero_factura="HUS0000999905",
        valor_objetado="$ 86.750",
    )
    assert "BANCO DE RESPUESTAS DEL HUS" in soportes


# ── 4. La lista de soportes que se anexan ────────────────────────────────
def test_la_lista_de_soportes_de_una_arl_no_pide_la_norma_del_pbs():
    from app.services.contexto_contractual_enriquecido import construir_contexto

    arl = construir_contexto(eps="POSITIVA", codigo_glosa="CO0801", texto_glosa=GLOSA_CASO5)
    lista = " | ".join(arl.soportes_recomendados)
    assert "PBS" not in lista
    assert "riesgos laborales" in lista
    eps = construir_contexto(eps="FAMISANAR EPS", codigo_glosa="CO0801", texto_glosa=GLOSA_EPS)
    assert any("PBS" in s for s in eps.soportes_recomendados)


# ── 5. De punta a punta: el prompt que recibe la IA en el caso 5 ─────────
class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _prompt_del_motor(monkeypatch, Sesion, eps: str, glosa: str) -> str:
    """El user prompt que recibe la IA para el código principal."""
    return (await _prompts_del_motor(monkeypatch, Sesion, eps, glosa))[1]


async def _prompts_del_motor(
    monkeypatch, Sesion, eps: str, glosa: str, few_shots=None, hint_gestor: str = ""
) -> tuple[str, str]:
    """El motor completo con el banco real; la IA y las secciones, falsas."""
    import app.database as database
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(database, "SessionLocal", Sesion)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    recibido: list[tuple[str, str]] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        recibido.append((system, user))
        return (
            "<paciente>N/A</paciente><argumento>ESE HUS NO ACEPTA LA GLOSA CO0801. "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</argumento>",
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
        numero_factura="HUS0000999905",
    )
    try:
        await gs.GlosaService(groq_api_key=None).analizar(
            data, contratos_db={}, few_shots=few_shots, hint_gestor=hint_gestor
        )
    except Exception:  # noqa: BLE001 — lo que se prueba es el prompt, no el escrito
        pass
    assert recibido, "no se llamó a la IA para el CO0801"
    return recibido[0]


@pytest.mark.asyncio
async def test_el_prompt_del_caso_5_no_lleva_el_regimen_de_salud(monkeypatch, banco_hus):
    user = await _prompt_del_motor(monkeypatch, banco_hus, "POSITIVA", GLOSA_CASO5)
    assert "PLANTILLA BASE" not in user
    assert "BANCO DE RESPUESTAS DEL HUS" not in user
    assert "Norma de inclusión PBS" not in user
    assert "Resolución 5269" not in user
    assert "CON CARGO A LA UPC" not in user
    assert "Decreto-Ley 1295 de 1994" in user


@pytest.mark.asyncio
async def test_el_prompt_de_una_eps_sigue_igual(monkeypatch, banco_hus):
    """El control de punta a punta: los caminos siguen vivos para una EPS."""
    user = await _prompt_del_motor(monkeypatch, banco_hus, "FAMISANAR EPS", GLOSA_EPS)
    assert "PLANTILLA BASE" in user
    # 09-12-2026 (P-56, G-73): en cobertura ya no va el banco (ver arriba).
    assert "BANCO DE RESPUESTAS DEL HUS" not in user
    # 14-10-2026 (L01): el plan de beneficios del año, no la Res. 5269.
    assert "RESOLUCIÓN 2765 DE 2025" in user
    assert "Resolución 5269" not in user
    # La lista de soportes a anexar ya no va sin soportes a la vista, para
    # nadie (30-09-2026, «SE ANEXAN»). La de una ARL se prueba arriba, directa.


# ── 6. Lo que encontró la revisión adversarial (30-09) ───────────────────
def test_un_pagador_con_regimen_propio_sigue_con_el_suyo():
    """Un Dispensario o el FOMAG con «accidente de trabajo» en el texto no se
    vuelven ARL: el bloque de régimen del prompt les da el suyo, y el agente
    jurídico no les pide las normas de riesgos laborales al lado."""
    from app.services.multi_agente import agente_juridico

    for eps, glosa, propia in (
        ("DISPENSARIO MEDICO", GLOSA_EPS + " - ACCIDENTE DE TRABAJO", "Decreto 1795 de 2000"),
        ("FOMAG", GLOSA_EPS + " - ENFERMEDAD LABORAL", None),
    ):
        _jur = agente_juridico("CO0801", eps, "RESPUESTA A GLOSA", glosa)
        # 14-10-2026 (batería b5dd0fd1, CON-05): las del régimen van en el marco.
        primarias = " | ".join(_jur["normas_primarias"] + _jur["marco"])
        assert "1295" not in primarias and "1562" not in primarias, (eps, primarias)
        if propia:
            assert propia in primarias


def test_arl_dentro_de_otra_palabra_no_es_arl():
    """«CHARLESTON SALUD» o «PARLAMENTO» recibían el régimen de riesgos
    laborales: «ARL» se buscaba en cualquier parte del nombre (el mismo error
    que la ronda 29 arregló en `get_contrato`)."""
    from app.services.glosa_ia_prompts import _detectar_regimen_especial, regimen_es_arl

    for eps in ("CHARLESTON SALUD", "PARLAMENTO"):
        assert _detectar_regimen_especial(eps, "", "") == ""
        assert not regimen_es_arl(eps, "")
    for eps in ("ARL SURA", "ARLSURA", "MAPFRE ARL", "POSITIVA", "SEGUROS DE VIDA AURORA"):
        assert regimen_es_arl(eps, ""), eps


def test_las_normas_arl_van_donde_se_quitaron_las_del_regimen_de_salud():
    """Cobertura y autorización; en una glosa de tarifa no se agregan."""
    from app.services.multi_agente import agente_juridico

    tarifa = agente_juridico("TA0801", "POSITIVA", "RESPUESTA A GLOSA", GLOSA_CASO5)
    assert "1295" not in " | ".join(tarifa["normas_primarias"])
    assert any("plan de beneficios" in e for e in tarifa["evitar"])


def test_la_lista_de_medicamentos_de_una_arl_no_pide_mipres():
    from app.services.contexto_contractual_enriquecido import _soportes_por_familia

    assert not any("MIPRES" in x for x in _soportes_por_familia("ME", [], es_arl=True))
    assert any("MIPRES" in x for x in _soportes_por_familia("ME", []))


@pytest.mark.asyncio
async def test_el_lote_tampoco_le_pasa_los_ejemplos_a_una_arl(monkeypatch, banco_hus):
    """/glosas/generar-lote le pasa al motor los ejemplos del banco sin mirar si
    es una ARL. El motor los quita; la pista del gestor se queda."""
    import json as _json

    plantillas = _json.loads(
        (RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8")
    )["plantillas"]
    co_g01 = next(p["argumento"] for p in plantillas if p["codigo_glosa"] == "CO-G01")
    pista = "PISTA DEL GESTOR: FRASES CORTAS."
    system, _ = await _prompts_del_motor(
        monkeypatch, banco_hus, "POSITIVA", GLOSA_CASO5, few_shots=[co_g01], hint_gestor=pista
    )
    assert "CON CARGO A LA UPC" not in system
    assert pista in system
    # El control: a una EPS le llegan.
    system_eps, _ = await _prompts_del_motor(
        monkeypatch, banco_hus, "FAMISANAR EPS", GLOSA_EPS, few_shots=[co_g01]
    )
    assert "CON CARGO A LA UPC" in system_eps


# ── 7. Lo que encontró la segunda revisión (30-09) ───────────────────────
def test_una_arl_por_su_contrato_aunque_el_texto_no_lo_diga():
    """HDI o Colmena son ARL por su contrato (malla contractual), igual que en
    el bloque de régimen del prompt."""
    from app.services.glosa_ia_prompts import regimen_es_arl
    from app.services.multi_agente import agente_juridico

    assert regimen_es_arl("HDI SEGUROS", GLOSA_EPS)
    assert regimen_es_arl("COLMENA SEGUROS", GLOSA_EPS)
    primarias = " | ".join(
        agente_juridico("CO0801", "HDI SEGUROS", "RESPUESTA A GLOSA", GLOSA_EPS)["normas_primarias"]
    )
    assert "5269" not in primarias and "1295" in primarias
    assert "BANCO DE RESPUESTAS DEL HUS" not in _prompt("HDI SEGUROS", GLOSA_EPS)


def test_un_alias_del_dispensario_se_decide_con_la_fecha_del_servicio():
    """«DSE EJERCITO» es el Dispensario por su contrato mientras estuvo vigente:
    con «accidente de trabajo» en el texto, sigue sin ser ARL."""
    from datetime import date

    from app.services.glosa_ia_prompts import regimen_es_arl

    assert not regimen_es_arl("DSE EJERCITO", GLOSA_CASO5, fecha_hecho=date(2026, 3, 15))


def test_una_clinica_con_aurora_en_el_nombre_no_es_arl():
    from app.services.glosa_ia_prompts import _es_pagador_arl, regimen_es_arl

    assert not _es_pagador_arl("CLINICA LAURORA", GLOSA_EPS)
    assert not regimen_es_arl("CLINICA LAURORA", GLOSA_EPS)


@pytest.mark.asyncio
async def test_los_ejemplos_se_quitan_con_la_entidad_ya_corregida(monkeypatch, banco_hus):
    """Selector en el Dispensario y el texto dice POSITIVA: el motor corrige la
    entidad a POSITIVA, y los ejemplos se quitan después de corregirla."""
    import json as _json

    plantillas = _json.loads(
        (RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8")
    )["plantillas"]
    co_g01 = next(p["argumento"] for p in plantillas if p["codigo_glosa"] == "CO-G01")
    system, _ = await _prompts_del_motor(
        monkeypatch,
        banco_hus,
        "DISPENSARIO MEDICO",
        "ARL POSITIVA - " + GLOSA_CASO5,
        few_shots=[co_g01],
    )
    assert "RIESGOS LABORALES" in system
    assert "CON CARGO A LA UPC" not in system
