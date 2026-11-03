"""La bandeja de la página nueva no quita botones (29-10-2026).

Yesid, al ver la primera versión de /v2: «no queremos quitar botones o cosas
que son importantes y que hoy por hoy se usan en gran manera» (PN-04 en
`docs/DECISIONES_DEL_AUDITOR.md`). La ficha de `static/v2/v2-bandeja.js` lleva
las acciones de «Mis glosas» de la página de siempre (`static/index.html`,
`loadMisGlosas`): si alguna se cae, esta prueba lo dice.

Y «Responder» / «Abrir en Analizar» abre esa glosa en «Analizar» como el
botón de Mis glosas: desde el 30-10-2026 (PN-18), dentro de la página
principal (`#/analizar?responder=<id>`, que la de siempre recibe en su marco
con `?responder=<id>`).
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
CLASICA = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

# Lo que hace cada botón de «Mis glosas» y la ruta con que lo hace.
ACCIONES_DE_MIS_GLOSAS = {
    "Responder / Ver en Analizar": "'#/analizar?responder='",
    "PDF de la respuesta (radicable)": "/dictamen.pdf",
    "Marcar respondida": "/transicionar",
    "Marcar radicada (con el número)": "/marcar-radicada",
    "Enviar a revisión, aprobar, devolver": "/workflow'",
    "Reasignar": "/asignar'",
    "Nota crédito": "/nota-credito'",
    "Eliminar (a la papelera)": "method: 'DELETE'",
}


def test_la_ficha_lleva_todas_las_acciones_de_mis_glosas():
    faltan = [nombre for nombre, ruta in ACCIONES_DE_MIS_GLOSAS.items() if ruta not in BANDEJA]
    assert not faltan, f"La ficha de /v2 perdió estas acciones de Mis glosas: {faltan}"


def test_las_acciones_de_mis_glosas_siguen_en_la_pagina_de_siempre():
    """Si la página de siempre cambia de ruta, esta lista se tiene que revisar."""
    for ruta in ("/dictamen.pdf", "/marcar-radicada", "/transicionar", "/asignar", "/nota-credito"):
        assert ruta in CLASICA, ruta


def test_la_pagina_de_siempre_abre_la_glosa_que_manda_la_bandeja():
    assert re.search(r"\[\?&\]responder=\(\\d\+\)", CLASICA), "falta leer ?responder=<id>"
    bloque = CLASICA[CLASICA.index("responder=(\\d+)") :][:600]
    assert "responderGlosa(" in bloque
    # Se quita de la dirección para que recargar la página no la vuelva a abrir.
    assert "history.replaceState" in bloque


def test_eliminar_y_reasignar_solo_para_coordinacion():
    """Como en Mis glosas (`puedeAprobar`): el gestor no ve esos dos."""
    bloque = BANDEJA[BANDEJA.index("function accionesDe(") :][:2600]
    coord = bloque[bloque.index("if (coord) {") :]
    assert "'reasignar'" in coord[:400] and "'eliminar'" in coord[:400]


def test_el_escrito_sale_con_su_formato_en_la_ficha():
    """30-10-2026. En párrafos de texto la tabla de arriba del escrito (código,
    valor, código de respuesta) quedaba partida renglón por renglón. Yesid:
    «se daño el escrito vea comos sale todo feo». El escrito va con su formato,
    en un marco donde no corre nada de lo que traiga (sin «allow-scripts»), y
    con el escrito guardado que manda el motor (el de la glosa, sus conceptos
    o su última versión)."""
    assert '<iframe class="v2-escrito" id="fx-escrito"' in BANDEJA
    sandbox = re.findall(r'sandbox="([^"]*)"', BANDEJA)
    assert sandbox == ["allow-same-origin"], sandbox
    assert "f.escrito.html + '</body></html>'" in BANDEJA
    assert "f.escrito.parrafos.map(" not in BANDEJA
