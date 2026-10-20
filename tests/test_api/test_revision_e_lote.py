"""«Generar respuestas en lote» respeta la plata guardada (quinta revisión en
contra, 20-10-2026).

Con «Regenerar aunque ya tengan dictamen», el lote rehacía el papel de una
glosa ACEPTADA al 100 % como una defensa («RE9901 GLOSA NO ACEPTADA … SE
SOLICITA EL LEVANTAMIENTO TOTAL»), mientras la base y el Excel del DGH
seguían en RE9702 con $804.000 aceptados: el papel que se radica decía lo
contrario de la plata. El lote guardaba el dictamen del motor sin pasar por la
regla de la plata (`_plata_del_escrito`), que re-analizar sí usa. Ahora el
papel sale de esa regla con lo guardado, y la plata no se toca.
"""

from __future__ import annotations

import re

from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    _guardada,
    client,
    db_session,
    llamadas_ia,
)


def _plano(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip().upper()


def _lote(client, glosa):  # noqa: F811
    r = client.post("/glosas/generar-lote", json={"glosa_ids": [glosa.id], "sobrescribir": True})
    assert r.status_code == 200, r.text
    assert r.json()["procesadas"] == 1, r.json()


def test_una_aceptada_al_100_sigue_aceptando(client, db_session, llamadas_ia):  # noqa: F811
    g = _guardada(
        db_session,
        estado="ACEPTADA",
        valor_aceptado=804_000,
        codigo_respuesta="RE9702",
        auditor_email="gestor@hus.gov.co",
        dictamen="<div>papel de antes</div>",
    )
    _lote(client, g)
    db_session.refresh(g)
    assert (g.estado, g.valor_aceptado, g.codigo_respuesta) == ("ACEPTADA", 804_000, "RE9702")
    papel = _plano(g.dictamen)
    assert "ACEPTA GLOSA TOTAL" in papel
    assert "NO ACEPTA" not in papel and "RE9901" not in papel


def test_una_parcial_sigue_aceptando_su_parte(client, db_session, llamadas_ia):  # noqa: F811
    g = _guardada(
        db_session,
        estado="PARCIALMENTE_ACEPTADA",
        valor_aceptado=300_000,
        codigo_respuesta="RE9801",
        auditor_email="gestor@hus.gov.co",
        dictamen="<div>papel de antes</div>",
    )
    _lote(client, g)
    db_session.refresh(g)
    assert (g.estado, g.valor_aceptado, g.codigo_respuesta) == (
        "PARCIALMENTE_ACEPTADA",
        300_000,
        "RE9801",
    )
    assert "300.000" in _plano(g.dictamen)


def test_una_defensa_sigue_defendiendo(client, db_session, llamadas_ia):  # noqa: F811
    g = _guardada(
        db_session,
        estado="RESPONDIDA",
        valor_aceptado=0,
        codigo_respuesta="RE9901",
        auditor_email="gestor@hus.gov.co",
        dictamen="<div>papel de antes</div>",
    )
    _lote(client, g)
    db_session.refresh(g)
    assert (g.estado, g.valor_aceptado, g.codigo_respuesta) == ("RESPONDIDA", 0, "RE9901")
    assert "ACEPTA GLOSA TOTAL" not in _plano(g.dictamen)


def test_una_aceptada_con_centavos_no_sale_parcial(client, db_session, llamadas_ia):  # noqa: F811
    """Sexta revisión en contra (20-10): el lote le cortaba los centavos a lo
    aceptado ($40.659,50 → $40.659) y la aceptada al 100 % salía con un papel
    «RE9801 … ACEPTA PARCIALMENTE … LA DIFERENCIA DE $0 NO ES ACEPTADA»,
    mientras la base y el DGH seguían en RE9702."""
    g = _guardada(
        db_session,
        estado="ACEPTADA",
        valor_objetado=40_659.5,
        valor_aceptado=40_659.5,
        codigo_respuesta="RE9702",
        auditor_email="gestor@hus.gov.co",
        texto_glosa_original="AU0601 - AUTORIZACION - CUPS 890201 - Valor objetado: $ 40.659,50",
        dictamen="<div>papel de antes</div>",
    )
    _lote(client, g)
    db_session.refresh(g)
    assert (g.estado, g.valor_aceptado, g.codigo_respuesta) == ("ACEPTADA", 40_659.5, "RE9702")
    papel = _plano(g.dictamen)
    assert "RE9702" in papel
    assert "RE9801" not in papel and "PARCIAL" not in papel
    assert "NO ACEPTA" not in papel
