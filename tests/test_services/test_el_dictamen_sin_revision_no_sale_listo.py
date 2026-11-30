"""Si una revisión del motor se cae a mitad del análisis, el escrito no sale LISTO.

POR QUÉ EXISTE (A3 del plan del fin de semana, 27-11-2026). La revisión de citas
corre después de que la IA escribe. Si se caía, el motor lo anotaba con
`logger.debug` (que en el PC no se ve), dejaba `verif_citas = None` y seguía: sin
reporte de citas no había hallazgos GRAVES que frenaran, y el escrito podía salir
LISTO sin que nadie hubiera revisado una sola cita. Lo mismo con las dos revisiones
que se repiten al final, cuando el texto cambió.

Ahora cada revisión que falla queda anotada, y el escrito sale NO LISTO con el
motivo a la vista. Ese motivo se guarda con la glosa (`veredicto_guardado`), así que
la Bandeja también lo dice.

Las glosas y los escritos son inventados (los del PPL de la batería B32).
"""

from __future__ import annotations

import pytest

from app.services.marcas_de_bloqueo import motivo_revision_fallida
from tests.test_services.test_la_revision_del_no_listo import ESCRITO_B32, GLOSA_B32, _analizar


def _revision_que_se_cae(monkeypatch):
    import app.services.citation_verifier as cv

    def se_cae(*a, **k):
        raise RuntimeError("el corpus de normas no cargó")

    monkeypatch.setattr(cv, "verificar_citas", se_cae)


@pytest.mark.asyncio
async def test_sin_revision_de_citas_el_escrito_sale_no_listo(monkeypatch, caplog):
    _revision_que_se_cae(monkeypatch)
    caplog.set_level("WARNING")
    r = await _analizar(monkeypatch, "PPL", GLOSA_B32, ESCRITO_B32, fecha_radicacion="2026-03-10")
    assert r.bloqueado_para_radicar, "salió LISTO sin que se revisara una sola cita"
    motivos = " | ".join(r.motivos_bloqueo or [])
    assert "Una revisión del motor no se pudo hacer" in motivos
    assert "la revisión de las citas" in motivos
    # El motivo es un defecto (NO LISTO), no un dato que completa el auditor.
    assert not any("revisión del motor" in d for d in (r.faltan_datos or []))
    assert "el corpus de normas no cargó" in caplog.text


@pytest.mark.asyncio
async def test_con_la_revision_de_citas_no_aparece_ese_motivo(monkeypatch):
    r = await _analizar(monkeypatch, "PPL", GLOSA_B32, ESCRITO_B32, fecha_radicacion="2026-03-10")
    assert not any("revisión del motor" in m for m in (r.motivos_bloqueo or []))


def test_el_motivo_nombra_cada_revision_una_vez():
    motivo = motivo_revision_fallida(
        ["la revisión de las citas", "la última revisión de las citas", "la revisión de las citas"]
    )
    assert motivo.count("la revisión de las citas") == 1
    assert "la última revisión de las citas" in motivo
    assert motivo.endswith("Vuelva a analizarla.")


def test_el_veredicto_guardado_lleva_el_motivo():
    """La Bandeja lee el veredicto guardado: el motivo tiene que llegar ahí."""
    import json
    from types import SimpleNamespace

    from app.services import veredicto_guardado

    glosa = SimpleNamespace()
    motivo = motivo_revision_fallida(["la revisión de las citas"])
    resultado = SimpleNamespace(
        bloqueado_para_radicar=True,
        motivos_bloqueo=[motivo],
        faltan_datos=None,
        soportes_citados=None,
    )
    veredicto_guardado.guardar(glosa, resultado, "<p>escrito</p>")
    assert glosa.veredicto_radicar == veredicto_guardado.NO_LISTO
    assert json.loads(glosa.veredicto_motivos) == [motivo]
