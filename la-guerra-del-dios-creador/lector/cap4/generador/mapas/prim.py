"""Formas básicas para los mapas de profundidad (ControlNet) de los capítulos 3 y 4.

Son las mismas primitivas que los mapas del capítulo 2 (cap2/generador/mapas/mapa_p12.3.py y
mapa_p14.1.py), juntadas en un solo lugar para no copiarlas en cada mapa: una cámara que mira hacia
adelante (eje y) y un poco hacia abajo, y cuerpos hechos de elipsoides y rodajas de cilindro.

Unidades: metros. El suelo es z = 0; la cámara está en (x, 0, alto) mirando hacia +y.

Lo aprendido en el capítulo 2 que va aquí por defecto:
  - desenfoque de 2,5 al guardar: con menos, de cerca, los bordes escalonados de las rodajas de cada
    cuerpo salían como vendas de momia (c02_p3.1r);
  - lo cercano es blanco y lo lejano negro, con curva 0,75.
"""

import numpy as np
from PIL import Image, ImageFilter


class Escena:
    def __init__(self, W, H, cam, pitch_grados, vfov_grados):
        self.W, self.H = W, H
        self.cam = np.asarray(cam, float)
        p = np.radians(pitch_grados)
        fwd = np.array([0.0, np.cos(p), -np.sin(p)])
        right = np.array([1.0, 0.0, 0.0])
        up = np.cross(right, fwd)
        th = np.tan(np.radians(vfov_grados) / 2)
        tw = th * W / H
        ys, xs = np.mgrid[0:H, 0:W]
        u = (xs + 0.5) / W * 2 - 1
        v = 1 - (ys + 0.5) / H * 2
        d = fwd[None, None] + u[..., None] * tw * right + v[..., None] * th * up
        self.d = d / np.linalg.norm(d, axis=-1, keepdims=True)
        self.best = np.full((H, W), np.inf)

    def tomar(self, t, ok):
        self.best = np.minimum(self.best, np.where(ok & (t > 1e-3), t, np.inf))

    def elipsoide(self, c, r):
        d, cam = self.d, self.cam
        oc = (cam - np.asarray(c, float)) / np.asarray(r, float)
        dd = d / np.asarray(r, float)
        a = np.einsum("hwk,hwk->hw", dd, dd)
        b = 2 * (dd @ oc)
        cc = oc @ oc - 1
        disc = b * b - 4 * a * cc
        ok = disc >= 0
        self.tomar((-b - np.sqrt(np.where(ok, disc, 0))) / (2 * a), ok)

    def tronco(self, cx, cy, a0, a1, b, z0, z1, pasos=28):
        """Cuerpo: rodajas de cilindro elíptico, de ancho a0 (abajo) a a1 (arriba)."""
        d, cam = self.d, self.cam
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
            t = (-B - np.sqrt(np.where(ok, disc, 0))) / (2 * np.where(A > 1e-12, A, 1e-12))
            z = cam[2] + t * d[..., 2]
            self.tomar(t, ok & (z >= za) & (z <= zb))

    def de_pie(self, x, y, alto=1.75):
        self.tronco(x, y, 0.3, 0.22, 0.16, 0.0, 0.82 * alto)
        self.elipsoide((x, y, 0.81 * alto), (0.23, 0.15, 0.11))  # hombros
        self.elipsoide((x, y, 0.885 * alto), (0.055, 0.055, 0.06))  # cuello
        self.elipsoide((x, y, 0.94 * alto), (0.095, 0.11, 0.125))  # cabeza

    def sentado(self, x, y, hacia=(0.0, -1.0), inclinado=0.0):
        """Alguien sentado en el suelo: las piernas como un bulto bajo hacia «hacia», el cuerpo y la
        cabeza. «inclinado» (metros) adelanta la cabeza hacia «hacia», como quien se asoma."""
        hx, hy = hacia
        n = max(1e-9, (hx * hx + hy * hy) ** 0.5)
        hx, hy = hx / n, hy / n
        self.elipsoide((x + 0.25 * hx, y + 0.25 * hy, 0.14), (0.34, 0.34, 0.14))
        self.tronco(x, y, 0.27, 0.2, 0.16, 0.1, 0.78)
        self.elipsoide(
            (x + 0.5 * inclinado * hx, y + 0.5 * inclinado * hy, 0.78), (0.22, 0.16, 0.1)
        )
        self.elipsoide(
            (x + inclinado * hx, y + inclinado * hy, 0.93 - 0.3 * inclinado), (0.095, 0.11, 0.12)
        )

    def piso(self, hasta=120.0):
        d, cam = self.d, self.cam
        dzf = np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
        t = -cam[2] / dzf
        self.tomar(t, (d[..., 2] < -1e-6) & (t < hasta))

    def muro_anillo(self, cx, cy, radio, alto, desde_dentro=True):
        """El muro del anillo: cilindro vertical de centro (cx, cy), de 0 a «alto» metros. Desde
        dentro se ve su cara interior; desde fuera (vista aérea), la exterior."""
        d, cam = self.d, self.cam
        ox, oy = cam[0] - cx, cam[1] - cy
        dx, dy = d[..., 0], d[..., 1]
        A = dx * dx + dy * dy
        B = 2 * (ox * dx + oy * dy)
        C = ox * ox + oy * oy - radio * radio
        disc = B * B - 4 * A * C
        ok = disc >= 0
        raiz = np.sqrt(np.where(ok, disc, 0))
        A = np.where(A > 1e-9, A, 1e-9)
        t = (-B + raiz) / (2 * A) if desde_dentro else (-B - raiz) / (2 * A)
        z = cam[2] + t * d[..., 2]
        self.tomar(t, ok & (z >= 0) & (z <= alto))

    def corona_muro(self, cx, cy, r_in, r_out, alto):
        """La parte de arriba del muro (un anillo plano a la altura «alto»), para la vista aérea."""
        d, cam = self.d, self.cam
        dz = np.where(np.abs(d[..., 2]) > 1e-9, d[..., 2], -1e-9)
        t = (alto - cam[2]) / dz
        x = cam[0] + t * d[..., 0] - cx
        y = cam[1] + t * d[..., 1] - cy
        r = np.sqrt(x * x + y * y)
        self.tomar(t, (r >= r_in) & (r <= r_out))

    def losa(self, x0, y0, x1, y1, z):
        """Un rectángulo plano horizontal a la altura z (el mapa extendido en el suelo)."""
        d, cam = self.d, self.cam
        dz = np.where(np.abs(d[..., 2]) > 1e-9, d[..., 2], -1e-9)
        t = (z - cam[2]) / dz
        x = cam[0] + t * d[..., 0]
        y = cam[1] + t * d[..., 1]
        self.tomar(t, (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1))

    def guardar(self, ruta, lejos=60.0, curva=0.75, desenfoque=2.5):
        best = self.best
        cielo = ~np.isfinite(best)
        cerca = float(best[~cielo].min())
        inv = (1 / np.where(cielo, lejos, np.minimum(best, lejos)) - 1 / lejos) / (
            1 / cerca - 1 / lejos
        )
        g = np.clip(inv, 0, 1) ** curva
        g[cielo] = 0
        Image.fromarray((g * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(desenfoque)
        ).convert("RGB").save(ruta)
        return float(cielo.mean())
