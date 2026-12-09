"""P-61 (G-73, 09-12-2026): la glosa de soportes que pide la orden médica o el resultado.

Batería b5dd0fd1, N08: «SO0801 - … NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA -
CUPS 902210 …». La IA recibía la Res. 1995 de 1999 (historia clínica) y la Res. 948 de 2026
(RIPS), que no tratan de eso, y el prompt le pedía «2 normas clave».

Yesid, 09-12-2026: «R: de acuerdo con las 54. Hágalas con su prueba y en PR en borrador».
Quedó: «Ninguna norma, solo el ofrecimiento del soporte: no se cita lo que no aplica».

Si la glosa también pide la historia clínica, la epicrisis o el RIPS, esas normas sí vienen
al caso y todo queda como antes. Sin el texto de la glosa, también como antes.
"""

from __future__ import annotations

import pytest

from app.services.glosa_ia_prompts import (
    _SO_CITA_LAS_NORMAS,
    _SO_LA_HISTORIA_CLINICA,
    _SO_P3_CON_NORMAS,
    SYSTEM_SO,
    _sin_normas_de_otro_tema,
    build_user_prompt,
    get_system_prompt,
    la_glosa_pide_la_orden_o_el_resultado,
)
from app.services.multi_agente import agente_juridico, orquestar_dictamen
from tests.test_services.test_la_arl_sin_el_regimen_de_salud import _prompts_del_motor

GLOSA_N08 = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800"
)
# Las mismas palabras con tildes y en minúscula, como pueden llegar del Excel.
GLOSA_N08_CON_TILDES = "SO0801 - no se anexa órdenes médicas ni resultados del hemograma"
GLOSA_CON_HISTORIA = (
    "SO0801 - NO SE ANEXA ORDEN MEDICA NI LA HISTORIA CLÍNICA DEL PACIENTE - CUPS 902210"
)
GLOSA_CON_EPICRISIS = "SO0101 - NO SE APORTA EPICRISIS NI RESULTADO DE LABORATORIO"
GLOSA_CON_RIPS = "SO0801 - EL RESULTADO NO COINCIDE CON EL RIPS RADICADO"
GLOSA_COMO_RESULTADO = (
    "SO0201 - COMO RESULTADO DE LA AUDITORIA SE EVIDENCIA QUE FALTA LA HOJA DE GASTOS"
)
NORMAS_SO = ["RESOLUCION 1995 DE 1999", "RESOLUCION 866 DE 2021", "RESOLUCION 2284 DE 2023"]


def _bloque_multiagente(prompt: str) -> str:
    i = prompt.find("═══ BLOQUE MULTI-AGENTE")
    assert i >= 0, "el prompt no trae el bloque multi-agente"
    fin = prompt.find("═══════════════════════════════════════════", i + 10)
    return prompt[i : fin if fin > 0 else len(prompt)]


def _bloque_del_agente_juridico(prompt: str) -> str:
    bloque = _bloque_multiagente(prompt)
    i = bloque.find("[AGENTE JURÍDICO]")
    fin = bloque.find("[AGENTE CLÍNICO]", i)
    return bloque[i : fin if fin > 0 else len(bloque)]


class TestCuandoAplica:
    @pytest.mark.parametrize("glosa", [GLOSA_N08, GLOSA_N08_CON_TILDES])
    def test_la_glosa_de_la_bateria(self, glosa):
        assert la_glosa_pide_la_orden_o_el_resultado("SO0801", glosa)

    @pytest.mark.parametrize(
        "glosa",
        [GLOSA_CON_HISTORIA, GLOSA_CON_EPICRISIS, GLOSA_CON_RIPS],
        ids=["historia-clinica", "epicrisis", "rips"],
    )
    def test_si_tambien_pide_lo_que_si_tiene_norma_queda_como_antes(self, glosa):
        assert not la_glosa_pide_la_orden_o_el_resultado(glosa[:6], glosa)

    def test_como_resultado_de_la_auditoria_no_es_pedir_el_resultado(self):
        assert not la_glosa_pide_la_orden_o_el_resultado("SO0201", GLOSA_COMO_RESULTADO)

    @pytest.mark.parametrize("codigo", ["FA0801", "TA0801", "CL0801", "AU0801", "", None])
    def test_solo_en_las_glosas_de_soportes(self, codigo):
        assert not la_glosa_pide_la_orden_o_el_resultado(codigo, GLOSA_N08)

    @pytest.mark.parametrize("texto", [None, "", "   "])
    def test_sin_el_texto_de_la_glosa_queda_como_antes(self, texto):
        assert not la_glosa_pide_la_orden_o_el_resultado("SO0801", texto)


class TestElMaterialDelPrompt:
    def test_la_glosa_de_la_bateria_se_queda_sin_ninguna_norma(self):
        assert _sin_normas_de_otro_tema(NORMAS_SO, "SO0801", GLOSA_N08) == []

    def test_con_la_historia_clinica_las_normas_siguen(self):
        assert _sin_normas_de_otro_tema(NORMAS_SO, "SO0801", GLOSA_CON_HISTORIA) == NORMAS_SO

    def test_el_prompt_no_trae_normas_y_dice_por_que(self):
        p = build_user_prompt(
            texto_glosa=GLOSA_N08, contexto_pdf="", codigo="SO0801", eps="NUEVA EPS"
        )
        assert "[NORMATIVA CON TEXTO LITERAL" not in p
        assert "[FUNDAMENTO DE ESTA GLOSA]" in p
        assert "No cites ninguna norma como fundamento" in p
        assert "2 normas clave" not in p
        assert "fundamenta en contrato y normativa" not in p
        assert "fundamenta en la normativa" not in p
        assert "(Res. 1995/1999)" not in p

    def test_con_la_historia_clinica_el_prompt_queda_como_antes(self):
        p = build_user_prompt(
            texto_glosa=GLOSA_CON_HISTORIA, contexto_pdf="", codigo="SO0801", eps="NUEVA EPS"
        )
        assert "[NORMATIVA CON TEXTO LITERAL" in p
        assert "[FUNDAMENTO DE ESTA GLOSA]" not in p


class TestElModuloDeSoportes:
    """El prompt del sistema de SO mandaba «Cita Res. 2284/2023 … y Res. 1995/1999»."""

    def test_las_frases_que_se_cambian_estan_en_el_modulo(self):
        # Si alguien reescribe el módulo SO, el cambio de P-61 dejaría de pegar.
        for frase in (_SO_LA_HISTORIA_CLINICA, _SO_CITA_LAS_NORMAS, _SO_P3_CON_NORMAS):
            assert frase in SYSTEM_SO

    def test_la_glosa_de_la_bateria_no_recibe_la_orden_de_citar(self):
        s = get_system_prompt("SO", "NUEVA EPS", texto_glosa=GLOSA_N08)
        for frase in (_SO_LA_HISTORIA_CLINICA, _SO_CITA_LAS_NORMAS, _SO_P3_CON_NORMAS):
            assert frase not in s
        assert "No cites norma" in s and "P3 ofrece el soporte que se pide" in s

    def test_con_el_documento_que_ya_preciso_la_entidad_tambien(self):
        s = get_system_prompt(
            "SO",
            "NUEVA EPS",
            documento_que_precisa="ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA",
            texto_glosa=GLOSA_N08,
        )
        assert _SO_CITA_LAS_NORMAS not in s and "No cites norma" in s

    @pytest.mark.parametrize("texto", [None, GLOSA_CON_HISTORIA])
    def test_sin_texto_o_con_la_historia_queda_como_antes(self, texto):
        s = get_system_prompt("SO", "NUEVA EPS", texto_glosa=texto)
        assert _SO_CITA_LAS_NORMAS in s and "No cites norma" not in s

    def test_otra_familia_no_cambia(self):
        assert get_system_prompt("FA", "NUEVA EPS", texto_glosa=GLOSA_N08) == get_system_prompt(
            "FA", "NUEVA EPS"
        )


class TestElAgenteJuridico:
    def test_la_glosa_de_la_bateria_no_recibe_normas_primarias(self):
        jur = agente_juridico("SO0801", "NUEVA EPS", "INICIAL", GLOSA_N08)
        assert jur["normas_primarias"] == []
        # El Manual Único se sigue nombrando para la causal, como en toda glosa.
        assert any("2284" in n for n in jur["marco"])

    @pytest.mark.parametrize("texto", [GLOSA_CON_HISTORIA, None])
    def test_con_la_historia_clinica_o_sin_texto_queda_como_antes(self, texto):
        jur = agente_juridico("SO0801", "NUEVA EPS", "INICIAL", texto)
        todo = " | ".join(jur["normas_primarias"])
        assert "1995" in todo and "948/2026" in todo, todo

    def test_el_bloque_del_orquestador(self):
        jur = _bloque_del_agente_juridico(
            orquestar_dictamen(
                codigo_glosa="SO0801", eps="NUEVA EPS", etapa="INICIAL", texto_glosa=GLOSA_N08
            )
        )
        assert "Normas PRIMARIAS" not in jur
        assert "1995" not in jur and "948" not in jur, jur


# ── De punta a punta: el prompt que recibe la IA en el motor ─────────────
@pytest.mark.asyncio
async def test_el_prompt_del_motor_no_le_da_normas(monkeypatch, banco_hus):
    sistema, user = await _prompts_del_motor(monkeypatch, banco_hus, "NUEVA EPS", GLOSA_N08)
    assert _SO_CITA_LAS_NORMAS not in sistema and "No cites norma" in sistema
    assert "[NORMATIVA CON TEXTO LITERAL" not in user
    assert "[FUNDAMENTO DE ESTA GLOSA]" in user
    jur = _bloque_del_agente_juridico(user)
    assert "1995" not in jur and "948" not in jur, jur
    assert "2 normas clave" not in user


@pytest.mark.asyncio
async def test_con_la_historia_clinica_el_motor_queda_como_antes(monkeypatch, banco_hus):
    sistema, user = await _prompts_del_motor(
        monkeypatch, banco_hus, "NUEVA EPS", GLOSA_CON_HISTORIA
    )
    assert _SO_CITA_LAS_NORMAS in sistema
    assert "[FUNDAMENTO DE ESTA GLOSA]" not in user
    jur = _bloque_del_agente_juridico(user)
    assert "1995" in jur, jur
