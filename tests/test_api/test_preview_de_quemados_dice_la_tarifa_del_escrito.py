"""«Lo que el motor leyó en la glosa» dice la tarifa del escrito de quemados
(24-11-2026).

En la HUS0000574344 (PROTEGER, sin contrato) el recuadro decía «Tarifa aplicada:
SOAT PLENO — Manual Tarifario SOAT 2026 (… UVB …)» y el escrito, la tarifa
institucional de la Unidad de Quemados (Acuerdo 03 de 2018): la pantalla decía lo
contrario del papel.
"""

from __future__ import annotations

import pytest

from app.api import deps
from app.models.db import UsuarioRecord
from app.services.soat_pleno_reconocido import TARIFA_DE_QUEMADOS_EN_LA_PANTALLA

QUEMADOS = (
    "TA0101 - El cargo por estancias u observación de urgencias - CUPS 106M02 - INTERNACIÓN "
    "EN UNIDAD DE CUIDADO INTERMEDIO PEDIÁTRICO PACIENTE QUEMADO - Valor objetado: $ "
    "1.012.500 - TA0101= SE OBJTETA MAYOR VALOR COBRADO ESTANCIA INTERNACION EN UNIDAD DE "
    "CUIDADO INTERMEDIO PEDIATRICO ; IPS FACTURA 3 DIAS $ 4.661.400 , ( IPS NO RED SIN "
    "LEGALIZACION DE SERVICIOS CONTRADOS) EL VALOR SE RECONOCERA DE ACUERDO AL MANUAL "
    "TARIFARIO UVB PLENO POR VALOR DE $ 1.216.300 SE GLOSA LA DIFERENCIA $ 1.012.500"
)


@pytest.fixture
def pedir(client):
    from app.main import app

    app.dependency_overrides[deps.get_auditor_o_superior] = lambda: UsuarioRecord(
        id=993, email="gestor@hus.gov.co", rol="AUDITOR", activo=1
    )
    try:
        yield lambda texto, eps: client.post("/analizar/preview", json={"texto": texto, "eps": eps})
    finally:
        app.dependency_overrides.pop(deps.get_auditor_o_superior, None)


def test_quemados_sin_contrato_dice_la_tarifa_institucional(pedir):
    d = pedir(QUEMADOS, "PROTEGER EPS S.A.S.").json()
    contrato = d.get("contrato") or {}
    if "SIN CONTRATO" not in str(contrato.get("numero") or "").upper():
        pytest.skip("en esta base PROTEGER tiene contrato: el caso no aplica")
    assert contrato["tarifa"] == TARIFA_DE_QUEMADOS_EN_LA_PANTALLA
    assert "SOAT PLENO" not in contrato["tarifa"]


def test_lo_demas_sin_contrato_sigue_igual(pedir):
    texto = "TA0201 - CONSULTA - Valor objetado: $ 85.000 - SE GLOSA MAYOR VALOR DE LA CONSULTA"
    contrato = pedir(texto, "PROTEGER EPS S.A.S.").json().get("contrato") or {}
    assert contrato.get("tarifa") != TARIFA_DE_QUEMADOS_EN_LA_PANTALLA
