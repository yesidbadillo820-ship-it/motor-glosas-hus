"""Mapa de profundidad para p13.1 del capítulo 3: Catalina, apartada, mira al grupo desde lejos.

PARA QUÉ (11-10-2026, para el reintento p13.1r)
  «Catalina de Erauso, apartada del grupo principal, observando la escena completa desde cierta
  distancia» (guion, pág. 13, panel 1, ancho). En la tanda a (3461-3463) salió como un montaje: su cara
  enorme y, encima, ella entera en chico; el grupo no aparece (y en 3463, las figuritas del fondo con su
  sombrero). Este mapa, horizontal: ella de pie apoyada en el muro, a la izquierda y cerca; a la
  derecha, lejos, el grupo sentado en corro alrededor del mapa.

USO
  .../arte-local/venv/bin/python mapa_p13.1.py          -> mapa_p13.1_depth.png (1216x832)
"""

import os

import numpy as np

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1216, 832, cam=(0.0, 0.0, 1.6), pitch_grados=5.0, vfov_grados=42.0)
e.piso(hasta=60.0)
e.muro_anillo(0.0, 6.0, 18.0, 4.0)  # el muro del anillo, al fondo
# un tramo de muro a la izquierda, cerca, donde ella se apoya
for k in range(16):
    e.elipsoide((-2.0, 3.0 + 0.25 * k, 1.1), (0.22, 0.2, 1.1))
e.de_pie(-1.45, 4.3, 1.72)  # ella, apoyada en el muro
# el grupo, lejos a la derecha, sentado en corro alrededor del mapa
GX, GY = 2.4, 10.5
for ang in range(0, 360, 36):
    a = np.radians(ang)
    x, y = GX + 1.4 * np.cos(a), GY + 1.0 * np.sin(a)
    e.sentado(x, y, hacia=(GX - x, GY - y), inclinado=0.25)

cielo = e.guardar(os.path.join(AQUI, "mapa_p13.1_depth.png"), lejos=40.0, desenfoque=3.0)
print("ok mapa_p13.1_depth.png", f"cielo {cielo:.2f}")
