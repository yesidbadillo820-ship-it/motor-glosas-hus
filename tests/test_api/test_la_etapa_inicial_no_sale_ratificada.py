"""Con «Etapa: Inicial», una glosa que termina en «… PERTINENCIA EN
CONCILIACION» no sale con el texto fijo de ratificada (caso de Yesid del
20-10-2026: FA5802 de FAMISANAR, «¿por qué cuando quiero sacar la respuesta me
sale una respuesta ratificada si le doy en etapa inicial?»)."""

from __future__ import annotations

import re

from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)
from tests.test_services.test_etapa_procesal import GLOSA_FAMISANAR_FA5802


def _plano(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip().upper()


def test_la_fa5802_de_famisanar_sale_como_inicial(client, db_session, llamadas_ia):  # noqa: F811
    r = client.post(
        "/analizar",
        data=dict(
            eps="FAMISANAR EPS",
            etapa="INICIAL",
            valor_aceptado="0",
            tabla_excel=GLOSA_FAMISANAR_FA5802,
            modo_respuesta="defender",
        ),
    )
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    assert (j.get("etapa_procesal") or "INICIAL") == "INICIAL"
    papel = _plano(j.get("dictamen"))
    assert "GLOSA RATIFICADA" not in papel
    assert "NO ACEPTA GLOSA RATIFICADA" not in papel
    assert "SE MANTIENE LA RESPUESTA DADA EN TRÁMITE DE LA GLOSA INICIAL" not in papel
