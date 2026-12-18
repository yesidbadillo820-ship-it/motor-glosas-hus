"""El tema de Navidad se pone solo el 1 de noviembre, se nota y no toca el papel (27-10-2026).

Yesid, el 27-10-2026, después de pedir el de Halloween: «y cuando se acabe el
mes automáticamente se coloque un tema bien navideño». Está anotado en
docs/DECISIONES_DEL_AUDITOR.md, MP-12: la Navidad va del 1 de noviembre al 25
de diciembre (antes, del 18 al 25), con el mismo cambio completo de Halloween.
Del 26 de diciembre al 2 de enero sigue Año Nuevo, sin disfraz, como estaba.
El 28-10-2026 Yesid pidió que vaya «hasta el 31 de diciembre»: Año Nuevo queda
del 1 al 2 de enero.

El disfraz vive en `static/tema-navidad.css` y se activa con
`<html data-skin="navidad">`, con la misma maquinaria de Halloween
(`aplicarTemaFestivo`, `_ponerDisfraz`, «Quitar tema», la lluvia con dibujos):
cabecera y menú de noche de pino, una guirnalda de luces que titilan en el
borde de abajo de la cabecera, una estrella con copos que caen, ramas de pino
en las esquinas, la página crema con copos, estrellitas y bastones, botones
rojos y verdes, un muñeco de nieve en lo vacío y la entrada con un paisaje
navideño.

06-11-2026, «noche azul»: Yesid mandó el video de un tema navideño de
WordPress y aprobó la vista previa («Si visto bueno AL TEMA»). La noche pasa
del verde pino al azul (con la misma luz), la estrella a una corona con moño
rojo, la guirnalda a una franja de nieve, sin ramas; la página, de crema a
blanca con copos; los títulos, a azul noche, y la entrada lleva colinas de
nieve con pinos y regalos en blanco. Lo que cuida esta prueba no cambió.

Esta prueba cuida lo mismo que `test_el_tema_de_halloween_se_nota.py` (y usa
sus herramientas para leer la hoja y correr el JavaScript):

- La hoja existe, está enlazada y todas sus reglas cuelgan del disfraz y de
  `@media screen` (al imprimir no sale nada). No baja nada de internet.
- Con menos movimiento nada se mueve, y lo que se mueve solo usa transform y
  opacity.
- Los adornos no reciben clics ni los lee el lector de pantalla, y no quedan
  encima de ningún botón ni letra, en anchos de 390 a 1920 px.
- EL PAPEL NO SE DISFRAZA (regla del 06-10), en el código y en Chromium.
- La fecha: el 31 de octubre sale Halloween, el 1 de noviembre, el 25 y el 31
  de diciembre la Navidad, el 1 de enero Año Nuevo (sin disfraz).
- «Quitar tema» la quita toda la temporada, y vuelve sola al año siguiente.
- Toda letra del disfraz se lee: 4,5 a 1 o más (también la del aviso de
  arriba, que en los demás temas tiene contraste bajo).

Lo que agregó la revisión del 28-10 (tres revisores, en un navegador):

- Lo común a todo disfraz (el papel no se disfraza, el tamaño de la lluvia)
  vive una sola vez en `static/tema-disfraz-comun.css` y se mide contra
  Halloween y Navidad; ninguna hoja lo vuelve a copiar.
- La sombra de la cabecera no oscurece la letra que queda justo debajo al
  bajar la página (en los dos disfraces).
- Quitar una vista previa (la Navidad mirada antes del 1 de noviembre) no
  apaga la temporada: vuelve «Auto».
- La nieve también cae en el renglón «Navegación» del menú: en la cabecera
  no salía de 1024 a 1280 px ni de 1536 a 1600.
- En la entrada, la nieve ya no se ve cortada y los regalos se apoyan en
  ella; en el celular, el paisaje va al pie de la pantalla.
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess

import pytest
from test_el_tema_de_halloween_se_nota import (
    _NAVEGADOR,
    COMUN,
    DS,
    HTML,
    JS_COMPARTIDO,
    PAPEL,
    STATIC,
    TODO_DISFRAZ,
    _bloques,
    _color,
    _contraste,
    _correr,
    _declaraciones,
    _funcion,
    _luz,
    _mezcla,
    _modulos_de_node,
    _normal,
    _root,
    _sin_comentarios,
    _sin_not,
)
from test_el_tema_de_halloween_se_nota import (
    _regla as _regla_de_la_hoja,
)
from test_el_tema_de_halloween_se_nota import (
    _reglas as _reglas_de_la_hoja,
)

HOJA = STATIC / "tema-navidad.css"
DISFRAZ = 'html[data-skin="navidad"]'
NO_PAPEL = ":not(:where(#p-analizar .result-area *, #f-factura-conceptos *))"
# 28-10-2026: la guirnalda es la misma en el motor y en la Pre-auditoría.
GUIRNALDA = (f"{DISFRAZ} #app > header::after", f"{DISFRAZ} .pagina-preauditoria > header::after")
# Los días que se prueban (mes de 0 a 11, como en JavaScript).
EN_NAVIDAD = (2026, 10, 15)


def _reglas() -> list[dict]:
    return _reglas_de_la_hoja(HOJA)


def _regla(*selectores: str) -> dict[str, str]:
    return _regla_de_la_hoja(*selectores, hoja=HOJA)


def _cuerpo(selector: str) -> str:
    return next(r["cuerpo"] for r in _reglas() if r.get("selectores") == [selector])


# ─── 1. La hoja existe, está enlazada y todo cuelga del disfraz ────────────


def test_la_hoja_existe_y_va_despues_de_las_otras():
    """03-12-2026: en el molde de los disfraces, como la de Halloween."""
    assert HOJA.exists(), "falta static/tema-navidad.css"
    cabeza = HTML[: HTML.index("</head>")]
    enlace = '<link rel="stylesheet" data-skin="navidad" href="/static/tema-navidad.css">'
    molde = cabeza[cabeza.index('<template id="hojas-de-disfraz">') : cabeza.index("</template>")]
    assert enlace in molde
    assert cabeza.count("/static/tema-navidad.css") == 1, "solo en el molde, no enlazada aparte"
    for otra in ("sinac-ds.css", "healthtech.css", "sinac-analizar-pro.css"):
        assert cabeza.index(f'href="/static/{otra}"') < cabeza.index(enlace), otra


def test_todo_va_en_media_screen_y_bajo_el_disfraz():
    css = _sin_comentarios(HOJA.read_text(encoding="utf-8"))
    assert [e for e, _ in _bloques(css)] == ["@media screen"], (
        "todo tiene que ir dentro de un solo @media screen: al imprimir no sale nada"
    )
    assert len([r for r in _reglas() if "selectores" in r]) > 40
    for r in _reglas():
        assert r["medios"][0] == "@media screen"
        if "keyframes" in r:
            assert r["keyframes"].startswith("nv-"), r["keyframes"]
            continue
        for s in r["selectores"]:
            assert s.startswith(DISFRAZ), f"esta regla no cuelga del disfraz: {s}"


def test_no_baja_nada_de_internet():
    """Los dibujos van dentro de la hoja: el motor no depende de internet."""
    css = _sin_comentarios(HOJA.read_text(encoding="utf-8"))
    dibujos = re.findall(r'url\("([^"]+)"\)', css)
    assert len(dibujos) >= 12
    for url in dibujos:
        assert url.startswith("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg'"), (
            url[:60]
        )
        assert "#" not in url, "un # suelto corta el dibujo: va como %23"
    resto = re.sub(r'url\("[^"]+"\)', "", css)
    assert "url(" not in resto and "@import" not in resto and "http" not in resto


def _fotogramas() -> dict[str, str]:
    """El cuerpo de cada @keyframes de la hoja."""
    css = _sin_comentarios(HOJA.read_text(encoding="utf-8"))
    (_, adentro), *_ = _bloques(css)
    salida: dict[str, str] = {}

    def recorrer(texto: str):
        for encabezado, cuerpo in _bloques(texto):
            if encabezado.startswith("@keyframes"):
                salida[encabezado.split()[1]] = cuerpo
            elif encabezado.startswith("@media"):
                recorrer(cuerpo)

    recorrer(adentro)
    return salida


def test_lo_que_se_mueve_solo_usa_transform_y_opacity():
    """Los copos, las luces, la esfera y el muñeco no le cuestan al computador."""
    fotogramas = _fotogramas()
    assert {"nv-nevar", "nv-titilar", "nv-mecer", "nv-flotar"} <= set(fotogramas)
    for nombre, cuerpo in fotogramas.items():
        propiedades = {p for _, paso in _bloques(cuerpo) for p in _declaraciones(paso)}
        assert propiedades and propiedades <= {"transform", "opacity"}, (nombre, propiedades)


def test_menos_movimiento_apaga_las_animaciones():
    reglas = [r for r in _reglas() if "selectores" in r]
    quietas = [r for r in reglas if any("prefers-reduced-motion: reduce" in m for m in r["medios"])]
    assert quietas, "falta el bloque de prefers-reduced-motion"
    apagadas = set()
    for r in quietas:
        if r["decl"].get("animation") == "none !important":
            apagadas |= {_sin_not(s) for s in r["selectores"]}
    animadas = [
        s
        for r in reglas
        if r not in quietas
        and (r["decl"].get("animation", "none") != "none" or "animation-name" in r["decl"])
        for s in r["selectores"]
    ]
    assert len(animadas) >= 5
    for s in animadas:
        # .dz-c2 … .dz-c5 solo cambian el ritmo de .dz-copo, que ya se apaga.
        if re.search(r"\.dz-c\d$", s) or s.endswith(".dz-luces-b"):
            continue
        assert _sin_not(s) in apagadas, f"esto se sigue moviendo con menos movimiento: {s}"
    # Y los copos no salen (quietos quedarían pegados arriba del cielo).
    assert any(
        r["decl"].get("display") == "none" and r["selectores"] == [f"{DISFRAZ} .dz-copo"]
        for r in quietas
    )


def _adornos_html() -> str:
    # 28-10-2026: los adornos viven en static/temas-festivos.js (los usa
    # también la Pre-auditoría).
    i = JS_COMPARTIDO.index("var _ADORNOS_DISFRAZ = {")
    bloque = JS_COMPARTIDO[i : JS_COMPARTIDO.index("\n};\n", i)]
    j = bloque.index("  navidad: ")
    return bloque[j:]


def test_los_adornos_no_reciben_clics_ni_los_lee_el_lector():
    """Los adornos son de mirar: los clics pasan y el lector de pantalla no los lee."""
    contenedor = _regla(f"{DISFRAZ} .disfraz-adornos")
    # La caja no ocupa lugar: sus piezas quedan como si fueran de la cabecera.
    assert contenedor["display"] == "contents"
    assert contenedor["pointer-events"] == "none"
    cuerpo = _funcion("_ponerAdornosDelDisfraz")
    assert "a.setAttribute('aria-hidden', 'true');" in cuerpo
    for pieza in (".dz-cielo", ".dz-copo", ".dz-luces", ".dz-rama"):
        assert _regla(f"{DISFRAZ} {pieza}")["pointer-events"] == "none", pieza
    assert _regla(*GUIRNALDA)["pointer-events"] == "none"
    for r in _reglas():
        for s in r.get("selectores", []):
            # Los dibujos que se ponen encima de algo (con position) tampoco.
            if s.endswith(("::before", "::after")) and r["decl"].get("content") == '""':
                if "position" in r["decl"]:
                    assert r["decl"].get("pointer-events") == "none", s
    # Cada pieza que dibuja la hoja la pone el JavaScript, y al revés.
    html = _adornos_html()
    puestas = set(re.findall(r"dz-[a-z0-9-]+", html))
    dibujadas = {
        m
        for r in _reglas()
        for s in r.get("selectores", [])
        for m in re.findall(r"dz-[a-z0-9-]+", s)
    }
    assert dibujadas <= puestas, dibujadas - puestas
    assert {"dz-rama-izq", "dz-rama-der", "dz-luces-a", "dz-luces-b", "dz-cielo"} <= puestas
    assert len(re.findall(r"dz-copo dz-c\d", html)) == 5, "pocos copos: cinco"


def test_la_corona_va_en_el_cielo_que_sobra():
    """La corona (antes la estrella) y los copos van en un pedazo más de la fila de la cabecera.

    Así no pueden quedar detrás de «Buscar…», «Salir» o el anillo del
    progreso (es lo que le pasaba a la luna de Halloween, fija a 290 px).
    """
    cielo = _regla(f"{DISFRAZ} .dz-cielo")
    assert cielo.get("position") == "relative", "fuera de la fila vuelve a quedar encima de algo"
    assert cielo["order"] == "1" and cielo["flex"] == "1 1 0" and cielo["min-width"] == "0"
    assert cielo["overflow"] == "hidden", "los copos no se salen del cielo"
    assert _regla(f"{DISFRAZ} #app > header > .hdr-right")["order"] == "2"
    assert "center / contain no-repeat" in _cuerpo(f"{DISFRAZ} .dz-cielo"), (
        "si sobra poco cielo, la corona se achica"
    )
    # Los copos van adentro del cielo.
    html = _adornos_html()
    adentro = html[html.index('<span class="dz-cielo">') : html.rindex("</span>")]
    assert adentro.count("dz-copo ") == 5


def test_la_nieve_va_en_el_borde_de_abajo():
    """Los 10 px de abajo de la cabecera llevan una franja de nieve.

    06-11-2026: en la «noche azul» los bombillos de colores de la guirnalda
    pasaron a nieve, y su brillo (.dz-luces) ya no sale. La misma franja va en
    la cabecera de la Pre-auditoría (28-10-2026).
    """
    franja = _regla(*GUIRNALDA)
    assert franja["height"] == "10px"
    cuerpo = next(r["cuerpo"] for r in _reglas() if r.get("selectores") == list(GUIRNALDA))
    assert "repeat-x" in cuerpo
    assert "fill='%23FFFFFF'" in cuerpo and "<ellipse" not in cuerpo, "nieve blanca, sin bombillos"
    assert _regla(f"{DISFRAZ} .dz-luces")["display"] == "none"


def test_los_botones_de_la_derecha_llevan_el_fondo_de_la_noche():
    """Los botones de la cabecera llevan el fondo de la noche, sin transparencia.

    Era para que la rama de la derecha pasara por detrás de «Salir». Desde el
    06-11-2026 («noche azul») no hay ramas en ningún ancho.
    """
    assert (
        _regla(f"{DISFRAZ} #app > header .hdr-btn")["background-color"] == "var(--nv-noche-honda)"
    )
    base = [
        r
        for r in _reglas()
        if r.get("selectores") == [f"{DISFRAZ} .dz-rama"]
        and tuple(r["medios"]) == ("@media screen",)
    ]
    assert base and base[0]["decl"].get("display") == "none", "las ramas no salen"


def test_adentro_la_campana_y_el_robot_no_llevan_el_fondo_de_la_noche():
    """02-12-2026: dentro de la página nueva (html.embebida) la barra es clara.

    Los emojis se dibujan de un solo color, el de la letra (gris adentro). Con el
    fondo de noche, la campana y el robot quedaban grises sobre azul casi negro:
    contraste de 2,49 a 1, en la captura de Yesid del PC de cartera.
    """
    pintan = [
        s
        for r in _reglas()
        for s in r.get("selectores", [])
        if "#hdr-notif-btn" in s or "#hdr-lote-entidad-btn" in s
    ]
    assert pintan, "la hoja ya no pinta la campana ni el robot"
    for s in pintan:
        assert s.startswith(f"{DISFRAZ}:not(.embebida) "), s


def test_los_titulos_de_pantalla_se_disfrazan():
    """06-11-2026: en azul noche, como los del video; el rojo queda para botones y detalles."""
    claro = [r for r in _reglas() if r.get("decl", {}).get("color") == "var(--nv-verde-noche)"]
    juntos = " ".join(s for r in claro for s in r["selectores"])
    for clase in (".page-title", ".venc-title", ".malla-titulo", ".auto-titulo"):
        assert clase in juntos, clase
    assert _regla(f"{DISFRAZ} body:not(.dark) #p-mi-dia div:has(+ #midia-sub)")["--text"] == (
        "var(--nv-verde-noche)"
    )


def test_las_tarjetas_del_tablero_tambien():
    assert _regla(f"{DISFRAZ} #p-dashboard #kpi-grid .kpi")["border-top"] == (
        "3px solid var(--nv-rojo-vivo)"
    )
    assert "#p-dashboard #kpi-grid .kpi{" in HTML


def test_lo_morado_y_rosado_de_siempre_no_se_queda():
    """Mis glosas y la etapa de Analizar escriben su morado y rosado con !important."""
    assert (
        "#p-mis-glosas .vista-chip.vista-active{\n    background:linear-gradient(180deg, #6366f1"
        in HTML
    )
    assert ".pa-seg .etapa-btn.sel{\n    background:linear-gradient(180deg, #ec4899" in HTML
    assert _regla(f"{DISFRAZ} #p-mis-glosas .btn-sm.btn-primary{NO_PAPEL}")["background"] == (
        "var(--nv-rojo) !important"
    )
    for elegido in ("#p-mis-glosas .vista-chip.vista-active", ".pa-seg .etapa-btn.sel"):
        assert _regla(f"{DISFRAZ} {elegido}")["background"] == "var(--nv-verde) !important"


def test_lo_vacio_lleva_el_muneco_de_nieve():
    dibujo = _regla(
        f"{DISFRAZ} .empty-state{NO_PAPEL}::before",
        f"{DISFRAZ} .empty-row td:has(> .empty-state-svg){NO_PAPEL}::before",
    )
    assert dibujo["content"] == '""' and dibujo["pointer-events"] == "none"
    assert dibujo["animation"].startswith("nv-flotar")


def test_la_nieve_tambien_cae_en_el_menu():
    """28-10-2026 (revisión): la nieve del cielo de la cabecera no salía de 1024
    a 1280 px ni de 1536 a 1600 (con los botones a la vista no sobra cielo).
    Ahora los mismos copos caen también en el renglón «Navegación» del menú,
    entre la palabra y el botón de plegar, que en el computador siempre se ve.
    """
    i = HTML.index("var _ADORNOS_MENU = {")
    bloque = HTML[i : HTML.index("\n};\n", i)]
    assert len(re.findall(r"dz-copo dz-c\d", bloque)) == 5
    assert "halloween" not in bloque, "Halloween sigue como estaba"
    cuerpo = _funcion("_ponerDisfraz")
    assert "['disfraz-menu', '#sidebar-nav .sn-toggle', 'disfraz-menu', _ADORNOS_MENU]" in cuerpo
    menu = _regla(f"{DISFRAZ} .disfraz-menu")
    assert menu["position"] == "absolute" and menu["overflow"] == "hidden"
    assert menu["pointer-events"] == "none"
    assert menu["left"] == "100px" and menu["right"] == "48px", "entre la palabra y el botón"
    assert menu["--nv-caida"] == "60px", "el renglón es más bajo que la cabecera"
    assert _regla(f"{DISFRAZ} .sidebar-nav.collapsed .disfraz-menu")["display"] == "none"
    # Cuánto caen lo dice --nv-caida (en la cabecera, 82 px, como antes).
    assert "var(--nv-caida, 82px)" in _fotogramas()["nv-nevar"]


def test_la_nieve_del_menu_se_pone_y_se_quita():
    """Se pone con el disfraz (sin clics ni lector de pantalla) y se va con él."""
    pasos = (
        "const menu = caja('div'); const _qs = document.querySelector;"
        "document.querySelector = (q) => (q === '#sidebar-nav .sn-toggle' ? menu : _qs(q));"
        "reiniciar('', ''); aplicarTemaFestivo();"
        "const m = ids['disfraz-menu'];"
        "salida.puesto = {en_el_menu: !!m && menu.hijos.includes(m),"
        " oculto: m ? m.getAttribute('aria-hidden') : null, clase: m ? m.className : null,"
        " copos: m ? (m.innerHTML.match(/dz-copo /g) || []).length : 0};"
        "cambiarTemaFestivo('off');"
        "salida.quitado = {menu: !!ids['disfraz-menu'], hijos: menu.hijos.length};"
    )
    s = _correr(pasos, hoy=EN_NAVIDAD)
    assert s["puesto"] == {
        "en_el_menu": True,
        "oculto": "true",
        "clase": "disfraz-menu",
        "copos": 5,
    }
    assert s["quitado"] == {"menu": False, "hijos": 0}
    # Halloween no lleva nada en el menú.
    h = _correr(pasos.replace("cambiarTemaFestivo('off');", ""), hoy=(2026, 9, 27))
    assert h["puesto"]["en_el_menu"] is False and h["quitado"]["hijos"] == 0


def _segmentos(d: str) -> list[tuple[tuple[float, float], ...]]:
    """Las curvas (Q y T) de un trazo SVG, cada una con sus tres puntos."""
    curvas, x, y, ctrl = [], 0.0, 0.0, (0.0, 0.0)
    for orden, numeros in re.findall(r"([MQTVHZ])([^MQTVHZ]*)", d):
        v = [float(n) for n in re.findall(r"-?[\d.]+", numeros)]
        if orden == "M":
            x, y = v
        elif orden == "V":
            y = v[0]
        elif orden == "H":
            x = v[0]
        elif orden in "QT":
            c = (v[0], v[1]) if orden == "Q" else (2 * x - ctrl[0], 2 * y - ctrl[1])
            fin = (v[-2], v[-1])
            curvas.append(((x, y), c, fin))
            ctrl, (x, y) = c, fin
    return curvas


def _alto_de_la_nieve(d: str, x: float) -> float:
    """La altura del borde de la nieve en la x dada (curvas que solo avanzan)."""
    for (x0, y0), (x1, y1), (x2, y2) in _segmentos(d):
        if x0 <= x <= x2:
            lo, hi = 0.0, 1.0
            for _ in range(60):
                t = (lo + hi) / 2
                if (1 - t) ** 2 * x0 + 2 * (1 - t) * t * x1 + t * t * x2 < x:
                    lo = t
                else:
                    hi = t
            return (1 - t) ** 2 * y0 + 2 * (1 - t) * t * y1 + t * t * y2
    raise AssertionError(f"la nieve no pasa por x={x}")


def test_el_paisaje_de_la_entrada_no_se_ve_cortado():
    """28-10-2026 (revisión): la nieve empezaba con un escalón recto de 18 px
    (se veía cortada a la izquierda) y los regalos quedaban metidos dentro del
    blanco, 15 a 25 px por debajo del borde.
    """
    # 06-11-2026 («noche azul»): el paisaje ocupa todo el ancho del panel, así
    # que la nieve empieza y termina en sus bordes, y los regalos se apoyan en ella.
    paisaje = _cuerpo(f"{DISFRAZ} #login-screen")
    assert "--nv-paisaje:" in paisaje
    blanco = paisaje.split("--nv-paisaje-dia:")[0]
    nieve = re.search(r"<path d='(M0 210[^']*)' fill='%23FFFFFF'/>", blanco).group(1)
    assert nieve.startswith("M0 210V") and nieve.endswith("1000 148V210Z"), "de borde a borde"
    regalos = re.findall(
        r"<rect x='([\d.]+)' y='([\d.]+)' width='([\d.]+)' height='([\d.]+)' rx='1.5'", blanco
    )
    assert len(regalos) == 4
    for x, y, ancho, alto in ((float(n) for n in r) for r in regalos):
        base = y + alto
        bordes = [_alto_de_la_nieve(nieve, x + f * ancho) for f in (0, 0.5, 1)]
        assert min(bordes) - 0.5 <= base <= max(bordes) + 4, (
            f"el regalo de x={x:g} no se apoya en la nieve: base {base:g}, nieve {bordes}"
        )
    # En el computador va a todo lo ancho, abajo del panel; en el celular, al pie.
    assert _regla(f"{DISFRAZ} .login-hero::after")["background"] == (
        "var(--nv-paisaje) center bottom / 100% auto no-repeat"
    )


def test_en_el_celular_la_entrada_lleva_el_paisaje_al_pie():
    """28-10-2026 (revisión): en el celular lo único navideño era una estrella."""
    reglas = [r for r in _reglas() if r.get("selectores") == [f"{DISFRAZ} .login-form-pane::after"]]
    assert len(reglas) == 1
    pie = reglas[0]
    assert pie["medios"][-1] == "@media (max-width: 860px) and (min-height: 780px)", (
        "en una pantalla baja no hay espacio libre: no sale"
    )
    assert pie["decl"]["pointer-events"] == "none" and pie["decl"]["height"] == "130px"
    # 06-11-2026: sobre la página clara va el paisaje de día (pinos azul noche y
    # nieve gris azulada): el blanco de la noche no se vería.
    assert pie["decl"]["background"].startswith("var(--nv-paisaje-dia) ")
    dia = _cuerpo(f"{DISFRAZ} #login-screen").split("--nv-paisaje-dia:")[1]
    assert "fill='%23DCE4F0'" in dia and "fill='%23223C6A'" in dia


def test_la_entrada_se_disfraza_sin_tocar_el_formulario():
    """Lo primero que se ve cada mañana: el panel de la izquierda, de noche navideña."""
    assert "var(--nv-noche)" in _cuerpo(f"{DISFRAZ} .login-hero")
    adornos = _regla(f"{DISFRAZ} .login-hero::after")
    assert adornos["mask-image"] == "none", "sin esto la máscara del dibujo viejo los borra"
    assert _regla(f"{DISFRAZ} .btn-login")["background"] == "var(--nv-rojo)"
    for r in _reglas():
        for sel in r.get("selectores", []):
            if (
                ".login-box" in sel
                or "login-field" in sel
                or "#login-" in sel.replace("#login-screen", "")
            ):
                assert sel in (
                    f"{DISFRAZ} .login-box::before",
                    f"{DISFRAZ} body.dark .login-box",
                ), sel


# ─── 2. El papel no se disfraza (lo común a todo disfraz) ──────────────────
# 28-10-2026 (revisión): la regla que devuelve el papel a los colores de
# siempre estaba copiada tal cual en las dos hojas (50 renglones). Ahora vive
# una sola vez en static/tema-disfraz-comun.css, con html[data-skin] (pesa lo
# mismo que html[data-skin="navidad"]), y se mide contra cada disfraz.

SKINS = ("halloween", "navidad")


def _hoja_de(skin: str):
    return STATIC / f"tema-{skin}.css"


def test_la_hoja_comun_existe_y_va_antes_de_cada_disfraz():
    assert COMUN.exists(), "falta static/tema-disfraz-comun.css"
    cabeza = HTML[: HTML.index("</head>")]
    enlace = '<link rel="stylesheet" href="/static/tema-disfraz-comun.css">'
    assert enlace in cabeza
    assert cabeza.index('href="/static/sinac-analizar-pro.css"') < cabeza.index(enlace)
    for skin in SKINS:
        assert cabeza.index(enlace) < cabeza.index(f'href="/static/tema-{skin}.css"'), skin


def test_la_hoja_comun_va_en_media_screen_y_solo_con_disfraz():
    css = _sin_comentarios(COMUN.read_text(encoding="utf-8"))
    assert [e for e, _ in _bloques(css)] == ["@media screen"], "al imprimir no sale nada"
    reglas = _reglas_de_la_hoja(COMUN)
    assert len(reglas) >= 6
    for r in reglas:
        assert r["medios"] == ("@media screen",)
        for sel in r["selectores"]:
            assert sel.startswith(f"{TODO_DISFRAZ} "), f"sin disfraz no se aplica nada: {sel}"
    assert "url(" not in css and "@import" not in css


def test_ninguna_hoja_vuelve_a_copiar_lo_comun():
    """Lo que vive en la hoja común no se vuelve a escribir en la de un disfraz."""
    comunes = {
        tuple(sel.replace(TODO_DISFRAZ, "", 1) for sel in r["selectores"])
        for r in _reglas_de_la_hoja(COMUN)
    }
    for skin in SKINS:
        d = f'html[data-skin="{skin}"]'
        for r in _reglas_de_la_hoja(_hoja_de(skin)):
            if "selectores" not in r:
                continue
            propia = tuple(sel.replace(d, "", 1) for sel in r["selectores"])
            assert propia not in comunes, f"{skin} repite una regla común: {r['selectores']}"


def _variables_que_cambia(skin: str) -> tuple[dict[str, str], set[str]]:
    """Las variables de :root que el disfraz cambia, y las que salen de ellas."""
    raiz = {**_root(HTML, ":root{"), **_root(DS.read_text(encoding="utf-8"), ":root {")}
    cambiadas = {
        v for v in _regla_de_la_hoja(f'html[data-skin="{skin}"]', hoja=_hoja_de(skin)) if v in raiz
    }
    assert "--sinac-blue-700" in cambiadas
    derivadas: set[str] = set()
    while True:
        nuevas = {
            v
            for v, valor in raiz.items()
            if v not in cambiadas | derivadas
            and any(f"var({c}" in valor.replace(" ", "") for c in cambiadas | derivadas)
        }
        if not nuevas:
            return raiz, cambiadas | derivadas
        derivadas |= nuevas


@pytest.mark.parametrize("skin", SKINS)
def test_el_papel_vuelve_a_los_colores_de_siempre_en_los_dos_modos(skin):
    raiz, tocadas = _variables_que_cambia(skin)
    assert {"--c-teal", "--grad-header", "--sds-blue-600"} <= tocadas
    papel = _regla_de_la_hoja(*(f"{TODO_DISFRAZ} {p}" for p in PAPEL), hoja=COMUN)
    for v in sorted(tocadas):
        assert v in papel, f"{v} cambia con {skin} y el papel no lo devuelve"
        assert _normal(papel[v]) == _normal(raiz[v]), f"{v}: {papel[v]} ≠ {raiz[v]}"


@pytest.mark.parametrize("skin", SKINS)
def test_el_papel_vuelve_al_claro_en_modo_claro(skin):
    raiz = _root(HTML, ":root{")
    claro = _regla_de_la_hoja(f'html[data-skin="{skin}"] body:not(.dark)', hoja=_hoja_de(skin))
    papel = _regla_de_la_hoja(*(f"{TODO_DISFRAZ} body:not(.dark) {p}" for p in PAPEL), hoja=COMUN)
    for v in claro:
        assert v in papel, f"{v} cambia en claro con {skin} y el papel no lo devuelve"
        assert _normal(papel[v]) == _normal(raiz[v]), f"{v}: {papel[v]} ≠ {raiz[v]}"


def test_en_oscuro_el_papel_lo_devuelve_la_regla_del_06_10():
    oscuro = _regla(f"{DISFRAZ} body.dark")
    papel_06_10 = _declaraciones(
        HTML.split("body.dark #p-analizar .result-area{", 1)[1].split("}", 1)[0]
    )
    for v in oscuro:
        assert v in papel_06_10, f"{v} cambia en oscuro y el papel no lo devuelve"


def test_nada_del_disfraz_entra_al_papel():
    """Ninguna regla de la hoja de Navidad apunta adentro del papel."""
    for r in _reglas():
        for s in r.get("selectores", []):
            visible = _sin_not(s)
            assert "result-area" not in visible and "f-factura-conceptos" not in visible, (
                f"esta regla le pone disfraz al papel: {s}"
            )
    generales = re.compile(
        r"\.btn-(primary|secondary)|\sa:not|\.card\b|\.stat-card-value|\.empty-(state|row)"
        r"|:focus-visible|\(input, textarea, select\):focus"
    )
    revisadas = 0
    for r in _reglas():
        if any("prefers-reduced-motion" in m for m in r["medios"]):
            continue
        for s in r.get("selectores", []):
            if generales.search(s) and ".sidebar-nav" not in s and "header" not in s:
                revisadas += 1
                assert NO_PAPEL[:-1] in s, s
    assert revisadas >= 10


# ─── 3. La fecha, y que se puede quitar ────────────────────────────────────


def _tema_de(hoy: tuple[int, int, int]) -> str | None:
    pasos = (
        "const t = getTemaFestivoHoy();"
        "salida.k = Object.keys(TEMAS_FESTIVOS).find((k) => TEMAS_FESTIVOS[k] === t) || null;"
    )
    return _correr(pasos, hoy=hoy)["k"]


@pytest.mark.parametrize(
    "hoy,tema",
    [
        ((2026, 9, 24), None),
        ((2026, 9, 25), "halloween"),
        ((2026, 9, 31), "halloween"),
        ((2026, 10, 1), "navidad"),
        ((2026, 10, 30), "navidad"),
        ((2026, 11, 18), "navidad"),
        ((2026, 11, 25), "navidad"),
        # 28-10-2026: la Navidad va hasta el 31 de diciembre.
        ((2026, 11, 26), "navidad"),
        ((2026, 11, 31), "navidad"),
        ((2027, 0, 1), "anio_nuevo"),
        ((2027, 0, 2), "anio_nuevo"),
        ((2027, 0, 3), None),
    ],
    ids=lambda x: "-".join(str(n) for n in x) if isinstance(x, tuple) else str(x),
)
def test_la_fecha_elige_el_tema(hoy, tema):
    """El 31-10 es Halloween; del 1-11 al 31-12, Navidad; del 1 al 2-01, Año Nuevo."""
    assert _tema_de(hoy) == tema


def test_navidad_trae_su_disfraz_y_su_texto():
    n = _correr("salida.n = TEMAS_FESTIVOS.navidad;")["n"]
    assert n["skin"] == "navidad"
    assert n["titulo"] == "¡Feliz Navidad!"
    assert n["corto"] == "¡Feliz temporada navideña!"
    assert n["mensaje"].startswith("🎄 SINAC SC les desea")
    assert set(n["dibujos"]) == {"copo", "estrella", "regalo", "baston", "esfera"}
    assert '<option value="navidad">🎄 Navidad (1 nov – 31 dic)</option>' in HTML


def test_en_temporada_el_disfraz_se_pone_solo():
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); salida.e = estado();"
        "salida.html = ids['disfraz-adornos'].innerHTML;",
        hoy=EN_NAVIDAD,
    )
    e = s["e"]
    assert e["skin"] == "navidad"
    assert e["aviso"] and e["adornos"] and e["adornos_ocultos"] == "true"
    assert not e["colores_sueltos"], "con disfraz no van encima los colores sueltos"
    assert "Navidad" in e["aviso_texto"] and "Quitar tema" in e["aviso_texto"]
    assert 'class="dz-cielo"' in s["html"]


def test_ano_nuevo_sigue_como_estaba():
    # 28-10-2026: Año Nuevo empieza el 1 de enero (antes, el 26 de diciembre).
    e = _correr("reiniciar('', ''); aplicarTemaFestivo(); salida.e = estado();", hoy=(2027, 0, 1))[
        "e"
    ]
    assert e["skin"] is None and not e["adornos"]
    assert e["colores_sueltos"], "Año Nuevo sigue con sus colores de siempre"
    assert "Año Nuevo" in e["aviso_texto"]


def test_quitar_tema_apaga_toda_la_navidad_y_vuelve_al_ano_siguiente():
    """La Navidad dura 61 días: quitada el 2 de noviembre, no vuelve el 18.

    Antes «Quitar tema» la dejaba apagada 15 días, porque ningún tema duraba
    más de 8. 28-10-2026: la Navidad va hasta el 31 de diciembre; quitada el
    1 de noviembre, sigue quitada el 31.
    """
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); quitarTemaDeTemporada();"
        "salida.guardado = localStorage.getItem('_festivo_override'); salida.e = estado();",
        hoy=(2026, 10, 2),
    )
    assert s["guardado"] == "off:navidad:2026-11-02"
    assert s["e"]["skin"] is None and not s["e"]["aviso"]
    for quitada, hoy in (
        ("2026-11-02", (2026, 10, 18)),
        ("2026-11-02", (2026, 11, 25)),
        ("2026-11-02", (2026, 11, 31)),
        ("2026-11-01", (2026, 11, 31)),  # el primer día y el último: 60 días
    ):
        e = _correr(
            f"reiniciar('', 'off:navidad:{quitada}'); aplicarTemaFestivo(); salida.e = estado();",
            hoy=hoy,
        )["e"]
        assert e["skin"] is None and not e["aviso"], hoy
        assert e["guardado"] == f"off:navidad:{quitada}", hoy
    # El 1 de enero sale Año Nuevo y lo guardado se borra.
    e = _correr(
        "reiniciar('', 'off:navidad:2026-11-02'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2027, 0, 1),
    )["e"]
    assert e["aviso"] and "Año Nuevo" in e["aviso_texto"] and e["guardado"] is None
    # Y el año siguiente vuelve la Navidad.
    e = _correr(
        "reiniciar('', 'off:navidad:2026-11-02'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2027, 10, 1),
    )["e"]
    assert e["skin"] == "navidad"


def test_lo_quitado_dura_toda_la_temporada_mas_larga():
    """28-10-2026: con la Navidad hasta el 31 de diciembre, la temporada dura 61 días.

    «Quitar tema» la deja quitada mientras sea su temporada, con un tope de
    días (_DIAS_QUE_DURA_LO_QUITADO, en static/temas-festivos.js). Era de 60:
    quitada el 1 de noviembre, el 31 de diciembre quedaba justo en el borde.
    Se recorren tres años, día por día: ninguna temporada dura más que el
    tope, y la misma no vuelve antes de que el tope se cumpla (lo quitado un
    año no apaga la del año siguiente).

    28-10-2026 (revisión): lo segundo se medía de un comienzo de temporada al
    siguiente (365 días), y con un tope de 320 la prueba seguía verde. Lo que
    cuenta es el último día en que se puede quitar (el 31-12) hasta el primero
    de la siguiente (el 1-11): 305 días. Ahora se mide así.
    """
    pasos = (
        "const dias = [];"
        "for (let t = new _Fecha(2026, 0, 1); t < new _Fecha(2029, 0, 1); t.setDate(t.getDate() + 1)) {"
        "  HOY[0] = t.getFullYear(); HOY[1] = t.getMonth(); HOY[2] = t.getDate();"
        "  const tema = getTemaFestivoHoy();"
        "  dias.push(Object.keys(TEMAS_FESTIVOS).find((k) => TEMAS_FESTIVOS[k] === tema) || '');"
        "}"
        "salida.dias = dias; salida.tope = _DIAS_QUE_DURA_LO_QUITADO;"
    )
    s = _correr(pasos)
    dias, tope = s["dias"], s["tope"]
    temporadas: list[tuple[str, int, int]] = []
    for i, tema in enumerate(dias):
        if not tema:
            continue
        if temporadas and temporadas[-1][0] == tema and temporadas[-1][2] == i - 1:
            temporadas[-1] = (tema, temporadas[-1][1], i)
        else:
            temporadas.append((tema, i, i))
    navidades = [fin - ini + 1 for tema, ini, fin in temporadas if tema == "navidad"]
    assert navidades == [61, 61, 61], "del 1 de noviembre al 31 de diciembre"
    for tema, ini, fin in temporadas:
        assert fin - ini <= tope, f"{tema} dura {fin - ini + 1} días y lo quitado, {tope}"
    for tema in {t for t, _, _ in temporadas}:
        del_tema = [(ini, fin) for t, ini, fin in temporadas if t == tema]
        for (_, fin_anterior), (inicio_siguiente, _) in zip(del_tema, del_tema[1:]):
            # Quitado el último día de una temporada, el primero de la siguiente
            # ya tiene que haberse vencido.
            assert inicio_siguiente - fin_anterior > tope, (
                f"{tema}: quitado el último día, sigue quitado cuando vuelve "
                f"({inicio_siguiente - fin_anterior} días y lo quitado dura {tope})"
            )


def test_quitada_el_ultimo_dia_vuelve_al_ano_siguiente():
    """28-10-2026 (revisión): la Navidad quitada el 31-12 sale el 1-11 del año
    siguiente, aunque el navegador no haya abierto el motor entre medio (lo guardado
    no se alcanzó a borrar con el Año Nuevo)."""
    e = _correr(
        "reiniciar('', 'off:navidad:2026-12-31'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2027, 10, 1),
    )["e"]
    assert e["skin"] == "navidad"
    assert e["guardado"] is None, "lo guardado se borra"


def test_quitar_una_vista_previa_no_apaga_la_temporada():
    """28-10-2026 (revisión): la Navidad mirada antes de tiempo y quitada no salía después.

    Con ?festivo=navidad el 30 de octubre, «Quitar tema» guardaba
    'off:navidad:2026-10-30', y como la Navidad ya duraba 55 días, el 2 de
    noviembre y el 24 de diciembre seguía apagada en ese navegador, sin
    avisar. Ahora, si lo que se ve no es el tema de la fecha, se quita la
    vista previa y vuelve «Auto».
    """
    for busqueda, guardado, hoy in (
        ("?festivo=navidad", "", (2026, 9, 30)),  # por la dirección
        ("", "navidad", (2026, 9, 31)),  # por el selector de Usuarios
    ):
        s = _correr(
            f"reiniciar('{busqueda}', '{guardado}'); aplicarTemaFestivo(); salida.vista = estado();"
            "quitarTemaDeTemporada(); salida.quitada = estado();",
            hoy=hoy,
        )
        assert s["vista"]["skin"] == "navidad", busqueda or guardado
        q = s["quitada"]
        assert q["guardado"] is None, f"{busqueda or guardado}: se guardó {q['guardado']}"
        assert q["skin"] == "halloween", "vuelve el tema de la fecha"
        assert "Vista previa quitada" in q["avisos"]
        for despues in ((2026, 10, 2), (2026, 11, 24)):
            e = _correr(
                f"reiniciar('', '{q['guardado'] or ''}'); aplicarTemaFestivo(); salida.e = estado();",
                hoy=despues,
            )["e"]
            assert e["skin"] == "navidad", f"{despues}: la Navidad no salió"
    # Quitada en su temporada sí queda quitada (la prueba de arriba lo mide entero).
    s = _correr(
        "reiniciar('?festivo=navidad', ''); aplicarTemaFestivo(); quitarTemaDeTemporada();"
        "salida.g = localStorage.getItem('_festivo_override');",
        hoy=(2026, 10, 5),
    )
    assert s["g"] == "off:navidad:2026-11-05"


def test_halloween_quitado_no_apaga_la_navidad():
    e = _correr(
        "reiniciar('', 'off:halloween:2026-10-31'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2026, 10, 1),
    )["e"]
    assert e["skin"] == "navidad" and e["guardado"] is None


def test_desactivar_apaga_y_auto_la_vuelve_a_poner():
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); cambiarTemaFestivo('off');"
        "aplicarTemaFestivo(); salida.apagado = estado();"
        "cambiarTemaFestivo(''); salida.auto = estado();"
        "reiniciar('?festivo=auto', 'off'); aplicarTemaFestivo(); salida.direccion = estado();",
        hoy=EN_NAVIDAD,
    )
    assert s["apagado"]["skin"] is None and s["apagado"]["guardado"] == "off"
    for como in ("auto", "direccion"):
        assert s[como]["skin"] == "navidad" and s[como]["guardado"] is None, como


def test_la_lluvia_de_navidad_sale_con_dibujos():
    s = _correr(
        "reiniciar('', '', true); aplicarTemaFestivo(); salida.en_la_entrada = estado();"
        "entrar(); salida.al_entrar = estado();",
        hoy=EN_NAVIDAD,
    )
    assert s["en_la_entrada"]["lluvia"] is None and s["en_la_entrada"]["lluvia_pendiente"]
    gotas = s["al_entrar"]["lluvia"]
    assert gotas and len(gotas) == 26
    assert all(g.startswith("fest-particula fest-dibujo fd-") and g.endswith("|") for g in gotas)
    dibujos = _correr("salida.d = TEMAS_FESTIVOS.navidad.dibujos;")["d"]
    escritas = {s for r in _reglas() for s in r.get("selectores", [])}
    for d in dibujos:
        assert f"{DISFRAZ} .fest-dibujo.fd-{d}" in escritas, d
        assert any(g.startswith(f"fest-particula fest-dibujo fd-{d}|") for g in gotas), d


def test_el_saludo_no_repite_el_aviso():
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); salida.con_aviso = estado();"
        "ids['banner-festivo-global'].hijos[0].onclick(); salida.cerrado = estado();",
        hoy=EN_NAVIDAD,
    )
    assert s["con_aviso"]["saludo"] == "<b>¡Feliz temporada navideña!</b>"
    assert "<b>¡Feliz Navidad!</b>" in s["cerrado"]["saludo"]
    assert "unión familiar" in s["cerrado"]["saludo"]


# ─── 4. Toda la letra del disfraz se lee ───────────────────────────────────


def _dibujos_del_fondo(oscuro: bool) -> tuple[list[str], float]:
    """Los colores del dibujo de copos, estrellas y bastones (body::before), ya mezclados."""
    modo = "body.dark::before" if oscuro else "body::before"
    for r in _reglas():
        if r.get("selectores") == [f"{DISFRAZ} {modo}"]:
            colores = set(re.findall(r"(?:fill|stroke)='%23([0-9A-Fa-f]{6})'", r["cuerpo"]))
            opacidad = float(r["decl"]["opacity"])
            assert colores and opacidad <= 0.06, "el dibujo del fondo no pasa del 6 %"
            return sorted(f"#{c}" for c in colores), opacidad
    raise AssertionError(f"falta la regla {modo}")


def _pares() -> list[tuple[str, str, str]]:
    raiz = _root(HTML, ":root{")
    c = {k: v for k, v in _regla(DISFRAZ).items() if k.startswith("--")}

    def col(valor: str, *mas: dict[str, str]) -> str:
        return _color(valor, *mas, c, raiz)

    claro = {k: col(raiz[k]) for k in ("--text", "--text2", "--text3")}
    claro.update({k: col(v) for k, v in _regla(f"{DISFRAZ} body:not(.dark)").items()})
    oscuro = {k: col(v) for k, v in _regla(f"{DISFRAZ} body.dark").items()}
    menu_decl = _regla(f"{DISFRAZ} .sidebar-nav")
    menu = {k: col(v, menu_decl) for k, v in menu_decl.items() if k.startswith("--")}
    c = {k: col(v) for k, v in c.items()}
    pares: list[tuple[str, str, str]] = []

    def par(nombre: str, letra: str, fondo: str):
        pares.append((nombre, letra, fondo))

    # La página con el dibujo del fondo encima: cada color del dibujo, al 6 %.
    colores, op = _dibujos_del_fondo(False)
    claro_dibujos = [_mezcla(d, op, claro["--bg"]) for d in colores]
    colores, op = _dibujos_del_fondo(True)
    oscuro_dibujos = [_mezcla(d, op, oscuro["--bg"]) for d in colores]

    for t in ("--text", "--text2", "--text3", "--text4"):
        for f in ("--bg", "--bg-subtle"):
            par(f"claro {t} sobre {f}", claro[t], claro[f])
        for d in claro_dibujos:
            par(f"claro {t} sobre el dibujo del fondo ({d})", claro[t], d)
        par(f"claro {t} sobre tarjeta blanca", claro[t], "#ffffff")
        for f in ("--bg", "--bg-card", "--bg-subtle"):
            par(f"oscuro {t} sobre {f}", oscuro[t], oscuro[f])
        for d in oscuro_dibujos:
            par(f"oscuro {t} sobre el dibujo del fondo ({d})", oscuro[t], d)
        for f in ("--bg-card", "--bg-subtle"):
            par(f"menú {t} sobre {f}", menu[t], menu[f])
        for f in ("--nv-noche", "--nv-noche-honda"):
            par(f"menú {t} sobre {f}", menu[t], c[f])
    for d in claro_dibujos:
        # Soportes: una tarjeta casi transparente (azul al 4 %) encima del dibujo.
        par(f"claro --text3 en Soportes ({d})", claro["--text3"], _mezcla("#0ea5e9", 0.04, d))
        par(f"rojo de la Malla sobre el dibujo del fondo ({d})", c["--nv-rojo"], d)
    par("letra de ayuda de la entrada (#fafbfc), en oscuro", c["--nv-gris-verde"], "#fafbfc")
    for f in ("--nv-noche", "--nv-noche-honda"):
        par(f"menú activo sobre {f}", c["--nv-oro-suave"], _mezcla(c["--nv-oro"], 0.16, c[f]))
        par(f"cabecera: letra blanca sobre {f}", "#ffffff", c[f])
        par(f"cabecera: subtítulo sobre {f}", _mezcla("#ffffff", 0.62, c[f]), c[f])
        par(f"enlace del menú sobre {f}", c["--nv-verde-claro"], c[f])
        # Lo pendiente de la cabecera, en ámbar (escrito en línea en index.html).
        par(f"cabecera: pendientes sobre {f}", "#fbbf24", c[f])
    par(
        "cabecera: «Salir» sobre su fondo",
        _mezcla("#ffffff", 0.5, c["--nv-noche-honda"]),
        c["--nv-noche-honda"],
    )
    # El aviso de arriba: en los demás temas el rojo sobre rosado daba 4,3.
    for f in ("--nv-noche-media", "--nv-noche"):
        par(f"aviso: letra sobre {f}", c["--nv-crema"], c[f])
        par(f"aviso: título sobre {f}", c["--nv-oro-suave"], c[f])
        par(f"entrada: pie (blanco al 60 %) sobre {f}", _mezcla("#ffffff", 0.6, c[f]), c[f])
    par("botón principal", "#ffffff", c["--nv-rojo"])
    par("botón principal, encima", "#ffffff", c["--nv-rojo-hondo"])
    par("vista elegida de Mis glosas", "#ffffff", c["--nv-verde"])
    par("botón secundario", c["--nv-verde-hondo"], c["--nv-verde-suave"])
    par("botón secundario, encima", c["--sinac-blue-900"], c["--sinac-blue-100"])
    par("botón secundario en oscuro", c["--nv-verde-claro"], c["--nv-boton-oscuro"])
    for f in (claro["--bg"], claro["--bg-subtle"], "#ffffff", *claro_dibujos):
        par(f"enlace sobre {f}", c["--nv-verde-hondo"], f)
        par(f"título en claro sobre {f}", c["--nv-rojo-hondo"], f)
        par(f"saludo en claro sobre {f}", c["--nv-verde-noche"], f)
    par("cifra de tarjeta en claro", c["--nv-rojo"], "#ffffff")
    for f in ("--bg", "--bg-card", "--bg-subtle"):
        par(f"título en oscuro sobre {f}", c["--nv-oro"], oscuro[f])
        par(f"pestaña elegida en oscuro sobre {f}", c["--nv-verde-claro"], oscuro[f])
        par(f"cifra de tarjeta en oscuro sobre {f}", c["--nv-rojo-claro"], oscuro[f])
    for d in oscuro_dibujos:
        par(f"título en oscuro sobre el dibujo del fondo ({d})", c["--nv-oro"], d)
    return pares


@pytest.mark.parametrize("nombre,letra,fondo", _pares(), ids=lambda x: x if " " in str(x) else "")
def test_la_letra_del_disfraz_se_lee(nombre, letra, fondo):
    assert _contraste(letra, fondo) >= 4.5, (
        f"{nombre}: {letra} sobre {fondo} da {_contraste(letra, fondo):.2f} (mínimo 4,5)"
    )


def _blanco_bajo_la_sombra(sombra: str, distancia: float) -> str:
    """El blanco que queda a `distancia` px debajo de la cabecera, con su sombra.

    Una sombra de caja es la caja corrida y difuminada con una campana de
    Gauss de desviación blur/2 (así la dibuja el navegador). Debajo de un borde
    largo, lo que alcanza a cubrir es Φ((corrimiento − distancia) / desviación).
    """
    m = re.fullmatch(r"0 (\d+)px (\d+)px rgba\((\d+), (\d+), (\d+), ([\d.]+)\)", sombra)
    assert m, f"sombra que no se sabe leer: {sombra}"
    corrida, blur, r, g, b, alfa = (float(n) for n in m.groups())
    z = (corrida - distancia) / (blur / 2)
    cubre = alfa * 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return _mezcla(f"#{int(r):02x}{int(g):02x}{int(b):02x}", cubre, "#ffffff")


@pytest.mark.parametrize("skin", SKINS)
def test_la_sombra_de_la_cabecera_no_oscurece_la_letra_de_abajo(skin):
    """28-10-2026 (revisión): al bajar la página, la letra pasa justo debajo de la cabecera.

    La sombra del disfraz (al 45 %, 6 px abajo y 26 de difuminado) dejaba el
    blanco de ahí en #B5BBB8: la letra gris de ayuda daba 3,2 a 1 hasta unos
    11 px más abajo (sin tema, 4,4 en el primer píxel y 4,55 a los 2). Ahora
    tiene la fuerza de la de siempre.
    """
    d = f'html[data-skin="{skin}"]'
    hoja = _hoja_de(skin)
    # 28-10-2026: la misma cabecera de noche va en la Pre-auditoría.
    cabeceras = (f"{d} #app > header", f"{d} .pagina-preauditoria > header")
    sombra = _regla_de_la_hoja(*cabeceras, hoja=hoja)["box-shadow"]
    afuera = [x.strip() for x in re.split(r",\s*(?![^()]*\))", sombra) if "inset" not in x]
    assert len(afuera) == 1, sombra
    raiz = _root(HTML, ":root{")
    paleta = {k: v for k, v in _regla_de_la_hoja(d, hoja=hoja).items() if k.startswith("--")}
    claro = {k: raiz[k] for k in ("--text", "--text2", "--text3")}
    claro.update(_regla_de_la_hoja(f"{d} body:not(.dark)", hoja=hoja))
    letras = {
        t: _color(claro[t], paleta, raiz) for t in ("--text", "--text2", "--text3", "--text4")
    }
    titulo = next(
        r["decl"]["color"]
        for r in _reglas_de_la_hoja(hoja)
        if any(
            sel.startswith(f"{d} body:not(.dark) :is(.page-title")
            for sel in r.get("selectores", [])
        )
    )
    letras["título"] = _color(titulo, paleta, raiz)
    for distancia in (0, 1, 2, 4, 8):
        fondo = _blanco_bajo_la_sombra(afuera[0], distancia)
        for nombre, letra in letras.items():
            assert _contraste(letra, fondo) >= 4.5, (
                f"{skin}: {nombre} ({letra}) a {distancia} px de la cabecera, sobre {fondo}, "
                f"da {_contraste(letra, fondo):.2f}"
            )


def test_el_aviso_de_navidad_trae_sus_colores():
    """El aviso pone sus colores en línea: el disfraz los cambia con !important."""
    aviso = _regla(f"{DISFRAZ} #banner-festivo-global")
    assert aviso["color"] == "var(--nv-crema) !important"
    assert aviso["background"].endswith("!important")


def test_el_verde_tiene_la_misma_luz_que_el_azul():
    """Así lo que se leía en azul se lee igual en verde, y nada empeora."""
    raiz = _root(HTML, ":root{")
    azul = {k: v for k, v in raiz.items() if k.startswith("--sinac-blue-")}
    assert len(azul) == 9
    verde = _regla(DISFRAZ)
    for k, v in azul.items():
        assert abs(_luz(verde[k]) - _luz(v)) <= 0.01 * max(_luz(v), 0.05), (
            f"{k}: {verde[k]} no tiene la luz de {v}"
        )
    oscuro = _regla(f"{DISFRAZ} body.dark")
    de_siempre = _declaraciones(HTML.split("body.dark{", 1)[1].split("}", 1)[0])
    for k in ("--text", "--text2", "--text3"):
        assert abs(_luz(oscuro[k]) - _luz(de_siempre[k])) <= 0.01, k


# ─── 5. En un navegador de verdad: el papel no cambia y lo demás sí ────────


def _correr_guion(tmp_path_factory, nombre: str, guion: str, *argumentos: str) -> dict:
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    archivo = tmp_path_factory.mktemp("navidad") / nombre
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo), *argumentos],
        capture_output=True,
        text=True,
        timeout=300,
        encoding="utf-8",
        env={**os.environ, "NODE_PATH": modulos},
    )
    assert r.returncode == 0, r.stderr[-2000:]
    datos = json.loads(r.stdout.strip().splitlines()[-1])
    if "sin" in datos:
        pytest.skip(f"no se pudo abrir el navegador ({datos['sin']})")
    return datos


@pytest.fixture(scope="module")
def en_el_navegador(tmp_path_factory):
    # El mismo guion de Halloween, con el disfraz de Navidad (argumento 3).
    return _correr_guion(tmp_path_factory, "papel.js", _NAVEGADOR, str(STATIC), "navidad")


@pytest.mark.parametrize("modo", ["claro", "oscuro"])
def test_en_el_navegador_el_papel_no_cambia(en_el_navegador, modo):
    sin, con = en_el_navegador[modo]["sin"]["papel"], en_el_navegador[modo]["con"]["papel"]
    for clave in sin:
        if clave == "#result-area":
            continue
        assert con[clave] == sin[clave], (
            f"en {modo}, el disfraz cambió {clave}: {sin[clave]} → {con[clave]}"
        )
    assert con["vacío::before"] in ("none", "normal"), "el muñeco de nieve se metió en el papel"


@pytest.mark.parametrize("modo", ["claro", "oscuro"])
def test_en_el_navegador_lo_demas_si_se_disfraza(en_el_navegador, modo):
    sin, con = en_el_navegador[modo]["sin"]["fuera"], en_el_navegador[modo]["con"]["fuera"]
    assert con["boton"] == "rgb(185, 28, 28)", f"el botón principal no es rojo: {con['boton']}"
    assert con["boton"] != sin["boton"]
    assert con["tarjeta"].endswith("3px") and con["tarjeta"] != sin["tarjeta"]
    assert con["pagina"] != sin["pagina"], "la página no cambió de color"


def test_el_navegador_lee_la_hoja_entera(en_el_navegador):
    """Si un selector no se entiende, el navegador bota la regla entera, callado."""
    assert en_el_navegador["reglas_leidas"] == len(_reglas())


def test_en_el_navegador_al_imprimir_no_sale_el_disfraz(en_el_navegador):
    assert en_el_navegador["imprimir"] == en_el_navegador["imprimir_sin"]


# ─── 6. En un navegador de verdad: nada tapa un botón ni una letra ─────────
# Se abre la página con la Navidad puesta y con TODOS los botones de la
# cabecera a la vista (la más llena posible), y se mide en anchos de 390 a
# 1920 px.

_CABECERA = r"""
const path = require('path');
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({sin: 'playwright'})); process.exit(0); }
const STATIC = process.argv[2];
async function servir(ctx) {
  await ctx.addInitScript(() => { try { localStorage.setItem('_festivo_override', 'navidad'); } catch (e) {} });
  await ctx.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'motor.prueba') return route.abort();
    // La página nueva pone la de siempre en un marco, con ?embebida=1 (02-12-2026).
    if (u.pathname === '/contenedor') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8',
      body: '<!doctype html><body style="margin:0"><iframe src="/?embebida=1" style="width:1440px;height:860px;border:0"></iframe></body>' });
    if (!u.pathname.startsWith('/static/') && u.pathname !== '/') return route.fulfill({ status: 404, body: '' });
    const archivo = u.pathname === '/' ? path.join(STATIC, 'index.html')
      : path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
    if (!fs.existsSync(archivo)) return route.fulfill({ status: 404, body: '' });
    const tipo = archivo.endsWith('.css') ? 'text/css' : archivo.endsWith('.js') ? 'text/javascript'
      : archivo.endsWith('.html') ? 'text/html; charset=utf-8' : 'application/octet-stream';
    return route.fulfill({ status: 200, contentType: tipo, body: fs.readFileSync(archivo) });
  });
}
async function abrir(ctx) {
  const page = await ctx.newPage();
  await page.goto('http://motor.prueba/', { waitUntil: 'load' });
  await page.waitForFunction(() => document.documentElement.dataset.skin === 'navidad', null, { timeout: 20000 });
  await page.evaluate(() => {
    document.getElementById('login-screen').classList.add('hidden');
    document.getElementById('app').classList.add('show');
    for (const id of ['hdr-lote-entidad-btn', 'hdr-progreso-btn', 'td-fab', 'fb-fab', 'asist-fab', 'pa-ia-badge']) {
      const b = document.getElementById(id); if (b) b.style.display = 'flex';
    }
    document.getElementById('hdr-user').textContent = 'COORDINADOR DE PRUEBA';
  });
  await page.waitForTimeout(400);
  return page;
}
// Lo que mide en cada ancho.
function medir() {
  const h = document.querySelector('#app > header');
  const hr = h.getBoundingClientRect();
  const visible = (e) => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width >= 1 && r.height >= 1 && s.visibility !== 'hidden' && s.display !== 'none';
  };
  const corta = (a, b) => a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5;
  const nombre = (e) => e.id || e.getAttribute('class') || e.tagName;
  const piezas = Array.from(h.querySelectorAll('*')).filter((e) => !e.closest('.disfraz-adornos') && !e.matches('.hdr-left, .hdr-right') && visible(e));
  // 1. El cielo (la estrella y los copos) ocupa solo el hueco entre la marca y los botones.
  const cielo = document.querySelector('.dz-cielo').getBoundingClientRect();
  const izq = document.querySelector('.hdr-left').getBoundingClientRect();
  const der = Array.from(document.querySelector('.hdr-right').children).filter(visible).map((e) => e.getBoundingClientRect().left);
  const choques_cielo = cielo.width > 0 ? piezas.filter((e) => corta(e.getBoundingClientRect(), cielo)).map(nombre) : [];
  // 2. Las ramas: lo que queda debajo tiene que ser «SINAC» (blanca entera)
  //    o un botón con fondo opaco.
  const debajo_de_ramas = [];
  for (const sel of ['.dz-rama-izq', '.dz-rama-der']) {
    const r = document.querySelector(sel);
    if (getComputedStyle(r).display === 'none') continue;
    const caja = r.getBoundingClientRect();
    for (const e of piezas) {
      if (!corta(e.getBoundingClientRect(), caja)) continue;
      if (e.closest('.hdr-wordmark, .hdr-brand-sep')) continue;
      const boton = e.closest('button');
      const fondo = boton ? getComputedStyle(boton).backgroundColor : '';
      if (boton && /^rgb\(/.test(fondo)) continue;
      debajo_de_ramas.push(sel + ' > ' + nombre(e) + ' (' + fondo + ')');
    }
  }
  // 3. La guirnalda va en los 10 px de abajo: ningún botón ni letra se mete ahí.
  const g = getComputedStyle(h, '::after');
  const franja = { left: hr.left, right: hr.right, top: hr.bottom - parseFloat(g.height), bottom: hr.bottom };
  const en_la_guirnalda = piezas.filter((e) => e.matches('button, a, input, span, div') && e.textContent.trim()
    && corta(e.getBoundingClientRect(), { ...franja, top: franja.top + 1 })).map(nombre);
  // 4. Los clics llegan: el centro de cada botón de la cabecera es el botón.
  const sin_clic = Array.from(h.querySelectorAll('button')).filter(visible).filter((b) => {
    const r = b.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (x < 0 || x > innerWidth) return false;
    const e = document.elementFromPoint(x, y);
    return !(e && (e === b || b.contains(e)));
  }).map(nombre);
  // 5. Ningún adorno recibe clics.
  const con_clic = Array.from(document.querySelectorAll('.disfraz-adornos *, .disfraz-menu, .disfraz-menu *'))
    .filter((e) => getComputedStyle(e).pointerEvents !== 'none').map(nombre);
  if (g.pointerEvents !== 'none') con_clic.push('header::after');
  // 6. La nieve del menú (28-10-2026): entre «Navegación» y el botón de
  //    plegar, sin tocar ni la palabra ni el botón, y a la vista.
  const nm = document.getElementById('disfraz-menu');
  let menu = null;
  if (nm) {
    const r = nm.getBoundingClientRect();
    const renglon = nm.parentElement.getBoundingClientRect();
    const rango = document.createRange();
    rango.selectNodeContents(document.querySelector('.sn-toggle-label'));
    const boton = document.querySelector('.sn-toggle button').getBoundingClientRect();
    const sb = document.querySelector('.sidebar-nav').getBoundingClientRect();
    menu = {
      ancho: r.width,
      a_la_vista: r.width > 40 && sb.right > 0 && sb.left < innerWidth && getComputedStyle(nm).display !== 'none',
      copos: Array.from(nm.querySelectorAll('.dz-copo')).filter((c) => getComputedStyle(c).display !== 'none').length,
      tapa_la_palabra: corta(r, rango.getBoundingClientRect()),
      tapa_el_boton: corta(r, boton),
      en_su_renglon: r.top >= renglon.top - 0.5 && r.bottom <= renglon.bottom + 0.5,
    };
  }
  return {
    cielo: { ancho: cielo.width, hueco: Math.min(...der) - izq.right, choques: choques_cielo },
    debajo_de_ramas, en_la_guirnalda, sin_clic, con_clic, menu,
    guirnalda: g.height,
    ramas: Array.from(document.querySelectorAll('.dz-rama')).map((r) => getComputedStyle(r).display),
    ancho: document.documentElement.scrollWidth,
  };
}
// Los botones que tampoco reciben el clic sin el disfraz: con la cabecera
// llena y la ventana angosta, los de la derecha ya se montan sobre los de la
// izquierda (la campana sobre el botón del menú a 768 px), con o sin tema.
const sinDisfraz = `(() => {
  delete document.documentElement.dataset.skin;
  const m = (${medir.toString()})();
  document.documentElement.dataset.skin = 'navidad';
  return m.sin_clic;
})()`;
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const salida = { anchos: {} };
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  await servir(ctx);
  const page = await abrir(ctx);
  for (const w of [768, 960, 1024, 1100, 1180, 1280, 1366, 1440, 1536, 1600, 1920]) {
    await page.setViewportSize({ width: w, height: 900 });
    await page.waitForTimeout(250);
    salida.anchos[w] = await page.evaluate(medir);
    salida.anchos[w].sin_clic_sin_disfraz = await page.evaluate(sinDisfraz);
  }
  salida.boton = await page.evaluate(() => getComputedStyle(document.querySelector('#app > header .hdr-btn')).backgroundColor);
  salida.kpi = await page.evaluate(() => {
    const k = getComputedStyle(document.querySelector('#p-dashboard #kpi-grid .kpi'));
    return k.borderTopWidth + ' ' + k.borderTopColor;
  });
  salida.elegidos = await page.evaluate(() => ['#p-mis-glosas .vista-chip.vista-active', '.pa-seg .etapa-btn.sel'].map((s) => {
    const e = getComputedStyle(document.querySelector(s));
    return e.backgroundImage + ' ' + e.backgroundColor;
  }));
  salida.aviso = await page.evaluate(() => {
    const b = getComputedStyle(document.getElementById('banner-festivo-global'));
    return { color: b.color, fondo: b.backgroundImage };
  });
  salida.esfera = await page.evaluate(() => getComputedStyle(document.querySelector('.sidebar-nav .sn-toggle'), '::after').pointerEvents);
  salida.animaciones = await page.evaluate(() => document.getAnimations().map((a) => a.animationName).filter((n) => /^nv-/.test(n || '')).length);
  await ctx.close();
  // El celular.
  const cel = await nav.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await servir(cel);
  const pc = await abrir(cel);
  salida.anchos[390] = await pc.evaluate(medir);
  salida.anchos[390].sin_clic_sin_disfraz = await pc.evaluate(sinDisfraz);
  await pc.evaluate(() => toggleSidebar(true));
  await pc.waitForTimeout(400);
  salida.menu_celular = (await pc.evaluate(medir)).menu;
  salida.celular = await pc.evaluate(() => ({
    aviso: document.getElementById('banner-festivo-global').offsetHeight,
    cabecera: document.querySelector('#app > header').getBoundingClientRect().top,
    menu: document.querySelector('.sidebar-nav').getBoundingClientRect().top,
    ancho: document.documentElement.scrollWidth,
  }));
  await cel.close();
  // La entrada (28-10-2026, revisión): en el celular, el paisaje al pie; los
  // campos y el botón reciben el clic.
  salida.entrada = {};
  for (const [w, h, oscuro] of [[390, 844, false], [390, 844, true], [390, 667, false], [1440, 900, false]]) {
    const ce = await nav.newContext({ viewport: { width: w, height: h }, isMobile: w < 700, hasTouch: w < 700 });
    await servir(ce);
    const pe = await ce.newPage();
    await pe.goto('http://motor.prueba/', { waitUntil: 'load' });
    await pe.waitForFunction(() => document.documentElement.dataset.skin === 'navidad', null, { timeout: 20000 });
    await pe.evaluate((o) => document.body.classList.toggle('dark', o), oscuro);
    await pe.waitForTimeout(300);
    salida.entrada[`${w}x${h}${oscuro ? '_oscuro' : ''}`] = await pe.evaluate(() => {
      const golpe = (sel) => {
        const e = document.querySelector(sel), r = e.getBoundingClientRect();
        const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return !!t && (t === e || e.contains(t));
      };
      const pie = getComputedStyle(document.querySelector('.login-form-pane'), '::after');
      const heroe = getComputedStyle(document.querySelector('.login-hero'), '::after');
      return {
        pie: pie.backgroundImage.startsWith('url("data:image/svg+xml') ? pie.height : null,
        heroe: heroe.display !== 'none' && heroe.backgroundImage.startsWith('url("data:image/svg+xml'),
        clics: ['#login-email', '#login-pass', '.btn-login'].map(golpe),
        libre: document.querySelector('.login-form-pane').getBoundingClientRect().bottom
          - document.querySelector('.login-box').getBoundingClientRect().bottom,
        ancho: document.documentElement.scrollWidth,
      };
    });
    await ce.close();
  }
  // Dentro de la página nueva (02-12-2026): la barra va clara, y la campana y el
  // robot tienen que llevar el fondo de sus vecinos, no el de la noche.
  const cm = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  await servir(cm);
  const pm = await cm.newPage();
  await pm.goto('http://motor.prueba/contenedor', { waitUntil: 'load' });
  const fm = await (await pm.waitForSelector('iframe')).contentFrame();
  await fm.waitForFunction(() => document.documentElement.dataset.skin === 'navidad'
    && document.documentElement.classList.contains('embebida'), null, { timeout: 20000 });
  salida.adentro = await fm.evaluate(() => {
    document.getElementById('login-screen').classList.add('hidden');
    document.getElementById('app').classList.add('show');
    for (const id of ['hdr-lote-entidad-btn', 'fb-fab']) { const b = document.getElementById(id); if (b) b.style.display = 'flex'; }
    const rgb = (c) => String(c).match(/[\d.]+/g).map(Number);
    const luz = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
      return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
    const boton = (id) => {
      const b = document.getElementById(id), icono = b.querySelector('span') || b;
      const fondo = getComputedStyle(b).backgroundColor, l1 = luz(rgb(getComputedStyle(icono).color)), l2 = luz(rgb(fondo));
      return { fondo, contraste: Math.round(((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)) * 100) / 100 };
    };
    return { embebida: document.documentElement.classList.contains('embebida'),
      campana: boton('hdr-notif-btn'), lote: boton('hdr-lote-entidad-btn'), vecino: boton('fb-fab') };
  });
  await cm.close();
  // Con menos movimiento.
  const quieto = await nav.newContext({ viewport: { width: 1920, height: 900 }, reducedMotion: 'reduce' });
  await servir(quieto);
  const pq = await abrir(quieto);
  salida.quieto = await pq.evaluate(() => ({
    animaciones: document.getAnimations().map((a) => a.animationName).filter((n) => /^nv-/.test(n || '')),
    copos: Array.from(document.querySelectorAll('.dz-copo')).map((c) => getComputedStyle(c).display),
    lluvia: !!document.getElementById('festivo-particulas-layer'),
  }));
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@pytest.fixture(scope="module")
def en_la_cabecera(tmp_path_factory):
    return _correr_guion(tmp_path_factory, "cabecera.js", _CABECERA, str(STATIC))


def test_en_el_navegador_la_estrella_no_tapa_nada(en_la_cabecera):
    """Ningún botón ni letra de la cabecera queda encima de la estrella, en ningún ancho."""
    for ancho, m in en_la_cabecera["anchos"].items():
        c = m["cielo"]
        assert not c["choques"], f"a {ancho} px la estrella queda detrás de {c['choques']}"
        assert abs(c["ancho"] - max(0, c["hueco"])) <= 1, f"a {ancho} px no ocupa el hueco: {c}"
    assert en_la_cabecera["anchos"]["1920"]["cielo"]["ancho"] >= 60, "en una pantalla ancha sale"


def test_en_el_navegador_no_hay_ramas_y_los_botones_son_de_noche(en_la_cabecera):
    """06-11-2026 («noche azul»): sin ramas en ningún ancho."""
    for ancho, m in en_la_cabecera["anchos"].items():
        assert not m["debajo_de_ramas"], f"a {ancho} px: {m['debajo_de_ramas']}"
        assert m["ramas"] == ["none", "none"], f"a {ancho} px salió una rama"
    assert en_la_cabecera["boton"] == "rgb(12, 22, 43)"


def test_en_el_navegador_adentro_la_campana_y_el_robot_se_ven(en_la_cabecera):
    """02-12-2026: dentro de la página nueva van como sus vecinos y se leen. Desde el
    18-12-2026 (G-81), en el lugar del robot va «Responder una entidad completa»."""
    a = en_la_cabecera["adentro"]
    assert a["embebida"], "la página no quedó dentro del marco"
    for nombre in ("campana", "lote"):
        assert a[nombre]["fondo"] == a["vecino"]["fondo"], (nombre, a)
        assert a[nombre]["contraste"] >= 4.5, (nombre, a)


def test_en_el_navegador_la_guirnalda_no_tapa_nada(en_la_cabecera):
    for ancho, m in en_la_cabecera["anchos"].items():
        assert m["guirnalda"] == "10px", ancho
        assert not m["en_la_guirnalda"], f"a {ancho} px la guirnalda tapa {m['en_la_guirnalda']}"


def test_en_el_navegador_los_clics_llegan_a_los_botones(en_la_cabecera):
    for ancho, m in en_la_cabecera["anchos"].items():
        assert not m["con_clic"], f"a {ancho} px estos adornos reciben clics: {m['con_clic']}"
        nuevos = set(m["sin_clic"]) - set(m["sin_clic_sin_disfraz"])
        assert not nuevos, f"a {ancho} px el disfraz les quita el clic a {sorted(nuevos)}"
    # A 1440 px, con la cabecera llena, todos reciben el clic.
    assert not en_la_cabecera["anchos"]["1440"]["sin_clic"]
    assert en_la_cabecera["esfera"] == "none"


def test_en_el_navegador_sin_desplazamiento_a_los_lados(en_la_cabecera):
    for ancho, m in en_la_cabecera["anchos"].items():
        assert m["ancho"] == int(ancho), f"a {ancho} px la página se corre a los lados"


def test_en_el_navegador_los_colores_de_la_navidad(en_la_cabecera):
    assert en_la_cabecera["kpi"] == "3px rgb(220, 38, 38)"
    # 06-11-2026: lo elegido va en el menta oscuro de la corona.
    assert en_la_cabecera["elegidos"] == ["none rgb(30, 125, 102)"] * 2, "lo elegido no es menta"
    assert en_la_cabecera["aviso"]["color"] == "rgb(254, 249, 231)"
    assert "linear-gradient" in en_la_cabecera["aviso"]["fondo"]
    assert en_la_cabecera["animaciones"] >= 5, "las luces, los copos y la esfera se mueven"


def test_en_el_navegador_el_menu_del_celular_arranca_bajo_la_cabecera(en_la_cabecera):
    c = en_la_cabecera["celular"]
    assert c["aviso"] > 36, "en el celular el aviso ocupa más de un renglón"
    assert c["cabecera"] == c["aviso"], "la página le deja al aviso lo que mide"
    assert c["menu"] - c["cabecera"] == 58
    assert c["ancho"] == 390, "sin desplazamiento a los lados"


def test_en_el_navegador_con_menos_movimiento_nada_se_mueve(en_la_cabecera):
    q = en_la_cabecera["quieto"]
    assert q["animaciones"] == [], q["animaciones"]
    assert set(q["copos"]) == {"none"}
    assert not q["lluvia"]


def test_en_el_navegador_la_nieve_se_ve_en_todos_los_anchos(en_la_cabecera):
    """28-10-2026 (revisión): de 1024 a 1280 y de 1536 a 1600 px no había ni estrella ni nieve.

    El cielo de la cabecera solo existe donde sobra espacio; la nieve del
    renglón «Navegación» se ve en el computador en cualquier ancho.
    """
    for ancho in ("1024", "1100", "1180", "1280", "1366", "1440", "1536", "1600", "1920"):
        m = en_la_cabecera["anchos"][ancho]["menu"]
        assert m and m["a_la_vista"] and m["copos"] == 5, f"a {ancho} px no se ve la nieve: {m}"
    assert en_la_cabecera["anchos"]["1920"]["cielo"]["ancho"] >= 60, "y la estrella, donde cabe"


def test_en_el_navegador_la_nieve_del_menu_no_tapa_nada(en_la_cabecera):
    menus = {a: m["menu"] for a, m in en_la_cabecera["anchos"].items() if m["menu"]}
    menus["390 con el menú abierto"] = en_la_cabecera["menu_celular"]
    assert menus["390 con el menú abierto"]["a_la_vista"], "en el celular, con el menú abierto"
    for ancho, m in menus.items():
        assert not m["tapa_la_palabra"], f"a {ancho} px la nieve pasa por «Navegación»"
        assert not m["tapa_el_boton"], f"a {ancho} px la nieve pasa por el botón de plegar"
        assert m["en_su_renglon"], f"a {ancho} px la nieve se sale de su renglón"


@pytest.mark.parametrize("pantalla", ["390x844", "390x844_oscuro"])
def test_en_el_navegador_la_entrada_del_celular_es_navidena(en_la_cabecera, pantalla):
    e = en_la_cabecera["entrada"][pantalla]
    assert e["pie"] == "130px", "el paisaje va al pie de la pantalla"
    assert e["libre"] >= 130, "y cabe entero debajo de la caja de entrada"
    assert e["clics"] == [True, True, True], "el correo, la clave e «Ingresar» reciben el clic"
    assert e["ancho"] == 390


def test_en_el_navegador_la_entrada_baja_o_de_computador_sin_paisaje_al_pie(en_la_cabecera):
    baja = en_la_cabecera["entrada"]["390x667"]
    assert baja["pie"] is None, "en una pantalla baja los pinos quedarían cortados por la caja"
    assert baja["clics"] == [True, True, True]
    grande = en_la_cabecera["entrada"]["1440x900"]
    assert grande["pie"] is None and grande["heroe"], "en el computador va en el panel"
    assert grande["clics"] == [True, True, True]


# ─── El menú de la página nueva (v2) ───────────────────────────────────────
# 06-11-2026. Yesid, con la foto del menú de la v2: «ESTA ZONA TAMBIEN ME
# GUSTARIA QUE FUERA PARTE DEL TEMA LA VEO ASI COMO MUY PALIDA». La v2 no tiene
# el renglón «Navegación» de la página de siempre, donde cuelgan la esfera y la
# nieve del menú: le quedaba solo el azul de la noche.
V2_HTML = (STATIC / "v2.html").read_text(encoding="utf-8")
V2_CSS = (STATIC / "v2" / "v2.css").read_text(encoding="utf-8")
MENU_V2 = f"{DISFRAZ} .pagina-v2 .sidebar-nav"


def _svg_de(valor: str) -> str:
    return re.search(r'url\("data:image/svg\+xml;utf8,(<svg.*?</svg>)"\)', valor).group(1)


def test_la_v2_trae_la_hoja_y_el_menu_que_se_disfraza():
    assert '<link rel="stylesheet" data-skin="navidad" href="/static/tema-navidad.css"/>' in V2_HTML
    assert '<body class="pagina-v2">' in V2_HTML
    for clase in ("sidebar-nav", "sn-norma", "sn-lista", "sn-mas", "sn-pie", "sn-pie-caja"):
        assert re.search(rf'class="(?:[^"]* )?{clase}(?: [^"]*)?"', V2_HTML), clase


def test_el_menu_de_la_v2_lleva_el_cielo_con_los_copos_de_la_pagina():
    # Los dibujos llevan «;» adentro (data:image/svg+xml;utf8): se leen del texto.
    fondo = _cuerpo(MENU_V2)
    assert "linear-gradient(180deg, var(--nv-noche) 0%, var(--nv-noche-honda) 100%);" in fondo, (
        "debajo de los copos sigue la noche del menú"
    )
    copo = "M12 12L12 2M12 6L9.9 3.9M12 6L14.1 3.9M12 12L20.7 7"
    assert copo in fondo and copo in _cuerpo(f"{DISFRAZ} body::before"), "los mismos copos"
    assert fondo.count(copo) == 5


def test_el_bosque_de_la_entrada_va_al_pie_del_menu_sin_tapar_nada():
    """Es el paisaje de la entrada, recortado al ancho del menú. Va fijo en el pie,
    encima de la caja de SINAC: en la lista no se vería cuando baja con su barra."""
    assert not [s for r in _reglas() for s in r.get("selectores", []) if ".sn-lista::after" in s], (
        "el bosque no va dentro de la lista"
    )
    pie = _cuerpo(f"{MENU_V2} .sn-pie")
    bosque = _svg_de(pie)
    entrada = _svg_de(_cuerpo(f"{DISFRAZ} #login-screen").split("--nv-paisaje-dia:")[0])
    piezas = re.findall(r"<(?:path|rect|polygon|circle)[^>]*/>", bosque)
    assert len(piezas) >= 30 and all(p in entrada for p in piezas), "las piezas de la entrada"
    _, y0, ancho, alto = (
        float(n) for n in re.search(r"viewBox='([^']+)'", bosque).group(1).split()
    )
    escala = float(re.search(r"--ancho-menu: (\d+)px;", V2_CSS).group(1)) / ancho
    # Ningún pino queda cortado por el borde derecho.
    for punta in re.findall(r"<path d='M([\d.]+) [\d.]+L", bosque):
        assert float(punta) + 45 < ancho or float(punta) - 45 > ancho, punta
    nieve = re.search(r"<path d='(M0 210[^']*)'", bosque).group(1)
    pinos = re.findall(r"<path d='M[\d.]+ [\d.]+L([^']+)Z'", bosque)
    abajo_pinos = max(float(y) for p in pinos for y in re.findall(r"[\d.]+ ([\d.]+)", p))
    abajo_regalos = max(
        float(y) + float(h)
        for y, h in re.findall(
            r"<rect x='[\d.]+' y='([\d.]+)' width='[\d.]+' height='([\d.]+)' rx", bosque
        )
    )
    tope_nieve = max(_alto_de_la_nieve(nieve, x) for x in range(0, int(ancho) + 1, 5))
    px = lambda y: (y - y0) * escala  # noqa: E731
    blanco = float(re.search(r"transparent (\d+)px, #ffffff \1px", pie).group(1))
    caja = float(_regla(f"{MENU_V2} .sn-pie")["padding-top"].removesuffix("px"))
    assert px(tope_nieve) <= blanco <= px(y0 + alto), (
        "la nieve del bosque sigue en el pie, sin raya"
    )
    assert max(px(abajo_pinos), px(abajo_regalos)) < caja, (
        "la caja de SINAC no tapa pinos ni regalos"
    )
    assert caja < px(y0 + alto), "la caja se apoya en la nieve"


def test_el_letrero_de_la_norma_lleva_nieve_y_la_opcion_elegida_va_en_cinta_roja():
    assert _regla(f"{MENU_V2} .sn-norma::before")["pointer-events"] == "none"
    assert "fill='%23FFFFFF'" in _cuerpo(f"{MENU_V2} .sn-norma::before")
    elegida = _regla(f"{MENU_V2} .sn-item.active")
    assert "overflow" not in elegida, "con overflow la cinta se aplasta cuando falta espacio"
    assert re.findall(r"var\((--nv-rojo[a-z-]*)\)", elegida["background"]) == [
        "--nv-rojo",
        "--nv-rojo-hondo",
    ]
    baston = _regla(f"{MENU_V2} .sn-item.active::before")
    assert baston["background"].startswith("repeating-linear-gradient(-45deg, #ffffff 0 4px")
    assert _regla(f"{MENU_V2} .sn-ico")["color"] == "var(--nv-oro-suave)"


def _pares_del_menu_v2() -> list[tuple[str, str, str]]:
    raiz = _root(HTML, ":root{")
    c = {k: v for k, v in _regla(DISFRAZ).items() if k.startswith("--")}
    menu_decl = _regla(f"{DISFRAZ} .sidebar-nav")
    menu = {k: _color(v, menu_decl, c, raiz) for k, v in menu_decl.items() if k.startswith("--")}
    c = {k: _color(v, c, raiz) for k, v in c.items()}
    fondo = _cuerpo(MENU_V2)
    dibujos = re.findall(
        r"(?:stroke|fill)='%23([0-9A-F]{6})' (?:stroke|fill)-opacity='([\d.]+)'", fondo
    )
    assert len(dibujos) == 3, dibujos
    pares = []
    for noche in ("--nv-noche", "--nv-noche-honda"):
        for hexa, op in dibujos:
            debajo = _mezcla(f"#{hexa}", float(op), c[noche])
            for t in ("--text", "--text2", "--text3", "--text4"):
                pares.append((f"{t} sobre el dibujo #{hexa} al {op} ({noche})", menu[t], debajo))
        par_norma = _mezcla("#ffffff", 0.08, c[noche])
        pares.append((f"letrero de la norma ({noche})", menu["--text"], par_norma))
        verde = _mezcla(c["--nv-verde-claro"], 0.16, c[noche])
        pares.append((f"cuántas en «Más herramientas» ({noche})", c["--nv-verde-claro"], verde))
    for v in ("--nv-rojo", "--nv-rojo-hondo"):
        pares.append((f"opción elegida: blanco sobre {v}", "#ffffff", c[v]))
        pares.append(
            (f"cifra en la opción elegida ({v})", "#ffffff", _mezcla("#ffffff", 0.12, c[v]))
        )
    pares.append(("vencidas: blanco sobre el rojo", "#ffffff", c["--nv-rojo-vivo"]))
    pares.append(("pie: letra en la caja de SINAC", menu["--text2"], menu["--bg-card"]))
    return pares


@pytest.mark.parametrize(
    "nombre,letra,fondo", _pares_del_menu_v2(), ids=lambda x: x if " " in str(x) else ""
)
def test_la_letra_del_menu_de_la_v2_se_lee(nombre, letra, fondo):
    assert _contraste(letra, fondo) >= 4.5, (
        f"{nombre}: {letra} sobre {fondo} da {_contraste(letra, fondo):.2f} (mínimo 4,5)"
    )
