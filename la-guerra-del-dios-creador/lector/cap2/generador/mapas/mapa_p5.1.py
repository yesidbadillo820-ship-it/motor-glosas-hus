"""Mapa de profundidad para p5.1 del capítulo 2: la multitud de COPIAS (Nereas, Alejandros, Boudicas).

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
W, H = 1344, 768
LEJOS = False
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


QUE = """
POR QUÉ (07-10-2026)
  En la tanda a (2231-2233) salieron multitudes de siluetas y paisajes raros, sin que se reconozca
  ninguna copia. El guion pide «una docena de Nereas, una docena de Alejandros, incluso varias copias
  de la propia Boudica, todas avanzando, todas hablando a la vez». Este mapa pone una primera fila
  cerca que alterna las tres siluetas (la anciana baja con moño; el hombre alto con hombreras y manto;
  la mujer alta con la melena que le cae por la espalda) y, detrás, la multitud de figuras iguales.
"""

# piso
dzf = np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
t_piso = -cam[2] / dzf
tomar(t_piso, (d[..., 2] < -1e-6) & (t_piso < 120))


def nerea(x, y):
    figura(x, y, 1.5)
    elipsoide((x, y + 0.03, 1.5 * 0.94 + 0.13), (0.075, 0.075, 0.07))  # moño en lo alto


def alejandro(x, y):
    figura(x, y, 1.8)
    for s_ in (-1, 1):
        elipsoide((x + s_ * 0.24, y, 1.8 * 0.83), (0.11, 0.12, 0.08))  # hombreras
    tronco(x, y + 0.08, 0.42, 0.26, 0.12, 0.05, 0.8 * 1.8)  # manto detrás


def boudica(x, y):
    figura(x, y, 1.8)
    tronco(
        x, y + 0.07, 0.17, 0.14, 0.07, 1.8 * 0.6, 1.8 * 0.92
    )  # melena larga por la espalda (no pasa de la coronilla)
    for s_ in (-1, 1):
        elipsoide(
            (x + s_ * 0.13, y + 0.02, 1.8 * 0.86), (0.06, 0.06, 0.14)
        )  # mechones sueltos a los lados


rng = np.random.default_rng(37)
tipos = [nerea, alejandro, boudica]
y0 = 2.2
xs_ = np.linspace(-2.1, 2.1, 7)
for k, x in enumerate(xs_):
    tipos[(k + 1) % 3](x + rng.uniform(-0.1, 0.1), y0 + rng.uniform(-0.3, 0.3))
for i, y in enumerate([4.0, 6.0, 8.5, 11.5, 15.0, 20.0, 26.0]):
    medio_ancho = np.tan(np.radians(40.0) / 2) * W / H * y * 1.15
    paso = 0.62
    n = int(2 * medio_ancho / paso) + 1
    for k in range(n):
        x = -medio_ancho + (i % 2) * paso / 2 + k * paso + rng.uniform(-0.15, 0.15)
        tipos[(k + i) % 3](x, y + rng.uniform(-0.3, 0.3))

cielo = ~np.isfinite(best)
lejos = 80.0
inv = (1 / np.where(cielo, lejos, np.minimum(best, lejos)) - 1 / lejos) / (
    1 / float(best[~cielo].min()) - 1 / lejos
)
g = np.clip(inv, 0, 1) ** 0.75
g[cielo] = 0
# 09-10-2026: desenfoque 2,5 (era 1,0). Con 1,0, de cerca, los bordes escalonados de las rodajas de cada cuerpo salían como vendas de momia (c02_p3.1r, 2174-2175).
Image.fromarray((g * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5)).convert(
    "RGB"
).save(os.path.join(AQUI, "mapa_p5.1_depth.png"))
print("ok mapa_p5.1_depth.png", f"cielo {cielo.mean():.2f}")
