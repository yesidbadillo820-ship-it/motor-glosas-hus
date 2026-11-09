"""La página principal es la nueva (29-10-2026, PN-17).

Yesid: «EMPIEZA CON LA FUSION DE V2 A LA PAGINA PRINCIPAL». Desde ese día:
- / sirve la página nueva (static/v2.html) y la de siempre queda en /clasica;
- los enlaces y marcadores viejos de la de siempre (/#analizar,
  /?tab=mis-glosas, /?responder=12) llegan a esa pantalla: desde el 30-10-2026
  (PN-18), dentro de la nueva (`test_una_sola_pagina.py`);
- PN-04, «no queremos quitar botones»: todo lo del menú de la de siempre está
  en el menú nuevo, y cada quien ve lo mismo que allá (coordinación,
  administración y el gestor). Hasta el 09-11-2026 lo que no iba arriba iba en
  «Más herramientas»; desde ese día el menú va por etapas, en una sola lista
  (PN-26).
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

RAIZ = Path(__file__).resolve().parents[2]
CLASICA = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
V2_HTML = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")


def _menu_de_la_clasica() -> dict[str, str]:
    """{pantalla: atributos del botón} del menú lateral de la de siempre."""
    nav = CLASICA[CLASICA.index('id="sidebar-nav"') :]
    nav = nav[: nav.index("</aside>")]
    salida = {}
    for m in re.finditer(r"<button ([^>]*class=\"sn-item[^\"]*\"[^>]*)>", nav):
        attrs = m.group(1)
        p = re.search(r"sidebarTab\(this,'([^']+)'\)|window\.location\.href='/([\w-]+)'", attrs)
        if p:
            salida[p.group(1) or p.group(2)] = attrs
    return salida


def _menu() -> dict[str, str]:
    """{pantalla: renglón} de la lista MENU de v2-base.js: el menú entero, por
    etapas (09-11-2026, PN-26)."""
    bloque = V2_BASE[V2_BASE.index("var MENU = [") :]
    bloque = bloque[: bloque.index("];")]
    return {m.group(1): m.group(0) for m in re.finditer(r"\{ id: '([\w-]+)'[^}]*\}", bloque)}


def _menu_de_v2() -> set[str]:
    """Las pantallas que el menú nuevo trae, propias, en su marco o con ↗."""
    return set(_menu())


def test_la_raiz_es_la_nueva_y_la_de_siempre_queda_en_clasica():
    from app.main import app

    with TestClient(app) as c:
        assert "V2.arrancar()" in c.get("/").text
        # Desde el 30-10-2026 (PN-20) solo se abre dentro de la nueva (test_una_sola_pagina.py).
        assert "doLogin" in c.get("/clasica?embebida=1").text
        r = c.get("/importar-masiva", follow_redirects=False)
        assert r.headers["location"] == "/#/importacion-masiva"


def test_los_enlaces_viejos_llegan_a_su_pantalla():
    bloque = V2_BASE[V2_BASE.index("var CLASICA = '/clasica';") :][:1400]
    assert "[?&]tab=" in bloque and "[?&]responder=" in bloque, "/?tab=… y /?responder=…"
    assert "^#([A-Za-z]" in bloque, "/#analizar (los de la nueva empiezan con #/)"
    # Ningún enlace de la nueva lleva a la de siempre por «/#…» o «/?responder».
    for archivo in (RAIZ / "static" / "v2").glob("*.js"):
        texto = archivo.read_text(encoding="utf-8")
        assert not re.search(r"['\"]/[#?]", texto), archivo.name
    assert 'href="/#' not in V2_HTML


def test_ningun_boton_del_menu_de_siempre_se_pierde():
    """PN-04: todo lo del menú de la de siempre está en el menú nuevo."""
    menu = _menu_de_la_clasica()
    escondidos = {p for p, a in menu.items() if "display:none" in a.replace(" ", "")}
    # «Inteligencia» se abre desde «Expediente» (PN-16), «Usuarios» es
    # «Configuración» y «Pre-auditoría de facturas» es «Pre-auditoría».
    ya_estan = _menu_de_v2() | {"inteligencia", "usuarios", "preauditoria"}
    faltan = sorted(set(menu) - escondidos - ya_estan)
    assert not faltan, f"Estas pantallas de la de siempre no quedaron en /: {faltan}"


def test_cada_quien_ve_lo_mismo_que_en_la_de_siempre():
    menu = _menu_de_la_clasica()
    lista = CLASICA[CLASICA.index("var AUDITOR_TABS_PERMITIDAS = {") :]
    lista = lista[: lista.index("};")]
    del_gestor = set(re.findall(r"'([\w-]+)':\s*true", lista))
    for pantalla, renglon in _menu().items():
        if "propia: true" in renglon:
            continue  # una pantalla de la nueva (el Validador RIPS, PN-19), no de la de siempre
        if "todos: true" in renglon:
            # Las del menú de arriba de antes (PN-19, PN-20): las veían todos, y
            # en el menú por etapas también (PN-26).
            continue
        attrs = menu.get(pantalla, "")
        if "data-solo-admin" in attrs:
            assert "quien: 'admin'" in renglon, pantalla
        elif "data-solo-coordinacion" in attrs or pantalla == "mando":
            assert "quien: 'coord'" in renglon, pantalla
        else:
            # El gestor ve en la nueva lo mismo que en la de siempre.
            assert ("gestor: true" in renglon) == (pantalla in del_gestor), pantalla


def test_la_de_siempre_tiene_como_volver():
    """El enlace va arriba del menú lateral, que se ve en cualquier ancho y en
    el celular. En la cabecera no cabía a 1024 px. No es un «sn-item», para
    que el reparto del menú del gestor no lo meta en «Más herramientas»."""
    nav = CLASICA[CLASICA.index('id="sidebar-nav"') :]
    nav = nav[: nav.index('class="sn-search"')]
    assert '<a href="/" class="sn-volver"' in nav
    assert "hdr-ir-nueva" not in CLASICA
