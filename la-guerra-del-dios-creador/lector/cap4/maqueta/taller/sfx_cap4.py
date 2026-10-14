"""Onomatopeyas dibujadas «a pincel» para el capítulo 4 (escribe ../sfx_cap4.json).

Igual que taller/sfx_cap2.py del capítulo 2: usa el mismo dibujante de la página viva aprobada
(pagina-viva/scripts/sfx_pincel.py), con los esqueletos que ya tenía, más la V, la P y los signos
¡ ! que agregaron los capítulos 1 y 2, y la B y la D, que el capítulo 4 necesita para BRUUUM y
DOOOOOM.

Las onomatopeyas salen de lector/datos/direccion.json, capítulo 4 (el guion no trae ninguna):
  p7.3 TRAM TRAM · p8.3 ¡TAC! · p9.1 BRUUUM · p9.3 ¡HAAAAAH! · p10.1 ZASS · p10.2 FSHHH
  p10.3 ¡SHIIING! · p14.3 DOOOOOM
TRAM TRAM va en dos piezas de tamaño distinto, como el ZAWA ZAWA del capítulo 2.

Uso:  python3 taller/sfx_cap4.py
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

# Esqueletos (caja 0..1, y hacia abajo; 'c' = esquina viva): V, ¡ y ! son los del capítulo 1, P la
# del capítulo 2; B y D son nuevas (el asta y la panza en un trazo, como la R).
pincel.L["V"] = [[(0.0, 0.0), (0.44, 1.0, "c"), (0.92, 0.02)]]
pincel.L["!"] = [[(0.47, 0.0), (0.41, 0.70)], [(0.40, 0.86), (0.39, 0.99)]]
pincel.L["¡"] = [[(0.43, 0.01), (0.42, 0.14)], [(0.41, 0.30), (0.47, 1.0)]]
pincel.L["P"] = [
    [(0.1, 1.0), (0.12, 0.0, "c"), (0.62, 0.03), (0.86, 0.23), (0.62, 0.45), (0.12, 0.47)]
]
pincel.L["B"] = [
    [(0.14, 1.0), (0.14, 0.0)],
    [
        (0.14, 0.03),
        (0.58, 0.0),
        (0.80, 0.2),
        (0.58, 0.45),
        (0.16, 0.48, "c"),
        (0.66, 0.50),
        (0.90, 0.74),
        (0.66, 0.98),
        (0.14, 0.97),
    ],
]
pincel.L["D"] = [
    [(0.14, 1.0), (0.14, 0.0)],
    [(0.14, 0.03), (0.52, 0.02), (0.84, 0.2), (0.92, 0.5), (0.82, 0.82), (0.5, 0.98), (0.14, 0.97)],
]
pincel.ADV.update({"V": 0.95, "!": 0.48, "¡": 0.48, "P": 0.82, "B": 0.86, "D": 0.92})

nuevas = {
    # el ejército de bronce marcha tras el Velo: pasos pesados, parejos, sin temblor
    "tram1": (
        "TRAM",
        dict(
            size=130,
            weight=0.22,
            slant=0.05,
            rot=-3,
            jit=2,
            yjit=0.03,
            track=0.06,
            seed=131,
            dry=0.12,
        ),
    ),
    "tram2": (
        "TRAM",
        dict(
            size=110,
            weight=0.22,
            slant=0.05,
            rot=4,
            jit=2,
            yjit=0.03,
            track=0.06,
            seed=137,
            dry=0.12,
        ),
    ),
    # el regatón de la lanza de Leónidas clavado en la grieta: un golpe seco
    "tac": (
        "¡TAC!",
        dict(size=150, weight=0.25, slant=0.18, rot=-6, jit=4, track=0.03, seed=139, dry=0.08),
    ),
    # el Paso Caliente: el suelo se comprime; letras que crecen y tiemblan
    "bruuum": (
        "BRUUUM",
        dict(
            size=180,
            weight=0.27,
            slant=0.08,
            grow=0.25,
            rot=-4,
            jit=6,
            yjit=0.1,
            track=0.04,
            seed=149,
            persp=0.2,
            dry=0.15,
        ),
    ),
    # el Grito de Esparta: letras que crecen, temblor fuerte
    "haaaaah": (
        "¡HAAAAAH!",
        dict(
            size=200,
            weight=0.25,
            slant=0.2,
            grow=0.3,
            rot=-5,
            jit=7,
            yjit=0.07,
            track=0.07,
            seed=151,
            persp=0.2,
            dry=0.15,
        ),
    ),
    # el corte de Catalina entre los flancos: oblicuo y rápido
    "zass": (
        "ZASS",
        dict(size=150, weight=0.2, slant=0.38, rot=-12, jit=4, track=0.03, seed=157, dry=0.12),
    ),
    # el golpe por la espalda que corta el aire: siseo largo, trazo fino y seco
    "fshhh": (
        "FSHHH",
        dict(
            size=140,
            weight=0.13,
            slant=0.25,
            grow=-0.15,
            rot=-8,
            jit=4,
            yjit=0.08,
            track=0.06,
            seed=163,
            dry=0.22,
        ),
    ),
    # la luz de Juana que se interpone: fino, largo, brillante
    "shiiing": (
        "¡SHIIING!",
        dict(
            size=160,
            weight=0.13,
            slant=0.15,
            grow=0.12,
            rot=-6,
            jit=2,
            yjit=0.03,
            track=0.05,
            seed=167,
            dry=0.03,
        ),
    ),
    # el trueno de la declaración de guerra: enorme, pesado, que crece hasta el final
    "dooooom": (
        "DOOOOOM",
        dict(
            size=210,
            weight=0.28,
            slant=0.06,
            grow=0.3,
            rot=-3,
            jit=6,
            yjit=0.06,
            track=0.03,
            seed=173,
            persp=0.25,
            dry=0.18,
        ),
    ),
}
out = {}
for clave, (texto, args) in nuevas.items():
    r = pincel.word(texto, **args)
    r.update(
        texto=texto, origen="taller/sfx_cap4.py con el pincel de pagina-viva/scripts/sfx_pincel.py"
    )
    out[clave] = r

destino = os.path.join(PAGINAS, "sfx_cap4.json")
json.dump(out, open(destino, "w"), ensure_ascii=False)
print(destino)
print({k: (round(v["w"]), round(v["h"]), len(v["d"])) for k, v in out.items()})
