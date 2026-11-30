"""«Marcar radicada» de SALUD TOTAL arma el archivo con lo contestado en la Bandeja (PN-90).

Yesid, 30-11-2026: «con salud total tenemos algo se reponde por la plataforma de
filezilla y se sube el archivo que sale despues de analizarlo con el boton salud total
del motor pero la idea es que todo quede y que lo puedan hacer desde la bandeja».

En la ventana de «Marcar radicada» de una glosa de SALUD TOTAL (`canal.salud_total`)
aparece «El archivo para Salud Total»: se sube la notificación, «🔎 Revisar qué va»
dice factura por factura qué va y qué falta, y «⬇ Descargar el archivo» baja el
RTAGLOSA (POST /glosas/{id}/salud-total/archivo). Se prueba en el código de la
pantalla; la ruta y el servicio, en `tests/test_services/test_salud_total_desde_la_bandeja.py`.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def test_la_ventana_de_salud_total_trae_el_archivo():
    assert "function pasosDeSaludTotal(f)" in BANDEJA
    assert "(canal && canal.salud_total ? pasosDeSaludTotal(f) : '')" in BANDEJA
    assert "if (canal && canal.salud_total && !robot) prenderSaludTotal(" in BANDEJA
    assert 'name="st_notificacion" type="file"' in BANDEJA


def test_revisa_y_baja_por_la_misma_ruta():
    assert "api('/glosas/' + f.id + '/salud-total/archivo', { method: 'POST', body: cuerpo })" in (
        BANDEJA
    )
    assert "'/salud-total/archivo?descargar=1', { method: 'POST', body: cuerpo, blob: true }" in (
        BANDEJA
    )
    # Bajar se prende solo cuando el motor dijo que hay registros que van.
    assert "descargar.disabled = !d.registros;" in BANDEJA
    # Cambiar el archivo apaga «Descargar» hasta revisar otra vez.
    assert "campo.onchange = function () {" in BANDEJA


def test_dice_que_falta_y_lo_que_va_a_decir_el_archivo():
    assert "function lineaDeLaFactura(x)" in BANDEJA
    assert "registro(s) sin respuesta segura" in BANDEJA
    assert "Lo que dice el archivo: " in BANDEJA
    assert "Esa notificación no trae la factura de esta glosa" in BANDEJA


@pytest.mark.skipif(shutil.which("node") is None, reason="sin node")
def test_el_codigo_de_la_pantalla_es_javascript_valido():
    r = subprocess.run(
        ["node", "--check", str(RAIZ / "static" / "v2" / "v2-bandeja.js")],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
