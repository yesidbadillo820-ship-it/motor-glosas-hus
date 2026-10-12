"""Mapa de profundidad para p14.1 del capítulo 3 (splash final): vista aérea del anillo al atardecer,
con los veinte ya separados en cuatro grupos alrededor del mapa.

PARA QUÉ (10-10-2026)
  «Vista aérea de Fortaleza Cero al atardecer: el círculo de veinte figuras alrededor del mapa, ya no
  una masa homogénea sino, visiblemente, empezando a separarse en grupos pequeños —cuatro núcleos
  distintos» (guion, pág. 14, splash). La nota de la viñeta clave ya avisa que la IA no garantiza el
  número de grupos; con un mapa, los cuatro grupos quedan puestos. Este mapa, vertical: el anillo de
  piedra visto desde arriba en diagonal (el muro y su corona), el mapa en el centro del suelo y cuatro
  grupos de cinco figuras diminutas alrededor, con huecos entre ellos.

USO
  .../arte-local/venv/bin/python mapa_p14.1.py          -> mapa_p14.1_depth.png (832x1216)
"""

import os

import numpy as np

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(832, 1216, cam=(0.0, 0.0, 17.0), pitch_grados=50.0, vfov_grados=50.0)
e.piso(hasta=400.0)

CX, CY, R = 0.0, 13.0, 8.0  # el anillo
e.muro_anillo(
    CX, CY, R + 1.2, 4.5, desde_dentro=False
)  # la cara de afuera del muro (lado de la cámara)
e.muro_anillo(CX, CY, R, 4.5, desde_dentro=True)  # la cara de adentro (lado lejano)
e.corona_muro(CX, CY, R, R + 1.2, 4.5)

e.losa(CX - 1.0, CY - 0.7, CX + 1.0, CY + 0.7, 0.03)  # el mapa
# cuatro grupos de cinco, cada uno en su cuadrante, con huecos entre ellos
rng = np.random.default_rng(3141)
for ang in (40, 130, 220, 310):
    a = np.radians(ang)
    gx, gy = CX + 2.6 * np.cos(a), CY + 2.6 * np.sin(a)
    for k in range(5):
        dx, dy = rng.normal(0, 0.45, 2)
        x, y = gx + dx, gy + dy
        if k % 2:
            e.sentado(x, y, hacia=(CX - x, CY - y))
        else:
            e.de_pie(x, y, 1.78)

cielo = e.guardar(os.path.join(AQUI, "mapa_p14.1_depth.png"), lejos=60.0)
print("ok mapa_p14.1_depth.png", f"cielo {cielo:.2f}")
