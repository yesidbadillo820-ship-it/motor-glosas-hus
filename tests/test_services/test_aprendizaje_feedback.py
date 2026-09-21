"""Tests del aprendizaje por retroalimentación (Ronda 3)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock


from app.services.aprendizaje_feedback import (
    _extraer_argumento_del_dictamen,
    aprender_de_decision_eps,
)


def test_extraer_argumento_del_dictamen_con_marker():
    html = (
        "<div><table>...</table><h4>ARGUMENTACIÓN JURÍDICA</h4>"
        "<p>ESE HUS NO ACEPTA LA GLOSA TA0201 por lo siguiente: "
        "el valor facturado coincide con el contrato S-13-1-03-1-04958.</p>"
        "<div>Nota: Generado con asistencia de IA</div></div>"
    )
    arg = _extraer_argumento_del_dictamen(html)
    assert "ESE HUS NO ACEPTA" in arg
    assert "Nota:" not in arg


def test_extraer_argumento_sin_html_devuelve_vacio():
    assert _extraer_argumento_del_dictamen("") == ""
    assert _extraer_argumento_del_dictamen(None) == ""


def test_extraer_argumento_corta_en_soportes():
    html = (
        "<div>ARGUMENTACIÓN JURÍDICA ESE HUS NO ACEPTA LA GLOSA. "
        "📎 RELACIÓN DE SOPORTES APORTADOS table tbody</div>"
    )
    arg = _extraer_argumento_del_dictamen(html)
    assert "ESE HUS NO ACEPTA" in arg
    assert "SOPORTES" not in arg


def _fake_glosa(**kwargs):
    """Factory para GlosaRecord mock."""
    defaults = dict(
        id=1,
        eps="FAMISANAR EPS",
        codigo_glosa="TA0201",
        dictamen="<h4>ARGUMENTACIÓN JURÍDICA</h4> ESE HUS NO ACEPTA LA GLOSA "
        "TA0201 porque el valor facturado coincide con el contrato "
        "vigente. Se solicita levantamiento. " * 2,
        valor_recuperado=100000.0,
        modelo_ia="groq/llama-3.3",
    )
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_decision_aceptada_no_aprende():
    """Si HUS aceptó la glosa, no hay nada que promover."""
    db = MagicMock()
    g = _fake_glosa()
    r = aprender_de_decision_eps(db, g, "ACEPTADA", "test@hus.gov.co")
    assert r["accion"] == "skip"


def test_decision_levantada_con_modelo_fijo_skip():
    """Si el dictamen fue plantilla fija, no la duplicamos en Gold."""
    db = MagicMock()
    g = _fake_glosa(modelo_ia="texto_fijo")
    r = aprender_de_decision_eps(db, g, "LEVANTADA", "test@hus.gov.co")
    assert r["accion"] == "skip"


def test_decision_levantada_sin_recuperado_skip():
    db = MagicMock()
    g = _fake_glosa(valor_recuperado=0)
    r = aprender_de_decision_eps(db, g, "LEVANTADA", "test@hus.gov.co")
    assert r["accion"] == "skip"


def test_decision_levantada_promueve_a_gold():
    """Caso feliz: glosa levantada con valor recuperado → crea Gold."""
    db = MagicMock()
    # query chain devuelve vacío (no hay duplicado)
    q = MagicMock()
    q.filter.return_value = q
    q.order_by.return_value = q
    q.all.return_value = []
    q.first.return_value = None
    db.query.return_value = q

    g = _fake_glosa(id=42, valor_recuperado=100_000)
    r = aprender_de_decision_eps(db, g, "LEVANTADA", "test@hus.gov.co")
    assert r["accion"] == "promovida"
    # Se debe haber llamado db.add() con la Plantilla Gold
    assert db.add.called
    assert db.commit.called


def test_decision_sin_eps_skip():
    db = MagicMock()
    g = _fake_glosa(eps=None)
    r = aprender_de_decision_eps(db, g, "LEVANTADA", "test@hus.gov.co")
    assert r["accion"] == "skip"


# ─── La mesa de pruebas puede dejar plantilla sin plata ──────────────────────
#
# 14-09-2026. En la mesa el auditor lee el dictamen poniéndose en los zapatos
# de la EPS: lo que afirma al levantar es «este escrito convence», no «entró
# plata». Todavía no ha entrado un peso.
#
# Con la exigencia de plata puesta para todos, la mesa dejaba al auditor entre
# dos salidas malas: anotar plata que ninguna EPS pagó —inventarse plata, justo
# lo que el motor tiene prohibido— o quedarse sin plantilla. Se midió: con el
# valor en 0 la respuesta era «skip: sin valor_recuperado > 0» y el prompt de
# la IA seguía recibiendo solo el banco genérico del HUS.
#
# La exigencia SIGUE EN PIE para las decisiones reales de la EPS, que es donde
# la plata existe de verdad. Esa es la que cuida
# `test_decision_levantada_sin_recuperado_skip`, aquí arriba.


def _db_sin_duplicados():
    db = MagicMock()
    q = MagicMock()
    q.filter.return_value = q
    q.order_by.return_value = q
    q.all.return_value = []
    q.first.return_value = None
    db.query.return_value = q
    return db


def test_levantada_sin_plata_desde_la_mesa_si_deja_plantilla():
    from app.services.aprendizaje_feedback import ORIGEN_MESA_DE_PRUEBAS

    db = _db_sin_duplicados()
    g = _fake_glosa(id=77, valor_recuperado=0)

    r = aprender_de_decision_eps(db, g, "LEVANTADA", ORIGEN_MESA_DE_PRUEBAS)

    assert r["accion"] == "promovida", r
    assert db.add.called


def test_desde_la_pantalla_la_exigencia_de_plata_sigue_en_pie():
    """El permiso es SOLO para la mesa: una decisión real de la EPS que dice
    haber levantado sin un peso recuperado sigue sin dejar plantilla."""
    db = _db_sin_duplicados()
    g = _fake_glosa(valor_recuperado=0)

    r = aprender_de_decision_eps(db, g, "LEVANTADA", "gestor@hus.gov.co")

    assert r["accion"] == "skip"
    assert r["razon"] == "sin valor_recuperado > 0"


def test_la_plantilla_de_la_mesa_no_se_titula_cero_pesos():
    """«$0» diría que se recuperaron cero pesos. Lo cierto es que nadie ha
    pagado todavía: son cosas distintas y la pantalla de Gold las muestra."""
    from app.services.aprendizaje_feedback import ORIGEN_MESA_DE_PRUEBAS

    db = _db_sin_duplicados()
    g = _fake_glosa(id=78, valor_recuperado=0)

    aprender_de_decision_eps(db, g, "LEVANTADA", ORIGEN_MESA_DE_PRUEBAS)

    creada = db.add.call_args[0][0]
    assert "$0" not in creada.titulo
    assert "mesa de pruebas" in creada.titulo
    assert "Sin valor recuperado anotado" in creada.notas


def test_con_plata_el_titulo_sigue_llevando_la_cifra():
    db = _db_sin_duplicados()
    g = _fake_glosa(id=79, valor_recuperado=2_350_000)

    aprender_de_decision_eps(db, g, "LEVANTADA", "gestor@hus.gov.co")

    creada = db.add.call_args[0][0]
    assert "$2,350,000" in creada.titulo
