"""La vista previa de «Analizar glosa» dice si la vigencia del contrato terminó
(01-12-2026).

El servidor manda `vigencia_terminada` con el contrato, para que la pantalla no diga
«Contrato vigente» de uno que ya terminó (`paEtiquetasDelContrato`). La historia y las
pruebas de la pantalla están en
`tests/test_frontend/test_la_vista_previa_no_dice_vigente_lo_vencido.py`.
"""

from __future__ import annotations

import pytest

from app.api import deps
from app.models.db import UsuarioRecord

VENCIDO = {
    "numero": "CONTRATO CON VIGENCIA TERMINADA: 440-DIGSA/DMBUG-2025 (venció 2026-07-30).",
    "tarifa": "TARIFA NO DETERMINADA — sin la fecha del servicio no se puede afirmar cuál rige.",
    "tipo": "",
    "_vigencia_vencida": True,
    "_tarifa_indeterminada": True,
}
VIGENTE = {
    "numero": "CONTRATOS CSA2025EVE3A005 + SSA2025EVE3A005",
    "tarifa": "SOAT -15 %",
    "tipo": "EPS / ASEGURADORA",
}


@pytest.fixture
def pedir(client, monkeypatch):
    """La vista previa con el contrato que se le dé, sin depender de la malla del día."""
    from app.api.routers import analizar
    from app.main import app

    app.dependency_overrides[deps.get_auditor_o_superior] = lambda: UsuarioRecord(
        id=994, email="gestor@hus.gov.co", rol="AUDITOR", activo=1
    )

    def _pedir(contrato: dict) -> dict:
        monkeypatch.setattr(analizar, "get_contrato", lambda *a, **k: dict(contrato))
        texto = "TA0201 - CONSULTA - Valor objetado: $ 85.000 - SE GLOSA MAYOR VALOR"
        r = client.post("/analizar/preview", json={"texto": texto, "eps": "DISPENSARIO MEDICO"})
        assert r.status_code == 200, r.text
        return r.json()["contrato"]

    try:
        yield _pedir
    finally:
        app.dependency_overrides.pop(deps.get_auditor_o_superior, None)


class TestLoQueMandaElServidor:
    def test_dice_que_la_vigencia_termino(self, pedir):
        c = pedir(VENCIDO)
        assert c["vigencia_terminada"] is True
        assert c["numero"].startswith("CONTRATO CON VIGENCIA TERMINADA")

    def test_el_que_rige_no_la_tiene_terminada(self, pedir):
        assert pedir(VIGENTE)["vigencia_terminada"] is False
