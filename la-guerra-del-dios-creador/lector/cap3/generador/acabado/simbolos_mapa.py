"""Dibuja símbolos de mapa a mano (montañas, un río, un camino, poblados) sobre la tela de p11.3.

POR QUÉ (11-10-2026)
  En el capítulo 3, p11.3 es el mapa de Nerea: «un mapa dibujado a mano, incompleto en los bordes». En
  dos tandas la IA no lo hizo. En la primera dibujó un paisaje de verdad; en el reintento, la mano y la
  tela (s3426: una mano arrugada que tira de la esquina de una tela plana con líneas irregulares, como
  fronteras), pero sin nada que la haga leerse como mapa. Esto le agrega encima, en tinta, los símbolos
  más simples: grupos de triangulitos (montañas), una línea ondulada (río), una línea de rayas (camino)
  y unos puntos con círculo (poblados), en las zonas planas de la tela, lejos de la mano y del pliegue.

QUÉ NO CAMBIA
  El dibujo de la IA queda igual: los trazos se multiplican encima, como tinta. La imagen original
  sigue en el taller (..._gris.png); la retocada es ..._retoque.png.

USO
  python3 simbolos_mapa.py entrada salida
  (las posiciones están medidas para p11.3r s3426, 832x1216)
"""

import math
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

entrada, salida = sys.argv[1], sys.argv[2]
im = Image.open(entrada).convert("L")
K = 4
W, H = im.size
capa = Image.new("L", (W * K, H * K), 255)
d = ImageDraw.Draw(capa)
rnd = random.Random(11)
TINTA = 45


def P(x, y):
    return (x * K, y * K)


def temblor(pts, amp=1.0):
    return [(x + rnd.uniform(-amp, amp) * K, y + rnd.uniform(-amp, amp) * K) for x, y in pts]


def montanas(cx, cy, n, tam):
    """Un grupo de triangulitos, con una raya de sombra en la ladera derecha."""
    for _ in range(n):
        x = cx + rnd.uniform(-tam * 2.2, tam * 2.2)
        y = cy + rnd.uniform(-tam * 0.9, tam * 0.9)
        s = tam * rnd.uniform(0.75, 1.25)
        pico, izq, der = (x, y - s), (x - s * 0.8, y + s * 0.35), (x + s * 0.8, y + s * 0.35)
        d.line(
            temblor([P(*izq), P(*pico), P(*der)], 0.6),
            fill=TINTA,
            width=int(2.4 * K),
            joint="curve",
        )
        d.line(
            temblor([P(x + s * 0.1, y - s * 0.6), P(x + s * 0.45, y + s * 0.25)], 0.4),
            fill=TINTA,
            width=int(1.4 * K),
        )


def rio(puntos, ancho=2.6):
    pts = []
    for (x0, y0), (x1, y1) in zip(puntos, puntos[1:]):
        for i in range(12):
            t = i / 12
            ox = math.sin(t * math.pi * 2 + x0) * 5
            pts.append(P(x0 + (x1 - x0) * t + ox, y0 + (y1 - y0) * t))
    pts.append(P(*puntos[-1]))
    d.line(temblor(pts, 0.5), fill=TINTA, width=int(ancho * K), joint="curve")


def camino(p0, p1, rayas=9):
    for i in range(rayas):
        t0, t1 = i / rayas, (i + 0.55) / rayas
        a = (p0[0] + (p1[0] - p0[0]) * t0, p0[1] + (p1[1] - p0[1]) * t0)
        b = (p0[0] + (p1[0] - p0[0]) * t1, p0[1] + (p1[1] - p0[1]) * t1)
        d.line([P(*a), P(*b)], fill=TINTA, width=int(2.0 * K))


def poblado(x, y):
    d.ellipse([P(x - 10, y - 10), P(x + 10, y + 10)], outline=TINTA, width=int(2.6 * K))
    d.ellipse([P(x - 3.5, y - 3.5), P(x + 3.5, y + 3.5)], fill=TINTA)


# zona de arriba a la izquierda (sobre el brazo) y franja de la izquierda (lejos del pliegue)
montanas(165, 150, 8, 26)
montanas(620, 85, 4, 20)
montanas(110, 840, 6, 24)
montanas(240, 640, 3, 18)
rio([(20, 330), (110, 420), (150, 560), (110, 700), (190, 980), (150, 1150)], ancho=4.0)
camino((320, 90), (500, 230), rayas=10)
camino((60, 260), (200, 330), rayas=6)
camino((260, 540), (300, 760), rayas=7)
poblado(500, 245)
poblado(255, 520)
poblado(230, 1060)
poblado(300, 780)

capa = capa.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.5))
ImageChops.multiply(im, capa).save(salida)
print("ok", salida)
