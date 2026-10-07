"""Mapas de profundidad (cerca = blanco) con los 20 CÍRCULOS RITUALES de Fortaleza Cero.

Nació el 07-10-2026: con solo texto, la IA dibujaba los veinte círculos como un
único remolino de anillos (p3.1) o no los dibujaba (p1.1). Aquí cada círculo es
un disco bajo sobre el piso del ritual, para que el ControlNet de profundidad
fuerce veinte formas redondas separadas. El brillo y la tiza los pone el texto.

Salidas en control/:
  p1-1_circulos_depth.png  832x1216  vista aérea oblicua (misma cámara que p1-1_depth.png)
  p3-1_depth.png           1216x832  desde arriba y más cerca: el piso con los 20 círculos
                                     (sirve también para p10.3, los círculos apagándose)
"""

import os

import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
R_IN, R_OUT, H_MURO = 47.0, 53.0, 15.0


def render(
    W,
    H,
    cam,
    pitch_deg,
    vfov_deg,
    discos=True,
    torres=True,
    nombre="x.png",
    lejos=4.0,
    alto_disco=2.2,
    aros=False,
):
    pitch = np.radians(pitch_deg)
    vfov = np.radians(vfov_deg)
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
    O = np.array(cam, dtype=float)
    best = np.full((H, W), np.inf)

    def tomar(t, ok):
        nonlocal best
        best = np.minimum(best, np.where(ok & (t > 1e-3), t, np.inf))

    def pared(cx, cy, r, z0, z1):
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

    def tapa(cx, cy, z, r_max, r_min=0.0):
        t = (z - O[2]) / np.where(np.abs(d[..., 2]) > 1e-9, d[..., 2], -1e-9)
        px, py = O[0] + t * d[..., 0] - cx, O[1] + t * d[..., 1] - cy
        rr = np.sqrt(px**2 + py**2)
        tomar(t, (rr <= r_max) & (rr >= r_min))

    # centro del anillo: donde el rayo central toca el suelo
    CX, CY = 0.0, O[1] + O[2] / np.tan(pitch)
    # suelo con dunas suaves
    t = -O[2] / np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
    gx, gy = O[0] + t * d[..., 0], O[1] + t * d[..., 1]
    duna = 1.2 * np.sin(gx * 0.05) * np.cos(gy * 0.04)
    t = t - duna / np.maximum(-d[..., 2], 1e-3) * 0.3
    tomar(t, d[..., 2] < -1e-6)
    # muralla anular
    pared(CX, CY, R_OUT, 0, H_MURO)
    pared(CX, CY, R_IN, 0, H_MURO)
    tapa(CX, CY, H_MURO, R_OUT, R_IN)
    if torres:
        for k in range(8):
            a_ = 2 * np.pi * k / 8 + np.pi / 8
            x, y = CX + 50.0 * np.cos(a_), CY + 50.0 * np.sin(a_)
            pared(x, y, 6.5, 0, 26.0)
            tapa(x, y, 26.0, 6.5)
    # piso de piedra del ritual
    pared(CX, CY, 38.0, 0, 0.8)
    tapa(CX, CY, 0.8, 38.0)
    if discos:
        # 20 círculos: 12 en un anillo exterior y 8 en uno interior, separados entre sí
        pos = [(29.0, 2 * np.pi * k / 12) for k in range(12)] + [
            (16.0, 2 * np.pi * k / 8 + np.pi / 8) for k in range(8)
        ]
        for rad, ang in pos:
            x, y = CX + rad * np.cos(ang), CY + rad * np.sin(ang)
            pared(x, y, 4.2, 0.8, 0.8 + alto_disco)
            if aros:  # aro fino (el círculo de tiza), no disco lleno: si no, la IA los dibuja como agujeros blancos
                pared(x, y, 3.3, 0.8, 0.8 + alto_disco)
                tapa(x, y, 0.8 + alto_disco, 4.2, 3.3)
            else:
                tapa(x, y, 0.8 + alto_disco, 4.2)

    cielo = ~np.isfinite(best)
    dmin = np.nanmin(best[~cielo])
    dmax = lejos * dmin
    inv = (1 / np.where(cielo, dmax, best) - 1 / dmax) / (1 / dmin - 1 / dmax)
    inv = np.clip(inv, 0, 1)
    inv[cielo] = 0
    Image.fromarray((inv * 255).astype(np.uint8)).convert("RGB").save(
        os.path.join(AQUI, "control", nombre)
    )
    print(nombre, "ok", round(float(dmin), 1), round(float(cielo.mean()), 3))


if __name__ == "__main__":
    # p1.1: misma cámara que profundidad_p11.py, ahora con los 20 círculos
    render(832, 1216, (0.0, -105.0, 95.0), 29.0, 66.0, nombre="p1-1_circulos_depth.png")
    # v2 (07-10, 04:35): con discos llenos los círculos salían como platos blancos; aros finos y bajos
    render(
        832,
        1216,
        (0.0, -105.0, 95.0),
        29.0,
        66.0,
        nombre="p1-1_aros_depth.png",
        alto_disco=1.0,
        aros=True,
    )
    # p3.1 / p10.3: más alto y más empinado, encuadre horizontal sobre el piso del ritual
    # sin torres (de cerca tapaban el piso) y con discos más altos para que se lean en la profundidad
    render(
        1216,
        832,
        (0.0, -30.0, 100.0),
        68.0,
        58.0,
        torres=False,
        nombre="p3-1_depth.png",
        lejos=1.35,
        alto_disco=4.5,
    )
    # v2 (07-10, 04:20): la v1 salía como una tapa con agujeros blancos. Vista oblicua, con muralla y torres
    # al fondo, y aros finos en vez de discos; se usa con el mapa mandando menos (0,4 hasta el 50 %).
    render(
        1216,
        832,
        (0.0, -30.0, 72.0),
        52.0,
        56.0,
        torres=False,
        nombre="p3-1_aros_depth.png",
        lejos=2.3,
        alto_disco=2.6,
        aros=True,
    )
