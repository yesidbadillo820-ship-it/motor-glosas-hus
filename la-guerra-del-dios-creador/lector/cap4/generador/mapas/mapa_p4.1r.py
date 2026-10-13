"""Mapa de profundidad para el reintento de p4.1 del capítulo 4 (splash): los cuatro parten.

POR QUÉ (13-10-2026)
  En la primera tanda (5201-5203) los cinco que miran partir, de pie junto al parapeto a unos 4 m,
  salieron como pilares y jarrones: a esa distancia la silueta de una persona de pie se lee como un
  poste. Y los cuatro, a 11-12 m, quedaron diminutos. Este mapa pone la cámara detrás de los que
  miran: dos de ellos cerca, a los lados de abajo, con la cámara un poco más alta que sus cabezas
  (cabeza y hombros de espaldas, grandes); el parapeto bajo un poco más allá; y los cuatro a 7-9 m, más grandes y más separados, de
  espaldas, caminando hacia el horizonte.

USO
  .../arte-local/venv/bin/python mapa_p4.1r.py          -> mapa_p4.1r_depth.png (832x1216)
"""

import os

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(832, 1216, cam=(0.0, 0.0, 2.15), pitch_grados=9.0, vfov_grados=56.0)
e.piso(hasta=300.0)
# dos de los que miran partir, muy cerca y a los lados: solo cabeza y hombros entran en el cuadro
e.de_pie(-0.7, 1.9, 1.8)
e.de_pie(0.72, 2.2, 1.74)
# el parapeto bajo del borde del anillo
for k in range(16):
    e.elipsoide((-2.7 + 0.36 * k, 3.9, 0.28), (0.22, 0.2, 0.28))
# los cuatro, de espaldas, alejándose (escalonados para que no se tapen)
for x, y in ((-1.0, 7.6), (-0.35, 8.4), (0.35, 7.9), (1.0, 8.8)):
    e.de_pie(x, y, 1.75)

cielo = e.guardar(os.path.join(AQUI, "mapa_p4.1r_depth.png"), lejos=60.0)
print("ok mapa_p4.1r_depth.png", f"cielo {cielo:.2f}")
