"""Mapa de profundidad para p12.1 del capítulo 3: el grupo inclinado sobre el mapa extendido.

PARA QUÉ (10-10-2026)
  «El grupo se inclina sobre el mapa extendido en el suelo, veinte cabezas distintas mirando el mismo
  territorio desconocido por primera vez» (guion, pág. 12, panel 1, ancho). Viñeta de grupo: sin mapa
  de composición no sale. Este mapa, visto desde arriba en diagonal: el mapa de tela como un
  rectángulo plano en el centro y, alrededor, un corro de gente sentada o arrodillada con la cabeza
  adelantada hacia el mapa; y una segunda fila detrás, también asomada.

USO
  .../arte-local/venv/bin/python mapa_p12.1.py          -> mapa_p12.1_depth.png (1216x832)
"""

import os

import numpy as np

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1216, 832, cam=(0.0, 0.0, 3.4), pitch_grados=42.0, vfov_grados=46.0)
e.piso()

MX, MY = 0.0, 3.9  # centro del mapa
e.losa(MX - 0.9, MY - 0.6, MX + 0.9, MY + 0.6, 0.02)  # el mapa de tela, extendido

# el corro alrededor del mapa, con la cabeza adelantada hacia él
for ang, r in [
    (180, 1.45),
    (150, 1.5),
    (120, 1.4),
    (90, 1.35),
    (60, 1.4),
    (30, 1.5),
    (0, 1.45),
    (215, 1.55),
    (-35, 1.55),
]:
    a = np.radians(ang)
    x, y = MX + r * np.cos(a), MY + r * np.sin(a)
    e.sentado(x, y, hacia=(MX - x, MY - y), inclinado=0.3)
# la segunda fila, detrás de la primera y también asomada (de pie, desde tan arriba, salían como
# columnas largas que la IA leería como pilares)
for ang, r in [(165, 2.35), (135, 2.4), (105, 2.3), (75, 2.3), (45, 2.4), (15, 2.35)]:
    a = np.radians(ang)
    x, y = MX + r * np.cos(a), MY + r * np.sin(a)
    e.sentado(x, y, hacia=(MX - x, MY - y), inclinado=0.2)

cielo = e.guardar(os.path.join(AQUI, "mapa_p12.1_depth.png"), lejos=25.0)
print("ok mapa_p12.1_depth.png", f"cielo {cielo:.2f}")
