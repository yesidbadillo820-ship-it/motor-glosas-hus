"""Mapa de profundidad para p7.3 del capítulo 3: Nakano Takeko sentada con mujeres de su escuadrón.

PARA QUÉ (10-10-2026, para el reintento p7.3r)
  «Nakano Takeko, sentada junto a un grupo pequeño de mujeres —algunas de su propio escuadrón,
  resucitadas junto a ella—, interviene con una voz calmada pero firme» (guion, pág. 7, panel 3). En la
  tanda a (3301-3303) salió sola: el escuadrón no aparece. Este mapa, horizontal: ella sentada un poco a
  la izquierda del centro, más cerca, y tres mujeres sentadas a su lado y detrás, a la derecha.

USO
  .../arte-local/venv/bin/python mapa_p7.3.py          -> mapa_p7.3_depth.png (1216x832)
"""

import os

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1216, 832, cam=(0.0, 0.0, 1.3), pitch_grados=8.0, vfov_grados=40.0)
e.piso(hasta=40.0)
e.muro_anillo(0.0, 2.0, 9.0, 4.0)  # el muro del anillo, detrás
e.sentado(-0.55, 2.6, hacia=(0.3, -1.0))  # ella, más cerca
e.sentado(0.45, 3.1, hacia=(-0.3, -1.0))  # su escuadrón, a su lado y detrás
e.sentado(1.15, 3.6, hacia=(-0.5, -1.0))
e.sentado(0.2, 4.1, hacia=(-0.2, -1.0))

cielo = e.guardar(os.path.join(AQUI, "mapa_p7.3_depth.png"), lejos=20.0, desenfoque=3.5)
print("ok mapa_p7.3_depth.png", f"cielo {cielo:.2f}")
