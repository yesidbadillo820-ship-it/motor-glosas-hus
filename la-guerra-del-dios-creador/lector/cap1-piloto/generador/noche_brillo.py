"""Acabado de una viñeta: la pasa a noche (curva de tonos) y le da resplandor a lo más claro.

Uso: python noche_brillo.py entrada.png salida.png [gamma=2.2] [umbral=200] [radio=10] [fuerza=0.9]
Nació el 07-10-2026 para p3.1: con el mapa de composición, los 20 círculos salían bien,
pero la imagen quedaba gris claro, de día; el guion dice noche, con los círculos
ardiendo desde adentro. Es un retoque de tono, no cambia el dibujo.
"""

import sys
from PIL import Image, ImageChops, ImageFilter

ent, sal = sys.argv[1], sys.argv[2]
gamma = float(sys.argv[3]) if len(sys.argv) > 3 else 2.2
umbral = int(sys.argv[4]) if len(sys.argv) > 4 else 200
radio = float(sys.argv[5]) if len(sys.argv) > 5 else 10
fuerza = float(sys.argv[6]) if len(sys.argv) > 6 else 0.9
im = Image.open(ent).convert("L")
noche = im.point([int(255 * ((i / 255) ** gamma)) for i in range(256)])
luces = im.point([255 if i >= umbral else 0 for i in range(256)]).filter(
    ImageFilter.GaussianBlur(radio)
)
luces = luces.point([int(i * fuerza) for i in range(256)])
ImageChops.screen(noche, luces).save(sal)
print("ok", sal)
