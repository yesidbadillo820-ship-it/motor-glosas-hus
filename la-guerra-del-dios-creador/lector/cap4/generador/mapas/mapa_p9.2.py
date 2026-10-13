"""Mapa de profundidad para p9.2 del capítulo 4: los Olímpicos, obligados a formar en fila.

PARA QUÉ (12-10-2026)
  «Los Olímpicos que intentan flanquear por los lados se encuentran, sin entender del todo por qué,
  obligados a formarse en fila frente a él, uno a uno, incapaces de abrirse en abanico» (guion,
  pág. 9, panel 2). Una fila de soldados la IA la abre en abanico si no se le pone. Este mapa: la
  cámara detrás de Leónidas, que ocupa abajo a la derecha, de espaldas; delante, un sendero estrecho
  entre dos laderas que suben a los lados, y por el sendero, en fila india, seis soldados que se
  acercan.

USO
  .../arte-local/venv/bin/python mapa_p9.2.py          -> mapa_p9.2_depth.png (832x1216)
"""

import os

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(832, 1216, cam=(0.4, 0.0, 1.7), pitch_grados=4.0, vfov_grados=55.0)
e.piso(hasta=200.0)
# las dos laderas que encajonan el sendero
for k in range(30):
    y = 3.0 + 0.8 * k
    e.elipsoide((-2.2, y, 0.0), (1.2, 0.7, 2.6))
    e.elipsoide((2.4, y, 0.0), (1.2, 0.7, 2.6))
# Leónidas, de espaldas, cerca, abajo a la derecha
e.de_pie(0.9, 1.9, 1.8)
# la fila india de soldados, por el centro del sendero
for i, y in enumerate((5.5, 7.5, 9.5, 11.5, 13.5, 15.5)):
    e.de_pie(0.05 * (i % 2), y, 1.8)

cielo = e.guardar(os.path.join(AQUI, "mapa_p9.2_depth.png"), lejos=40.0)
print("ok mapa_p9.2_depth.png", f"cielo {cielo:.2f}")
