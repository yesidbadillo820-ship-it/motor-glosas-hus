"""Mapa de profundidad para el reintento de p5.3 del capítulo 4: el Velo del Edén.

POR QUÉ (13-10-2026)
  «Una cortina de energía vertical que recorre el horizonte de un extremo a otro» (guion, pág. 5).
  En la primera tanda (5251-5253) la IA leyó «vertical curtain of energy» como un rayo de luz que baja
  del cielo (5251, 5252) o dibujó un planeta enorme (5253). Ninguna tiene la cortina de lado a lado.
  Este mapa le da la forma: una pared muy alta y apenas curva que cruza todo el fondo a unos 40 m,
  del suelo hasta casi arriba del cuadro (queda una franja de cielo), y delante, en la llanura, los cuatro de espaldas, chicos.
  (El muro es la cara interior de un anillo de 40 m de radio alrededor de la cámara: de frente se ve
  como una pared que se pierde a los dos lados.)

USO
  .../arte-local/venv/bin/python mapa_p5.3r.py          -> mapa_p5.3r_depth.png (1216x832)
"""

import os

from prim import Escena

AQUI = os.path.dirname(os.path.abspath(__file__))
e = Escena(1216, 832, cam=(0.0, 0.0, 1.7), pitch_grados=-2.0, vfov_grados=50.0)
e.piso(hasta=300.0)
# el Velo: una pared altísima a 40 m, de lado a lado, que deja una franja de cielo arriba
e.muro_anillo(0.0, -6.0, 46.0, 15.0, desde_dentro=True)
# los cuatro, de espaldas, delante de la cortina (separados para que se cuenten)
for x, y in ((-1.6, 10.0), (-0.6, 10.8), (0.4, 10.4), (1.4, 11.2)):
    e.de_pie(x, y, 1.75)

cielo = e.guardar(os.path.join(AQUI, "mapa_p5.3r_depth.png"), lejos=80.0)
print("ok mapa_p5.3r_depth.png", f"cielo {cielo:.2f}")
