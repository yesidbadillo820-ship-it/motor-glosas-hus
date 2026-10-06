"""La pantalla no baja librerías de internet (06-10-2026).

Plan de estética, etapa 8, aprobado por Yesid. La pantalla bajaba Chart.js (los
gráficos del tablero) y SheetJS (Excel) de `cdn.jsdelivr.net` cada vez que se
abría. Si la red del hospital no alcanza ese sitio, el tablero no carga y sale
«No se pudo cargar: el tablero» (se vio en el contenedor, que no tiene
internet; en el PC del hospital cargaba). Ahora las sirve el propio motor desde
`static/vendor/`, y `static/vendor/LEEME.md` dice de dónde salieron y con qué
huella.

La prueba del navegador (`test_todo_se_lee_y_se_entra_sin_estorbos.py`) corre
sin internet y sin simular los gráficos: si la pantalla volviera a pedirlos
afuera, al entrar saldría el aviso de error.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"
VENDOR = RAIZ / "static" / "vendor"

# Archivo, encabezado de licencia con el que empieza y huella sha256 (la misma
# que anota static/vendor/LEEME.md).
LIBRERIAS = [
    (
        "chart.umd-4.4.0.js",
        "Chart.js v4.4.0",
        "321e3a3fa98da4aaa957d10be57cbb514de0989eed8f9d726b5d05902cd01904",
    ),
    (
        "xlsx.full.min-0.18.5.js",
        "SheetJS",
        "c9506197caf809a075b6dee1da0d36fb19da7158ffe8a88e7b0c96c5d8623c99",
    ),
]


def _html() -> str:
    return INDEX.read_text(encoding="utf-8")


def test_ningun_script_se_baja_de_internet():
    html = _html()
    externos = re.findall(r"<script[^>]+src=\"(https?://[^\"]+)\"", html)
    dinamicos = re.findall(r"\.src\s*=\s*'(https?://[^']+\.js)'", html)
    assert not externos, externos
    assert not dinamicos, dinamicos
    for cdn in ("cdn.jsdelivr.net", "unpkg.com", "cdnjs.cloudflare.com"):
        assert cdn not in html, cdn


@pytest.mark.parametrize("archivo,encabezado,huella", LIBRERIAS)
def test_la_libreria_esta_en_el_motor_tal_cual_salio_del_registro(archivo, encabezado, huella):
    ruta = VENDOR / archivo
    assert ruta.exists(), f"falta {ruta}"
    datos = ruta.read_bytes()
    assert encabezado in datos[:200].decode("utf-8", "ignore"), "sin su encabezado de licencia"
    assert hashlib.sha256(datos).hexdigest() == huella, (
        "el archivo cambió: si se actualizó la versión, actualizar también LEEME.md y esta prueba"
    )
    assert huella in (VENDOR / "LEEME.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("archivo", [a for a, _, _ in LIBRERIAS])
def test_la_pantalla_la_pide_al_motor(archivo):
    assert f"/static/vendor/{archivo}" in _html()
