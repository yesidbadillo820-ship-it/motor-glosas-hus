"""temas_de_color.py — Los temas de color del motor (28-11-2026, PN-88).

Yesid, 28-11-2026: «Seguimos con dan noche azul hojos ámbar, implement al menos 15 temas
aparte de los de festividades». Este programa arma los dos archivos de los temas:

- `static/temas-color.css`: los colores de cada tema, en las variables que ya usan la
  página nueva (`--st-…`) y la de siempre (`--sinac-blue-…`, `--bg`, `--grad-header`…);
- `static/temas-color.js`: la lista para escoger, y lo que pone el tema guardado.

QUÉ CAMBIA UN TEMA Y QUÉ NO. Cambia el fondo, las tarjetas, la letra, los botones, los
enlaces, la barra de arriba y su degradé. NO cambia los colores que dicen algo: el verde de
lo listo, el ámbar de lo que vence, el rojo de lo vencido y el gris de lo que no aplica
significan lo mismo con cualquier tema. Los de festividades (Navidad, Halloween…) siguen
aparte (`static/temas-festivos.js`) y se ponen encima, como siempre (MP-12).

DE DÓNDE SALE CADA COLOR. De una cuenta, no de la mano: el tono y la saturación de la lista
`TEMAS`, y una luz que se busca hasta que la letra se lea sobre su fondo (contraste de
4,5 a 1 o más, el de las pautas WCAG AA; 7 a 1 para la letra de siempre y los títulos). La
prueba `tests/test_frontend/test_temas_de_color.py` vuelve a medir todo.

USO (si se cambia o se agrega un tema; después se commitean los dos archivos):
    python tools/temas_de_color.py
"""

from __future__ import annotations

import colorsys
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CSS = RAIZ / "static" / "temas-color.css"
JS = RAIZ / "static" / "temas-color.js"

BLANCO = "#ffffff"
#: El fondo y las tarjetas del modo oscuro (static/v2/v2.css, body.dark).
FONDO_OSCURO = "#0b0f19"
TARJETA_OSCURA = "#111827"

#: id, nombre, tono del acento (0-360), saturación del acento, tono y saturación del fondo.
#: Ninguno usa el rojo, el ámbar ni el verde de los estados como acento.
TEMAS: list[tuple[str, str, float, float, float, float]] = [
    ("azul-noche", "Azul noche", 218, 60, 218, 30),
    ("oceano", "Océano", 192, 75, 195, 35),
    ("turquesa", "Turquesa", 174, 70, 176, 30),
    ("pino", "Pino", 165, 45, 160, 18),
    ("cielo", "Cielo", 204, 85, 205, 45),
    ("cobalto", "Cobalto", 226, 75, 228, 40),
    ("indigo", "Índigo", 240, 55, 240, 30),
    ("lavanda", "Lavanda", 258, 50, 260, 35),
    ("uva", "Uva", 282, 50, 285, 25),
    ("orquidea", "Orquídea", 305, 50, 305, 30),
    ("rosa", "Rosa", 330, 60, 335, 40),
    ("cafe", "Café de Santander", 26, 35, 30, 25),
    ("arena", "Arena", 38, 30, 40, 30),
    ("grafito", "Grafito", 220, 8, 220, 6),
    ("pizarra", "Pizarra", 212, 22, 212, 14),
    ("acero", "Acero", 198, 20, 198, 12),
]

#: El de alto contraste: negro sobre blanco y un azul muy oscuro, para quien lee con
#: dificultad o en una pantalla con mucho reflejo.
ALTO_CONTRASTE = {
    "id": "alto-contraste",
    "nombre": "Alto contraste",
    "claro": {
        "--st-fondo": "#ffffff",
        "--st-papel": "#ffffff",
        "--st-papel-bajo": "#f2f2f2",
        "--st-papel-medio": "#e8e8e8",
        "--st-papel-alto": "#dedede",
        "--st-papel-max": "#d4d4d4",
        "--st-tinta": "#000000",
        "--st-tinta-2": "#1f1f1f",
        "--st-linea": "#6b6b6b",
        "--st-azul": "#002b80",
        "--st-azul-boton": "#002b80",
        "--st-azul-vivo": "#0039a6",
        "--border": "#8a8a8a",
        "--cabecera": "#000000",
    },
    "rampa": {
        "900": "#001a4d",
        "800": "#00236b",
        "700": "#002b80",
        "600": "#0039a6",
        "500": "#0047c2",
        "400": "#3b6fd6",
        "200": "#b3c6f0",
        "100": "#e0e8fa",
        "50": "#f2f6fd",
    },
    "oscuro": {
        "--st-azul": "#9ec2ff",
        "--st-azul-boton": "#1f4fbf",
        "--st-azul-vivo": "#8ab4ff",
    },
}


# ── Las cuentas del color ───────────────────────────────────────────────────


def hex_de(tono: float, sat: float, luz: float) -> str:
    """Tono 0-360, saturación y luz 0-100 → #rrggbb."""
    r, g, b = colorsys.hls_to_rgb(
        (tono % 360) / 360, max(0, min(100, luz)) / 100, max(0, min(100, sat)) / 100
    )
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def luminancia(color: str) -> float:
    """La luminancia relativa de WCAG 2.x."""
    color = color.lstrip("#")
    canales = [int(color[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lineal = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * lineal[0] + 0.7152 * lineal[1] + 0.0722 * lineal[2]


def contraste(a: str, b: str) -> float:
    la, lb = luminancia(a), luminancia(b)
    claro, oscuro = max(la, lb), min(la, lb)
    return (claro + 0.05) / (oscuro + 0.05)


def oscurecer_hasta(tono: float, sat: float, luz: float, fondo: str, minimo: float) -> str:
    """El color de ese tono, con la luz más alta (desde `luz`) que da `minimo` sobre `fondo`."""
    while luz > 0:
        color = hex_de(tono, sat, luz)
        if contraste(color, fondo) >= minimo:
            return color
        luz -= 0.5
    return hex_de(tono, sat, 0)


def aclarar_hasta(tono: float, sat: float, luz: float, fondo: str, minimo: float) -> str:
    """Lo mismo hacia arriba: para los acentos del modo oscuro."""
    while luz < 100:
        color = hex_de(tono, sat, luz)
        if contraste(color, fondo) >= minimo:
            return color
        luz += 0.5
    return hex_de(tono, sat, 100)


def paleta(tono: float, sat: float, tono_f: float, sat_f: float) -> dict:
    """Los colores de un tema, en claro y los acentos del oscuro."""
    fondo = hex_de(tono_f, sat_f, 97.5)
    bajo = hex_de(tono_f, sat_f, 95.5)
    maximo = hex_de(tono_f, sat_f * 0.9, 87.5)
    boton = oscurecer_hasta(tono, sat, 42, BLANCO, 5.0)
    claro = {
        "--st-fondo": fondo,
        "--st-papel": BLANCO,
        "--st-papel-bajo": bajo,
        "--st-papel-medio": hex_de(tono_f, sat_f, 93),
        "--st-papel-alto": hex_de(tono_f, sat_f, 90.5),
        "--st-papel-max": maximo,
        "--st-tinta": hex_de(tono_f, min(sat_f + 10, 40), 12),
        "--st-tinta-2": oscurecer_hasta(tono_f, min(sat_f, 15), 32, maximo, 4.5),
        "--st-linea": hex_de(tono_f, sat_f * 0.5, 80),
        "--st-azul": oscurecer_hasta(tono, sat, 30, bajo, 7.0),
        "--st-azul-boton": boton,
        "--st-azul-vivo": oscurecer_hasta(tono, min(sat + 10, 95), 50, fondo, 4.5),
        "--border": hex_de(tono_f, sat_f * 0.6, 90),
        "--cabecera": hex_de(tono, sat, 13),
    }
    rampa = {
        "900": oscurecer_hasta(tono, sat, 24, BLANCO, 9.0),
        "800": oscurecer_hasta(tono, sat, 30, BLANCO, 7.5),
        "700": boton,
        "600": oscurecer_hasta(tono, sat, 46, BLANCO, 4.5),
        "500": oscurecer_hasta(tono, sat, 52, BLANCO, 3.0),
        "400": hex_de(tono, sat, 62),
        "200": hex_de(tono, sat * 0.8, 84),
        "100": hex_de(tono, sat * 0.7, 93),
        "50": hex_de(tono, sat * 0.6, 97.5),
    }
    oscuro = {
        "--st-azul": aclarar_hasta(tono, min(sat + 15, 90), 70, TARJETA_OSCURA, 7.0),
        "--st-azul-boton": oscurecer_hasta(tono, sat, 48, BLANCO, 4.5),
        "--st-azul-vivo": aclarar_hasta(tono, sat, 60, FONDO_OSCURO, 4.5),
    }
    return {"claro": claro, "rampa": rampa, "oscuro": oscuro}


def todos() -> list[dict]:
    """Los temas, en el orden de la lista, con el de alto contraste al final."""
    salida = []
    for tema_id, nombre, tono, sat, tono_f, sat_f in TEMAS:
        salida.append({"id": tema_id, "nombre": nombre, **paleta(tono, sat, tono_f, sat_f)})
    salida.append(ALTO_CONTRASTE)
    return salida


# ── Los archivos ────────────────────────────────────────────────────────────


def _bloque_claro(t: dict) -> str:
    c, r = t["claro"], t["rampa"]
    lineas = [f"  {k}: {v};" for k, v in c.items() if k != "--cabecera"]
    lineas += [f"  --sinac-blue-{n}: {v};" for n, v in r.items()]
    lineas += [
        f"  --sinac-off-white: {c['--st-fondo']};",
        f"  --sinac-gray-50: {c['--st-papel-bajo']};",
        f"  --bg: {c['--st-fondo']}; --bg-card: {c['--st-papel']};",
        f"  --bg-subtle: {c['--st-papel-bajo']}; --bg-hover: {c['--st-papel-medio']};",
        f"  --border2: {c['--st-linea']}; --border-focus: {c['--st-azul-vivo']};",
        f"  --text: {c['--st-tinta']}; --text2: {c['--st-tinta-2']};",
        f"  --link: {c['--st-azul']};",
        f"  --c-teal: {c['--st-azul-boton']}; --c-teal2: {c['--st-azul-vivo']};",
        f"  --grad-header: linear-gradient(135deg, {c['--cabecera']} 0%, {c['--st-azul-boton']} 100%);",
    ]
    return f'html[data-tema="{t["id"]}"] {{\n' + "\n".join(lineas) + "\n}"


def _bloque_oscuro(t: dict) -> str:
    o = t["oscuro"]
    lineas = [f"  {k}: {v};" for k, v in o.items()]
    lineas += [
        f"  --link: {o['--st-azul']}; --border-focus: {o['--st-azul-vivo']};",
        f"  --c-teal: {o['--st-azul-boton']}; --c-teal2: {o['--st-azul-vivo']};",
    ]
    return f'html[data-tema="{t["id"]}"] body.dark {{\n' + "\n".join(lineas) + "\n}"


CABECERA_CSS = """/* ═══════════════════════════════════════════════════════════════════
   TEMAS DE COLOR (28-11-2026, PN-88) — NO SE EDITA A MANO
   Lo arma tools/temas_de_color.py; si se cambia un tema, se cambia allá y se corre.
   Yesid: «implement al menos 15 temas aparte de los de festividades».
   Cambian el fondo, las tarjetas, la letra, los botones y la barra de arriba. Los
   colores que dicen algo (verde listo, ámbar vence, rojo vencido) no cambian nunca.
   Se escoge en «Mi cuenta» y queda guardado en el navegador (static/temas-color.js).
   ═══════════════════════════════════════════════════════════════════ */

/* El selector de «Mi cuenta». */
.tc-muestras { display: grid; grid-template-columns: repeat(auto-fill, minmax(124px, 1fr)); gap: 8px; }
.tc-muestra { display: grid; gap: 6px; padding: 6px; text-align: left; cursor: pointer; font: inherit;
  font-size: .78rem; color: var(--text, #131b2e); background: var(--bg-card, #fff);
  border: 1px solid var(--border, #e4e6f2); border-radius: 10px; }
.tc-muestra:hover { border-color: var(--border-focus, #1d4ed8); }
.tc-muestra[aria-pressed="true"] { outline: 2px solid var(--border-focus, #1d4ed8); outline-offset: 1px; font-weight: 700; }
.tc-franja { display: block; height: 30px; border-radius: 6px; border: 1px solid rgba(0, 0, 0, .08); }
"""


def armar_css(temas: list[dict]) -> str:
    partes = [CABECERA_CSS]
    for t in temas:
        partes.append(_bloque_claro(t))
        partes.append(_bloque_oscuro(t))
    return "\n\n".join(partes) + "\n"


PLANTILLA_JS = """/* ═══════════════════════════════════════════════════════════════════
   TEMAS DE COLOR (28-11-2026, PN-88) — NO SE EDITA A MANO
   Lo arma tools/temas_de_color.py. Pone en <html data-tema="…"> el tema guardado en
   este navegador (localStorage «hus_tema_color»), el mismo en todas las páginas del
   motor y en las pantallas de la página de siempre que se abren dentro de la nueva:
   cuando se cambia en una, las demás se enteran (el aviso «storage»). Se escoge en
   «Mi cuenta». Sin tema guardado queda el de siempre (SINAC).
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var CLAVE = 'hus_tema_color';
  var TEMAS = __TEMAS__;
  var POR_ID = {};
  TEMAS.forEach(function (t) { POR_ID[t.id] = t; });
  var COLOR_DE_SIEMPRE = null;

  function leer() {
    try { return localStorage.getItem(CLAVE) || ''; } catch (e) { return ''; }
  }
  function aplicar(id) {
    var raiz = document.documentElement;
    var tema = POR_ID[id];
    if (tema) raiz.setAttribute('data-tema', id);
    else raiz.removeAttribute('data-tema');
    // La barra del navegador del celular, con el color de la cabecera del tema.
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      if (COLOR_DE_SIEMPRE === null) COLOR_DE_SIEMPRE = meta.getAttribute('content') || '';
      meta.setAttribute('content', tema ? tema.cabecera : COLOR_DE_SIEMPRE);
    }
    try { window.dispatchEvent(new CustomEvent('tema-color', { detail: tema ? id : '' })); } catch (e) {}
  }
  function poner(id) {
    var valido = POR_ID[id] ? id : '';
    try {
      if (valido) localStorage.setItem(CLAVE, valido);
      else localStorage.removeItem(CLAVE);
    } catch (e) {}
    aplicar(valido);
  }
  aplicar(leer());
  window.addEventListener('storage', function (e) {
    if (e.key === CLAVE) aplicar(e.newValue || '');
  });
  window.TemasColor = {
    lista: TEMAS,
    actual: function () { return POR_ID[leer()] ? leer() : ''; },
    poner: poner,
  };
})();
"""


def armar_js(temas: list[dict]) -> str:
    lista = [
        {
            "id": t["id"],
            "nombre": t["nombre"],
            "cabecera": t["claro"]["--cabecera"],
            "boton": t["claro"]["--st-azul-boton"],
            "fondo": t["claro"]["--st-fondo"],
        }
        for t in temas
    ]
    return PLANTILLA_JS.replace("__TEMAS__", json.dumps(lista, ensure_ascii=False))


def main() -> int:
    temas = todos()
    CSS.write_text(armar_css(temas), encoding="utf-8")
    JS.write_text(armar_js(temas), encoding="utf-8")
    print(f"{len(temas)} temas → {CSS.relative_to(RAIZ)} y {JS.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
