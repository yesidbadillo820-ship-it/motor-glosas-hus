"""El reporte del robot de VCO dice qué códigos sí ofrece el portal (P-09, 09-12-2026).

LO QUE PASABA. Cuando el desplegable de RESPUESTA de VCO no trae el código que toca
(RE9901 con la HUS555848 el 15-09; RE9502 con la HUS570220 el 11-11), el robot no
escoge otro y lo reporta: «El dropdown no ofrece el código RE9502». Los códigos que sí
ofrece salían en la consola y en el `--log`, no en el reporte que se abre después.

LO QUE SE DECIDIÓ. Yesid, 09-12-2026 (G-73): «E: de acuerdo con la propuesta de cada
una». P-09: no escoger otro código y reportar, como hoy, y que el bot ponga en el
reporte los códigos que sí ofrece el portal, para escoger con la lista a la vista.

LO QUE HACE. El motivo del error, que es lo que va a la columna «detalle» del reporte,
trae la lista. Sigue sin escoger otro código.
"""

from __future__ import annotations

import importlib
import inspect
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture(scope="module")
def bot():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("responder_glosas_coosalud")
    finally:
        sys.path.remove(str(_TOOLS))


def test_el_motivo_trae_la_lista_de_lo_que_ofrece(bot):
    motivo = bot.motivo_sin_el_codigo(
        "RE9502", ["RE9901 - GLOSA EXTEMPORANEA", "RE9702 - ACEPTADA", "RE9801"]
    )
    assert motivo.startswith("El dropdown no ofrece el código RE9502.")
    assert "No se escogió otro." in motivo
    assert (
        "El portal ofrece (3): RE9901 - GLOSA EXTEMPORANEA | RE9702 - ACEPTADA | RE9801" in motivo
    )


def test_sin_lista_lo_dice(bot):
    motivo = bot.motivo_sin_el_codigo("RE9901", [])
    assert "No se pudo leer la lista de lo que sí ofrece" in motivo


def test_la_lista_larga_se_corta_y_dice_cuantas_faltan(bot):
    ofrecidos = [f"RE{9000 + i}" for i in range(30)]
    motivo = bot.motivo_sin_el_codigo("RE9502", ofrecidos)
    assert "El portal ofrece (30):" in motivo
    assert "RE9024" in motivo and "RE9025" not in motivo
    assert "… y 5 más" in motivo


def test_repetidas_y_espacios_no_ensucian_el_reporte(bot):
    motivo = bot.motivo_sin_el_codigo("RE9502", ["RE9901  -  X", "RE9901 - X", "", "  "])
    assert "El portal ofrece (1): RE9901 - X" in motivo


def test_el_robot_lo_usa_y_sigue_sin_escoger_otro_codigo(bot):
    """El error que sube al reporte es el motivo con la lista; no se hace clic en otra."""
    fuente = inspect.getsource(bot.responder_grupo)
    assert "raise RuntimeError(motivo_sin_el_codigo(cod, ofrecidos))" in fuente
    i = fuente.index("raise RuntimeError(motivo_sin_el_codigo(cod, ofrecidos))")
    # Antes del error no hay un clic a otra opción de la lista.
    tramo = fuente[fuente.index("if opcion is None:\n                if ofrecidos:") : i]
    assert ".click()" not in tramo


def test_el_detalle_del_reporte_es_el_motivo(bot):
    """La columna «detalle» del reporte guarda el texto del error tal cual."""
    fuente = inspect.getsource(bot)
    assert (
        'reg["detalle"] = str(e)' in fuente
        or 'reg["detalle"] = f"{type(e).__name__}: {e}"' in fuente
    )
