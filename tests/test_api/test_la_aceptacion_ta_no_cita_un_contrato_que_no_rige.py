"""La aceptación de una glosa TA no cita un contrato que no se puede citar.

27-10-2026. Al aceptar una TA de una EPS sin contrato, el papel decía «…FRENTE A
LA TARIFA PACTADA EN SIN CONTRATO PACTADO.». Al correrlo con otras entidades
salieron dos más: «…PACTADA EN SIN NÚMERO EN LA MALLA — no citar número de
contrato.» (ARL y aseguradoras de la malla sin número) y «…PACTADA EN CONTRATO
CON VIGENCIA TERMINADA: 440-DIGSA/DMBUG-2025 (venció 2026-07-30)..», que además
nombra el contrato del Dispensario (DS-09 lo prohíbe). Yesid: «ayudame a corregir
y dejar listo todos estos errores».

Sin un contrato que rija, la tarifa no se llama «pactada» (MG-06): el motivo dice
«LA TARIFA APLICABLE AL SERVICIO» (lo propuso Claude). Con contrato, se cita con
la palabra CONTRATO delante, como en el resto del motor.
"""

from __future__ import annotations

import re

import pytest


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip().upper()


def _aceptacion(eps: str) -> str:
    from app.api.routers.analizar import _construir_dictamen_aceptacion

    return _texto(
        _construir_dictamen_aceptacion(
            eps=eps,
            codigo_glosa="TA0801",
            val_obj=50000.0,
            val_ac=50000.0,
            estado="ACEPTADA",
            cod_resp="RE9702",
            desc_resp="GLOSA ACEPTADA AL 100%",
            tabla_excel="TA0801 mayor valor cobrado",
            contexto_pdf="",
        )
    )


@pytest.mark.parametrize(
    "eps",
    [
        "SANITAS",
        "OTRA / SIN DEFINIR",
        "COMPAÑIA MUNDIAL DE SEGUROS",
        "DISPENSARIO MEDICO",
        # 30-11-2026: era NUEVA EPS, que la malla del 18-11-2026 prorrogó hasta el
        # 31-03-2027. SUMIMEDICAL (FPS23-050) terminó el 31-07-2026.
        "SUMIMEDICAL",
    ],
)
def test_sin_un_contrato_que_rija_no_se_cita(eps):
    d = _aceptacion(eps)
    for prohibido in (
        "SIN CONTRATO PACTADO",
        "SIN NÚMERO EN LA MALLA",
        "NO CITAR",
        "VIGENCIA TERMINADA",
        "TARIFA PACTADA",
        "440-DIGSA",
        "..",
    ):
        assert prohibido not in d, prohibido
    assert "FRENTE A LA TARIFA APLICABLE AL SERVICIO" in d


def test_con_contrato_que_rige_se_cita_con_su_nombre():
    d = _aceptacion("FAMISANAR EPS")
    assert "TARIFA PACTADA EN EL CONTRATO S-13-1-03-1-04958" in d


def test_el_motivo_sin_contrato():
    from app.api.routers.analizar import _motivo_de_aceptacion

    m = _motivo_de_aceptacion("TA0201", "")
    assert m.startswith("ESTO CORRESPONDE A UN MAYOR VALOR COBRADO FRENTE A LA TARIFA APLICABLE")
    assert "PACTADA" not in m
