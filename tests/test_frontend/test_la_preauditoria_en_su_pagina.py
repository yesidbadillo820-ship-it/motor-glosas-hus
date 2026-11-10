"""La pre-auditoría, en su página (29-10-2026).

Yesid, después de pedir el calendario dentro de «Conciliación»: «igual la
pagina de preauditoria». La pantalla «Pre-auditoría» de /v2 era una copia
del resumen de /preauditoria: sus cifras pasan arriba de esa página, con
las tarjetas de la maqueta, y el menú de /v2 abre la página de siempre.
"""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = (RAIZ / "static" / "preauditoria.html").read_text(encoding="utf-8")
V2 = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
V2_PANTALLAS = (RAIZ / "static" / "v2" / "v2-pantallas.js").read_text(encoding="utf-8")
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")


def test_las_cifras_de_v2_estan_arriba_en_la_preauditoria():
    assert 'id="pa-resumen"' in PAGINA
    assert PAGINA.index('id="pa-resumen"') < PAGINA.index('<div class="tabs">')
    funcion = PAGINA[PAGINA.index("async function cargarResumenArriba") :][:3500]
    for ruta in (
        "/preauditoria/estadisticas",
        "/preauditoria/fuentes/pendientes-facturacion",
        "/pre-auditoria/resumen",
    ):
        assert ruta in funcion, ruta
    # Las mismas cifras que mostraba /v2: lo pendiente, lo listo, lo devuelto
    # con su tasa, lo que Facturación no ha radicado y el semáforo.
    for cifra in ("pendientes", "radicar", "tasa_devolucion", "vencidas", "semaforo_oficios"):
        assert cifra in funcion, cifra
    assert "cargarResumenArriba();" in PAGINA


def test_v2_ya_no_tiene_preauditoria_aparte():
    assert "V2.pantalla('preauditoria'" not in V2_PANTALLAS
    assert "function preauditoria(" not in V2_PANTALLAS
    # Desde el 09-11-2026 (PN-26) el menú lo pinta v2-base.js: la pre-auditoría
    # va en «5 · Facturas nuevas» y es la única que abre en su página.
    menu = V2_BASE[V2_BASE.index("var MENU = [") :][:12000]
    assert (
        "{ id: 'preauditoria', g: 'facturas', t: 'Pre-auditoría', ico: 'preauditoria', todos: true, propia: true, href: '/preauditoria' }"
        in menu
    )
    assert "preauditoria: '/preauditoria'" in V2_BASE
    assert 'data-icono="preauditoria"' not in V2, "el menú ya no va escrito a mano en v2.html"
