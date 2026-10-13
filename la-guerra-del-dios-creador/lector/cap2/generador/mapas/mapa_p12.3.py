"""Mapa de profundidad para p12.3 del capítulo 2: silencio; los que pelearon se miran entre sí.

Primitivas tomadas de mapa_p11.1.py.

PARA QUÉ (08-10-2026, preparado por si la tanda a no sale)
  «Silencio. Los veinte —los que participaron en el combate y los que observaron desde lejos— se
  miran entre sí, respirando agitados» (guion, pág. 12, panel 3, ancho). Las viñetas de grupo sin mapa
  salen amontonadas o como paisaje (capítulo 1, p11.1; capítulo 2, p11.1). Este mapa pone siete
  figuras de pie, sueltas, en un corro abierto con el centro vacío (se miran unas a otras, nadie a
  cámara), y más atrás, a los lados, otras más chicas: los que miraban desde lejos.

USO
  .../arte-local/venv/bin/python mapa_p12.3.py          -> mapa_p12.3_depth.png (1216x832)
"""

import os

import numpy as np
from PIL import Image, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 1216, 832
LEJOS = False
cam = np.array([0.0, 0.0, 2.2])
pitch = np.radians(13.0)
vfov = np.radians(40.0)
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


def elipsoide(c, r):
    oc = (cam - np.asarray(c, float)) / r
    dd = d / r
    a = np.einsum("hwk,hwk->hw", dd, dd)
    b = 2 * (dd @ oc)
    cc = oc @ oc - 1
    disc = b * b - 4 * a * cc
    ok = disc >= 0
    tomar((-b - np.sqrt(np.where(ok, disc, 0))) / (2 * a), ok)


def tronco(cx, cy, a0, a1, b, z0, z1, pasos=28):
    """Cuerpo envuelto en tela: rodajas de cilindro elíptico, de ancho a0 (abajo) a a1 (arriba)."""
    for k in range(pasos):
        za, zb = z0 + (z1 - z0) * k / pasos, z0 + (z1 - z0) * (k + 1) / pasos
        a = a0 + (a1 - a0) * (k + 0.5) / pasos
        ox, oy = (cam[0] - cx) / a, (cam[1] - cy) / b
        dx, dy = d[..., 0] / a, d[..., 1] / b
        A = dx * dx + dy * dy
        B = 2 * (ox * dx + oy * dy)
        C = ox * ox + oy * oy - 1
        disc = B * B - 4 * A * C
        ok = disc >= 0
        t = (-B - np.sqrt(np.where(ok, disc, 0))) / (2 * A)
        z = cam[2] + t * d[..., 2]
        tomar(t, ok & (z >= za) & (z <= zb))


def figura(x, y, alto=1.75):
    tronco(x, y, 0.3, 0.22, 0.16, 0.0, 0.82 * alto)
    elipsoide((x, y, 0.81 * alto), (0.23, 0.15, 0.11))  # hombros redondeados, bajo la tela
    elipsoide((x, y, 0.885 * alto), (0.055, 0.055, 0.06))  # cuello
    elipsoide((x, y, 0.94 * alto), (0.095, 0.11, 0.125))  # cabeza calva


# piso
dzf = np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
t_piso = -cam[2] / dzf
tomar(t_piso, (d[..., 2] < -1e-6) & (t_piso < 120))

# el corro, con el centro vacío
for x, y, alto in [
    (-2.6, 5.2, 1.85),
    (-1.5, 6.9, 1.84),
    (-0.2, 7.6, 1.62),
    (1.3, 7.1, 1.82),
    (2.6, 5.6, 1.72),
    (-1.1, 4.3, 1.86),
    (1.4, 4.6, 1.76),
]:
    figura(x, y, alto)
elipsoide((2.6, 5.6, 1.72 * 0.94 + 0.1), (0.3, 0.3, 0.025))  # el sombrero de Catalina
elipsoide((2.6, 5.6, 1.72 * 0.94 + 0.15), (0.12, 0.12, 0.07))
# los que miraban desde lejos, a los lados
for x, y in [(-5.8, 11.0), (-4.4, 13.0), (4.6, 11.5), (6.0, 13.5), (-7.0, 15.0), (7.2, 15.5)]:
    figura(x, y, 1.75)

cielo = ~np.isfinite(best)
lejos = 60.0
inv = (1 / np.where(cielo, lejos, np.minimum(best, lejos)) - 1 / lejos) / (
    1 / float(best[~cielo].min()) - 1 / lejos
)
g = np.clip(inv, 0, 1) ** 0.75
g[cielo] = 0
# 09-10-2026: desenfoque 2,5 (era 1,0). Con 1,0, de cerca, los bordes escalonados de las rodajas de cada cuerpo salían como vendas de momia (c02_p3.1r, 2174-2175).
Image.fromarray((g * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5)).convert(
    "RGB"
).save(os.path.join(AQUI, "mapa_p12.3_depth.png"))
print("ok mapa_p12.3_depth.png", f"cielo {cielo.mean():.2f}")
