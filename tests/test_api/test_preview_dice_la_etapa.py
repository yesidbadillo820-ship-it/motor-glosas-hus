"""La vista previa dice la etapa con la misma regla del motor (MP-03, 19-10-2026).

La guía pregunta la etapa (Yesid: «P-74 - debe preguntar») y la trae marcada
si el texto la dice. La pantalla tenía su propia regla (/RATIFIC/) y el motor
otra, más amplia (`clasificar_etapa_procesal`): «se mantiene la glosa» era
ratificación para el motor y para la guía no.
"""

from __future__ import annotations

import pytest

from app.api import deps
from app.models.db import UsuarioRecord


@pytest.fixture
def pedir(client):
    from app.main import app

    app.dependency_overrides[deps.get_auditor_o_superior] = lambda: UsuarioRecord(
        id=992, email="gestor@hus.gov.co", rol="AUDITOR", activo=1
    )
    try:
        yield lambda texto: client.post("/analizar/preview", json={"texto": texto, "eps": ""})
    finally:
        app.dependency_overrides.pop(deps.get_auditor_o_superior, None)


@pytest.mark.parametrize(
    "texto,etapa",
    [
        ("COOSALUD TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA $ 85.000", "INICIAL"),
        ("COOSALUD SE MANTIENE LA GLOSA SO3401 FALTA LA EPICRISIS $ 230.000", "RATIFICACION"),
        ("NUEVA EPS RATIFICA LA GLOSA TA0201 POR $ 85.000", "RATIFICACION"),
        # Revisión del 19-10: «RATIFICÓ» y «RATIFICO» salían INICIAL en el
        # servidor (la regla exigía «RATIFICA…») y la pantalla los marcaba.
        ("LA EPS RATIFICÓ LA GLOSA TA0201 POR $ 85.000", "RATIFICACION"),
        ("LA EPS RATIFICO LA GLOSA TA0201 POR $ 85.000", "RATIFICACION"),
        ("LA EPS NO ACEPTA LA RESPUESTA DEL PRESTADOR TA0201 $ 85.000", "RATIFICACION"),
        ("ACTA DE CONCILIACION COOSALUD TA0201 $ 85.000", "CONCILIACION"),
    ],
)
def test_la_etapa_sale_de_la_regla_del_motor(pedir, texto, etapa):
    r = pedir(texto)
    assert r.status_code == 200
    assert r.json()["etapa_sugerida"] == etapa
