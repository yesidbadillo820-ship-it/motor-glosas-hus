"""P-114: los comentarios del equipo en «Analizar», en la pestaña «Herramientas» (09-12-2026).

Las funciones que pintan y envían los comentarios de una glosa existían
(`cargarComentarios`, `enviarComentario`, `resolverComentario`, `eliminarComentario`),
y también sus estilos, pero la pantalla no tenía la caja. Yesid, G-73: «R: de acuerdo
con las 54»; lo que se propuso: poner la caja en la pestaña «Herramientas».
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
CSP = (RAIZ / "static" / "csp-analizar.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = INDEX.index(f"function {nombre}(")
    return INDEX[i : INDEX.index("\n}\n", i) + 2]


def _caja(glosa_id, destino):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _funcion("cajaDeComentarios")
        + f"process.stdout.write(JSON.stringify(cajaDeComentarios({json.dumps(glosa_id)}, "
        + f"{json.dumps(destino)})));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_la_caja_trae_lo_que_buscan_las_funciones_de_los_comentarios():
    html = _caja(42, None)
    for ident in ('id="thread-box"', 'id="thread-body"', 'id="thread-list"', 'id="thread-input"'):
        assert ident in html, ident
    assert 'id="thread-count"' in html and 'id="thread-toggle"' in html
    assert 'data-pa-accion="thread-enviar"' in html and 'data-pa-accion="thread-toggle"' in html
    # Las funciones que la usan buscan esos mismos ids.
    assert "getElementById('thread-list')" in _funcion("cargarComentarios")
    assert "getElementById('thread-input')" in _funcion("enviarComentario")


def test_abre_cerrada_y_se_abre_con_el_teclado():
    html = _caja(42, None)
    assert 'class="thread-box thread-collapsed"' in html and 'style="display:none"' in html
    assert 'role="button" tabindex="0"' in html and 'data-pa-teclado="thread"' in html
    assert "ev.key === 'Enter'" in CSP


def test_no_va_en_los_conceptos_del_lote_ni_sin_glosa_guardada():
    assert _caja(42, {"lote": 1}) == ""
    assert _caja(0, None) == ""


def test_va_en_la_pestana_herramientas_del_resultado():
    render = _funcion("renderResult")
    i = render.index("var herramientas =")
    herramientas = render[i : render.index("var pestanas", i)]
    assert "cajaDeComentarios(_idDeLaGlosa, destino)" in herramientas
