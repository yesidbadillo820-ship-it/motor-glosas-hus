"""El calendario de las mesas vive en «Conciliación» (29-10-2026).

Yesid, al ver el calendario de /v2: «ya tenemos la pagina de conciliaciones
que es donde se hacen las mesas, me gustaria que esta parte estuviera alla,
asi de esta manera optimizamos la pagina y colocamos todo donde debe ir sin
tener paginas por aparte». Y «no queremos quitar botones» (PN-04): todo lo
que hacía el calendario de /v2 sigue en el de «Conciliación».
"""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CLASICA = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
CALENDARIO = (RAIZ / "static" / "conciliacion-calendario.js").read_text(encoding="utf-8")
V2 = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")

# Lo que hacía el calendario de /v2 y la ruta con que lo hace.
LO_QUE_HACIA = {
    "Ver el mes, la semana o la lista": "/agenda-conciliaciones?desde=",
    "Anotar una mesa": "'/agenda-conciliaciones', { method: 'POST'",
    "Cambiarla, marcarla realizada o cancelarla": "method: 'PATCH'",
    "Quitarla (sin borrarla)": "method: 'DELETE'",
    "Las entidades para escoger": "/agenda-conciliaciones/entidades",
    "Las notas del mes": "/agenda-conciliaciones/notas/",
    "Cargar el cronograma de Excel, con la vista previa": "/agenda-conciliaciones/importar/vista-previa",
    "Confirmar la carga": "/agenda-conciliaciones/importar/confirmar",
    "Bajarlo en Excel": "/agenda-conciliaciones/exportar.xlsx",
    "Unir la mesa con su acta": "/conciliaciones/mesa?limite=",
}


def test_el_calendario_esta_en_la_pestana_de_conciliacion():
    panel = CLASICA[CLASICA.index('id="p-conciliacion"') :][:1500]
    assert 'id="cc-calendario"' in panel, "el calendario va arriba en «Conciliación»"
    assert '<script src="/static/conciliacion-calendario.js"></script>' in CLASICA
    assert '<link rel="stylesheet" href="/static/conciliacion-calendario.css">' in CLASICA
    # Se pinta al abrir la pestaña, junto con la lista de mesas (actas). Desde
    # el 19-11-2026 (PN-48) puede llegar con la entidad de la glosa.
    assert "CalendarioConciliacion.mostrar(" in CLASICA


def test_no_se_perdio_nada_del_calendario_de_v2():
    faltan = [que for que, ruta in LO_QUE_HACIA.items() if ruta not in CALENDARIO]
    assert not faltan, f"El calendario de «Conciliación» perdió: {faltan}"


def test_la_mesa_y_su_acta_en_la_misma_pestana():
    """«Abrir el acta» la carga en la mesa de abajo; «Armar el acta» llena los
    datos de «Armar el acta» con los de la mesa del calendario."""
    assert "mesaCargar(m.mesa_id)" in CALENDARIO
    for campo in ("armar-nit", "armar-razon", "armar-fecha"):
        assert campo in CALENDARIO and f'id="{campo}"' in CLASICA


def test_v2_ya_no_tiene_calendario_aparte():
    assert not (RAIZ / "static" / "v2" / "v2-calendario.js").exists()
    assert "v2-calendario.js" not in V2
    # 30-10-2026 (PN-18): «Conciliación» se abre dentro de la página principal.
    # Desde el 09-11-2026 (PN-26) el menú lo pinta v2-base.js, en «4 · Cerrar».
    menu = V2_BASE[V2_BASE.index("var MENU = [") :][:12000]
    assert (
        "{ id: 'conciliacion', g: 'cerrar', t: 'Conciliaciones', ico: 'conciliaciones', todos: true }"
        in menu
    )
    assert "href=\"#/' + V2.esc(h.id) + '\" data-pantalla=\"' + V2.esc(h.id)" in V2_BASE
    # Los enlaces viejos a #/calendario llevan a la pestaña.
    assert "calendario: '#/conciliacion'" in V2_BASE
    assert "V2.rutaCalendario = '#/conciliacion'" in V2_BASE


def test_el_viewer_solo_mira():
    bloque = CALENDARIO[CALENDARIO.index("function puedeEditar") :][:300]
    assert "'SUPER_ADMIN'" in bloque and "'COORDINADOR'" in bloque and "'AUDITOR'" in bloque
    assert "'VIEWER'" not in bloque
