"""Mapas de profundidad (cerca = blanco) de una MULTITUD de figuras iguales que avanzan de frente.

PARA QUÉ (07-10-2026, capítulo 2)
  p3.1: «Las siluetas ya están lo bastante cerca para distinguirse: todas tienen el mismo rostro».
  En la tanda a (2171-2173) la IA no dibujó una multitud: cabezas flotando, una cara gigante en el
  cielo, una figura sola. Con solo texto no arma «una fila delante y muchas filas detrás». Este mapa
  pone figuras de pie, todas de frente, en filas que se alejan: la primera fila cerca (cortada a la
  altura del pecho, para que se vean las caras), y cada fila más chica y más apretada. Sin muros ni
  cielo con formas: arriba, una franja de cielo (0) sobre la fortaleza lejana, apenas una línea.

  Sirve también para p1.1 (la marcha de lejos) con otra cámara: --lejos.

CÓMO
  Cámara a 1,6 m (altura de los ojos), mirando 4° hacia abajo, campo vertical de 40°. Cada figura:
  cabeza (elipsoide), cuello, hombros y cuerpo envuelto en tela (cilindro elíptico que se ensancha
  hacia abajo), todas de 1,75 m, de frente. Filas a 1,6 · 3,2 · 5 · 7,5 · 10 · 14 · 19 · 25 m.

USO
  .../arte-local/venv/bin/python mapa_multitud.py          -> mapa_p3.1_depth.png (1216x832)
"""

import os
import sys

import numpy as np
from PIL import Image, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 1216, 832
LEJOS = "--lejos" in sys.argv
# --suave (09-10-2026, para c02_p3.1r2): desenfoque 2,5 en vez de 1,0 y la primera fila a 2,2 m en vez de 1,6.
# Con 1,0, de cerca, los bordes escalonados de las rodajas de cada cuerpo salían como vendas de momia, y las
# cabezas de la primera fila, tan grandes, sin cara (c02_p3.1r, 2174-2175). Sin --suave, todo sale igual que antes.
SUAVE = "--suave" in sys.argv
cam = np.array([0.0, 0.0, 1.6 if not LEJOS else 4.0])
pitch = np.radians(4.0 if not LEJOS else 9.0)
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
# muralla lejana, baja (solo una línea en el horizonte)
if not LEJOS:
    ok = d[..., 1] > 1e-6
    t = np.where(ok, 60.0 / np.where(ok, d[..., 1], 1), np.inf)
    z = cam[2] + t * d[..., 2]
    tomar(t, ok & (z <= 5.0))

rng = np.random.default_rng(31)
filas = (
    [1.6, 3.2, 5.0, 7.5, 10.0, 14.0, 19.0, 25.0]
    if not LEJOS
    else [8, 11, 15, 20, 26, 33, 42, 54, 68]
)
if SUAVE:
    filas[0] = 2.2
for i, y in enumerate(filas):
    medio_ancho = np.tan(np.radians(40.0) / 2) * W / H * y * 1.15
    paso = 0.75 if i < 2 else 0.62
    n = int(2 * medio_ancho / paso) + 1
    off = (i % 2) * paso / 2
    for k in range(n):
        x = -medio_ancho + off + k * paso + rng.uniform(-0.08, 0.08) * (3 if LEJOS else 1)
        if i == 0 and abs(x) < 0.25:
            x += 0.4  # que la primera fila no tape el centro con una sola cara enorme
        figura(
            x, y + rng.uniform(-0.25, 0.25) * (3 if LEJOS else 1), 1.75 + rng.uniform(-0.04, 0.04)
        )  # de lejos, desparejos: no un desfile

cielo = ~np.isfinite(best)
lejos = 80.0
inv = (1 / np.where(cielo, lejos, np.minimum(best, lejos)) - 1 / lejos) / (
    1 / float(best[~cielo].min()) - 1 / lejos
)
g = np.clip(inv, 0, 1) ** 0.75
g[cielo] = 0
nombre = (
    "mapa_p1.1_depth.png" if LEJOS else ("mapa_p3.1b_depth.png" if SUAVE else "mapa_p3.1_depth.png")
)
Image.fromarray((g * 255).astype(np.uint8)).filter(
    ImageFilter.GaussianBlur(2.5 if SUAVE else 1.0)
).convert("RGB").save(os.path.join(AQUI, nombre))
print("ok", nombre, f"cielo {cielo.mean():.2f}")
