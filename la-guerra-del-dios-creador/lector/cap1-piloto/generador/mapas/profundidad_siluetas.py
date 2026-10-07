"""Mapa de profundidad (cerca = blanco) para p3.2: siluetas que se forman DENTRO de los círculos.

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
W, H = 1344, 768
cam = np.array([0.0, -24.0, 5.5])
pitch = np.radians(5.0)
vfov = np.radians(36.0)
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
# muralla curva al fondo (anillo grande centrado delante de la cámara)
CY = -20.0  # la cámara queda DENTRO del anillo: la muralla se ve solo al fondo
for r in (46.0, 40.0):
    cilindro(0.0, CY, r, 0, 12.0, tapa=False)
# seis círculos con figuras
fig = [
    (-15, 6, "lanza"),
    (-9, 2, "espada"),
    (-3, 4, "puños"),
    (3, 1, "estandarte"),
    (9, 5, "medio"),
    (15, 3, "medio"),
]
for x, y, tipo in fig:
    cilindro(x, y, 2.6, 0, 0.35)  # el círculo, apenas levantado
    alto = 2.2 if tipo == "medio" else 4.6
    cilindro(x, y, 0.75, 0.35, alto)  # cuerpo
    if tipo != "medio":
        esfera(x, y, alto + 0.6, 0.55)  # cabeza
        cilindro(x - 0.95, y, 0.28, 2.0, alto - 0.3)  # brazo izq.
        cilindro(x + 0.95, y, 0.28, 2.0, alto - 0.3)  # brazo der.
    if tipo == "lanza":
        cilindro(x + 1.3, y, 0.12, 0.35, alto + 3.5)
    if tipo == "estandarte":
        cilindro(x + 1.3, y, 0.14, 0.35, alto + 2.0)
        cilindro(x + 1.3, y - 0.2, 0.45, alto - 0.5, alto + 1.8)  # tela enrollada
    if tipo == "espada":
        cilindro(x + 1.25, y - 0.3, 0.1, 1.2, 2.6)

cielo = ~np.isfinite(best)
dmin = np.nanmin(best[~cielo])
dmax = 2.6 * dmin
inv = (1 / np.where(cielo, dmax, best) - 1 / dmax) / (1 / dmin - 1 / dmax)
inv = np.clip(inv, 0, 1)
inv[cielo] = 0
Image.fromarray((inv * 255).astype(np.uint8)).convert("RGB").save(
    os.path.join(AQUI, "control", "p3-2_depth.png")
)
print("ok", round(float(dmin), 1), round(float(cielo.mean()), 3))
