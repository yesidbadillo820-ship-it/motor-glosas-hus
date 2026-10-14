"""Mapa de profundidad para p13.3 del capítulo 4: los cuatro junto al mojón, mirando el Velo.

PARA QUÉ (12-10-2026)
  «Los cuatro, de pie junto al mojón, mirando hacia el Velo del Edén» (guion, pág. 13, panel 3,
  ancho). Este mapa, horizontal: los cuatro de espaldas, en fila suelta un poco a la izquierda del
  centro, y a la derecha el mojón (una lanza clavada hasta la mitad); el fondo lejano, en negro,
  queda para la cortina de energía.

USO
  .../arte-local/venv/bin/python mapa_p13.3.py          -> mapa_p13.3_depth.png (1216x832)
"""

import os

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1216, 832, cam=(0.0, 0.0, 1.6), pitch_grados=3.0, vfov_grados=40.0)
e.piso(hasta=60.0)
for x, y, alto in ((-2.2, 4.6, 1.78), (-1.2, 4.3, 1.62), (-0.1, 4.7, 1.8), (0.9, 4.4, 1.7)):
    e.de_pie(x, y, alto)
# el mojón: una lanza clavada, delgada, a la derecha
e.elipsoide((1.8, 4.2, 0.9), (0.09, 0.09, 0.9))

cielo = e.guardar(os.path.join(AQUI, "mapa_p13.3_depth.png"), lejos=40.0)
print("ok mapa_p13.3_depth.png", f"cielo {cielo:.2f}")
