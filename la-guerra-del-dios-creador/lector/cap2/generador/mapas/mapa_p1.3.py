"""Mapa de profundidad (cerca = blanco, lejos = negro) para p1.3 del capítulo 2: UN círculo de tiza en primer plano.

QUÉ VIÑETA ES
  Capítulo 2, página 1, viñeta 3 (detalle): el vigésimo círculo, el último, apenas empieza a brillar.
  Cartela: «Círculo 6. El último en encenderse.»

POR QUÉ HACE FALTA (07-10-2026)
  En la tanda a (semillas 2131-2133) la IA no dibujó ningún círculo: salieron piedra agrietada y
  rayos de luz. Es lo mismo que pasó en el capítulo 1 con los veinte círculos, que solo salieron con
  un mapa (arte-local/profundidad_circulos.py: cada círculo es un disco bajo sobre el piso). Aquí
  va uno solo, de cerca: un aro algo levantado sobre el piso (la línea de tiza), exagerado en alto
  para que el ControlNet lo vea (10 cm; en la imagen la tiza no tiene relieve), visto desde arriba
  y en diagonal, llenando casi todo el cuadro. El brillo débil y la tiza los pone el texto.

CÓMO
  Cámara a 1,7 m del piso, mirando 58° hacia abajo, campo vertical de 50°. Aro de 0,5 m de radio
  y 9 cm de ancho, con centro a 1,15 m delante de la cámara: entra entero, con piso alrededor.

USO
  .../arte-local/venv/bin/python mapa_p1.3.py   -> mapa_p1.3_depth.png (832x1216)
"""

import os

import numpy as np
from PIL import Image, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 832, 1216
cam = np.array([0.0, 0.0, 1.7])
pitch, vfov = np.radians(58.0), np.radians(50.0)
fwd = np.array([0.0, np.cos(pitch), -np.sin(pitch)])
right = np.array([1.0, 0.0, 0.0])
up = np.cross(right, fwd)
th = np.tan(vfov / 2)
tw = th * W / H
ys, xs = np.mgrid[0:H, 0:W]
u = (xs + 0.5) / W * 2 - 1
v = 1 - (ys + 0.5) / H * 2
d = fwd[None, None] + u[..., None] * tw * right + v[..., None] * th * up
d /= np.linalg.norm(d, axis=-1, keepdims=True)
best = np.full((H, W), np.inf)


def tomar(t, ok):
    global best
    best = np.minimum(best, np.where(ok & (t > 1e-3), t, np.inf))


def pared(cx, cy, r, z0, z1):
    ox, oy = cam[0] - cx, cam[1] - cy
    a = d[..., 0] ** 2 + d[..., 1] ** 2
    b = 2 * (ox * d[..., 0] + oy * d[..., 1])
    c = ox**2 + oy**2 - r**2
    disc = b * b - 4 * a * c
    ok = disc >= 0
    sq = np.sqrt(np.where(ok, disc, 0))
    for t in ((-b - sq) / (2 * a), (-b + sq) / (2 * a)):
        z = cam[2] + t * d[..., 2]
        tomar(t, ok & (z >= z0) & (z <= z1))


def tapa(cx, cy, z, r_max, r_min):
    dz = np.where(np.abs(d[..., 2]) > 1e-9, d[..., 2], -1e-9)
    t = (z - cam[2]) / dz
    px, py = cam[0] + t * d[..., 0] - cx, cam[1] + t * d[..., 1] - cy
    rr = px**2 + py**2
    tomar(t, (rr <= r_max**2) & (rr >= r_min**2))


# piso
dzf = np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
tomar(-cam[2] / dzf, d[..., 2] < -1e-6)
# el aro de tiza (exagerado en alto)
CX, CY, R, ANCHO, ALTO = 0.0, 1.15, 0.5, 0.09, 0.1
pared(CX, CY, R + ANCHO / 2, 0.0, ALTO)
pared(CX, CY, R - ANCHO / 2, 0.0, ALTO)
tapa(CX, CY, ALTO, R + ANCHO / 2, R - ANCHO / 2)

lejos = 8.0
inv = (1 / np.minimum(best, lejos) - 1 / lejos) / (1 / float(best.min()) - 1 / lejos)
g = np.clip(inv, 0, 1) ** 0.8
img = (
    Image.fromarray((g * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)).convert("RGB")
)
img.save(os.path.join(AQUI, "mapa_p1.3_depth.png"))
print("ok", W, H)
