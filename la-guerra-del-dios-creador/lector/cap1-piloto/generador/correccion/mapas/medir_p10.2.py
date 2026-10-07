"""Mide la hoja del mapa de profundidad de p10.2 («La última página»), 07-10-2026.

QUÉ DICE
  - dónde queda la hoja (la zona casi blanca, gris >= 232): caja y centro, en píxeles y en
    fracciones de la imagen (para cotejar con el no_tapar de maqueta.json);
  - la distancia mínima, en píxeles, de la hoja al fondo (cielo o piso, gris < 100), es decir,
    al contorno de la figura.

POR QUÉ
  En la primera versión del mapa la hoja tocaba el contorno (6 px del cielo en el hombro y la
  esquina de arriba pegada a la línea de los hombros, junto al cuello). Una hoja que comparte
  borde con el escote la IA la dibuja como babero o pechera; si toca el brazo, como hoja sujeta
  bajo el brazo. Con 20 px o más de túnica alrededor se lee como una lámina aparte, delante.

USO
  .../arte-local/venv/bin/python medir_p10.2.py mapa_p10.2_depth.png
"""

import sys
import numpy as np
from PIL import Image

a = np.asarray(Image.open(sys.argv[1]).convert("L")).astype(int)
H, W = a.shape
hoja = a >= 232
fondo = a < 100
ys, xs = np.nonzero(hoja)
print(
    f"hoja: x {xs.min()}-{xs.max()} ({xs.min() / W:.3f}-{xs.max() / W:.3f})  y {ys.min()}-{ys.max()} ({ys.min() / H:.3f}-{ys.max() / H:.3f})  centro ({xs.mean() / W:.3f},{ys.mean() / H:.3f})"
)
fy, fx = np.nonzero(fondo)
sel = (fy > ys.min() - 120) & (fy < ys.max() + 120) & (fx > xs.min() - 120) & (fx < xs.max() + 120)
fy, fx = fy[sel], fx[sel]
# borde de la hoja
b = hoja & ~(
    np.roll(hoja, 1, 0) & np.roll(hoja, -1, 0) & np.roll(hoja, 1, 1) & np.roll(hoja, -1, 1)
)
by, bx = np.nonzero(b)
d = np.sqrt((by[:, None] - fy[None]) ** 2 + (bx[:, None] - fx[None]) ** 2)
i = np.unravel_index(np.argmin(d), d.shape)
print(
    f"distancia mínima hoja-fondo: {d.min():.0f} px (en hoja ({bx[i[0]]},{by[i[0]]}) hacia fondo ({fx[i[1]]},{fy[i[1]]}))"
)
