"""Mapa de profundidad para p11.2 del capítulo 4: los Olímpicos se repliegan hacia el Velo.

PARA QUÉ (12-10-2026)
  «Con el flanco protegido por Leónidas y el centro sostenido por Catalina y Juana, los Olímpicos
  restantes [...] empiezan a replegarse hacia el Velo» (guion, pág. 11, panel 2, ancho). Este mapa,
  horizontal: adelante, de espaldas, los tres que sostienen la línea (Leónidas en el centro, Catalina
  a la izquierda, Juana a la derecha); en el medio y al fondo, soldados sueltos que se alejan hacia
  el Velo (el fondo lejano, en negro, es donde la indicación pide la cortina de energía).

USO
  .../arte-local/venv/bin/python mapa_p11.2.py          -> mapa_p11.2_depth.png (1216x832)
"""

import os

import numpy as np

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1216, 832, cam=(0.0, 0.0, 1.6), pitch_grados=4.0, vfov_grados=42.0)
e.piso(hasta=60.0)
# los tres, de espaldas, adelante
e.de_pie(-1.5, 3.4, 1.7)  # Catalina
e.de_pie(0.0, 3.0, 1.8)  # Leónidas
e.de_pie(1.4, 3.5, 1.6)  # Juana
# soldados que se alejan, sueltos
rng = np.random.default_rng(1102)
for k in range(9):
    x = rng.uniform(-4.5, 4.5)
    y = rng.uniform(10.0, 18.0)
    e.de_pie(x, y, 1.8)

cielo = e.guardar(os.path.join(AQUI, "mapa_p11.2_depth.png"), lejos=40.0)
print("ok mapa_p11.2_depth.png", f"cielo {cielo:.2f}")
