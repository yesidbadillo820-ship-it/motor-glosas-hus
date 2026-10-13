"""Tapa una luna que la IA dibujó en el cielo (09-10-2026).

El cielo del anillo de Fortaleza Cero no tiene luna ni estrellas (en el negativo van 'moon', 'stars'),
pero a veces la IA la dibuja igual. El retoque rellena solo el disco de la luna, en dos capas:
  - el tono: en cada columna, un degradado entre el cielo de justo arriba y el de justo abajo del disco;
  - el rayado: el detalle fino (sin su tono) de un pedazo de cielo vecino, desplazado DX, DY.
Se pega con el borde difuminado. Fuera del disco (más un margen de 14 px) no cambia nada.

Uso:  python3 tapar_luna.py entrada.png salida.png CX CY RADIO DX DY
  CX, CY, RADIO  centro y radio de la luna, en píxeles de la imagen
  DX, DY         de dónde se toma el rayado: desplazamiento desde la luna, en píxeles

c02_p9.1r_s2354: python3 tapar_luna.py c02_p9.1r_s2354_gris.png c02_p9.1r_s2354_retoque.png 421 141 50 -130 0
"""

import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ent, sal = sys.argv[1], sys.argv[2]
cx, cy, r, dx, dy = (int(x) for x in sys.argv[3:8])
im = Image.open(ent).convert("L")
a = np.asarray(im).astype(float)
m = r + 14
x0, y0, x1, y1 = cx - m, cy - m, cx + m, cy + m
# tono: degradado vertical por columna, entre una franja de arriba y una de abajo del disco (fuera del halo)
arriba = a[y0 - 8 : y0, x0:x1].mean(axis=0)
abajo = a[y1 : y1 + 8, x0:x1].mean(axis=0)
t = np.linspace(0, 1, y1 - y0)[:, None]
tono = arriba[None, :] * (1 - t) + abajo[None, :] * t
tono = np.asarray(
    Image.fromarray(tono.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))
).astype(float)
# rayado: el detalle fino de un pedazo de cielo vecino (la imagen menos su versión desenfocada)
vecino = im.crop((x0 + dx, y0 + dy, x1 + dx, y1 + dy))
detalle = np.asarray(vecino).astype(float) - np.asarray(
    vecino.filter(ImageFilter.GaussianBlur(5))
).astype(float)
relleno = Image.fromarray(np.clip(tono + detalle, 0, 255).astype(np.uint8))
mascara = Image.new("L", relleno.size, 0)
ImageDraw.Draw(mascara).ellipse((6, 6, 2 * m - 6, 2 * m - 6), fill=255)
mascara = mascara.filter(ImageFilter.GaussianBlur(5))
im.paste(relleno, (x0, y0), mascara)
im.save(sal)
print(
    "ok", sal, "zona cambiada:", ImageChops.difference(Image.open(ent).convert("L"), im).getbbox()
)
