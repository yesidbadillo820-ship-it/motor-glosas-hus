"""Mapa de profundidad (estilo MiDaS: cerca = blanco) para P1.1, Fortaleza Cero.

Escena mínima por trazado de rayos: suelo de desierto con dunas suaves,
muralla anular con 8 torres y 20 columnas de humo que suben recto desde los
círculos rituales. Cámara alta y oblicua (vista aérea con horizonte arriba),
832x1216. Es el «esqueleto» de composición que la guía pide con ControlNet Depth.
"""

import os

import numpy as np
from PIL import Image

W, H = 832, 1216
AQUI = os.path.dirname(os.path.abspath(__file__))

cam = np.array([0.0, -105.0, 95.0])
pitch = np.radians(29.0)  # grados hacia abajo
vfov = np.radians(66.0)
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
INF = np.inf
t_best = np.full((H, W), INF)


def tomar(t, ok):
    global t_best
    t = np.where(ok & (t > 1e-3), t, INF)
    t_best = np.minimum(t_best, t)


def cilindro(cx, cy, r, h, z0=0.0):
    ox, oy = O[0] - cx, O[1] - cy
    a = d[..., 0] ** 2 + d[..., 1] ** 2
    b = 2 * (ox * d[..., 0] + oy * d[..., 1])
    c = ox**2 + oy**2 - r**2
    disc = b * b - 4 * a * c
    okd = disc >= 0
    sq = np.sqrt(np.where(okd, disc, 0))
    for t in ((-b - sq) / (2 * a), (-b + sq) / (2 * a)):
        z = O[2] + t * d[..., 2]
        tomar(t, okd & (z >= z0) & (z <= z0 + h))
    # tapa superior
    t = (z0 + h - O[2]) / d[..., 2]
    px, py = O[0] + t * d[..., 0] - cx, O[1] + t * d[..., 1] - cy
    tomar(t, px**2 + py**2 <= r**2)


# centro del anillo: donde el rayo central toca el suelo
dist_suelo = O[2] / np.tan(pitch)
CX, CY = 0.0, O[1] + dist_suelo
R_IN, R_OUT, H_MURO = 47.0, 53.0, 15.0

# suelo con dunas suaves
t = -O[2] / np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
gx, gy = O[0] + t * d[..., 0], O[1] + t * d[..., 1]
duna = 1.2 * np.sin(gx * 0.05) * np.cos(gy * 0.04)
t = t - duna / np.maximum(-d[..., 2], 1e-3) * 0.3
tomar(t, d[..., 2] < -1e-6)

# muralla anular (sólido entre R_IN y R_OUT)
for r in (R_OUT, R_IN):
    ox, oy = O[0] - CX, O[1] - CY
    a = d[..., 0] ** 2 + d[..., 1] ** 2
    b = 2 * (ox * d[..., 0] + oy * d[..., 1])
    c = ox**2 + oy**2 - r**2
    disc = b * b - 4 * a * c
    okd = disc >= 0
    sq = np.sqrt(np.where(okd, disc, 0))
    for tt in ((-b - sq) / (2 * a), (-b + sq) / (2 * a)):
        z = O[2] + tt * d[..., 2]
        tomar(tt, okd & (z >= 0) & (z <= H_MURO))
tt = (H_MURO - O[2]) / d[..., 2]
px, py = O[0] + tt * d[..., 0] - CX, O[1] + tt * d[..., 1] - CY
rr = np.sqrt(px**2 + py**2)
tomar(tt, (rr >= R_IN) & (rr <= R_OUT))

# 8 torres sobre la muralla
for k in range(8):
    a_ = 2 * np.pi * k / 8 + np.pi / 8
    cilindro(CX + 50.0 * np.cos(a_), CY + 50.0 * np.sin(a_), 6.5, 26.0)

# Las 20 columnas de humo NO van en la profundidad: el humo no es sólido y,
# dibujado como cilindro, el modelo lo convierte en pilares de piedra.
# Un estrado bajo en el centro (piso de piedra del ritual).
cilindro(CX, CY, 34.0, 1.2)

cielo = ~np.isfinite(t_best)
dmin = np.nanmin(t_best[~cielo])
dmax = 4.0 * dmin  # recorta lo lejano: más contraste en la fortaleza
inv = (1 / np.where(cielo, dmax, t_best) - 1 / dmax) / (1 / dmin - 1 / dmax)
inv = np.clip(inv, 0, 1)
inv[cielo] = 0
img = Image.fromarray((inv * 255).astype(np.uint8)).convert("RGB")
img.save(os.path.join(AQUI, "control", "p1-1_depth.png"))
print("ok", dmin, dmax, cielo.mean())
