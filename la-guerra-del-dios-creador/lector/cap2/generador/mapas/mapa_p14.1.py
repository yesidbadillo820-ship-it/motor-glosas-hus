"""Mapa de profundidad para p14.1 del capítulo 2 (splash final): el anillo al amanecer, con los que
pelearon sentados, cansados.

Primitivas tomadas de mapa_p9.1.py (y estas, de mapa_multitud.py).

PARA QUÉ (08-10-2026, preparado por si la tanda a no sale)
  «Vista amplia del anillo de Fortaleza Cero al amanecer (...) ilumina sus caras cansadas» (guion,
  pág. 14, splash). Es una viñeta de grupo de página entera: sin mapa salen amontonados o como
  paisaje. Este mapa, vertical: arriba, cielo (el sol bajo lo pone el texto); al fondo, la cara de
  adentro del muro del anillo, baja y curva; en el suelo, siete figuras sentadas y dos de pie,
  sueltas, de cerca a lejos.

USO
  .../arte-local/venv/bin/python mapa_p14.1.py          -> mapa_p14.1_depth.png (832x1216)
"""

import os

import numpy as np
from PIL import Image, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 832, 1216
LEJOS = False
cam = np.array([0.0, 0.0, 2.4])
pitch = np.radians(12.0)
vfov = np.radians(50.0)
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


def muro_anillo(cy, radio, alto):
    """La cara de adentro del muro del anillo: cilindro vertical de centro (0, cy) y ese radio, visto
    desde dentro (la cámara está dentro del anillo), de 0 a «alto» metros."""
    ox, oy = cam[0], cam[1] - cy
    dx, dy = d[..., 0], d[..., 1]
    A = dx * dx + dy * dy
    B = 2 * (ox * dx + oy * dy)
    C = ox * ox + oy * oy - radio * radio
    disc = B * B - 4 * A * C
    ok = disc >= 0
    t = (-B + np.sqrt(np.where(ok, disc, 0))) / (2 * np.where(A > 1e-9, A, 1e-9))
    z = cam[2] + t * d[..., 2]
    tomar(t, ok & (z >= 0) & (z <= alto))


def sentado(x, y):
    """Alguien sentado en el suelo, cansado: las piernas como un bulto bajo, el cuerpo y la cabeza."""
    elipsoide((x, y - 0.25, 0.14), (0.32, 0.38, 0.14))
    tronco(x, y, 0.27, 0.2, 0.16, 0.1, 0.82)
    elipsoide((x, y, 0.8), (0.22, 0.14, 0.1))
    elipsoide((x, y, 0.97), (0.095, 0.11, 0.12))


# piso
dzf = np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
t_piso = -cam[2] / dzf
tomar(t_piso, (d[..., 2] < -1e-6) & (t_piso < 120))

muro_anillo(12.0, 15.0, 3.0)
# En vertical se ve poco de ancho (a 4 m, ±1,1 m): las figuras van cerca del eje, de cerca a lejos.
for x, y in [(-0.55, 3.4), (0.6, 3.9), (0.1, 6.2), (-1.4, 7.4), (1.5, 8.2), (-0.4, 9.5)]:
    sentado(x, y)
figura(1.1, 5.6, 1.82)  # de pie, mirando el amanecer
figura(-0.9, 5.0, 1.72)
elipsoide((-0.9, 5.0, 1.72 * 0.94 + 0.1), (0.3, 0.3, 0.025))  # el sombrero de Catalina
elipsoide((-0.9, 5.0, 1.72 * 0.94 + 0.15), (0.12, 0.12, 0.07))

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
).save(os.path.join(AQUI, "mapa_p14.1_depth.png"))
print("ok mapa_p14.1_depth.png", f"cielo {cielo.mean():.2f}")
