"""Mapa de profundidad para p11.1 del capítulo 2: el grupo entero converge sobre el Cambiante Líder.

Primitivas tomadas de mapa_p9.1.py (y estas, de mapa_multitud.py).

POR QUÉ (08-10-2026)
  «Con la información de Alejandro, el grupo entero converge sobre el Cambiante Líder, dejando el
  resto de las copias sin nadie que las coordine» (guion, pág. 11, panel 1, ancho). En la tanda a
  (2411) salieron bloques de piedra vistos desde arriba con figuritas encima: sin el grupo ni el
  líder. Una viñeta de grupo sin mapa no sale (igual que la de los veinte del capítulo 1).

CÓMO
  Cámara alta (2,7 m, 17° hacia abajo, campo vertical de 40°), detrás del grupo. El líder, de pie en
  el centro a 7,5 m. Alrededor, en media luna y más cerca de la cámara, cinco siluetas que se le
  vienen encima, cada una con su forma: Alejandro con capa (más ancho), Boudica (alta), Juana (más
  baja), Musashi con moño y Catalina con sombrero de ala ancha. La columna del centro queda libre
  para que el líder se vea. Al fondo, copias quietas y dispersas, a 12-18 m.

USO
  .../arte-local/venv/bin/python mapa_p11.1.py          -> mapa_p11.1_depth.png (1216x832)
"""

import os

import numpy as np
from PIL import Image, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 1216, 832
LEJOS = False
cam = np.array([0.0, 0.0, 2.7])
pitch = np.radians(17.0)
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

# el Cambiante Líder, en el centro
figura(0.0, 7.5, 1.76)
# el grupo, en media luna, más cerca de la cámara; la columna del centro queda libre
figura(-2.5, 5.4, 1.85)  # Alejandro, con capa: la capa lo ensancha
tronco(-2.5, 5.4, 0.42, 0.3, 0.2, 0.05, 0.8 * 1.85)
figura(-1.3, 4.5, 1.86)  # Boudica, alta
figura(-0.95, 6.4, 1.62)  # Juana, más baja, ya cerca del líder
figura(1.3, 4.6, 1.72)  # Catalina, con sombrero de ala ancha
elipsoide((1.3, 4.6, 1.72 * 0.94 + 0.1), (0.3, 0.3, 0.025))  # ala
elipsoide((1.3, 4.6, 1.72 * 0.94 + 0.15), (0.12, 0.12, 0.07))  # copa
figura(2.5, 5.5, 1.82)  # Musashi
elipsoide((2.5, 5.52, 1.82 * 0.94 + 0.14), (0.05, 0.05, 0.06))  # moño
# las copias, quietas y dispersas al fondo
for x, y in [
    (-5.5, 12.0),
    (-3.4, 14.5),
    (-1.6, 12.8),
    (1.9, 13.4),
    (3.8, 12.2),
    (5.6, 15.0),
    (-6.4, 16.5),
    (0.4, 17.5),
    (6.8, 18.0),
]:
    figura(x, y, 1.76)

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
).save(os.path.join(AQUI, "mapa_p11.1_depth.png"))
print("ok mapa_p11.1_depth.png", f"cielo {cielo.mean():.2f}")
