"""Dibuja en la arena el diagrama de Nerea (capítulo 3, p3.1): un punto en el centro (Apeiron), doce
líneas alrededor (los Hermanos) y veinte puntos más lejos (los Generales).

POR QUÉ (10-10-2026)
  La IA no sabe dibujar un esquema: en las tres versiones de p3.1 (3161-3163) Nerea dibuja en la arena,
  pero sin el diagrama, y la viñeta es justo la que explica la cosmología. La nota de la viñeta ya
  preveía retocarlo a mano. Esto lo traza como surcos de palo en la arena, en perspectiva (la toma es
  desde arriba en diagonal, así que el círculo se aplasta en una elipse), delante de ella.

QUÉ NO CAMBIA
  El dibujo de la IA queda igual: solo se agregan los trazos encima. La imagen original sigue en el
  taller (..._gris.png); la retocada es ..._retoque.png, y decisiones_vinetas.json lo dice con
  "acabado": "retoque".

USO
  python3 diagrama_arena.py entrada salida CX CY R_LINEAS R_PUNTOS APLASTADO
  (centro, radio de las doce líneas y de los veinte puntos, en píxeles de la imagen; APLASTADO es el
  alto de la elipse sobre su ancho, por la perspectiva)
  Para p3.1:  c03_p3.1_s3163_gris.png c03_p3.1_s3163_retoque.png 430 680 105 235 0.55
"""

import math
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

entrada, salida = sys.argv[1], sys.argv[2]
cx, cy, r_lin, r_pun, aplastado = (float(x) for x in sys.argv[3:8])

im = Image.open(entrada).convert("L")
K = 4  # se dibuja a 4 veces el tamaño y se reduce: trazos suaves
W, H = im.size
capa = Image.new("L", (W * K, H * K), 255)
d = ImageDraw.Draw(capa)
rnd = random.Random(3)  # siempre los mismos trazos
TINTA = 52  # gris muy oscuro, como el surco en sombra


def punto(ang, r):
    return (cx + r * math.cos(ang)) * K, (cy + r * aplastado * math.sin(ang)) * K


def surco(p0, p1, ancho):
    """Una línea levemente temblorosa, como hecha con un palo."""
    pasos = 9
    pts = []
    for i in range(pasos + 1):
        t = i / pasos
        x = p0[0] + (p1[0] - p0[0]) * t + rnd.uniform(-1.2, 1.2) * K
        y = p0[1] + (p1[1] - p0[1]) * t + rnd.uniform(-1.2, 1.2) * K
        pts.append((x, y))
    d.line(pts, fill=TINTA, width=int(ancho * K), joint="curve")


def mancha(x, y, rx, ry):
    d.ellipse([x - rx * K, y - ry * K, x + rx * K, y + ry * K], fill=TINTA)


# el centro: Apeiron
x0, y0 = cx * K, cy * K
mancha(x0, y0, 9, 9 * aplastado)
# doce líneas alrededor: los Hermanos
for i in range(12):
    a = 2 * math.pi * i / 12 + rnd.uniform(-0.06, 0.06)
    surco(punto(a, 20), punto(a, r_lin * rnd.uniform(0.93, 1.05)), 3.2)
# veinte puntos más lejos: los Generales
for i in range(20):
    a = 2 * math.pi * i / 20 + rnd.uniform(-0.08, 0.08)
    x, y = punto(a, r_pun * rnd.uniform(0.94, 1.05))
    mancha(x, y, 5.5, 5.5 * aplastado)

capa = capa.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))
# como tinta sobre el papel: se multiplica, así el rayado de la arena sigue viéndose debajo
ImageChops.multiply(im, capa).save(salida)
print("ok", salida)
