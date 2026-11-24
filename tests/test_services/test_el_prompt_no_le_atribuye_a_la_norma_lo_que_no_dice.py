"""El prompt no le da a la IA normas que dicen otra cosa (24-11-2026).

Salió en la HUS0000574652 (SURA ARL), la segunda de las 15 facturas del 17-11. El
escrito de la VDRL (CL0801) decía que la Resolución 2284 de 2023 «exige un informe
de par académico o auditor médico de la misma especialidad», y el de la sala de
observación (CL0101) citaba «el artículo 17 del Código de Ética Médica (Ley 23 de
1981)» como autonomía médica. Las dos cosas las ponía el propio motor:

- a toda glosa CL o PE, `build_user_prompt` le pasaba el vicio «AUSENCIA DE
  CONCEPTO TECNICO ESPECIALIZADO… (Res. 2284/2023 Anexo Tecnico 3)» y le exigía
  nombrar al menos un vicio. El motor no tiene ese texto y el articulado de la
  Res. 2284 no lo dice (P-63, sin decidir desde el 14-10);
- el prompt del sistema decía «Ley 23/1981 (Ética Médica): Art. 1, Art. 11
  (decisión independiente)» y «PREVALENCIA DEL CRITERIO MÉDICO (Ley 23/1981 Art.
  11…)». El art. 11 dice «La actitud del médico ante el paciente será siempre de
  apoyo…» y el 17 «La cronicidad o incurabilidad de la enfermedad no constituye
  motivo para que el médico prive de asistencia a un paciente» (normogramas de la
  Supersalud y de la Cancillería, leídos el 24-11-2026).

Yesid: «sorprendeme con una resolutiva sorprendente, tu como agente de codigo y
auditor que harias».
"""

from __future__ import annotations

import pytest

from app.services.glosa_ia_prompts import build_user_prompt, get_system_prompt

# El prompt del sistema de una glosa CL, como lo arma el motor.
SYSTEM_PROMPT_BASE = get_system_prompt("CL", "SEGUROS DE VIDA DE PRUEBA S.A. ARL")

GLOSA_VDRL = (
    "CL0801 - Los cargos por apoyo diagnóstico que vienen relacionados en los soportes "
    "de cobro no son pertinentes - CUPS 906915 - PRUEBA NO TREPONEMICA MANUAL - Valor "
    "objetado: $ 26.700 - SE OBJETA EL RECONOCIMIENTO DE LA PRUEBA VDRL, TODA VEZ QUE "
    "CONFORME A LINEAMIENTOS TÉCNICOS VIGENTES DEL PROTOCOLO DE RIESGO BIOLÓGICO DICHA "
    "PRUEBA NO HACE PARTE DEL TAMIZAJE ESTÁNDAR"
)


@pytest.mark.parametrize("codigo", ["CL0801", "CL0101", "PE0101"])
def test_la_glosa_de_pertinencia_no_trae_el_vicio_del_par_academico(codigo):
    prompt = build_user_prompt(GLOSA_VDRL, "", codigo, "SEGUROS DE VIDA DE PRUEBA S.A. ARL")
    assert "AUSENCIA DE CONCEPTO TECNICO ESPECIALIZADO" not in prompt.upper()
    assert "PAR ACADEMICO" not in prompt.upper().replace("É", "E")
    assert "MISMA ESPECIALIDAD" not in prompt.upper()


def test_el_prompt_no_dice_que_el_art_11_de_la_ley_23_es_la_decision_independiente():
    assert "Art. 11 (decisión independiente)" not in SYSTEM_PROMPT_BASE
    assert "Ley 23/1981 Art. 11" not in SYSTEM_PROMPT_BASE


def test_el_prompt_avisa_que_los_arts_11_y_17_no_son_la_autonomia():
    assert "Art. 17 de la enfermedad crónica o incurable" in SYSTEM_PROMPT_BASE
    assert "Art. 10 (el médico indica los exámenes indispensables" in SYSTEM_PROMPT_BASE


def test_la_autonomia_sigue_con_la_ley_1751():
    assert "AUTONOMÍA DEL ACTO MÉDICO + LEX ARTIS AD HOC (Ley 1751/2015 Art. 17)" in (
        SYSTEM_PROMPT_BASE
    )
