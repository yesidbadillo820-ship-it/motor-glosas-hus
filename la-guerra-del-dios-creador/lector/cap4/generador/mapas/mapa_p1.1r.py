"""Mapa de profundidad para p1.1 del capítulo 4 (ancho): la fortaleza habitada, cuatro racimos.

PARA QUÉ (12-10-2026)
  «El anillo ya no es el círculo vacío del Capítulo 1: hay refugios improvisados agrupados en cuatro
  racimos distintos [...] uno ordenado y silencioso, uno ruidoso y fraternal, uno disperso casi al
  borde del anillo, uno construido como una muralla en miniatura» (guion, pág. 1, panel 1). En el
  capítulo 3, la vista aérea de los cuatro grupos (p14.1) solo salió con mapa. Este mapa, horizontal:
  el anillo visto desde arriba en diagonal, y en cada cuadrante un racimo de carpas con su forma:
  en cuadrícula (ordenado), en corro alrededor de un fuego (fraternal), sueltas junto al muro
  (disperso) y en una fila larga (la murallita).

VARIANTE r (12-10-2026, para el reintento p1.1r): en la tanda a, con el muro de 4 m, la IA llenó el
  anillo de construcciones (una ciudad de chozas, una meseta de roca, un castillo). Aquí el muro baja
  a 1,8 m y las carpas crecen, para que manden los cuatro campamentos y no el muro.

USO
  .../arte-local/venv/bin/python mapa_p1.1r.py         -> mapa_p1.1r_depth.png (1344x768)
"""

import os

import numpy as np

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1344, 768, cam=(0.0, 0.0, 24.0), pitch_grados=42.0, vfov_grados=30.0)
e.piso(hasta=400.0)
CX, CY, R = 0.0, 30.0, 11.0
e.muro_anillo(CX, CY, R + 1.0, 1.8, desde_dentro=False)
e.muro_anillo(CX, CY, R, 1.8, desde_dentro=True)
e.corona_muro(CX, CY, R, R + 1.0, 1.8)


def carpa(x, y):
    e.elipsoide((x, y, 0.0), (1.0, 1.0, 1.3))


# ordenado: cuadrícula, adelante a la izquierda
for i in range(3):
    for j in range(2):
        carpa(CX - 6.0 + 1.4 * i, CY - 5.0 + 1.4 * j)
# fraternal: corro alrededor de un fuego, adelante a la derecha
for ang in range(0, 360, 51):
    a = np.radians(ang)
    carpa(CX + 4.5 + 1.6 * np.cos(a), CY - 4.0 + 1.6 * np.sin(a))
# disperso: sueltas junto al muro, al fondo a la izquierda
for x, y in ((-7.5, 25.0), (-5.0, 28.5), (-8.8, 21.5), (-3.0, 29.8)):
    carpa(CX + x, CY - 20.0 + y)
# la murallita: una fila larga y apretada, al fondo a la derecha
for k in range(9):
    e.elipsoide((CX + 2.0 + 0.7 * k, CY + 5.5 + 0.25 * k, 0.0), (0.4, 0.35, 0.8))

cielo = e.guardar(os.path.join(AQUI, "mapa_p1.1r_depth.png"), lejos=80.0)
print("ok mapa_p1.1r_depth.png", f"cielo {cielo:.2f}")
