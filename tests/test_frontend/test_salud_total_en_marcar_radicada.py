"""«Marcar radicada» arma el archivo de la entidad con lo contestado en la Bandeja.

PN-90, SALUD TOTAL. Yesid, 30-11-2026: «con salud total tenemos algo se reponde por la
plataforma de filezilla y se sube el archivo que sale despues de analizarlo con el boton
salud total del motor pero la idea es que todo quede y que lo puedan hacer desde la
bandeja».

PN-91, SANITAS. El mismo día: «este mismo sistema se podria implementar con sanitas que
es por correo y toca reponder el excel que ellos envian».

En la ventana de «Marcar radicada» de una glosa de SALUD TOTAL (`canal.salud_total`) o
de SANITAS (`canal.sanitas`) aparece la sección del archivo: se sube lo que mandó la
entidad, «🔎 Revisar qué va» dice factura por factura qué va y qué falta, y
«⬇ Descargar el archivo» baja el RTAGLOSA (POST /glosas/{id}/salud-total/archivo) o el
Excel lleno (POST /glosas/{id}/sanitas/excel). Se prueba en el código de la pantalla; las
rutas y los servicios, en `tests/test_services/test_salud_total_desde_la_bandeja.py` y
`tests/test_services/test_sanitas_desde_la_bandeja.py`.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def test_la_ventana_trae_el_archivo_de_salud_total_y_de_sanitas():
    assert "if (canal.salud_total) return ARCHIVO_DE_LA_ENTIDAD.salud_total;" in BANDEJA
    assert "if (canal.sanitas) return ARCHIVO_DE_LA_ENTIDAD.sanitas;" in BANDEJA
    # Donde el robot radica no aplica; por correo (SANITAS) y por FTP (Salud Total), sí.
    assert "var archivo = robot ? null : archivoDeLaEntidad(canal);" in BANDEJA
    assert BANDEJA.count("(archivo ? pasosDelArchivo(archivo) : '')") == 2
    assert "if (archivo) prenderElArchivo(v.cuerpo.querySelector('form'), f, archivo);" in BANDEJA
    assert 'name="archivo_entidad" type="file"' in BANDEJA


def test_cada_entidad_va_por_su_ruta_y_con_su_campo():
    assert "ruta: '/salud-total/archivo'," in BANDEJA
    assert "campo: 'notificacion'," in BANDEJA
    assert "ruta: '/sanitas/excel'," in BANDEJA
    assert "campo: 'excel'," in BANDEJA
    assert "porDefecto: '900006037.xlsx'," in BANDEJA


def test_revisa_y_baja_por_la_misma_ruta():
    assert "api('/glosas/' + f.id + cfg.ruta, { method: 'POST', body: cuerpo })" in BANDEJA
    assert (
        "api('/glosas/' + f.id + cfg.ruta + '?descargar=1', { method: 'POST', body: cuerpo, blob: true })"
        in BANDEJA
    )
    # Bajar se prende solo cuando el motor dijo que hay registros que van.
    assert "descargar.disabled = !d.registros;" in BANDEJA
    # Cambiar el archivo apaga «Descargar» hasta revisar otra vez.
    assert "campo.onchange = function () {" in BANDEJA


def test_dice_que_falta_y_lo_que_va_a_decir_el_archivo():
    assert "function lineaDeLaFactura(x)" in BANDEJA
    assert "registro(s) sin respuesta segura" in BANDEJA
    assert "ya traían respuesta y no se tocan" in BANDEJA
    assert "Lo que dice el archivo: " in BANDEJA
    assert "Esa notificación no trae la factura de esta glosa" in BANDEJA
    assert "Ese Excel no trae la factura de esta glosa" in BANDEJA


@pytest.mark.skipif(shutil.which("node") is None, reason="sin node")
def test_el_codigo_de_la_pantalla_es_javascript_valido():
    r = subprocess.run(
        ["node", "--check", str(RAIZ / "static" / "v2" / "v2-bandeja.js")],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
