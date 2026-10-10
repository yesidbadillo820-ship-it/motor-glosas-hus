"""Mapa de profundidad para p9.1 del capítulo 2: Musashi en el centro y TRES Cambiantes alrededor.

Primitivas tomadas de mapa_multitud.py.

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

import numpy as np
from PIL import Image, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 832, 1216
LEJOS = False
cam = np.array([0.0, 0.0, 2.2])
pitch = np.radians(14.0)
vfov = np.radians(46.0)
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


QUE = """
POR QUÉ (08-10-2026)
  En la tanda a (2351-2353) Musashi salió bien, pero no los tres Cambiantes que lo rodean: estatuas
  con caras, cabezas flotando en el cielo, una roca. El guion pide «Musashi se enfrenta a tres
  Cambiantes a la vez». Este mapa pone a Musashi de cuerpo entero en el centro, a 4,4 m, y tres
  figuras envueltas en tela alrededor de él: una a cada lado, algo más cerca y dentro del cuadro, y una detrás. Cámara
  un poco alta (2,2 m, 14° hacia abajo) para que se vea el suelo entre ellos.
"""

# piso
dzf = np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
t_piso = -cam[2] / dzf
tomar(t_piso, (d[..., 2] < -1e-6) & (t_piso < 120))

# Musashi en el centro (algo más alto y angosto: kimono), con la melena atada arriba
figura(0.0, 4.4, 1.82)
elipsoide((0.0, 4.42, 1.82 * 0.94 + 0.14), (0.05, 0.05, 0.06))  # moño
# los tres Cambiantes alrededor
figura(-0.78, 3.5, 1.76)
figura(0.82, 3.7, 1.76)
figura(0.42, 6.4, 1.76)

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
).save(os.path.join(AQUI, "mapa_p9.1_depth.png"))
print("ok mapa_p9.1_depth.png", f"cielo {cielo.mean():.2f}")
