"""Mapa de profundidad para p1.1 del capítulo 3: los veinte alrededor de la fogata, de día.

PARA QUÉ (10-10-2026)
  «Los veinte, ya todos despiertos, sentados o de pie en un círculo irregular alrededor de una fogata
  que Tobías mantiene encendida» (guion, pág. 1, panel 1, ancho). En los capítulos 1 y 2, ninguna
  viñeta de grupo salió sin mapa: se amontonaban o salía paisaje. Este mapa pone una fogata en el
  centro y, alrededor, un círculo irregular de gente: la mayoría sentada mirando al fuego, tres de pie
  (uno es Gengis Kan, que no se sienta), y uno agachado junto al fuego (Tobías). Al fondo, la cara de
  adentro del muro del anillo. Se deja un hueco al frente para ver el fuego.

USO
  .../arte-local/venv/bin/python mapa_p1.1.py          -> mapa_p1.1_depth.png (1216x832)
"""

import os

import numpy as np

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1216, 832, cam=(0.0, 0.0, 3.0), pitch_grados=22.0, vfov_grados=42.0)
e.piso()
e.muro_anillo(0.0, 4.0, 24.0, 4.5)

FX, FY = 0.0, 7.2  # la fogata
e.elipsoide((FX, FY, 0.12), (0.55, 0.55, 0.14))  # leña y brasas
e.elipsoide((FX, FY, 0.45), (0.28, 0.28, 0.4))  # la llama

# el círculo, irregular: (ángulo en grados, radio, cómo está)
for ang, r, como in [
    (200, 3.1, "sentado"),
    (170, 3.4, "sentado"),
    (145, 3.0, "de_pie"),
    (125, 3.3, "sentado"),
    (100, 3.6, "sentado"),
    (80, 3.2, "de_pie"),  # Gengis Kan, de pie
    (60, 3.5, "sentado"),
    (35, 3.0, "sentado"),
    (10, 3.4, "sentado"),
    (-15, 3.2, "de_pie"),
    (-40, 3.1, "sentado"),
    (220, 3.6, "sentado"),
]:
    a = np.radians(ang)
    x, y = FX + r * np.cos(a), FY + r * np.sin(a)
    if como == "de_pie":
        e.de_pie(x, y, 1.8)
    else:
        e.sentado(x, y, hacia=(FX - x, FY - y))
e.sentado(FX + 0.9, FY - 1.1, hacia=(-0.9, 1.1), inclinado=0.25)  # Tobías, agachado junto al fuego

cielo = e.guardar(os.path.join(AQUI, "mapa_p1.1_depth.png"))
print("ok mapa_p1.1_depth.png", f"cielo {cielo:.2f}")
