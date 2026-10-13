"""Dibuja a carbón, sobre la piel estirada, el mapa de Tobías (capítulo 4, p1.2): Fortaleza Cero al
centro, una línea ondulada más allá (el Velo del Edén) y, junto a ella, la palabra «VELO» en letras
temblorosas.

POR QUÉ (13-10-2026)
  El guion pide «un mapa torpe pero funcional: Fortaleza Cero al centro, y una línea ondulada más
  allá que Tobías marcó con la palabra "VELO" en letras temblorosas». La IA no sabe dibujar un
  esquema ni escribir una palabra: en la primera tanda de p1.2 (5121-5123) salieron baldosas, pozos o
  garabatos. El reintento (p1.2r) pide la piel en blanco con la mano que sostiene el carbón, y el
  mapa se traza aquí encima, como en el capítulo 3 se trazó el diagrama de Nerea en la arena.

QUÉ NO CAMBIA
  El dibujo de la IA queda igual: solo se agregan los trazos encima, multiplicados (como el carbón
  sobre el cuero, que deja ver el grano debajo). La imagen original sigue en el taller
  (..._gris.png); la retocada es ..._retoque.png, y decisiones_vinetas.json lo dice con
  "acabado": "retoque".

USO
  python3 mapa_piel.py entrada salida CX CY R APLASTADO GIRO [LADO]
  CX CY: centro de Fortaleza Cero, en píxeles de la imagen.
  R: radio del anillo de Fortaleza Cero, en píxeles; el Velo queda a unos 2,6 R y la palabra a 3,3 R.
  APLASTADO: alto sobre ancho por la perspectiva (la piel está en el suelo; 1 = vista desde arriba).
  GIRO: hacia dónde queda el Velo visto desde la fortaleza, en grados (0 = derecha, 90 = abajo,
        -90 = arriba).
  LADO: «1» (por omisión) pone la palabra del lado de afuera del Velo; «-1», del lado de adentro.
"""

import math
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

entrada, salida = sys.argv[1], sys.argv[2]
cx, cy, R, aplastado, giro = (float(x) for x in sys.argv[3:8])
lado = float(sys.argv[8]) if len(sys.argv) > 8 else 1.0

im = Image.open(entrada).convert("L")
K = 4  # se dibuja a 4 veces el tamaño y se reduce: trazos suaves
W, H = im.size
capa = Image.new("L", (W * K, H * K), 255)
d = ImageDraw.Draw(capa)
rnd = random.Random(4)  # siempre los mismos trazos
TINTA = 40  # carbón: casi negro donde carga, gris donde raspa
th = math.radians(giro)
GROSOR = R / 55  # el trazo engorda con el tamaño del mapa en la imagen


def a_imagen(u, v):
    """De coordenadas del mapa (en radios de la fortaleza; u hacia el Velo) a píxeles ×K."""
    x = u * math.cos(th) - v * math.sin(th)
    y = u * math.sin(th) + v * math.cos(th)
    return (cx + x * R) * K, (cy + y * R * aplastado) * K


def carbon(pts_mapa, ancho, temblor=0.03, pasadas=3):
    """Un trazo de carbón: varias pasadas un poco corridas, más gruesa la primera."""
    for p in range(pasadas):
        dx, dy = rnd.uniform(-0.02, 0.02), rnd.uniform(-0.02, 0.02)
        pts = []
        for u, v in pts_mapa:
            pts.append(
                a_imagen(
                    u + dx + rnd.uniform(-temblor, temblor), v + dy + rnd.uniform(-temblor, temblor)
                )
            )
        w = ancho * GROSOR * (1.0 if p == 0 else 0.55) * rnd.uniform(0.85, 1.1)
        d.line(pts, fill=TINTA + 30 * p, width=max(1, int(w * K)), joint="curve")


def anillo(r, n=40, abierto=0.25):
    """Un círculo a mano alzada que no cierra del todo (el carbón se levanta antes)."""
    a0 = rnd.uniform(0, 2 * math.pi)
    span = 2 * math.pi - abierto
    return [
        (
            r * (1 + rnd.uniform(-0.04, 0.04)) * math.cos(a0 + span * i / n),
            r * (1 + rnd.uniform(-0.04, 0.04)) * math.sin(a0 + span * i / n),
        )
        for i in range(n + 1)
    ]


# Fortaleza Cero: el anillo, doble y torpe, y los cuatro racimos como cuatro rayitas adentro
carbon(anillo(1.0), 4.0)
carbon(anillo(0.82, abierto=0.6), 2.6, pasadas=2)
for i in range(4):
    a = math.pi / 4 + i * math.pi / 2 + rnd.uniform(-0.15, 0.15)
    r = rnd.uniform(0.35, 0.45)
    carbon(
        [
            (r * math.cos(a) - 0.08, r * math.sin(a)),
            (r * math.cos(a) + 0.08, r * math.sin(a) + 0.03),
        ],
        3.0,
        pasadas=2,
    )

# el Velo: una línea ondulada, más allá, de lado a lado
u0 = 2.6
ola = [(u0 + 0.16 * math.sin(i * 0.9), -2.3 + 4.6 * i / 22) for i in range(23)]
carbon(ola, 3.4, temblor=0.025)

# «VELO», en letras temblorosas, a lo largo de la línea (cada letra en su caja de 0..1)
LETRAS = {
    "V": [[(0.0, 0.0), (0.45, 1.0), (0.9, 0.0)]],
    "E": [[(0.85, 0.0), (0.05, 0.02), (0.08, 1.0), (0.9, 0.98)], [(0.07, 0.5), (0.65, 0.48)]],
    "L": [[(0.1, 0.0), (0.12, 1.0), (0.85, 0.97)]],
    "O": [
        [
            (
                0.5 + 0.45 * math.cos(t / 12 * 2 * math.pi - 1.4),
                0.5 + 0.5 * math.sin(t / 12 * 2 * math.pi - 1.4),
            )
            for t in range(13)
        ]
    ],
}
alto, paso = 0.6, 0.5  # en radios de la fortaleza
# La palabra se lee de izquierda a derecha en la imagen, cualquiera que sea el GIRO: se ancla junto a
# la línea, del lado de afuera, y se escribe en horizontal, aplastada por la perspectiva.
ax, ay = a_imagen(u0, 0.0)
nx, ny = lado * math.cos(th), lado * math.sin(th) * aplastado  # hacia afuera, en la imagen
nn = math.hypot(nx, ny)
nx, ny = nx / nn, ny / nn
ancho_pal, alto_pal = 4 * paso * R * 0.95, alto * R * aplastado
lejos = 0.3 * R + abs(nx) * ancho_pal / 2 + abs(ny) * alto_pal / 2  # que no toque la línea
x_txt = ax / K + nx * lejos - ancho_pal / 2
y_mid = ay / K + ny * lejos
for k, letra in enumerate("VELO"):
    x_l = x_txt + k * paso * R + rnd.uniform(-0.04, 0.04) * R
    y_l = y_mid + rnd.uniform(-0.05, 0.05) * R * aplastado
    inclin = rnd.uniform(-0.12, 0.12)
    for trazo in LETRAS[letra]:
        pts = []
        for x, y in trazo:
            px = x_l + (x * 0.8 + inclin * (0.5 - y)) * paso * R
            py = y_l + (y - 0.5) * alto * R * aplastado
            pts.append((px, py))
        # carbon() trabaja en coordenadas del mapa: aquí se dibuja directo, con el mismo temblor
        for pasada in range(2):
            j = 0.045 * R
            q = [
                ((px + rnd.uniform(-j, j)) * K, (py + rnd.uniform(-j, j) * aplastado) * K)
                for px, py in pts
            ]
            w = 2.6 * GROSOR * (1.0 if pasada == 0 else 0.55)
            d.line(q, fill=TINTA + 30 * pasada, width=max(1, int(w * K)), joint="curve")

capa = capa.resize((W, H), Image.LANCZOS)
# el grano del carbón: donde hay trazo, el cuero raspa y deja huecos claros
grano = Image.effect_noise((W, H), 60).filter(ImageFilter.GaussianBlur(0.5))
grano = grano.point(lambda p: 255 if p > 150 else 0)
trazo = ImageChops.invert(capa)  # blanco donde hay carbón
trazo = ImageChops.subtract(trazo, grano.point(lambda p: 70 if p else 0))
capa = ImageChops.invert(trazo).filter(ImageFilter.GaussianBlur(0.5))
ImageChops.multiply(im, capa).save(salida)
print("ok", salida)
