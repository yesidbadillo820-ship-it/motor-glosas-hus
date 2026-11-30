"""La vista previa de «Analizar glosa» dice el servicio de su renglón (13-11-2026).

En «Lo que el motor leyó en la glosa», las cuatro glosas de varias causales de la batería
«al límite» (L086 a L089) decían «Servicio: ESTUDIO FIRMADA POR EL RADIOLOGO - CUPS»: un
pedazo de la causal SO0803. La explicación completa está en
`tests/test_utils/test_el_servicio_sale_del_renglon_del_cups.py`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.api import deps
from app.models.db import UsuarioRecord

RAIZ = Path(__file__).resolve().parents[2]
CASOS = {
    c["id"]: c
    # 30-11-2026: las respuestas de la IA de estas pruebas se grabaron con los casos de la
    # batería como era antes de la malla del 18-11-2026 (la copia fija de abajo). La de
    # `tools/` se volvió a generar con la malla nueva y sus casos cambiaron.
    for c in json.loads(
        (RAIZ / "tests" / "test_services" / "bateria_ia_casos_5_grabada.json").read_text(
            encoding="utf-8"
        )
    )["casos"]
}


@pytest.fixture
def pedir(client):
    from app.main import app

    app.dependency_overrides[deps.get_auditor_o_superior] = lambda: UsuarioRecord(
        id=993, email="gestor@hus.gov.co", rol="AUDITOR", activo=1
    )
    try:
        yield lambda texto: client.post("/analizar/preview", json={"texto": texto, "eps": ""})
    finally:
        app.dependency_overrides.pop(deps.get_auditor_o_superior, None)


@pytest.mark.parametrize(
    ("caso", "cups", "servicio"),
    [
        ("L089", "868703", "GLUTEOPLASTIA DE AUMENTO CON DISPOSITIVO"),
        ("L087", "868206", "RITIDECTOMIA SUBPERIOSTICA"),
    ],
)
def test_la_vista_previa_dice_el_servicio_de_verdad(pedir, caso, cups, servicio):
    """Lo que ve el gestor antes de analizar, pegando la fila como la pega del Excel."""
    r = pedir(CASOS[caso]["eps"] + "\tHUS0000996089\t" + CASOS[caso]["glosa"])
    assert r.status_code == 200
    d = r.json()
    assert d["cups"] == cups
    assert d["descripcion_servicio"] == servicio
