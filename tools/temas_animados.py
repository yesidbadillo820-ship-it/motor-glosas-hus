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
#
# P-292, Yesid, 07-12-2026: «sí, aplica la propuesta de P-292». El fondo que se mueve no
# cuenta la letra del color del tema (`--st-azul`, `--st-azul-boton`): esa letra va en las
# pestañas y en los botones, cada uno en su caja, y el dibujo va debajo. Antes de aplicarlo
# se miró en el navegador, pantalla por pantalla, qué rótulo de ese color quedaba sobre el
# fondo: dos (las pestañas de la Bandeja y el mes de «Resumen del mes»), y desde ese día
# llevan el fondo de la página como fondo propio. La prueba del navegador vigila que
# ningún texto de ese color vuelva a quedar sobre el fondo que se mueve. En la cabecera sí
# se cuenta: ahí la marca y el rol van encima de la firma.
# Lo que sí se sigue contando, a 3 a 1, es el borde del foco y de lo escogido
# (`--st-azul-vivo`), que se dibuja por fuera de su caja, encima del fondo. Lo propuso
# Claude al aplicarla: no cambia ningún tono (medido en los 16 temas, en claro y en oscuro).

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
#: Desde P-292 (07-12-2026) quedan dos, en oscuro: lo que manda ahí es la letra tenue del
#: modo oscuro, que no es el color del tema. En claro ya no queda ninguna.
TENUES: dict[tuple[str, str, str], str] = {
    ("pizarra", "oscuro", "ambiente"): (
        "un gris más claro haría bajar de 4,5 a 1 la letra tenue del modo oscuro"
    ),
    ("acero", "oscuro", "ambiente"): (
        "un gris más claro haría bajar de 4,5 a 1 la letra tenue del modo oscuro"
    ),
}
#: Lo menos que se distingue una capa tenue: por debajo, ya no es tenue, es una capa que
#: no se ve. (Del 04 al 07-12, con la regla estricta, fue 3: Café, Arena y Acero no pasaban
#: de 4 en claro.)
TENUE_MINIMO = 5.0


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
    # Sin la letra del color del tema, y con el borde del foco (P-292): ver arriba, en «Las
    # letras que quedan encima».
    sobre_la_pagina_c = [
        (c["--st-tinta"], TITULOS),
        (c["--st-tinta-2"], LETRA),
        (TENUE_CLARO, LETRA),
        (c["--st-azul-vivo"], NO_ES_LETRA),
    ]
    sobre_la_pagina_o = [
        (TEXTO_OSCURO, TITULOS),
        (TEXTO2_OSCURO, LETRA),
        *((tenue, LETRA) for tenue in TENUES_OSCURO),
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


def _elipse(x: int, y: int, rx: int, ry: int) -> str:
    """Una elipse (centro y radios) en un solo trazo: dos medias vueltas."""
    return f"M{x - rx} {y}a{rx} {ry} 0 1 0 {2 * rx} 0a{rx} {ry} 0 1 0-{2 * rx} 0"


def _poligono(puntos: list[tuple[int, int]]) -> str:
    """Una figura cerrada que une los puntos, con el trazo más corto: `h` y `v` cuando la
    raya es derecha, y `l` cuando va en diagonal."""
    (x0, y0), trazo = puntos[0], f"M{puntos[0][0]} {puntos[0][1]}"
    for x, y in puntos[1:]:
        dx, dy = x - x0, y - y0
        trazo += f"h{dx}" if dy == 0 else f"v{dy}" if dx == 0 else f"l{dx} {dy}"
        x0, y0 = x, y
    return (trazo + "z").replace(" -", "-")


# TURQUESA. Agua de cenote vista desde arriba y un poco de lado: cae una gota y abre
# tres anillos que se ensanchan y se borran, uno detrás del otro, como pasa de verdad
# (cada uno sale medio segundo después del anterior). Son elipses y no círculos, porque
# el agua se ve en perspectiva. En «Quieto» quedan los tres, uno dentro del otro.
_ANILLO_DEL_CENOTE = _elipse(640, 100, 120, 40)
_TURQUESA_AMBIENTE = (
    f'<path class="ta-onda" d="{_ANILLO_DEL_CENOTE}"/>'
    f'<path class="ta-onda ta-onda-segunda" d="{_ANILLO_DEL_CENOTE}"/>'
    f'<path class="ta-onda ta-onda-tercera" d="{_ANILLO_DEL_CENOTE}"/>'
    '<path class="ta-gota" d="M640 91v7"/>'
)

# La cabecera tiene los botones y el buscador en el medio: lo que se ve de la firma es la
# franja de arriba y la de abajo. Aquí el borde de abajo es el agua: caen dos gotas, una a
# cada lado, y cada una abre su anillo, a destiempo. Donde cayó queda un punto quieto.
_TURQUESA_FIRMA = (
    f'<path class="ta-gota-quieta" d="{_puntos([(572, 28), (1004, 28)])}"/>'
    f'<path class="ta-onda" d="{_elipse(572, 28, 30, 3)}"/>'
    f'<path class="ta-onda ta-onda-lejana" d="{_elipse(1004, 28, 30, 3)}"/>'
)

_TURQUESA_CSS = """
.ta-onda{stroke-width:1.1;opacity:.5;transform-box:fill-box;transform-origin:center;animation:ta-ondear calc(8s*var(--ta-paso)) ease-out infinite}
.ta-onda-segunda{transform:scale(.62);animation-delay:calc(-7.5s*var(--ta-paso))}
.ta-onda-tercera{transform:scale(.28);animation-delay:calc(-7s*var(--ta-paso))}
.ta-onda-lejana{animation-delay:calc(-4s*var(--ta-paso))}
.ta-gota,.ta-gota-quieta{stroke-width:2.4}
.ta-gota{opacity:0;animation:ta-gotear calc(8s*var(--ta-paso)) ease-in infinite}
@keyframes ta-ondear{0%,9%{opacity:0;transform:scale(.04)}13%{opacity:1}to{opacity:0;transform:none}}
@keyframes ta-gotear{0%{transform:translateY(-60px)}9%{opacity:1;transform:none}10%,to{opacity:0}}
"""

# PINO. Un bosque en la loma, a plumilla: tres pinos de distinto alto, cada uno con tres
# pisos de ramas y su tronco; la bruma pasa por delante en dos bandas que se cruzan, y
# caen tres pares de agujas, girando, una detrás de otra. Los pinos no se mueven.
_FORMA_DEL_PINO = [(0, 0), (-6, 11), (-2, 11), (-10, 22), (-5, 22), (-15, 35), (15, 35),
                   (5, 22), (10, 22), (2, 11), (6, 11)]  # fmt: skip
#: El de la barra: dos pisos, para que quepa en la franja de abajo.
_FORMA_DEL_PINO_CHICO = [(0, 0), (-3, 5), (-1, 5), (-5, 10), (5, 10), (1, 5), (3, 5)]


def _pino(x: int, y: int, tamano: float = 1.0, forma: list | None = None) -> str:
    """Un pino desde la punta (x, y): sus ramas, cerradas, y el tronco."""
    forma = forma or _FORMA_DEL_PINO
    alto = max(b for _a, b in forma)
    ramas = _poligono([(x + round(a * tamano), y + round(b * tamano)) for a, b in forma])
    return ramas + f"m0 {round(alto * tamano)}v{max(3, round(alto * tamano / 5))}"


_PINO_AMBIENTE = (
    '<path class="ta-pinos" d="' + _pino(540, 82, 1.2) + _pino(598, 66, 1.5) + _pino(652, 90, 1.05) + '"/>'
    '<path class="ta-bruma" d="M440 112h330"/>'
    '<path class="ta-bruma ta-bruma-baja" d="M470 126h300"/>'
    '<path class="ta-aguja" d="M560 66l4 8m-4-8l-4 8"/>'
    '<path class="ta-aguja ta-aguja-media" d="M614 64l4 8m-4-8l-4 8"/>'
    '<path class="ta-aguja ta-aguja-tarde" d="M668 72l4 8m-4-8l-4 8"/>'
)  # fmt: skip

# En la barra, dos pinos chicos a cada lado, en el borde de abajo, y la bruma que pasa
# por encima.
_PINO_FIRMA = (
    '<path class="ta-pinos" d="'
    + "".join(_pino(x, y, 1, _FORMA_DEL_PINO_CHICO) for x, y in ((552, 19), (564, 21), (998, 21), (1010, 19)))
    + '"/>'
    '<path class="ta-bruma" d="M520 27h580"/>'
)  # fmt: skip

_PINO_CSS = """
.ta-bruma{stroke-width:5;stroke-dasharray:60 18 110 30 40 60;opacity:.12;animation:ta-brumar calc(18s*var(--ta-paso)) ease-in-out infinite alternate}
.ta-bruma-baja{animation-direction:alternate-reverse;animation-delay:-9s}
.ta-firma .ta-bruma{stroke-width:3}
.ta-aguja{stroke-width:.9;opacity:0;transform-box:fill-box;transform-origin:center;animation:ta-caer calc(15s*var(--ta-paso)) ease-in-out infinite}
.ta-aguja-media{animation-delay:-5s}
.ta-aguja-tarde{animation-delay:-10s}
@keyframes ta-brumar{0%{transform:translateX(-30px)}50%{opacity:.4}to{transform:translateX(30px)}}
@keyframes ta-caer{8%,85%{opacity:1}50%{transform:translate(9px,34px) rotate(160deg)}to{opacity:0;transform:translate(-5px,72px) rotate(340deg)}}
"""

# CIELO. Un día claro: el sol arriba a la derecha, con su halo de rayos (un anillo
# punteado) que respira y gira un poco; dos nubes de borde redondo derivan de un lado a
# otro, cada una a su paso. Las nubes van con arcos, como se dibujan a mano.
_CIELO_AMBIENTE = (
    f'<path class="ta-sol" d="{_elipse(712, 86, 13, 13)}"/>'
    f'<path class="ta-halo" d="{_elipse(712, 86, 24, 24)}"/>'
    '<path class="ta-nube" d="M468 96h86a12 12 0 0 0-8-21a18 18 0 0 0-32-9a14 14 0 0 0-26 8a15 15 0 0 0-20 22z"/>'
    '<path class="ta-nube ta-nube-lenta" d="M598 132h62a10 10 0 0 0-6-17a14 14 0 0 0-26-6a11 11 0 0 0-20 7a10 10 0 0 0-10 16z"/>'
)  # fmt: skip

# En la barra, el sol asoma por el borde de arriba con su halo, y dos nubecitas planas
# derivan por el borde de abajo.
_CIELO_FIRMA = (
    '<path class="ta-sol" d="M794 0a6 6 0 0 0 12 0"/>'
    f'<path class="ta-halo" d="{_elipse(800, 0, 11, 11)}"/>'
    '<path class="ta-nube" d="M600 31h30a4 4 0 0 0-4-6a6 6 0 0 0-11-2a5 5 0 0 0-9 2a4 4 0 0 0-6 6z"/>'
    '<path class="ta-nube ta-nube-lenta" d="M960 31h26a4 4 0 0 0-4-5a5 5 0 0 0-9-2a4 4 0 0 0-8 2a4 4 0 0 0-5 5z"/>'
)  # fmt: skip

_CIELO_CSS = """
.ta-halo{stroke-width:1.6;stroke-dasharray:2 5.5;transform-box:fill-box;transform-origin:center;animation:ta-respirar calc(7s*var(--ta-paso)) ease-in-out infinite}
.ta-firma .ta-halo{stroke-dasharray:1.5 3}
.ta-nube{stroke-width:1.1;animation:ta-derivar calc(28s*var(--ta-paso)) ease-in-out infinite alternate}
.ta-nube-lenta{animation-duration:calc(37s*var(--ta-paso));animation-delay:-11s}
@keyframes ta-respirar{50%{opacity:.35;transform:scale(1.15) rotate(20deg)}}
@keyframes ta-derivar{to{transform:translateX(36px)}}
"""

# COBALTO. Una tarjeta de circuito: el chip a la izquierda, con sus patas, y tres pistas
# que salen derecho, doblan a 45 grados y terminan en su anillo de soldadura. Se
# encienden en orden, una detrás de otra, como una señal que pasa; el chip no se mueve.
_COBALTO_AMBIENTE = (
    '<path class="ta-chip" d="M452 74h24v46h-24zM476 82h6m-6 10h6m-6 10h6m-6 10h6"/>'
    f'<path class="ta-pista" d="M482 82h36l14-14h86l10 10h46{_elipse(677, 78, 3, 3)}"/>'
    f'<path class="ta-pista ta-pista-media" d="M482 92h110l12 12h62{_elipse(669, 104, 3, 3)}"/>'
    f'<path class="ta-pista ta-pista-tarde" d="M482 102h24l22 22h120l8-8h24{_elipse(683, 116, 3, 3)}"/>'
)  # fmt: skip

# En la barra, una pista por la franja de arriba a la izquierda y otra por la de abajo a
# la derecha, con sus anillos: se encienden por turnos.
_COBALTO_FIRMA = (
    f'<path class="ta-pista" d="M520 3h44l4 4h64l4-4h36{_elipse(675, 3, 3, 3)}"/>'
    f'<path class="ta-pista ta-pista-media" d="M950 29h50l4-4h70l4 4h40{_elipse(1121, 29, 3, 3)}"/>'
)

_COBALTO_CSS = """
.ta-chip{stroke-width:1.1}
.ta-pista{stroke-width:1.4;opacity:.35;animation:ta-encender calc(6s*var(--ta-paso)) ease-in-out infinite}
.ta-pista-media{animation-delay:calc(-4s*var(--ta-paso))}
.ta-pista-tarde{animation-delay:calc(-2s*var(--ta-paso))}
@keyframes ta-encender{0%,45%,to{opacity:.35}12%,30%{opacity:1}}
"""

# LAVANDA. Un manojo de tres espigas de lavanda, a plumilla: el tallo curvo y los
# botones en la punta, uno a cada lado. Las espigas se mecen desde abajo, y tres pétalos
# sueltos flotan con el viento y giran, uno detrás de otro.
_BOTONES = [(686, 92), (691, 87), (686, 81), (692, 76), (688, 70),
            (707, 93), (713, 88), (709, 82), (715, 77), (713, 71),
            (666, 103), (661, 98), (665, 92), (660, 87), (662, 82)]  # fmt: skip
_PETALO = "q4-5 8 0q-4 5-8 0"
_LAVANDA_AMBIENTE = (
    '<path class="ta-espigas" d="M690 158q-6-46 2-92M700 158q2-50 18-86M682 158q-14-40-22-74"/>'
    f'<path class="ta-espigas ta-botones" d="{_puntos(_BOTONES)}"/>'
    f'<path class="ta-petalo" d="M612 60{_PETALO}"/>'
    f'<path class="ta-petalo ta-petalo-segundo" d="M640 104{_PETALO}"/>'
    f'<path class="ta-petalo ta-petalo-tercero" d="M588 86{_PETALO}"/>'
)  # fmt: skip

# En la barra, una espiga chica a cada lado, en el borde de abajo, y un pétalo que pasa.
_LAVANDA_FIRMA = (
    '<path class="ta-tallos" d="M566 32q-1-6 2-12M1004 32q-1-6 2-12"/>'
    f'<path class="ta-botones" d="{_puntos([(565, 24), (569, 22), (566, 20), (1003, 24), (1007, 22), (1004, 20)])}"/>'
    f'<path class="ta-petalo" d="M640 26{_PETALO}"/>'
)  # fmt: skip

_LAVANDA_CSS = """
.ta-espigas{transform-origin:690px 158px;animation:ta-ladear calc(9s*var(--ta-paso)) ease-in-out infinite}
.ta-botones{stroke-width:3}
.ta-firma .ta-botones{stroke-width:2.2}
.ta-petalo{stroke-width:.9;opacity:0;--ta-va:-70px,26px;transform-box:fill-box;transform-origin:center;animation:ta-flotar calc(12s*var(--ta-paso)) ease-in-out infinite}
.ta-firma .ta-petalo{--ta-va:-60px,2px}
.ta-petalo-segundo{animation-delay:-4s}
.ta-petalo-tercero{animation-delay:-8s}
@keyframes ta-ladear{50%{transform:rotate(2.5deg)}}
@keyframes ta-flotar{15%,85%{opacity:1}to{opacity:0;transform:translate(var(--ta-va)) rotate(1.5turn)}}
"""

# UVA. Un racimo de uvas en tinta, con su tallo, su hoja y un zarcillo: el brillo de los
# granos se enciende por turnos, como el de un líquido; debajo está el mosto, y en su
# borde revientan burbujas chicas, primero una y luego la otra.
_GRANOS = [(604, 96), (617, 96), (630, 96), (610, 107), (623, 107), (617, 118)]
_UVA_AMBIENTE = (
    '<path class="ta-racimo" d="'
    + _anillos([(x, y, 6) for x, y in _GRANOS])
    + 'M617 90q0-8 7-12q4-16 22-14q-2 16-22 14m8-4q8-6 13-1t-2 7M560 140q30-6 60 0t60 0"/>'
    '<path class="ta-brillo" d="M600 94a4 4 0 0 1 3-3M619 105a4 4 0 0 1 3-3"/>'
    '<path class="ta-brillo ta-brillo-otro" d="M626 94a4 4 0 0 1 3-3M606 105a4 4 0 0 1 3-3"/>'
    '<path class="ta-hervor" d="M594 137h0"/>'
    '<path class="ta-hervor ta-hervor-luego" d="M646 138h0"/>'
)  # fmt: skip

# En la barra, la parra corre por el borde de arriba, con un racimo chico de tres granos
# colgando a cada lado; el brillo de los granos se enciende y se apaga.
_UVA_FIRMA = (
    '<path class="ta-racimo" d="M520 2q25 5 50 0t50 0M960 2q25 5 50 0t50 0'
    + _anillos([(586, 7, 2), (591, 7, 2), (588, 11, 2), (1023, 7, 2), (1028, 7, 2), (1025, 11, 2)])
    + '"/>'
    '<path class="ta-brillo" d="M585 6h0M1022 6h0"/>'
)  # fmt: skip

_UVA_CSS = """
.ta-brillo{stroke-width:1.2;opacity:.2;animation:ta-brillar calc(5s*var(--ta-paso)) ease-in-out infinite}
.ta-brillo-otro{animation-delay:-2.5s}
.ta-hervor{stroke-width:2.4;opacity:0;transform-box:fill-box;transform-origin:center;animation:ta-reventar calc(6s*var(--ta-paso)) ease-out infinite}
.ta-hervor-luego{animation-delay:-3s}
@keyframes ta-brillar{50%{opacity:1}}
@keyframes ta-reventar{0%{transform:scale(.3)}30%{opacity:1;transform:none}45%,to{opacity:0;transform:scale(1.6)}}
"""


# ORQUÍDEA. Una orquídea a plumilla, de frente: tres sépalos, dos pétalos anchos y el
# labelo en el centro, cada pieza con su curva; el tallo baja con dos capullos. La flor
# respira: los sépalos se abren mientras los pétalos se recogen, y al revés, despacio.
_ORQUIDEA_AMBIENTE = (
    '<path class="ta-sepalos" d="M650 100q-9-20 0-34q9 14 0 34q-20 10-26 26q18 0 26-26q20 10 26 26q-18 0-26-26"/>'
    '<path class="ta-sepalos ta-petalos" d="M650 100q-30-16-40 0q10 16 40 0q30-16 40 0q-10 16-40 0q-6 10 0 16q6-6 0-16"/>'
    '<path class="ta-tallo" d="M651 116q8 22-4 44m2-28q8-2 12-10m-10 24q-9-1-12-9"/>'
    f'<path class="ta-capullos" d="{_puntos([(662, 121), (638, 136)])}"/>'
)  # fmt: skip


def _florcita(x: int, y: int) -> str:
    """Una florcita de cinco pétalos en (x, y): cinco rayas cortas que salen del centro."""
    return f"M{x} {y}v-3m0 3l3-1m-3 1l2 2m-2-2l-2 2m2-2l-3-1"


# En la barra, la vara florida de la orquídea por el borde de abajo, a cada lado, con sus
# florecitas abiertas, que respiran como la grande. (La primera versión iba arriba, con
# florecitas de puntos, y en la captura de las cabeceras seguidas se confundía con la parra
# de Uva: se rehízo.)
_ORQUIDEA_FIRMA = (
    '<path class="ta-tallo" d="M530 31q60-9 120-3M960 31q50-8 100-3"/>'
    f'<path class="ta-sepalos ta-florcitas" d="{_florcita(580, 25)}{_florcita(608, 24)}"/>'
    f'<path class="ta-sepalos ta-florcitas" d="{_florcita(1010, 25)}{_florcita(1036, 26)}"/>'
)  # fmt: skip

_ORQUIDEA_CSS = """
.ta-sepalos{transform-box:fill-box;transform-origin:center;animation:ta-alentar calc(8s*var(--ta-paso)) ease-in-out infinite}
.ta-petalos{animation-delay:calc(-4s*var(--ta-paso))}
.ta-florcitas{stroke-width:1.3}
.ta-capullos{stroke-width:4}
@keyframes ta-alentar{50%{opacity:.7;transform:scale(1.07)}}
"""

# ROSA. Una rosa a plumilla: la espiral del botón, envuelta por dos pétalos y la copa, y
# el tallo con su hoja. Late como un corazón, dos golpes y una pausa; a los lados brillan dos
# destellos, cada uno a su tiempo, y de vez en cuando se le cae un pétalo.
_ROSA_AMBIENTE = (
    '<path class="ta-rosa" d="M664 92c-2-3 3-6 6-3s0 9-6 9-9-6-6-11 12-6 15 0 1 14-9 16M656 86c-10 6-8 24 8 26M672 86c10 6 8 24-8 26M650 94c-4 14 4 26 14 26s18-12 14-26"/>'
    '<path class="ta-tallo-de-rosa" d="M664 120v30m0-10c-8 0-14-4-16-10 8 0 14 4 16 10"/>'
    '<path class="ta-destello" d="M624 80v8m-4-4h8"/>'
    '<path class="ta-destello ta-destello-luego" d="M708 120v8m-4-4h8"/>'
    '<path class="ta-petalo-de-rosa" d="M688 114q0-6 5-6t5 6q-5 3-10 0"/>'
)  # fmt: skip

# En la barra, una rosa chica en el borde de abajo, y dos destellos arriba.
_ROSA_FIRMA = (
    '<path class="ta-rosa" d="M580 26c-1-1 1-2 2-1s0 4-2 4-4-2-2-5 5-2 6 0 0 6-4 7M574 27c-2 6 2 9 6 9s8-3 6-9"/>'
    '<path class="ta-destello" d="M640 1v6m-3-3h6"/>'
    '<path class="ta-destello ta-destello-luego" d="M1060 1v6m-3-3h6"/>'
)  # fmt: skip

_ROSA_CSS = """
.ta-rosa,.ta-destello{transform-box:fill-box;transform-origin:center}
.ta-rosa{animation:ta-latir calc(4.8s*var(--ta-paso)) ease-in-out infinite}
.ta-destello{stroke-width:1.4;opacity:.2;animation:ta-destellar calc(6s*var(--ta-paso)) ease-in-out infinite}
.ta-destello-luego{animation-delay:-3s}
.ta-petalo-de-rosa{opacity:0;animation:ta-deshojar calc(14s*var(--ta-paso)) ease-in infinite}
@keyframes ta-latir{6%,18%{transform:scale(1.06)}12%{transform:scale(1.01)}24%{transform:none}}
@keyframes ta-destellar{50%{opacity:1;transform:rotate(45deg) scale(1.3)}}
@keyframes ta-deshojar{10%,80%{opacity:1}to{opacity:0;transform:translate(-14px,30px) rotate(120deg)}}
"""

# CAFÉ DE SANTANDER. Un tinto en su taza y su plato, a plumilla: suben tres hilos de
# vapor, uno detrás de otro, y por la mesa ruedan dos granos con su raya.
_GRANO = "m5-3q-3 3 0 6"
_CAFE_AMBIENTE = (
    '<path class="ta-taza" d="M612 106h52v12c0 12-11 20-26 20s-26-8-26-20zM664 110c10 0 10 14 0 14M596 142c20 6 64 6 84 0"/>'
    '<path class="ta-vapor" d="M626 100c-6-6 6-12 0-20"/>'
    '<path class="ta-vapor ta-vapor-luego" d="M638 98c-6-6 6-12 0-20"/>'
    '<path class="ta-vapor ta-vapor-tarde" d="M650 100c-6-6 6-12 0-20"/>'
    f'<path class="ta-grano" d="{_elipse(712, 140, 5, 4)}{_GRANO}"/>'
    f'<path class="ta-grano ta-grano-lento" d="{_elipse(734, 141, 5, 4)}{_GRANO}"/>'
)  # fmt: skip

# En la barra, un grano a cada lado por el borde de abajo, y dos hilos de vapor por arriba.
_CAFE_FIRMA = (
    f'<path class="ta-taza" d="{_elipse(566, 28, 4, 3)}m4-2q-2 2 0 4{_elipse(1010, 28, 4, 3)}m4-2q-2 2 0 4"/>'
    '<path class="ta-vapor" d="M640 8c-3-3 3-5 0-8"/>'
    '<path class="ta-vapor ta-vapor-luego" d="M1060 8c-3-3 3-5 0-8"/>'
)  # fmt: skip

_CAFE_CSS = """
.ta-vapor{opacity:0;animation:ta-humear calc(6s*var(--ta-paso)) ease-out infinite}
.ta-vapor-luego{animation-delay:-2s}
.ta-vapor-tarde{animation-delay:-4s}
.ta-grano{transform-box:fill-box;transform-origin:center;animation:ta-rodar calc(9s*var(--ta-paso)) ease-in-out infinite alternate}
.ta-grano-lento{animation-duration:calc(13s*var(--ta-paso))}
@keyframes ta-humear{0%{transform:translateY(8px)}30%{opacity:.8}to{opacity:0;transform:translateY(-12px)}}
@keyframes ta-rodar{to{transform:translateX(-30px) rotate(-1turn)}}
"""

# ARENA. Dunas a plumilla: tres crestas, una detrás de otra, que se corren despacio, cada
# una a su paso; el viento levanta arena de las crestas en dos ráfagas de puntos.
_ARENA_AMBIENTE = (
    '<path class="ta-duna" d="M450 140q60-34 130-14t130-8"/>'
    '<path class="ta-duna ta-duna-media" d="M490 118q50-26 110-10t110-6"/>'
    '<path class="ta-duna ta-duna-lejos" d="M540 96q40-18 90-6t80-4"/>'
    f'<path class="ta-ventisca" d="{_puntos([(586, 120), (596, 116), (608, 118), (620, 114), (632, 117)])}"/>'
    f'<path class="ta-ventisca ta-ventisca-luego" d="{_puntos([(636, 98), (646, 94), (656, 97), (668, 93)])}"/>'
)  # fmt: skip

# En la barra, una duna larga por el borde de abajo y arena que vuela por arriba.
_ARENA_FIRMA = (
    '<path class="ta-duna" d="M520 31q40-8 80-2t80 0 80-2 80 0 80-2 80 0 80-2"/>'
    f'<path class="ta-ventisca" d="{_puntos([(600, 4), (612, 2), (626, 5), (980, 3), (994, 5), (1006, 2)])}"/>'
)  # fmt: skip

_ARENA_CSS = """
.ta-duna{stroke-width:1.2;animation:ta-desplazar calc(20s*var(--ta-paso)) ease-in-out infinite alternate}
.ta-duna-media{animation-duration:calc(27s*var(--ta-paso))}
.ta-duna-lejos{animation-duration:calc(35s*var(--ta-paso))}
.ta-ventisca{stroke-width:1.8;opacity:0;animation:ta-soplar calc(5s*var(--ta-paso)) ease-out infinite}
.ta-ventisca-luego{animation-delay:-2.5s}
@keyframes ta-desplazar{to{transform:translateX(-14px)}}
@keyframes ta-soplar{20%{opacity:.9}to{opacity:0;transform:translate(34px,-6px)}}
"""

# PIZARRA. Un tablero de tiza: una mano que no se ve subraya, marca un chulo y encierra
# en un óvalo, una cosa detrás de otra, y después se borra. Del borde cae polvo de tiza.
_PIZARRA_AMBIENTE = (
    '<path class="ta-tiza" d="M560 126q60-6 130-2"/>'
    '<path class="ta-tiza ta-tiza-luego" d="M700 96l8 10 18-24"/>'
    f'<path class="ta-tiza ta-tiza-tarde" d="{_elipse(616, 100, 46, 16)}"/>'
    f'<path class="ta-polvo" d="{_puntos([(600, 136), (612, 140), (626, 137), (640, 141)])}"/>'
)  # fmt: skip

# En la barra, el borde del tablero por abajo, con su tiza, y el polvo que se levanta.
_PIZARRA_FIRMA = (
    '<path class="ta-borde" d="M520 30h250M840 30h260"/>'
    '<path class="ta-tiza-quieta" d="M600 27h14"/>'
    f'<path class="ta-polvo" d="{_puntos([(596, 24), (606, 21), (618, 23), (1000, 25), (1012, 22)])}"/>'
)  # fmt: skip

_PIZARRA_CSS = """
.ta-tiza{stroke-width:1.8;transform-box:fill-box;transform-origin:0 50%;animation:ta-escribir calc(12s*var(--ta-paso)) ease-out infinite}
.ta-tiza-luego{animation-delay:-10s}
.ta-tiza-tarde{animation-delay:-8s}
.ta-tiza-quieta{stroke-width:3}
.ta-polvo{stroke-width:1.6;opacity:0;animation:ta-empolvar calc(6s*var(--ta-paso)) ease-in infinite}
@keyframes ta-escribir{0%{transform:scaleX(0)}15%,80%{opacity:1;transform:none}95%,to{opacity:0}}
@keyframes ta-empolvar{20%{opacity:.8}to{opacity:0;transform:translateY(12px)}}
"""

# ACERO. Una lámina de acero cepillado: rayas finas de lado a lado, con un remache en
# cada esquina. Cada 12 segundos la cruza un brillo en diagonal, de izquierda a derecha,
# y se va.
_ACERO_AMBIENTE = (
    '<path class="ta-cepillado" d="M460 76h300m-290 14h290m-300 14h300m-290 14h280m-280 14h290"/>'
    f'<path class="ta-remaches" d="{_anillos([(452, 68, 3), (768, 68, 3), (452, 136, 3), (768, 136, 3)])}"/>'
    '<path class="ta-reflejo" d="M500 142l60-80m14 0l-60 80"/>'
    '<path class="ta-reflejo ta-reflejo-ancho" d="M507 142l60-80"/>'
)  # fmt: skip

# En la barra, el borde de la lámina: las rayas del cepillado y los remaches, por arriba y
# por abajo, y el mismo brillo que pasa. (Sin las rayas, los remaches solos se confundían
# con las estrellas de Azul noche en la captura de las cabeceras seguidas.)
_ACERO_FIRMA = (
    '<path class="ta-cepillado" d="M520 2h560M520 30h560"/>'
    f'<path class="ta-remaches" d="{_puntos([(540, 3), (700, 3), (900, 3), (1060, 3), (540, 29), (700, 29), (900, 29), (1060, 29)])}"/>'
    '<path class="ta-reflejo" d="M560 32l20-32m8 0l-20 32"/>'
)  # fmt: skip

_ACERO_CSS = """
.ta-cepillado{stroke-width:.5;stroke-dasharray:70 6 120 10 40 8}
.ta-firma .ta-remaches{stroke-width:2.2}
.ta-reflejo{stroke-width:1.2;opacity:0;animation:ta-barrer calc(12s*var(--ta-paso)) ease-in-out infinite}
.ta-reflejo-ancho{stroke-width:8;--ta-tope:.25}
@keyframes ta-barrer{0%{transform:translateX(-80px)}4%,12%{opacity:var(--ta-tope,.9)}16%,to{opacity:0;transform:translateX(260px)}}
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
    "turquesa": Animado(
        brief=(
            "Agua de cenote en perspectiva: cae una gota y abre tres anillos que se "
            "ensanchan y se borran; elipses concéntricas."
        ),
        firma_nombre="Dos gotas que abren sus anillos",
        ambiente=_TURQUESA_AMBIENTE,
        firma=_TURQUESA_FIRMA,
        css=_TURQUESA_CSS,
        micro=".hdr-btn:active{transform:scale(.92)}",
        se_mueve=(
            "cae la gota y abre tres anillos, uno detrás del otro",
            "las dos gotas abren su anillo a destiempo",
            "el botón de la barra se encoge un punto al oprimirlo, como una gota",
        ),
    ),
    "pino": Animado(
        brief=(
            "Plumilla de un bosque en la loma: la bruma cruza en dos bandas y caen tres "
            "pares de agujas; pinos de tres pisos."
        ),
        firma_nombre="Dos bosquecitos de pinos con la bruma",
        ambiente=_PINO_AMBIENTE,
        firma=_PINO_FIRMA,
        css=_PINO_CSS,
        micro=".v2-btn-fila:hover{transform:translateX(2px)}",
        se_mueve=(
            "la bruma cruza en dos bandas que van en sentido contrario, y caen tres pares de agujas",
            "la bruma pasa por delante de los pinos",
            "el botón del renglón se corre un punto al pasar el ratón",
        ),
    ),
    "cielo": Animado(
        brief=(
            "Un día claro a lápiz: el halo de rayos del sol respira y gira un poco, y dos "
            "nubes derivan; arcos redondos."
        ),
        firma_nombre="El sol chico y dos nubecitas",
        ambiente=_CIELO_AMBIENTE,
        firma=_CIELO_FIRMA,
        css=_CIELO_CSS,
        micro=".v2-tarjeta-enlace:hover{transform:translateX(2px)}",
        se_mueve=(
            "el halo de rayos del sol respira y gira un poco, y dos nubes derivan, cada una a "
            "su paso",
            "el halo del sol que asoma respira, y las dos nubecitas derivan",
            "el enlace de la tarjeta se corre un punto al pasar el ratón",
        ),
    ),
    "cobalto": Animado(
        brief=(
            "Tarjeta de circuito: las pistas se encienden en orden, como una señal que "
            "pasa; rectas a 45 grados con su anillo."
        ),
        firma_nombre="Dos pistas de circuito con sus anillos",
        ambiente=_COBALTO_AMBIENTE,
        firma=_COBALTO_FIRMA,
        css=_COBALTO_CSS,
        micro=".btn-secondary:not(:disabled):active{transform:translateY(1px)}",
        se_mueve=(
            "las tres pistas se encienden en orden, una detrás de otra",
            "las dos pistas se encienden por turnos",
            "el botón secundario se hunde un punto al oprimirlo",
        ),
    ),
    "lavanda": Animado(
        brief=(
            "Plumilla de un manojo de lavanda: las espigas se mecen y tres pétalos flotan "
            "y giran; tallos curvos y botones."
        ),
        firma_nombre="Espigas de lavanda en el borde",
        ambiente=_LAVANDA_AMBIENTE,
        firma=_LAVANDA_FIRMA,
        css=_LAVANDA_CSS,
        micro=".sn-item:active{transform:scale(.98)}",
        se_mueve=(
            "las espigas se mecen desde abajo y tres pétalos flotan y giran",
            "un pétalo flota y gira por encima de las espigas",
            "el renglón del menú se encoge un punto al oprimirlo",
        ),
    ),
    "uva": Animado(
        brief=(
            "Un racimo en tinta sobre el mosto: el brillo de los granos se enciende por "
            "turnos y revientan burbujas; anillos y una hoja."
        ),
        firma_nombre="La parra con dos racimos colgando",
        ambiente=_UVA_AMBIENTE,
        firma=_UVA_FIRMA,
        css=_UVA_CSS,
        micro=".btn-primary:not(:disabled):hover{transform:translateY(-1px)}",
        se_mueve=(
            "el brillo de los granos se enciende por turnos y en el mosto revientan burbujas",
            "el brillo de los granos se enciende y se apaga",
            "el botón principal sube un punto al pasar el ratón",
        ),
    ),
    "orquidea": Animado(
        brief=(
            "Plumilla de una orquídea de frente: la flor respira, los sépalos se abren y los "
            "pétalos se recogen; curvas de pétalo y un tallo."
        ),
        firma_nombre="La vara florida de la orquídea",
        ambiente=_ORQUIDEA_AMBIENTE,
        firma=_ORQUIDEA_FIRMA,
        css=_ORQUIDEA_CSS,
        micro=".v2-hoy-ir:hover{transform:translateX(2px)}",
        se_mueve=(
            "la flor respira: los sépalos se abren mientras los pétalos se recogen",
            "las florecitas de la vara respiran como la grande",
            "el botón de cada renglón de «Lo primero de hoy» se corre un punto",
        ),
    ),
    "rosa": Animado(
        brief=(
            "Plumilla de una rosa abierta: late como un corazón, brillan dos destellos y "
            "se le cae un pétalo; espiral y copa."
        ),
        firma_nombre="Dos rosas chicas y sus destellos",
        ambiente=_ROSA_AMBIENTE,
        firma=_ROSA_FIRMA,
        css=_ROSA_CSS,
        micro=".pl-estado:hover{transform:scale(1.05)}",
        se_mueve=(
            "la rosa late, dos golpes y una pausa; brillan dos destellos y cae un pétalo",
            "la rosa chica late y los destellos brillan",
            "la etiqueta del estado late un poco al pasar el ratón",
        ),
    ),
    "cafe": Animado(
        brief=(
            "Plumilla de un tinto en su taza: suben tres hilos de vapor y ruedan dos granos; "
            "curvas de taza y elipses."
        ),
        firma_nombre="Granos de café y el vapor",
        ambiente=_CAFE_AMBIENTE,
        firma=_CAFE_FIRMA,
        css=_CAFE_CSS,
        micro=".bj-fila:hover{transform:translateX(1px)}",
        se_mueve=(
            "suben tres hilos de vapor, uno detrás de otro, y ruedan dos granos",
            "suben dos hilos de vapor",
            "el renglón de la Bandeja se corre un punto al pasar el ratón",
        ),
    ),
    "arena": Animado(
        brief=(
            "Plumilla de dunas: las crestas se corren despacio y el viento levanta arena en "
            "dos ráfagas; curvas largas y puntos."
        ),
        firma_nombre="Una duna larga y la arena que vuela",
        ambiente=_ARENA_AMBIENTE,
        firma=_ARENA_FIRMA,
        css=_ARENA_CSS,
        micro=".bj-pestana:hover{transform:translateY(-1px)}",
        se_mueve=(
            "las tres dunas se corren, cada una a su paso, y sopla arena en dos ráfagas",
            "la duna se corre y la arena vuela",
            "la pestaña de la Bandeja sube un punto al pasar el ratón",
        ),
    ),
    "pizarra": Animado(
        brief=(
            "Tiza sobre tablero: aparecen un subrayado, un chulo y un óvalo, se borran y cae "
            "polvo; trazos de mano alzada."
        ),
        firma_nombre="El borde del tablero con su tiza",
        ambiente=_PIZARRA_AMBIENTE,
        firma=_PIZARRA_FIRMA,
        css=_PIZARRA_CSS,
        micro=".eu-zona:hover{transform:scale(1.01)}",
        se_mueve=(
            "aparecen el subrayado, el chulo y el óvalo, uno detrás de otro, se borran y cae polvo",
            "el polvo de tiza se levanta y cae",
            "la zona para soltar archivos se agranda un poco al pasar el ratón",
        ),
    ),
    "acero": Animado(
        brief=(
            "Acero cepillado con remaches: cada 12 segundos lo cruza un brillo en diagonal; "
            "rayas finas y dos líneas oblicuas."
        ),
        firma_nombre="Remaches y el brillo que pasa",
        ambiente=_ACERO_AMBIENTE,
        firma=_ACERO_FIRMA,
        css=_ACERO_CSS,
        micro=".fx-menu-item:hover{transform:translateX(2px)}",
        se_mueve=(
            "cada 12 segundos cruza un brillo en diagonal",
            "el mismo brillo cruza la barra",
            "el renglón del menú de la ficha se corre un punto al pasar el ratón",
        ),
    ),
}

#: Los que faltan, en el orden del plan. Ya no falta ninguno.
POR_HACER: tuple[str, ...] = ()


# ── Los archivos ────────────────────────────────────────────────────────────

CABECERA_CSS = """/* TEMAS ANIMADOS — NO SE EDITA A MANO: lo arma tools/temas_animados.py (ahí está explicado). */
.ta-ambiente,.ta-firma{pointer-events:none;-webkit-user-select:none;user-select:none;overflow:hidden}
.ta-ambiente{position:fixed;inset:0;z-index:-1;color:var(--ta-vivo,transparent)}
.ta-con-firma{isolation:isolate}
.ta-firma{position:absolute;inset:0;z-index:-1;color:var(--ta-firma,transparent)}
body.dark .ta-ambiente{color:var(--ta-vivo-oscuro,transparent)}
body.dark .ta-firma{color:var(--ta-firma-oscura,transparent)}
.ta-ambiente svg,.ta-firma svg{display:block;width:100%;height:100%}
.ta-ambiente path,.ta-firma path{fill:none;stroke:currentColor;stroke-linecap:round}
html[data-skin] .ta-firma,html.embebida .ta-firma{display:none}
html:has(#p-analizar.active) .ta-ambiente{display:none}
html{--ta-paso:1}
html[data-movimiento=suave]{--ta-paso:2}
html[data-movimiento=quieto] .ta-ambiente *,html[data-movimiento=quieto] .ta-firma *,html[data-movimiento=suave] .ta-firma *{animation:none!important}
html[data-ta-en-pausa] .ta-ambiente *,html[data-ta-en-pausa] .ta-firma *{animation-play-state:paused!important}
@media (prefers-reduced-motion:reduce){.ta-ambiente *,.ta-firma *{animation:none!important}.ta-pausa{display:none}}
@media print{.ta-ambiente,.ta-firma,.ta-pausa{display:none!important}}
html.embebida .ta-pausa,html[data-movimiento=quieto] .ta-pausa{display:none}
.ta-pausa{letter-spacing:-.15em}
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
# - el color de cada capa lo pone el tema, con su tono en claro y en oscuro en un solo
#   renglón; con la página en oscuro (`body.dark`) se usa el oscuro;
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
# - el botón «Pausar el movimiento» va en la cabecera, junto al de claro y oscuro. No sale
#   donde nada se mueve: en «Quieto», con «menos movimiento», al imprimir, ni en la página
#   de siempre cuando se abre dentro de la nueva (ahí está el de la nueva).
#   Las micros van al final, todas dentro de `@media (prefers-reduced-motion:
#   no-preference)`: con «menos movimiento» ni siquiera existen.


def _css_del_tema(tema_id: str, animado: Animado, t: dict) -> str:
    raiz = f'html[data-tema="{tema_id}"]'
    return (
        f"{raiz}{{--ta-vivo:{t['claro']['vivo']};--ta-firma:{t['claro']['firma']};"
        f"--ta-vivo-oscuro:{t['oscuro']['vivo']};--ta-firma-oscura:{t['oscuro']['firma']}}}"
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


PLANTILLA_JS = """/* TEMAS ANIMADOS — NO SE EDITA A MANO: lo arma tools/temas_animados.py (ahí está explicado). Aquí no se mueve nada: el movimiento es CSS. */
(function () {
  'use strict';
  var CLAVE = '__CLAVE__';
  var MODOS = __MODOS__;
  var DE_ENTRADA = '__ENTRADA__';
  var AYUDA = __AYUDA__;
  // Cada tema: [el dibujo del ambiente, el de la firma].
  var TEMAS = __TEMAS__;
  var raiz = document.documentElement;
  // La pausa la pone el botón de la cabecera y dura hasta que se vuelva a oprimir o se
  // cierre la página. «Quieto», en cambio, se guarda.
  var enPausa = false;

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
    var viejas = document.querySelectorAll('.ta-ambiente, .ta-firma, .ta-pausa');
    for (var i = 0; i < viejas.length; i++) viejas[i].parentNode.removeChild(viejas[i]);
    var tema = TEMAS[raiz.getAttribute('data-tema') || ''];
    if (!tema || !document.body) return;
    // El papel no se disfraza: donde está «Analizar», el ambiente se quita con :has() (CSS).
    // Si el navegador no lo entiende, en esa página no se pone.
    var conPapel = document.getElementById('p-analizar');
    var entiende = window.CSS && CSS.supports && CSS.supports('selector(:has(a))');
    if (!conPapel || entiende) {
      document.body.insertBefore(capa('ta-ambiente', '__LIENZO_AMBIENTE__', tema[0]), document.body.firstChild);
    }
    var cabecera = document.querySelector('#app > header');
    if (cabecera) {
      cabecera.classList.add('ta-con-firma');
      cabecera.appendChild(capa('ta-firma', '__LIENZO_FIRMA__', tema[1]));
      // El botón de la pausa, junto al de claro y oscuro (o al comienzo de la derecha).
      var sitio = cabecera.querySelector('.hdr-right');
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'hdr-btn hdr-icono ta-pausa';
      b.addEventListener('click', function () {
        enPausa = !enPausa;
        pausar();
      });
      if (sitio) sitio.insertBefore(b, document.getElementById('v2-oscuro') || sitio.firstChild);
    }
    pausar();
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
    var b = document.querySelector('.ta-pausa');
    if (b) {
      b.textContent = enPausa ? '►' : '❚❚';
      b.title = (enPausa ? 'Seguir' : 'Pausar') + ' el movimiento';
      b.setAttribute('aria-label', b.title);
      b.setAttribute('aria-pressed', enPausa);
    }
    if (document.hidden || enPausa) raiz.setAttribute('data-ta-en-pausa', '');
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
    "Quieto: nada se mueve. Suave: solo el fondo, despacio. Festivo: todo. Quieto no es "
    "la pausa: la pausa (el botón de arriba) detiene el movimiento un rato."
)


def _sin_escapar(dibujo: str) -> str:
    """El dibujo con comillas simples: dentro del JavaScript no hay que escaparlas."""
    return dibujo.replace('"', "'")


def armar_js() -> str:
    temas = {tid: [_sin_escapar(a.ambiente), _sin_escapar(a.firma)] for tid, a in ANIMADOS.items()}
    # Sin las sangrías ni los comentarios: el archivo tiene tope de peso, y el programa
    # queda aquí, legible y comentado.
    plantilla = "\n".join(
        renglon.strip()
        for renglon in PLANTILLA_JS.splitlines()
        if not renglon.strip().startswith("//")
    )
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
    if POR_HACER:
        print(
            f"Pesan {total} de {PESO_MAXIMO}. Queda para cada uno de los que faltan: "
            f"{queda_por_tema()}."
        )
    else:
        print(f"Pesan {total} de {PESO_MAXIMO}, con los {len(ANIMADOS)} temas dentro.")
    for tema_id in ANIMADOS:
        print(ficha(tema_id))
    alcanza = not POR_HACER or queda_por_tema() >= PISO_POR_TEMA
    return 0 if total <= PESO_MAXIMO and alcanza else 1


if __name__ == "__main__":
    raise SystemExit(main())
