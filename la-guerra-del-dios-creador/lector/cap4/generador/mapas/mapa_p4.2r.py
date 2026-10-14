"""Mapa de profundidad para el reintento de p4.2 del capítulo 4: la tierra cansada.

POR QUÉ (13-10-2026)
  La indicación pide «four tiny figures walking in a line», pero la IA no cuenta: en la primera
  tanda (5211-5213) salieron dos figuras (5211, una pareja en un sendero entre árboles muertos), un
  adulto con un niño (5212) o ocho (5213). Lección de los capítulos 2 y 3: los grupos no salen sin
  mapa. Este mapa es horizontal y casi a ras del suelo: una llanura abierta y, en el centro, los
  cuatro de espaldas, en fila y un poco en diagonal, a 11-16 m y bien separados, chicos pero contables; la cámara un poco alta, para que la tierra
  ocupe casi todo el cuadro.

USO
  .../arte-local/venv/bin/python mapa_p4.2r.py          -> mapa_p4.2r_depth.png (1216x832)
"""

import os

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1216, 832, cam=(0.0, 0.0, 2.6), pitch_grados=7.0, vfov_grados=44.0)
e.piso(hasta=300.0)
# los cuatro, de espaldas, en fila y un poco en diagonal (separados para que se cuenten)
for x, y in ((-1.9, 11.0), (-0.8, 12.6), (0.3, 14.0), (1.4, 15.6)):
    e.de_pie(x, y, 1.75)

cielo = e.guardar(os.path.join(AQUI, "mapa_p4.2r_depth.png"), lejos=80.0)
print("ok mapa_p4.2r_depth.png", f"cielo {cielo:.2f}")
