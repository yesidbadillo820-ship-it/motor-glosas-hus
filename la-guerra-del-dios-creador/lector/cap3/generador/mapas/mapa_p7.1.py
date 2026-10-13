"""Mapa de profundidad para p7.1 del capítulo 3: Simo Häyhä, casi invisible al fondo del grupo.

PARA QUÉ (10-10-2026, para el reintento p7.1r)
  «Un hombre pequeño, de rasgos finlandeses, casi invisible al fondo del grupo, que nadie había
  notado hasta que habla por primera vez» (guion, pág. 7, panel 1). En la tanda a (3281-3283) salió
  solo, en primer plano o detrás de un poste, nunca detrás de la gente. Este mapa, vertical y a la
  altura de los ojos de alguien sentado: dos espaldas grandes en primer plano, a los lados, y entre
  ellas, al fondo, una figura sentada más chica (él), con otros dos sentados más atrás.

USO
  .../arte-local/venv/bin/python mapa_p7.1.py          -> mapa_p7.1_depth.png (832x1216)
"""

import os

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(832, 1216, cam=(0.0, 0.0, 1.35), pitch_grados=9.0, vfov_grados=44.0)
e.piso(hasta=40.0)
e.muro_anillo(0.0, 3.0, 9.0, 4.0)  # el muro del anillo, detrás
e.sentado(-0.42, 2.1, hacia=(0.0, 1.0))  # espalda grande, izquierda
e.sentado(0.48, 2.3, hacia=(0.0, 1.0))  # espalda grande, derecha
e.sentado(0.04, 4.6, hacia=(0.0, -1.0))  # él, al fondo, de frente, entre las dos espaldas
e.sentado(-1.4, 5.6, hacia=(0.6, -1.0))
e.sentado(1.5, 5.9, hacia=(-0.6, -1.0))

# desenfoque 4: de cerca, las espaldas mostraban las rodajas (el riesgo de las «momias» del capítulo 2)
cielo = e.guardar(os.path.join(AQUI, "mapa_p7.1_depth.png"), lejos=20.0, desenfoque=4.0)
print("ok mapa_p7.1_depth.png", f"cielo {cielo:.2f}")
