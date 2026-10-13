"""Mapa de profundidad para p6.1 del capítulo 3: Khalid, Yi Sun-sin y Ricardo I alrededor del fuego.

PARA QUÉ (10-10-2026, para el reintento p6.1r)
  «Un silencio incómodo. Varios de los presentes —Khalid ibn al-Walid, Yi Sun-sin, Ricardo I—
  intercambian miradas» (guion, pág. 6, panel 1, ancho). En la tanda a (3251-3253) salieron dos
  personas, no tres (dos ancianos de turbante; una muchacha con cruz y un anciano; dos encapuchados).
  Este mapa pone a los tres sentados alrededor de una fogata baja, a media distancia: uno a cada lado
  y uno al fondo, en el medio, para que el texto diga quién va dónde.

USO
  .../arte-local/venv/bin/python mapa_p6.1.py          -> mapa_p6.1_depth.png (1216x832)
"""

import os

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1216, 832, cam=(0.0, 0.0, 1.55), pitch_grados=11.0, vfov_grados=40.0)
e.piso(hasta=40.0)
e.muro_anillo(0.0, 2.0, 9.0, 4.0)  # el muro del anillo, detrás
FX, FY = 0.0, 3.1
e.elipsoide((FX, FY, 0.08), (0.35, 0.35, 0.1))  # la fogata, baja: no tapa al del medio
e.elipsoide((FX, FY, 0.2), (0.14, 0.14, 0.16))
e.sentado(-1.15, 3.2, hacia=(1.0, 0.0))  # izquierda: Khalid
e.sentado(0.0, 4.45, hacia=(0.0, -1.0))  # al fondo, en el medio: Ricardo
e.sentado(1.15, 3.3, hacia=(-1.0, 0.0))  # derecha: Yi Sun-sin

cielo = e.guardar(os.path.join(AQUI, "mapa_p6.1_depth.png"), lejos=20.0, desenfoque=3.0)
print("ok mapa_p6.1_depth.png", f"cielo {cielo:.2f}")
