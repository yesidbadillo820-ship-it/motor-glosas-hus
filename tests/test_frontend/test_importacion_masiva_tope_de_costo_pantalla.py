"""La pantalla de la Importación masiva sobre el tope: el botón rojo pregunta el costo
(19-11-2026, PN-56).

Yesid escogió «Dejar procesar con confirmación»: «El botón rojo sale encendido
y, antes de procesar, pregunta si acepta ese costo en dólares». Hasta ese día el
aviso pedía oprimir el botón rojo, pero el botón salía apagado con «No hay filas
válidas para procesar».

El freno del motor: `tests/test_api/test_importacion_masiva_tope_de_costo.py`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_frontend.test_importacion_masiva_pide_la_fecha_pantalla import (
    _datos,
    _vista_previa,
)

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _pregunta(datos) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _funcion("imPreguntaDelCosto")
        + f"process.stdout.write(JSON.stringify(imPreguntaDelCosto({json.dumps(datos)})));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestElBotonRojo:
    def test_sale_encendido_y_dice_que_pasa_del_tope(self):
        html = _vista_previa(_datos(bloquear=True, costo_estimado_usd=25.5, ok_para_procesar=True))
        assert 'onclick="confirmarImportMasiva()"' in html
        assert "🚨 Confirmar y procesar (sobrepasa umbral)" in html
        assert "El costo pasa del tope" in html
        assert "antes de empezar le pregunta si acepta ese costo" in html
        assert "No hay filas válidas para procesar" not in html


class TestLaPregunta:
    def test_dice_el_costo_y_el_tope_en_dolares(self):
        assert _pregunta(
            {"bloquear": True, "costo_estimado_usd": 25.5, "umbral_alerta_usd": 20}
        ) == (
            "El costo estimado de la IA para este lote es $25.50 de dólar, más que el tope de "
            "$20.00.\n\n¿Acepta ese costo y procesa el lote?"
        )

    @pytest.mark.parametrize("datos", [None, {}, {"bloquear": False, "costo_estimado_usd": 1}])
    def test_por_debajo_del_tope_no_pregunta(self, datos):
        assert _pregunta(datos) == ""

    def test_se_pregunta_antes_de_procesar_y_viaja_la_confirmacion(self):
        confirmar = _funcion("confirmarImportMasiva")
        i_pregunta = confirmar.index("if(preguntaCosto && !confirm(preguntaCosto)) return;")
        assert i_pregunta < confirmar.index("fetch('/glosas/importar-masiva'")
        assert "confirmar_costo: !!preguntaCosto," in confirmar
