"""Quita el recuadro que a veces dibuja la IA dentro de la imagen (una viñeta dentro de la viñeta).

POR QUÉ (10-10-2026)
  A veces la IA dibuja un marco fino a unos 60 px de los bordes, con una franja gris afuera. Si esa es
  la mejor versión de la viñeta (capítulo 3, p9.1, s3343: la única con la media sonrisa que pide el
  guion), se recorta por dentro del marco, con la misma proporción de la imagen, y se vuelve a llevar
  a su tamaño. No cambia el dibujo: solo lo encuadra.

USO
  python3 quitar_recuadro.py entrada salida X0 Y0 X1 Y1
  (la caja de adentro del marco, en píxeles; se achica lo justo para conservar la proporción)
  Para p9.1:  c03_p9.1_s3343_gris.png c03_p9.1_s3343_retoque.png 76 72 820 1094
"""

import sys

from PIL import Image

entrada, salida = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = (int(v) for v in sys.argv[3:7])
im = Image.open(entrada)
W, H = im.size
r = W / H
w, h = x1 - x0, y1 - y0
if w / h > r:  # la caja es más ancha: se recorta de los lados
    nw = round(h * r)
    x0 += (w - nw) // 2
    x1 = x0 + nw
else:  # más alta: se recorta arriba y abajo
    nh = round(w / r)
    y0 += (h - nh) // 2
    y1 = y0 + nh
im.crop((x0, y0, x1, y1)).resize((W, H), Image.LANCZOS).save(salida)
print("ok", salida, (x0, y0, x1, y1))
