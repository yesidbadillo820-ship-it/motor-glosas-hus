"""El inventario de lo que las páginas traen en línea (Fase 3.1 de la auditoría, 07-12-2026).

Plan de la auditoría de Yesid, punto 3.1: «Inventario de scripts y estilos en línea de
index.html y v2. Lista cerrada, con dueño». La herramienta `tools/inventario_en_linea.py`
cuenta, archivo por archivo, lo que una CSP estricta bloquearía. Solo lee.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import inventario_en_linea as inv  # noqa: E402

PAGINA = """<!doctype html><html><head>
<script src="/static/app.js"></script>
<script src="https://cdn.tailwindcss.com"></script>
<script>var a = 1;</script>
<style>.x{color:red}</style>
</head><body>
<button onclick="hacer()">A</button>
<a href="javascript:salir()" style="font-weight:700">B</a>
<div onmouseover='mirar()' style="color:blue">C</div>
<script>eval("2+2"); new Function("return 1");</script>
</body></html>"""


def test_cuenta_lo_que_trae_una_pagina(tmp_path):
    (tmp_path / "static").mkdir()
    ruta = tmp_path / "static" / "pagina.html"
    ruta.write_text(PAGINA, encoding="utf-8")
    a = inv.contar(ruta, tmp_path)
    assert a.ruta == "static/pagina.html"
    assert a.scripts_en_linea == 2, "los de archivo no cuentan"
    assert a.manejadores_en_linea == 2
    assert a.estilos_en_atributo == 2
    assert a.bloques_de_estilo == 1
    assert a.urls_javascript == 1
    assert a.eval_o_function == 2
    assert a.origenes_externos == ["https://cdn.tailwindcss.com"]
    assert a.total == 10


def test_en_el_javascript_cuenta_el_html_que_arma(tmp_path):
    (tmp_path / "static").mkdir()
    ruta = tmp_path / "static" / "cosa.js"
    ruta.write_text("x.innerHTML = '<button onclick=\"ir()\">ir</button>';", encoding="utf-8")
    assert inv.contar(ruta, tmp_path).manejadores_en_linea == 1


def test_recorre_las_paginas_de_verdad():
    archivos = {a.ruta: a for a in inv.inventario()}
    assert "static/index.html" in archivos and "static/v2/v2-base.js" in archivos
    assert archivos["static/index.html"].manejadores_en_linea > 0
    texto = inv.tabla(list(archivos.values()))
    assert "TOTAL" in texto and "static/index.html" in texto
