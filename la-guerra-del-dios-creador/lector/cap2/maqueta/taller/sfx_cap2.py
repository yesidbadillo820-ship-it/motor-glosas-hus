"""Onomatopeyas dibujadas «a pincel» para el capítulo 2 (escribe ../sfx_cap2.json).

Igual que taller/sfx_cap1.py del capítulo 1: usa el mismo dibujante de la página viva aprobada
(pagina-viva/scripts/sfx_pincel.py), con los esqueletos que ya tenía más la V y los signos ¡ ! que
agregó el capítulo 1, y la P, que el capítulo 2 necesita para ¡PAM!.

Las onomatopeyas salen de lector/datos/direccion.json, capítulo 2:
  p4.3 FSSHH · p5.1 ZAWA ZAWA · p6.2 SHIIING · p6.3 ¡AAAAGH! · p7.3 ¡TAK! ¡TAK! · p9.3 ZAS ZAS ZAS
  p10.3 ¡PAM! · p12.2 FSHHH
Las que se repiten (¡TAK!, ZAS) van como piezas sueltas de tamaño distinto, como los ZSH del capítulo 1.

Uso:  python3 taller/sfx_cap2.py
"""

import importlib.util
import json
import os
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
PAGINAS = os.path.dirname(AQUI)
S = os.path.dirname(os.path.dirname(PAGINAS))  # .../scratchpad
PV = os.path.join(S, "pagina-viva")

spec = importlib.util.spec_from_file_location(
    "sfx_pincel", os.path.join(PV, "scripts", "sfx_pincel.py")
)
pincel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pincel)

# Esqueletos (caja 0..1, y hacia abajo; 'c' = esquina viva): V, ¡ y ! son los del capítulo 1; P es nueva.
pincel.L["V"] = [[(0.0, 0.0), (0.44, 1.0, "c"), (0.92, 0.02)]]
pincel.L["!"] = [[(0.47, 0.0), (0.41, 0.70)], [(0.40, 0.86), (0.39, 0.99)]]
pincel.L["¡"] = [[(0.43, 0.01), (0.42, 0.14)], [(0.41, 0.30), (0.47, 1.0)]]
pincel.L["P"] = [
    [(0.1, 1.0), (0.12, 0.0, "c"), (0.62, 0.03), (0.86, 0.23), (0.62, 0.45), (0.12, 0.47)]
]
pincel.ADV.update({"V": 0.95, "!": 0.48, "¡": 0.48, "P": 0.82})

nuevas = {
    # el puño atraviesa humo: siseo largo, trazo fino y seco
    "fsshh": (
        "FSSHH",
        dict(
            size=150,
            weight=0.13,
            slant=0.2,
            grow=-0.15,
            rot=-4,
            jit=4,
            yjit=0.08,
            track=0.06,
            seed=71,
            dry=0.2,
        ),
    ),
    # el murmullo de las copias que hablan a la vez: dos palabras temblorosas
    "zawa1": (
        "ZAWA",
        dict(
            size=120, weight=0.15, slant=0.1, rot=-5, jit=5, yjit=0.12, track=0.08, seed=73, dry=0.1
        ),
    ),
    "zawa2": (
        "ZAWA",
        dict(
            size=105, weight=0.15, slant=0.1, rot=6, jit=5, yjit=0.12, track=0.08, seed=79, dry=0.1
        ),
    ),
    # la luz que estalla en la mano de Juana: fino, largo, brillante
    "shiiing": (
        "SHIIING",
        dict(
            size=150,
            weight=0.12,
            slant=0.15,
            grow=0.1,
            rot=-6,
            jit=2,
            yjit=0.03,
            track=0.05,
            seed=83,
            dry=0.03,
        ),
    ),
    # el grito propio de la falsa Juana: letras que crecen, temblor fuerte
    "aaaagh": (
        "¡AAAAGH!",
        dict(
            size=200,
            weight=0.24,
            slant=0.2,
            grow=0.3,
            rot=-5,
            jit=7,
            yjit=0.07,
            track=0.08,
            seed=89,
            persp=0.2,
            dry=0.15,
        ),
    ),
    # golpes secos de Catalina
    "tak1": (
        "¡TAK!",
        dict(size=150, weight=0.24, slant=0.22, rot=-8, jit=4, track=0.03, seed=97, dry=0.08),
    ),
    "tak2": (
        "¡TAK!",
        dict(size=125, weight=0.24, slant=0.22, rot=6, jit=4, track=0.03, seed=101, dry=0.08),
    ),
    # tres cortes de Musashi: oblicuos, cada uno más grande
    "zas1": (
        "ZAS",
        dict(size=120, weight=0.2, slant=0.35, rot=-12, jit=4, track=0.03, seed=103, dry=0.1),
    ),
    "zas2": (
        "ZAS",
        dict(size=140, weight=0.2, slant=0.35, rot=-8, jit=4, track=0.03, seed=107, dry=0.1),
    ),
    "zas3": (
        "ZAS",
        dict(size=165, weight=0.21, slant=0.35, rot=-14, jit=4, track=0.03, seed=109, dry=0.1),
    ),
    # el puñetazo de Boudica
    "pam": (
        "¡PAM!",
        dict(
            size=190,
            weight=0.27,
            slant=0.15,
            grow=0.15,
            rot=-7,
            jit=6,
            track=0.04,
            seed=113,
            persp=0.15,
            dry=0.12,
        ),
    ),
    # las copias se deshacen en humo
    "fshhh": (
        "FSHHH",
        dict(
            size=150,
            weight=0.12,
            slant=0.12,
            grow=-0.2,
            rot=3,
            jit=4,
            yjit=0.1,
            track=0.07,
            seed=127,
            dry=0.22,
        ),
    ),
}
out = {}
for clave, (texto, args) in nuevas.items():
    r = pincel.word(texto, **args)
    r.update(
        texto=texto, origen="taller/sfx_cap2.py con el pincel de pagina-viva/scripts/sfx_pincel.py"
    )
    out[clave] = r

destino = os.path.join(PAGINAS, "sfx_cap2.json")
json.dump(out, open(destino, "w"), ensure_ascii=False)
print(destino)
print({k: (round(v["w"]), round(v["h"]), len(v["d"])) for k, v in out.items()})
