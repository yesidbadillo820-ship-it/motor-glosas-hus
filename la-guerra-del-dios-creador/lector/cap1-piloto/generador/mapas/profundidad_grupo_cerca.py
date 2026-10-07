"""v2, cámara más cerca y más baja (07-10, 05:20): en la v1 las veinte figuras salían diminutas para una página completa.
Mapa de profundidad (cerca = blanco) para p11.1: los veinte resucitados de pie, dispersos por el anillo.

07-10-2026: con solo texto, la IA ponía multitudes o una figura flotando, sin círculos
en el suelo. Aquí hay seis círculos bajos en fila, cada uno con una figura de pie
(cuerpo, cabeza): una con lanza, una con espada corta, una con estandarte enrollado
y otra con los puños cerrados (brazos abajo), más dos a medio formar (solo el
cuerpo bajo). Al fondo, la muralla curva. 1344x768.
"""

import os

import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 832, 1216
cam = np.array([0.0, -50.0, 17.0])
pitch = np.radians(16.0)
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
O = cam
best = np.full((H, W), np.inf)


def tomar(t, ok):
    global best
    best = np.minimum(best, np.where(ok & (t > 1e-3), t, np.inf))


def cilindro(cx, cy, r, z0, z1, tapa=True):
    ox, oy = O[0] - cx, O[1] - cy
    a = d[..., 0] ** 2 + d[..., 1] ** 2
    b = 2 * (ox * d[..., 0] + oy * d[..., 1])
    c = ox**2 + oy**2 - r**2
    disc = b * b - 4 * a * c
    okd = disc >= 0
    sq = np.sqrt(np.where(okd, disc, 0))
    for t in ((-b - sq) / (2 * a), (-b + sq) / (2 * a)):
        z = O[2] + t * d[..., 2]
        tomar(t, okd & (z >= z0) & (z <= z1))
    if tapa:
        t = (z1 - O[2]) / np.where(np.abs(d[..., 2]) > 1e-9, d[..., 2], -1e-9)
        px, py = O[0] + t * d[..., 0] - cx, O[1] + t * d[..., 1] - cy
        tomar(t, px**2 + py**2 <= r**2)


def esfera(cx, cy, cz, r):
    oc = O - np.array([cx, cy, cz])
    b = 2 * (d @ oc)
    c = oc @ oc - r * r
    disc = b * b - 4 * c
    ok = disc >= 0
    t = (-b - np.sqrt(np.where(ok, disc, 0))) / 2
    tomar(t, ok)


# suelo
t = -O[2] / np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
tomar(t, d[..., 2] < -1e-6)
# muralla anular con torres (la cámara mira desde fuera y arriba, por encima del muro cercano)
for r in (53.0, 47.0):
    cilindro(0.0, 0.0, r, 0, 9.0, tapa=False)
for k in range(8):
    a_ = 2 * np.pi * k / 8 + np.pi / 8
    cilindro(50.0 * np.cos(a_), 50.0 * np.sin(a_), 5.0, 0, 17.0)
# veinte figuras dispersas, a distancias y orientaciones distintas; una en el centro, más adelante
rng = np.random.default_rng(20)
pos = [(0.0, -10.0)]
while len(pos) < 20:
    x, y = rng.uniform(-36, 36), rng.uniform(-34, 34)
    if x * x + y * y < 38**2 and all((x - a) ** 2 + (y - b) ** 2 > 7.5**2 for a, b in pos):
        pos.append((x, y))
for i, (x, y) in enumerate(pos):
    alto = 4.8 if i else 5.2
    cilindro(x, y, 0.85, 0, alto)
    esfera(x, y, alto + 0.65, 0.6)
    cilindro(x - 1.05, y, 0.3, 2.2, alto - 0.3)
    cilindro(x + 1.05, y, 0.3, 2.2, alto - 0.3)
    if i % 4 == 1:
        cilindro(x + 1.4, y, 0.12, 0, alto + 3.0)  # lanza o asta

cielo = ~np.isfinite(best)
dmin = np.nanmin(best[~cielo])
dmax = 4.5 * dmin
inv = (1 / np.where(cielo, dmax, best) - 1 / dmax) / (1 / dmin - 1 / dmax)
inv = np.clip(inv, 0, 1)
inv[cielo] = 0
Image.fromarray((inv * 255).astype(np.uint8)).convert("RGB").save(
    os.path.join(AQUI, "control", "p11-1_cerca_depth.png")
)
print("ok", round(float(dmin), 1), round(float(cielo.mean()), 3))
