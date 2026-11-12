"""«Mi día», «Mi desempeño» e «Inteligencia» se abren desde «Expediente» (29-10-2026).

Yesid, con los tres botones del menú en pantalla: «estos apartados me gustaria
quitarlos o unificarlos en el boton que dice EXPEDIENTE porque veo que son
cosas que no me aportan nada y si me llenan todo».

«Expediente» es solo de coordinación. Por eso salen del menú solo para
coordinación. El gestor no tiene «Expediente»: su «Mi día» sigue entre las seis
pantallas de todos los días (decisión de Yesid del 06-10, «6 arriba, el resto
plegado»), y «Mi desempeño» sigue en su menú.
"""

from __future__ import annotations

import re
from pathlib import Path

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def _boton(id_pantalla: str) -> str:
    m = re.search(r"<button[^>]*onclick=\"sidebarTab\(this,'" + id_pantalla + r"'\)\"[^>]*>", HTML)
    assert m, id_pantalla
    return m.group(0)


def test_los_tres_quedan_marcados_para_expediente():
    for pantalla in ("mi-dia", "mi-desempeno", "inteligencia"):
        assert 'data-en-expediente="1"' in _boton(pantalla), pantalla


def test_salen_del_menu_solo_para_coordinacion():
    funcion = HTML[HTML.index("function aplicarPermisosDelMenu") :][:3000]
    bloque = funcion[funcion.index("data-en-expediente") - 200 :][:500]
    assert "if(puede)" in bloque, "solo coordinación, que es quien tiene «Expediente»"
    # El gestor sigue con «Mi día» entre las seis de todos los días.
    assert "var MENU_DIARIO_GESTOR = [" in HTML and "'mi-dia'];" in HTML


def test_expediente_los_abre():
    panel = HTML[HTML.index('id="p-expediente"') :][:3000]
    for pantalla, nombre in (
        ("mi-dia", "Mi día"),
        ("mi-desempeno", "Mi desempeño"),
        ("inteligencia", "Inteligencia"),
    ):
        # Desde el 12-11-2026 (PN-36) pasan por `expIrA`, que además les pone
        # arriba el «Volver al expediente».
        assert f"expIrA('{pantalla}')\">{nombre}</button>" in panel, pantalla
    funcion = HTML[HTML.index("function expIrA(id){") :][:400]
    assert "sidebarTab(document.getElementById('sn-expediente'), id)" in funcion


def test_venga_de_donde_venga_el_menu_marca_expediente():
    funcion = HTML[HTML.index("function sidebarTab(el, id){") :][:800]
    assert "data-en-expediente" in funcion and "document.getElementById('sn-expediente')" in funcion
