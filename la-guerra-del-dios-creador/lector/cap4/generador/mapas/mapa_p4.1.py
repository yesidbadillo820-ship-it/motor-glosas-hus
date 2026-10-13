"""Mapa de profundidad para p4.1 del capítulo 4 (splash): los cuatro parten.

PARA QUÉ (12-10-2026)
  «Los cuatro —Alejandro, Juana, Leónidas, Catalina— cruzando el borde exterior de Fortaleza Cero,
  alejándose hacia el horizonte mientras el resto de los diecisiete los observa partir en silencio»
  (guion, pág. 4, splash). Lección de los capítulos 2 y 3: los grupos no salen sin mapa. Este mapa,
  vertical: la cámara en el borde del anillo, a la altura de un hombre; abajo, un parapeto bajo de
  piedra con cinco figuras de pie mirando hacia afuera (dos a la izquierda, tres a la derecha, a los lados del cuadro); en el
  medio, los cuatro de espaldas, separados, caminando hacia el horizonte; arriba, el cielo.

USO
  .../arte-local/venv/bin/python mapa_p4.1.py          -> mapa_p4.1_depth.png (832x1216)
"""

import os

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(832, 1216, cam=(0.0, 0.0, 2.3), pitch_grados=6.0, vfov_grados=58.0)
e.piso(hasta=300.0)
# el parapeto del borde del anillo, abajo
for k in range(16):
    e.elipsoide((-2.6 + 0.35 * k, 3.6, 0.3), (0.22, 0.2, 0.3))
# los que miran partir, de pie junto al parapeto
for x, y in ((-1.45, 4.3), (-1.05, 4.6), (1.0, 4.5), (1.35, 4.2), (1.7, 4.7)):
    e.de_pie(x, y, 1.75)
# los cuatro, de espaldas, alejándose (escalonados para que no se tapen)
for x, y in ((-0.75, 11.0), (-0.25, 11.6), (0.3, 11.2), (0.8, 11.9)):
    e.de_pie(x, y, 1.75)

cielo = e.guardar(os.path.join(AQUI, "mapa_p4.1_depth.png"), lejos=60.0)
print("ok mapa_p4.1_depth.png", f"cielo {cielo:.2f}")
