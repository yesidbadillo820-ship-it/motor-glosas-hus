"""temas_animados.py — La capa de movimiento de los temas de color (F11 a F13 del plan).

Yesid, 02-12-2026 (G-67): «esos temas los quiero bien programados como de página hecha
con mucha programación y dedicación, no que suene a pura página web hecha con IA». Y el
04-12-2026 (G-71): «haz todo de una vez… sin necesidad de parar».

NO ES UN SISTEMA NUEVO: es el movimiento de los temas de color que ya existen. La lista
es la de `tools/temas_de_color.py`, que aquí se importa y no se copia: el mismo
identificador (`azul-noche`, `oceano`…) y ningún tema de más. Este programa arma:

- `static/temas-animados.css`: las capas, sus tonos y sus animaciones;
- `static/temas-animados.js`: un solo JavaScript que engancha las capas en la página. No
  hay JavaScript por cuadro: lo que se mueve, se mueve con CSS.

LAS TRES PIEZAS DE CADA TEMA, dibujadas a mano y ni una más (PU-31):

- el AMBIENTE: el fondo que se mueve, fijo detrás del contenido. Una sola capa;
- la FIRMA: el adorno de la cabecera, un SVG escrito a mano y con nombre;
- la MICRO: un movimiento pequeño de la página (el botón que se hunde).

LO QUE NINGÚN TEMA ROMPE (plan §6 y PU-31, y lo vuelve a medir
`tests/test_frontend/test_temas_animados.py`):

- solo se anima `transform` y `opacity`;
- la letra se sigue leyendo sobre el tono más marcado del movimiento: 4,5 a 1 la letra y
  7 a 1 los títulos. El tono de cada capa sale de una cuenta, no de la mano
  (`el_mas_visible`), con los colores de letra que de verdad quedan encima;
- con «menos movimiento» del sistema todo queda quieto, y al imprimir no sale nada;
- las capas no reciben clics ni las lee el lector de pantalla;
- el papel no se disfraza: dentro de `#p-analizar .result-area` y de
  `#f-factura-conceptos` no entra nada del tema, y en la pantalla «Analizar» el fondo
  que se mueve no se pone;
- el disfraz de temporada (Navidad, Halloween) se sigue poniendo encima;
- sin internet, sin imágenes y sin dependencias: CSS y SVG en línea;
- los dos archivos no pasan de 30 KB juntos, con los 16 temas dentro.

EL CONTROL «QUIETO / SUAVE / FESTIVO» (`<html data-movimiento="…">`, guardado en el
navegador como `hus_movimiento`; se escoge en «Mi cuenta», debajo de los temas):

- Quieto: las capas se ven y nada se mueve;
- Suave: se mueve una capa, el ambiente, a media velocidad;
- Festivo: se mueven todas: el ambiente, la firma y la micro.

USO (si se cambia o se agrega un tema; después se commitean los dos archivos):
    python tools/temas_animados.py
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import temas_de_color as tc  # noqa: E402 - el catálogo se importa, no se copia

CSS = RAIZ / "static" / "temas-animados.css"
JS = RAIZ / "static" / "temas-animados.js"

#: Lo que pueden pesar los dos archivos juntos, con los 16 temas dentro (PU-31, k).
PESO_MAXIMO = 30_000
#: Lo menos que le tiene que quedar a cada tema que falta para poder dibujarse. Azul
#: noche pesa más que los demás (es una carta de estrellas, punto por punto).
PISO_POR_TEMA = 1_400

#: El lienzo de cada capa. El del ambiente llena la pantalla recortando lo que sobre. El
#: de la firma es una franja muy larga, para que siempre se ajuste por el alto de la
#: cabecera y los bordes de arriba y de abajo no se corten.
LIENZO_AMBIENTE = "800 450"
LIENZO_FIRMA = "1600 32"

#: Los modos del control, en el orden en que salen. El primero que no es «quieto» es el
#: que queda cuando nadie ha escogido.
MODOS = ("quieto", "suave", "festivo")
MODO_DE_ENTRADA = "suave"
CLAVE = "hus_movimiento"

# ── Las letras que quedan encima de cada capa ───────────────────────────────
# Medido en el navegador el 04-12-2026, en Inicio, Bandeja, Vencimientos, Conciliaciones
# y Radicación, en claro y en oscuro: qué letra queda directamente sobre el fondo de la
# página y sobre la cabecera, sin una tarjeta debajo.
#
# Sobre el fondo de la página: el título de la pantalla (`--text`), el subtítulo
# (`--text2`), la fecha y lo tenue (`--text3`, `--text4`) y el rótulo de las pestañas
# (`--st-azul`, `--st-azul-boton`). Sobre la cabecera: la marca y el rol (`--st-azul`), el
# nombre (`--text`) y «Rol:» y «Salir» (`--text2`). En la cabecera no hay títulos.

#: La letra tenue de la página nueva (`static/v2/v2.css`): no cambia con el tema.
TENUE_CLARO = "#5b5d6b"
#: Y la letra del modo oscuro, que tampoco cambia con el tema.
TEXTO_OSCURO, TEXTO2_OSCURO, TENUES_OSCURO = "#e2e8f0", "#cbd5e1", ("#94a3b8", "#7c8aa0")

TITULOS = 7.0
LETRA = 4.5
#: Lo que no es letra: el borde de lo escogido y el foco (WCAG 1.4.11).
NO_ES_LETRA = 3.0
#: Un pelo de más, para que el redondeo de un color no deje una cuenta en 6,99.
HOLGURA = 0.05
#: Para que la capa «se vea» (PU-31, g): lo que tiene que distinguirse de su fondo.
SE_VE = 12.0
#: Las capas que no llegan a `SE_VE` por la regla del contraste, con el porqué. No se
#: arreglan solas: bajar el contraste es una decisión de Yesid (P-292). La prueba exige
#: que la lista diga exactamente cuáles son, ni una de más ni una de menos.
TENUES: dict[tuple[str, str, str], str] = {
    ("grafito", "claro", "ambiente"): (
        "un gris no puede ser más oscuro sin que la letra secundaria del tema baje de 4,5 a 1"
    ),
}


def mezcla(encima: str, debajo: str, cuanto: float) -> str:
    """`encima` con esa opacidad (0 a 1) sobre `debajo`."""
    a, b = encima.lstrip("#"), debajo.lstrip("#")
    canales = [
        round(int(a[i : i + 2], 16) * cuanto + int(b[i : i + 2], 16) * (1 - cuanto))
        for i in (0, 2, 4)
    ]
    return "#%02x%02x%02x" % tuple(canales)


def _lab(color: str) -> tuple[float, float, float]:
    """El color en CIELAB (D65), para medir cuánto se distingue de otro."""
    color = color.lstrip("#")
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (0, 2, 4))

    def lineal(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = lineal(r), lineal(g), lineal(b)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def distancia(a: str, b: str) -> float:
    """Cuánto se distingue un color de otro (ΔE de 1976): 2 apenas se nota, 10 se ve."""
    la, lb = _lab(a), _lab(b)
    return sum((p - q) ** 2 for p, q in zip(la, lb, strict=True)) ** 0.5


def se_lee(tono: str, letras: list[tuple[str, float]]) -> bool:
    """Todas esas letras dan su contraste sobre ese tono."""
    return all(tc.contraste(color, tono) >= minimo + HOLGURA for color, minimo in letras)


def el_mas_visible(
    tono: float, fondo: str, letras: list[tuple[str, float]], sat_max: float = 95
) -> str:
    """El tono del color del tema que más se distingue de `fondo` sin dejar de leerse
    encima ninguna de `letras` (cada una con su contraste mínimo).

    Se busca cerca del tono del tema (12 grados a cada lado), con toda la luz y hasta la
    saturación `sat_max`. La cuenta de contraste solo mira la luz del color: por eso un
    tono saturado se ve más que uno gris con el mismo contraste, y por eso cada tema
    tiene su tope (`saturacion_maxima`): sin él, Grafito saldría azul vivo."""
    mejor, cuanto = fondo, 0.0
    for giro in (0, -6, 6, -12, 12):
        for sat in range(20, int(sat_max) + 1, 5):
            for medio in range(4, 196):
                candidato = tc.hex_de(tono + giro, sat, medio / 2)
                d = distancia(candidato, fondo)
                if d > cuanto and se_lee(candidato, letras):
                    mejor, cuanto = candidato, d
    return mejor


def saturacion_maxima(sat_del_acento: float) -> float:
    """Hasta dónde puede saturarse el tono de las capas: una vez y media la del acento
    del tema, entre 30 y 95. Los temas grises (Grafito, Pizarra, Acero) se quedan
    grises; los de color, como están."""
    return min(95.0, max(30.0, 1.6 * sat_del_acento))


def tonos(tema: dict) -> dict[str, dict[str, str]]:
    """Los tonos de las dos capas de un tema, en claro y en oscuro, con su fondo.

    `vivo` es el del ambiente, sobre el fondo de la página. `firma` es el de la
    cabecera de la página nueva, que es papel al 92 % sobre el fondo."""
    fila = next(t for t in tc.TEMAS if t[0] == tema["id"])
    tono, tope = fila[2], saturacion_maxima(fila[3])
    c, o = tema["claro"], tema["oscuro"]
    fondo_c, fondo_o = c["--st-fondo"], tc.FONDO_OSCURO
    cabecera_c = mezcla(c["--st-papel"], fondo_c, 0.92)
    cabecera_o = mezcla(tc.TARJETA_OSCURA, fondo_o, 0.92)
    sobre_la_pagina_c = [
        (c["--st-tinta"], TITULOS),
        (c["--st-tinta-2"], LETRA),
        (TENUE_CLARO, LETRA),
        (c["--st-azul"], TITULOS),
        (c["--st-azul-boton"], LETRA),
        (c["--st-azul-vivo"], NO_ES_LETRA),
    ]
    sobre_la_pagina_o = [
        (TEXTO_OSCURO, TITULOS),
        (TEXTO2_OSCURO, LETRA),
        *((tenue, LETRA) for tenue in TENUES_OSCURO),
        (o["--st-azul"], TITULOS),
        (o["--st-azul-vivo"], NO_ES_LETRA),
    ]
    sobre_la_cabecera_c = [
        (c["--st-tinta"], LETRA),
        (c["--st-tinta-2"], LETRA),
        (c["--st-azul"], LETRA),
    ]
    sobre_la_cabecera_o = [(TEXTO_OSCURO, LETRA), (TEXTO2_OSCURO, LETRA), (o["--st-azul"], LETRA)]
    return {
        "claro": {
            "fondo": fondo_c,
            "vivo": el_mas_visible(tono, fondo_c, sobre_la_pagina_c, tope),
            "cabecera": cabecera_c,
            "firma": el_mas_visible(tono, cabecera_c, sobre_la_cabecera_c, tope),
        },
        "oscuro": {
            "fondo": fondo_o,
            "vivo": el_mas_visible(tono, fondo_o, sobre_la_pagina_o, tope),
            "cabecera": cabecera_o,
            "firma": el_mas_visible(tono, cabecera_o, sobre_la_cabecera_o, tope),
        },
        "letras": {
            "pagina_claro": sobre_la_pagina_c,
            "pagina_oscuro": sobre_la_pagina_o,
            "cabecera_claro": sobre_la_cabecera_c,
            "cabecera_oscuro": sobre_la_cabecera_o,
        },
    }


# ── Los temas ───────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Animado:
    """La capa de movimiento de un tema de color. Todo va escrito a mano."""

    #: Una línea, escrita antes de programar: material, movimiento y geometría.
    brief: str
    #: El nombre de la firma: lo que se reconoce en la cabecera.
    firma_nombre: str
    #: El fondo que se mueve: lo que va dentro del SVG del ambiente (lienzo `LIENZO_AMBIENTE`).
    ambiente: str
    #: El adorno de la cabecera: lo que va dentro del SVG de la firma (lienzo `LIENZO_FIRMA`).
    firma: str
    #: Sus animaciones. Las piezas se nombran por lo que son (`ta-estrella`), y ese
    #: nombre es de un solo tema: por eso sus reglas no repiten el del tema.
    css: str
    #: La micro: un movimiento pequeño de la página, solo en «festivo». Va sin la parte
    #: de `html[data-tema="…"][data-movimiento=festivo]`, que la pone el programa.
    micro: str
    #: Qué se mueve en cada capa, para la ficha y para la prueba que las cuenta.
    se_mueve: tuple[str, str, str]


def _puntos(puntos: list[tuple[int, int]]) -> str:
    """Unos puntos como el trazo de un `<path>`: cada uno es una raya de largo cero, que
    con la punta redonda se dibuja como un círculo del grueso de la raya. Pesa la tercera
    parte que un `<circle>` por punto."""
    trazo, x0, y0 = "", 0, 0
    for n, (x, y) in enumerate(puntos):
        trazo += (f"M{x} {y}" if n == 0 else f"m{x - x0} {y - y0}") + "h0"
        x0, y0 = x, y
    return trazo.replace(" -", "-")


def _rayas(figuras: list[list[tuple[int, int]]]) -> str:
    """Las líneas rectas que unen los puntos de cada figura."""
    return "".join("M" + "L".join(f"{x} {y}" for x, y in figura) for figura in figuras).replace(
        " -", "-"
    )


# AZUL NOCHE. La carta del cielo: Casiopea, Orión y la Cruz del Sur, cada una con sus
# estrellas en su sitio, puestas a mano en un lienzo de 800 × 450. Van arriba, a la
# derecha del título de la pantalla, que es donde la página deja ver el fondo; las
# sueltas llenan lo demás y asoman entre las tarjetas. Titilan en tres tandas.
_CASIOPEA = [(362, 96), (381, 72), (401, 92), (420, 70), (441, 89)]
_ORION_HOMBROS = [(523, 64), (566, 68)]
_ORION_CINTURON = [(537, 98), (545, 101), (553, 104)]
_ORION_PIES = [(527, 136), (571, 138)]
_CRUZ_DEL_SUR = [(684, 62), (686, 140), (660, 104), (712, 98)]
_SUELTAS = [(250, 58), (470, 150), (610, 76), (752, 150), (214, 168), (330, 236), (486, 290),
            (640, 222), (742, 318), (236, 372), (420, 410), (590, 384)]  # fmt: skip
#: Las más brillantes de cada figura, un poco más grandes: Betelgeuse y Rígel en Orión,
#: Ácrux al pie de la Cruz y Shedar en Casiopea.
_BRILLANTES = [_ORION_HOMBROS[0], _ORION_PIES[1], _CRUZ_DEL_SUR[1], _CASIOPEA[0]]


def _sin_las_brillantes(puntos: list[tuple[int, int]]) -> list[tuple[int, int]]:
    return [p for p in puntos if p not in _BRILLANTES]


_AZUL_NOCHE_AMBIENTE = (
    '<path class="ta-figura" d="'
    + _rayas([
        _CASIOPEA,
        [_ORION_HOMBROS[0], _ORION_CINTURON[0], _ORION_PIES[0]],
        [_ORION_HOMBROS[1], _ORION_CINTURON[2], _ORION_PIES[1]],
        [_ORION_CINTURON[0], _ORION_CINTURON[2]],
        [_CRUZ_DEL_SUR[0], _CRUZ_DEL_SUR[1]],
        [_CRUZ_DEL_SUR[2], _CRUZ_DEL_SUR[3]],
    ])
    + '"/>'
    f'<path class="ta-estrella" d="{_puntos(_sin_las_brillantes(_CASIOPEA + _SUELTAS[:4]))}"/>'
    f'<path class="ta-estrella ta-despues" d="{_puntos(_sin_las_brillantes(_ORION_HOMBROS + _ORION_CINTURON + _ORION_PIES + _SUELTAS[4:8]))}"/>'
    f'<path class="ta-estrella ta-al-final" d="{_puntos(_sin_las_brillantes(_CRUZ_DEL_SUR + _SUELTAS[8:]))}"/>'
    f'<path class="ta-estrella ta-brillante" d="{_puntos(_BRILLANTES)}"/>'
    # La estrella fugaz: una raya corta, con la cola hacia donde vino.
    '<path class="ta-fugaz" d="M0 0l32-13"/>'
)  # fmt: skip

# La cabecera mide 64 de alto y lleva los botones en el medio. La firma es una franja de
# 1600 × 32 (se ve el pedazo del centro que quepa): las estrellas van en el borde de
# arriba y en el de abajo, y la Cruz del Sur, entera, en el hueco que queda entre el
# buscador y los botones cuando la pantalla es ancha.
_FRANJA = [(430, 5), (488, 27), (549, 4), (612, 28), (672, 5), (733, 27), (868, 27), (927, 5),
           (990, 28), (1052, 4), (1112, 27), (1172, 5)]  # fmt: skip
_CRUZ_CHICA = [(806, 4), (807, 28), (796, 15), (818, 14)]

_AZUL_NOCHE_FIRMA = (
    '<path class="ta-figura" d="'
    + _rayas([[_CRUZ_CHICA[0], _CRUZ_CHICA[1]], [_CRUZ_CHICA[2], _CRUZ_CHICA[3]]])
    + '"/>'
    f'<path class="ta-estrella" d="{_puntos(_CRUZ_CHICA + _FRANJA[::2])}"/>'
    f'<path class="ta-estrella ta-despues" d="{_puntos(_FRANJA[1::2])}"/>'
    '<path class="ta-fugaz" d="M0 0l15-4"/>'
)

_AZUL_NOCHE_CSS = """
.ta-figura{stroke-width:.6;opacity:.55}
.ta-estrella{stroke-width:3;animation:ta-titilar calc(6s*var(--ta-paso)) ease-in-out infinite}
.ta-brillante{stroke-width:5}
.ta-firma .ta-estrella{stroke-width:2}
.ta-despues{animation-delay:-2s}
.ta-al-final{animation-delay:-4s}
.ta-fugaz{stroke-width:1.2;opacity:0;animation:ta-fugaz calc(18s*var(--ta-paso)) linear infinite}
.ta-ambiente .ta-fugaz{--ta-de:640px,40px;--ta-a:480px,105px}
.ta-firma .ta-fugaz{--ta-de:980px,3px;--ta-a:920px,19px;stroke-width:.8;animation-delay:-9s}
@keyframes ta-titilar{50%{opacity:.35}}
@keyframes ta-fugaz{0%{opacity:0;transform:translate(var(--ta-de))}1.5%{opacity:1}7%,to{opacity:0;transform:translate(var(--ta-a))}}
"""


def _anillos(anillos: list[tuple[int, int, int]]) -> str:
    """Unos anillos (x, y, radio) en un solo trazo: dos medias vueltas cada uno."""
    trazo, x0, y0 = "", 0, 0
    for n, (x, y, r) in enumerate(anillos):
        inicio = (x - r, y)
        trazo += (f"M{inicio[0]} {y}" if n == 0 else f"m{inicio[0] - x0} {y - y0}") + (
            f"a{r} {r} 0 1 0 {2 * r} 0a{r} {r} 0 1 0-{2 * r} 0"
        )
        x0, y0 = inicio
    return trazo.replace(" -", "-")


def _rayos(rayos: list[tuple[int, int, int]]) -> str:
    """Unas rayas verticales (x, arriba, largo) en un solo trazo."""
    trazo, x0, y0 = "", 0, 0
    for n, (x, y, largo) in enumerate(rayos):
        trazo += (f"M{x} {y}" if n == 0 else f"m{x - x0} {y - y0}") + f"v{largo}"
        x0, y0 = x, y + largo
    return trazo.replace(" -", "-")


# OCÉANO. Un grabado en tinta de una ola que viaja hacia la izquierda y rompe donde
# termina el título de la pantalla: la espalda sube desde la derecha, la cresta se
# vuelca y se enrosca, y adelante queda el agua quieta con dos rayas de espuma. Las
# rayas de adentro le dan el volumen, como en un grabado. Bajo la superficie suben
# burbujas, en tres tandas.
_OCEANO_AGUA = (
    "M790 118C740 114 680 98 632 72C612 60 588 50 562 52"
    "M776 128C730 124 676 110 634 88M760 138C716 134 668 122 630 104"
    "M512 112C490 116 466 118 440 118"
)
#: La cresta y las garras de espuma: es lo que se vuelca.
_OCEANO_LABIO = (
    "M562 52C538 54 520 66 518 84C516 98 530 106 540 98C548 90 542 80 534 84"
    "M566 50c-2-9-10-12-16-8M548 54c-3-7-10-8-14-3M532 62c-4-6-11-5-13 1"
)
_OCEANO_AMBIENTE = (
    f'<path class="ta-agua" d="{_OCEANO_AGUA}"/>'
    f'<path class="ta-labio" d="{_OCEANO_LABIO}"/>'
    f'<path class="ta-burbuja" d="{_anillos([(642, 150, 3), (750, 146, 3)])}"/>'
    f'<path class="ta-burbuja ta-burbuja-media" d="{_anillos([(704, 160, 2), (772, 156, 2)])}"/>'
    f'<path class="ta-burbuja ta-burbuja-honda" d="{_anillos([(612, 158, 2), (690, 146, 3)])}"/>'
)  # fmt: skip

# En la barra: dos hileras de crestas chicas en el borde de abajo, que se mecen a
# destiempo, y arriba suben burbujas.
_CRESTAS = "q15-7 30 0" + " 15-7 30 0" * 7
_OCEANO_FIRMA = (
    f'<path class="ta-crestas" d="M444 28{_CRESTAS}"/>'
    f'<path class="ta-crestas ta-crestas-otras" d="M916 28{_CRESTAS}"/>'
    f'<path class="ta-burbuja" d="{_puntos([(476, 12), (612, 9), (906, 11), (1046, 8), (1150, 12)])}"/>'
)  # fmt: skip

_OCEANO_CSS = """
.ta-agua{stroke-width:1.1;opacity:.7}
.ta-labio{stroke-width:1.3;transform-origin:600px 60px;animation:ta-rizo calc(9s*var(--ta-paso)) ease-in-out infinite}
.ta-burbuja{stroke-width:.9;--ta-sube:-46px;animation:ta-burbujear calc(7s*var(--ta-paso)) ease-in infinite}
.ta-burbuja-media{animation-delay:-2.3s}
.ta-burbuja-honda{animation-delay:-4.6s}
.ta-firma .ta-burbuja{stroke-width:2.4;--ta-sube:-7px}
.ta-crestas{stroke-width:1.1;animation:ta-mecer calc(5s*var(--ta-paso)) ease-in-out infinite}
.ta-crestas-otras{animation-delay:-2.5s}
@keyframes ta-rizo{50%{transform:rotate(-5deg)}}
@keyframes ta-burbujear{0%{opacity:0;transform:none}20%{opacity:1}to{opacity:0;transform:translateY(var(--ta-sube))}}
@keyframes ta-mecer{50%{transform:translateY(1.5px)}}
"""

# ÍNDIGO. Una aurora vista de lejos: tres cortinas de rayos verticales que cuelgan de
# curvas distintas. La del frente es la más ancha y la más clara; la de arriba, rala;
# la de abajo, corta y a la derecha. Cada una se ondula y se estira a su ritmo, desde
# su borde de arriba, como una tela colgada. Cada rayo es entero arriba y se va rompiendo
# hacia abajo (`stroke-dasharray`, quieto): así la luz se desvanece sin un degradado.
_CORTINA = [(444, 74, 34), (462, 70, 40), (480, 66, 46), (498, 64, 42), (516, 66, 36),
            (534, 70, 30), (552, 72, 34), (570, 70, 42), (588, 64, 48), (606, 58, 44),
            (624, 56, 38), (642, 58, 32), (660, 62, 36), (678, 64, 44), (696, 62, 50),
            (714, 58, 42), (732, 56, 36), (750, 58, 30), (768, 62, 26)]  # fmt: skip
_CORTINA_ALTA = [(470, 48, 28), (500, 44, 32), (530, 42, 26), (560, 44, 30), (590, 40, 34),
                 (620, 36, 28), (650, 34, 24), (680, 36, 30), (710, 34, 34), (740, 30, 26),
                 (770, 32, 22)]  # fmt: skip
_CORTINA_BAJA = [(600, 110, 18), (626, 106, 22), (652, 104, 26), (678, 106, 20), (704, 110, 24),
                 (730, 108, 18), (756, 104, 22)]  # fmt: skip
_INDIGO_AMBIENTE = (
    f'<path class="ta-cortina ta-cortina-alta" d="{_rayos(_CORTINA_ALTA)}"/>'
    f'<path class="ta-cortina" d="{_rayos(_CORTINA)}"/>'
    f'<path class="ta-cortina ta-cortina-baja" d="{_rayos(_CORTINA_BAJA)}"/>'
)

# En la barra la aurora asoma por el borde de arriba: rayos cortos que brillan y se
# apagan, en dos grupos que no van a la par.
_VELO = [(444, 2, 9), (462, 2, 12), (480, 2, 8), (498, 2, 13), (516, 2, 10), (534, 2, 7),
         (552, 2, 11), (570, 2, 9), (588, 2, 13), (606, 2, 8), (624, 2, 11), (642, 2, 9),
         (660, 2, 12), (678, 2, 8)]  # fmt: skip
_INDIGO_FIRMA = (
    f'<path class="ta-velo" d="{_rayos(_VELO)}"/>'
    f'<path class="ta-velo ta-velo-otro" d="{_rayos([(x + 476, y, l) for x, y, l in _VELO])}"/>'
)

_INDIGO_CSS = """
.ta-cortina{stroke-width:3.2;opacity:.55;stroke-dasharray:16 2 9 3 5 4 3 5 1 60;transform-origin:600px 64px;animation:ta-aurora calc(11s*var(--ta-paso)) ease-in-out infinite}
.ta-cortina-alta{stroke-width:2.4;opacity:.35;transform-origin:620px 38px;animation-duration:calc(13s*var(--ta-paso));animation-delay:-4s}
.ta-cortina-baja{stroke-width:2;opacity:.3;transform-origin:680px 106px;animation-duration:calc(17s*var(--ta-paso));animation-delay:-9s}
.ta-velo{stroke-width:1.6;opacity:.6;animation:ta-velar calc(8s*var(--ta-paso)) ease-in-out infinite}
.ta-velo-otro{animation-delay:-4s}
@keyframes ta-aurora{50%{transform:skewX(-7deg) scaleY(1.2)}}
@keyframes ta-velar{50%{opacity:.15}}
"""

# GRAFITO. Papel milimetrado: una rejilla de 20 en 20 se traza sola, primero las
# horizontales de izquierda a derecha y luego las verticales de arriba abajo. Cuando
# está entera, la punta del lápiz la recorre a escuadra (por abajo, y sube) y la
# rejilla se borra para volver a empezar.
_HORIZONTALES = "M440 46h340" + "m-340 20h340" * 5
_VERTICALES = "M440 46v100" + "m20-100v100" * 17
_GRAFITO_AMBIENTE = (
    f'<path class="ta-horizontales" d="{_HORIZONTALES}"/>'
    f'<path class="ta-verticales" d="{_VERTICALES}"/>'
    '<path class="ta-punta" d="M0 0h0"/>'
)

# En la barra, una regla de dibujo: rayas largas y cortas alternadas en el borde de
# abajo, a los dos lados, y en el centro una escuadra. La punta corre por la regla.
_MARCAS = "v-8" + "m42 8v-4m42 4v-8" * 3
_GRAFITO_FIRMA = (
    f'<path class="ta-regla" d="M444 28h256M444 28{_MARCAS}M900 28h256M900 28{_MARCAS}'
    'M790 28h40l-40-22z"/>'
    '<path class="ta-punta" d="M0 0h0"/>'
)

_GRAFITO_CSS = """
.ta-horizontales,.ta-verticales{stroke-width:.5;transform-origin:440px 46px;animation:ta-trazar-horizontales calc(14s*var(--ta-paso)) ease-out infinite}
.ta-verticales{animation-name:ta-trazar-verticales}
.ta-regla{stroke-width:.8}
.ta-punta{stroke-width:4;opacity:0;--ta-1:440px,146px;--ta-2:600px,146px;--ta-3:600px,66px;animation:ta-recorrer calc(14s*var(--ta-paso)) linear infinite}
.ta-firma .ta-punta{stroke-width:2.4;--ta-1:452px,24px;--ta-2:572px,24px;--ta-3:690px,24px}
@keyframes ta-trazar-horizontales{0%{transform:scaleX(0)}20%{transform:none}85%{opacity:1}to{opacity:0}}
@keyframes ta-trazar-verticales{0%,20%{transform:scaleY(0)}40%{transform:none}85%{opacity:1}to{opacity:0}}
@keyframes ta-recorrer{0%,40%{opacity:0;transform:translate(var(--ta-1))}44%{opacity:1}60%{transform:translate(var(--ta-2))}78%{opacity:1;transform:translate(var(--ta-3))}82%,to{opacity:0;transform:translate(var(--ta-3))}}
"""

ANIMADOS: dict[str, Animado] = {
    "azul-noche": Animado(
        brief=(
            "Tinta sobre carta del cielo: las estrellas titilan despacio y una fugaz cruza "
            "cada 18 segundos; puntos unidos por líneas rectas y finas."
        ),
        firma_nombre="La Cruz del Sur en una franja de estrellas",
        ambiente=_AZUL_NOCHE_AMBIENTE,
        firma=_AZUL_NOCHE_FIRMA,
        css=_AZUL_NOCHE_CSS,
        micro=".btn-primary:not(:disabled):active{transform:translateY(1px)}",
        se_mueve=(
            "las estrellas titilan en tres tandas, a destiempo, y cruza una estrella fugaz",
            "las estrellas de la franja titilan en dos tandas y la cruza una fugaz pequeña",
            "el botón principal se hunde un punto al oprimirlo",
        ),
    ),
    "oceano": Animado(
        brief=(
            "Grabado en tinta de una ola: la cresta se riza y rompe despacio y suben "
            "burbujas; curvas de pluma y anillos."
        ),
        firma_nombre="Dos hileras de crestas, como el borde de un grabado",
        ambiente=_OCEANO_AMBIENTE,
        firma=_OCEANO_FIRMA,
        css=_OCEANO_CSS,
        micro=".stat-card:hover{transform:translateY(-1px)}",
        se_mueve=(
            "la cresta de la ola se riza y rompe, y suben burbujas en tres tandas",
            "las dos hileras de crestas se mecen a destiempo y suben burbujas",
            "la tarjeta del tablero sube un punto al pasar el ratón",
        ),
    ),
    "indigo": Animado(
        brief=(
            "Seda de luz polar: tres cortinas de aurora se ondulan y se estiran a destiempo; "
            "rayos verticales colgados de curvas."
        ),
        firma_nombre="La aurora asomada en el borde de la barra",
        ambiente=_INDIGO_AMBIENTE,
        firma=_INDIGO_FIRMA,
        css=_INDIGO_CSS,
        micro=".sn-item:hover{transform:translateX(2px)}",
        se_mueve=(
            "tres cortinas de aurora se ondulan y se estiran, cada una a su ritmo",
            "los rayos de la aurora del borde brillan y se apagan, en dos grupos",
            "el renglón del menú se corre un punto al pasar el ratón",
        ),
    ),
    "grafito": Animado(
        brief=(
            "Grafito sobre papel milimetrado: la rejilla se traza y la punta del lápiz la "
            "recorre; rectas a escuadra."
        ),
        firma_nombre="Una regla de dibujo con su escuadra",
        ambiente=_GRAFITO_AMBIENTE,
        firma=_GRAFITO_FIRMA,
        css=_GRAFITO_CSS,
        micro=".v2-pestana:hover{transform:translateY(-1px)}",
        se_mueve=(
            "la rejilla se traza, primero las horizontales y luego las verticales, y la "
            "punta del lápiz la recorre",
            "la punta del lápiz corre por la regla",
            "la pestaña sube un punto al pasar el ratón",
        ),
    ),
}

#: Los que faltan, en el orden del plan: F12 y F13.
POR_HACER = (
    "turquesa", "pino", "cielo", "cobalto", "lavanda", "uva",
    "orquidea", "rosa", "cafe", "arena", "pizarra", "acero",
)  # fmt: skip


# ── Los archivos ────────────────────────────────────────────────────────────

CABECERA_CSS = """/* TEMAS ANIMADOS — NO SE EDITA A MANO: lo arma tools/temas_animados.py (ahí está explicado).
   El movimiento de los temas de color: el ambiente, la firma y la micro. */
.ta-ambiente,.ta-firma{pointer-events:none;-webkit-user-select:none;user-select:none;overflow:hidden}
.ta-ambiente{position:fixed;inset:0;z-index:-1;color:var(--ta-vivo,transparent)}
.ta-con-firma{isolation:isolate}
.ta-firma{position:absolute;inset:0;z-index:-1;color:var(--ta-firma,transparent)}
.ta-ambiente svg,.ta-firma svg{display:block;width:100%;height:100%}
.ta-ambiente path,.ta-firma path{fill:none;stroke:currentColor;stroke-linecap:round}
html[data-skin] .ta-firma,html.embebida .ta-firma{display:none}
html:has(#p-analizar.active) .ta-ambiente{display:none}
html{--ta-paso:1}
html[data-movimiento=suave]{--ta-paso:2}
html[data-movimiento=quieto] .ta-ambiente *,html[data-movimiento=quieto] .ta-firma *,html[data-movimiento=suave] .ta-firma *{animation:none!important}
html[data-ta-en-pausa] .ta-ambiente *,html[data-ta-en-pausa] .ta-firma *{animation-play-state:paused!important}
@media (prefers-reduced-motion:reduce){.ta-ambiente *,.ta-firma *{animation:none!important}}
@media print{.ta-ambiente,.ta-firma{display:none!important}}
.ta-control{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:12px}
.ta-control b{font-size:.82rem}
.ta-modo{font:inherit;font-size:.8rem;padding:6px 12px;cursor:pointer;color:var(--text,#131b2e);background:var(--bg-card,#fff);border:1px solid var(--border,#e4e6f2);border-radius:8px}
.ta-modo:hover{border-color:var(--border-focus,#1d4ed8)}
.ta-modo[aria-pressed=true]{outline:2px solid var(--border-focus,#1d4ed8);outline-offset:1px;font-weight:700}
.ta-ayuda{flex-basis:100%;margin:0;font-size:.78rem;color:var(--text2,#444651)}
"""

# Lo que dice esa hoja, regla por regla (aquí, y no en el archivo, que tiene tope de peso):
# - las capas no reciben clics ni se seleccionan, y lo que se salga de ellas no se ve;
# - el ambiente va fijo y detrás de todo (`z-index: -1`): el fondo del cuerpo queda
#   debajo y el contenido encima. La firma va igual, dentro de la cabecera;
# - con un disfraz de temporada puesto, la cabecera es del disfraz: la firma no sale.
#   Tampoco dentro de la página de siempre cuando se abre en la nueva, que ahí no trae
#   cabecera propia;
# - EL PAPEL NO SE DISFRAZA: el escrito (`#p-analizar .result-area`) y los conceptos de
#   la factura (`#f-factura-conceptos`) son transparentes y dejan ver el fondo del cuerpo.
#   Para no tocarles ni un color, en la pantalla «Analizar» de la página de siempre
#   (`#p-analizar.active`) el ambiente no se pone. Eso se dice con `:has()`; en un
#   navegador viejo que no lo entienda, el JavaScript no pone el ambiente en esa página;
# - quieto: ninguna animación. Suave: solo el ambiente, al doble de lento (`--ta-paso`).
#   Festivo: todo;
# - con la pestaña escondida las animaciones quedan en pausa;
# - con «menos movimiento» del sistema, nada se mueve; y al imprimir no sale ninguna capa.
#   Las micros van al final, todas dentro de `@media (prefers-reduced-motion:
#   no-preference)`: con «menos movimiento» ni siquiera existen.


def _css_del_tema(tema_id: str, animado: Animado, t: dict) -> str:
    raiz = f'html[data-tema="{tema_id}"]'
    return (
        f"/* {tema_id} */\n"
        f"{raiz}{{--ta-vivo:{t['claro']['vivo']};--ta-firma:{t['claro']['firma']}}}\n"
        f"{raiz} body.dark{{--ta-vivo:{t['oscuro']['vivo']};--ta-firma:{t['oscuro']['firma']}}}"
        + animado.css.replace("TEMA", raiz).rstrip()
    )


def armar_css(temas: list[dict] | None = None) -> str:
    por_id = {t["id"]: t for t in (temas or tc.todos())}
    partes = [CABECERA_CSS]
    for tema_id, animado in ANIMADOS.items():
        partes.append(_css_del_tema(tema_id, animado, tonos(por_id[tema_id])))
    partes.append(
        "/* micro */\n@media (prefers-reduced-motion:no-preference){"
        + "".join(
            f'html[data-tema="{tema_id}"][data-movimiento=festivo] {animado.micro}'
            for tema_id, animado in ANIMADOS.items()
        )
        + "}"
    )
    return "\n".join(partes) + "\n"


PLANTILLA_JS = """/* TEMAS ANIMADOS — NO SE EDITA A MANO: lo arma tools/temas_animados.py (ahí está explicado).
   Engancha las capas del tema de color puesto y el control de «Mi cuenta». Aquí no se
   mueve nada: el movimiento es CSS (static/temas-animados.css). */
(function () {
  'use strict';
  var CLAVE = '__CLAVE__';
  var MODOS = __MODOS__;
  var DE_ENTRADA = '__ENTRADA__';
  var AYUDA = __AYUDA__;
  var TEMAS = __TEMAS__;
  var raiz = document.documentElement;

  function modo() {
    var guardado = '';
    try { guardado = localStorage.getItem(CLAVE) || ''; } catch (e) {}
    return MODOS.indexOf(guardado) >= 0 ? guardado : DE_ENTRADA;
  }
  function capa(clase, lienzo, dibujo) {
    var caja = document.createElement('div');
    caja.className = clase;
    caja.setAttribute('aria-hidden', 'true');
    caja.innerHTML = '<svg viewBox="0 0 ' + lienzo + '" preserveAspectRatio="xMidYMid slice" focusable="false">' + dibujo + '</svg>';
    return caja;
  }
  function vestir() {
    var viejas = document.querySelectorAll('.ta-ambiente, .ta-firma');
    for (var i = 0; i < viejas.length; i++) viejas[i].parentNode.removeChild(viejas[i]);
    var tema = TEMAS[raiz.getAttribute('data-tema') || ''];
    if (!tema || !document.body) return;
    // El papel no se disfraza: donde está «Analizar», el ambiente se quita con :has() (CSS).
    // Si el navegador no lo entiende, en esa página no se pone.
    var conPapel = document.getElementById('p-analizar');
    var entiende = window.CSS && CSS.supports && CSS.supports('selector(:has(a))');
    if (!conPapel || entiende) {
      document.body.insertBefore(capa('ta-ambiente', '__LIENZO_AMBIENTE__', tema.ambiente), document.body.firstChild);
    }
    var cabecera = document.querySelector('#app > header');
    if (cabecera) {
      cabecera.classList.add('ta-con-firma');
      cabecera.appendChild(capa('ta-firma', '__LIENZO_FIRMA__', tema.firma));
    }
  }
  function pintarControl() {
    var temas = document.getElementById('selector-tema-color');
    if (!temas) return;
    var caja = document.getElementById('selector-movimiento');
    if (!caja) {
      caja = document.createElement('div');
      caja.id = 'selector-movimiento';
      caja.className = 'ta-control';
      caja.setAttribute('role', 'group');
      caja.setAttribute('aria-label', 'Movimiento del tema');
      temas.parentNode.insertBefore(caja, temas.nextSibling);
    }
    var actual = modo();
    var html = '<b>Movimiento del tema</b>';
    MODOS.forEach(function (m) {
      html += '<button type="button" class="ta-modo" data-modo="' + m + '" aria-pressed="' + (m === actual) + '">' +
        m.charAt(0).toUpperCase() + m.slice(1) + '</button>';
    });
    caja.innerHTML = html + '<p class="ta-ayuda">' + AYUDA + '</p>';
  }
  function poner(m) {
    var valido = MODOS.indexOf(m) >= 0 ? m : DE_ENTRADA;
    try { localStorage.setItem(CLAVE, valido); } catch (e) {}
    raiz.setAttribute('data-movimiento', valido);
    pintarControl();
  }
  function pausar() {
    if (document.hidden) raiz.setAttribute('data-ta-en-pausa', '');
    else raiz.removeAttribute('data-ta-en-pausa');
  }

  raiz.setAttribute('data-movimiento', modo());
  function arrancar() { vestir(); pintarControl(); pausar(); }
  if (document.body) arrancar();
  else document.addEventListener('DOMContentLoaded', arrancar);
  window.addEventListener('tema-color', vestir);
  window.addEventListener('storage', function (e) {
    if (e.key === CLAVE) { raiz.setAttribute('data-movimiento', modo()); pintarControl(); }
  });
  document.addEventListener('visibilitychange', pausar);
  document.addEventListener('click', function (e) {
    var boton = e.target && e.target.closest ? e.target.closest('.ta-modo') : null;
    if (boton) poner(boton.getAttribute('data-modo'));
  });
  window.TemasAnimados = { modos: MODOS, actual: modo, poner: poner, temas: Object.keys(TEMAS) };
})();
"""

AYUDA = (
    "Quieto: el tema se ve y nada se mueve. Suave: se mueve solo el fondo, despacio. "
    "Festivo: se mueve todo. Quieto no es la pausa: la pausa detiene el movimiento un "
    "rato, y Quieto lo deja así."
)


def _sin_escapar(dibujo: str) -> str:
    """El dibujo con comillas simples: dentro del JavaScript no hay que escaparlas."""
    return dibujo.replace('"', "'")


def armar_js() -> str:
    temas = {
        tid: {"ambiente": _sin_escapar(a.ambiente), "firma": _sin_escapar(a.firma)}
        for tid, a in ANIMADOS.items()
    }
    # Sin las sangrías: el archivo tiene tope de peso, y el programa queda aquí, legible.
    plantilla = "\n".join(renglon.strip() for renglon in PLANTILLA_JS.splitlines())
    return (
        plantilla.replace("__CLAVE__", CLAVE)
        .replace("__MODOS__", json.dumps(list(MODOS)))
        .replace("__ENTRADA__", MODO_DE_ENTRADA)
        .replace("__LIENZO_AMBIENTE__", LIENZO_AMBIENTE)
        .replace("__LIENZO_FIRMA__", LIENZO_FIRMA)
        .replace("__AYUDA__", json.dumps(AYUDA, ensure_ascii=False))
        .replace("__TEMAS__", json.dumps(temas, ensure_ascii=False, separators=(",", ":")))
    )


def peso_de(tema_id: str) -> int:
    """Lo que ocupa un tema entre los dos archivos, en letras de UTF-8."""
    animado = ANIMADOS[tema_id]
    tema = next(t for t in tc.todos() if t["id"] == tema_id)
    css = _css_del_tema(tema_id, animado, tonos(tema))
    return len((css + animado.ambiente + animado.firma).encode("utf-8"))


def queda_por_tema() -> int:
    """Lo que le queda a cada tema que falta, repartiendo parejo lo que sobra del tope."""
    usado = len(armar_css().encode("utf-8")) + len(armar_js().encode("utf-8"))
    return (PESO_MAXIMO - usado) // max(len(POR_HACER), 1)


def ficha(tema_id: str) -> str:
    """La ficha del tema, con sus medidas, para la bitácora y para el PR."""
    animado = ANIMADOS[tema_id]
    tema = next(t for t in tc.todos() if t["id"] == tema_id)
    t = tonos(tema)
    renglones = [
        f"{tema['nombre']} ({tema_id}) — {animado.brief}",
        f"  firma: {animado.firma_nombre}",
    ]
    for capa_, que in zip(("ambiente", "firma", "micro"), animado.se_mueve, strict=True):
        renglones.append(f"  {capa_}: {que}")
    for modo_ in ("claro", "oscuro"):
        for capa_, tono_, fondo_ in (("ambiente", "vivo", "fondo"), ("firma", "firma", "cabecera")):
            tono, fondo = t[modo_][tono_], t[modo_][fondo_]
            letras = t["letras"][("pagina_" if capa_ == "ambiente" else "cabecera_") + modo_]
            peor = min(letras, key=lambda par: tc.contraste(par[0], tono) - par[1])
            renglones.append(
                f"  {modo_}, {capa_}: {tono} sobre {fondo} (se distingue {distancia(tono, fondo):.0f}); "
                f"la letra más justa, {peor[0]}, da {tc.contraste(peor[0], tono):.2f} a 1 "
                f"(pide {peor[1]:g})"
            )
    renglones.append(f"  peso: {peso_de(tema_id)}")
    return "\n".join(renglones)


def main() -> int:
    css, js = armar_css(), armar_js()
    CSS.write_text(css, encoding="utf-8")
    JS.write_text(js, encoding="utf-8")
    total = len(css.encode("utf-8")) + len(js.encode("utf-8"))
    print(
        f"{len(ANIMADOS)} de {len(tc.TEMAS)} temas → {CSS.relative_to(RAIZ)} y {JS.relative_to(RAIZ)}"
    )
    print(
        f"Pesan {total} de {PESO_MAXIMO}. Queda para cada uno de los que faltan: {queda_por_tema()}."
    )
    for tema_id in ANIMADOS:
        print(ficha(tema_id))
    return 0 if total <= PESO_MAXIMO and queda_por_tema() >= PISO_POR_TEMA else 1


if __name__ == "__main__":
    raise SystemExit(main())
