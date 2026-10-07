"""Mapa de profundidad para p12.2, tanda k: el de la tanda h con la muralla baja y cielo de noche.

QUÉ CAMBIA (07-10-2026)
  Es mapa_p12.2.py (ver su encabezado: plano por encima del hombro, Nerea de espaldas en primer
  plano y Alejandro de frente) con UN solo cambio: la muralla del anillo. Allá medía 16 m y
  llenaba todo el fondo, para que no quedara una franja negra arriba. Las cuatro candidatas de
  la tanda h cumplieron la composición, pero la IA pintó esa pared como el muro de ladrillo de
  un cuarto, con la antorcha como una lámpara: se lee «interior» y no el patio de la fortaleza
  de noche que pide el guion («En un rincón apartado del anillo… el círculo de luz de las
  antorchas»).
  Ahora la muralla mide 5,5 m, como en el mapa de p11.1 (la misma fortaleza), y lleva almenas.
  Queda una franja de cielo de noche arriba, del alto de la de p11.1 (allí la IA la pintó como
  cielo y no como borde de viñeta). Nerea y Alejandro no se movieron: las posiciones que imprime
  el script son las mismas de la tanda h.

USO
  .../arte-local/venv/bin/python mapa_p12.2k.py
  Deja mapa_p12.2k_depth.png (control_image de c01_p12.2k) y mapa_p12.2k_vista.png (revisión).
"""

import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
MAQUETA = (
    "/home/user/motor-glosas-hus/la-guerra-del-dios-creador/lector/cap1-piloto/maqueta/maqueta.json"
)
W, H = 1216, 832

# ---- cámara -----------------------------------------------------------------------------
cam = np.array([0.0, 0.0, 1.42])
pitch = np.radians(0.0)  # horizontal
vfov = np.radians(38.0)
fwd = np.array([0.0, np.cos(pitch), np.sin(pitch)])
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


def proyectar(p):
    """Punto 3D -> píxel (x, y), para ubicar las figuras contra la maqueta."""
    q = np.asarray(p, float) - O
    z = q @ fwd
    return ((q @ right) / (z * tw) + 1) / 2 * W, (1 - (q @ up) / (z * th)) / 2 * H


def tomar(t, ok):
    global best
    best = np.minimum(best, np.where(ok & (t > 1e-3), t, np.inf))


def girar_z(ang):
    a = np.radians(ang)
    return np.array([[np.cos(a), -np.sin(a), 0.0], [np.sin(a), np.cos(a), 0.0], [0.0, 0.0, 1.0]])


def elipsoide(c, r, R=None):
    """Elipsoide de centro c y semiejes r (x, y, z), girado por la matriz R (opcional)."""
    r = np.asarray(r, float)
    c = np.asarray(c, float)
    oc = O - c
    dd = d
    if R is not None:  # llevar el rayo al marco propio del elipsoide
        oc = R.T @ oc
        dd = d @ R
    oc = oc / r
    dd = dd / r
    a = np.einsum("hwk,hwk->hw", dd, dd)
    b = 2 * (dd @ oc)
    cc = oc @ oc - 1
    disc = b * b - 4 * a * cc
    ok = disc >= 0
    t = (-b - np.sqrt(np.where(ok, disc, 0))) / (2 * a)
    tomar(t, ok)


def capsula(p0, p1, r, n=14):
    """Brazo o antebrazo: esferas seguidas de p0 a p1."""
    for s in np.linspace(0, 1, n):
        c = np.asarray(p0, float) * (1 - s) + np.asarray(p1, float) * s
        elipsoide(c, (r, r, r))


def cilindro(cx, cy, r, z0, z1):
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


def figura(centro, ang, piezas):
    """Piezas dadas en el marco propio de la figura (x = su izquierda->derecha vista de frente,
    y = hacia atrás, z = altura). La figura mira hacia -y propio; se gira 'ang' grados."""
    R = girar_z(ang)
    for c, r in piezas:
        elipsoide(np.asarray(centro, float) + R @ np.asarray(c, float), r, R)


# ---- escenario --------------------------------------------------------------------------
# piso de piedra
t = -O[2] / np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
tomar(t, d[..., 2] < -1e-6)
# muralla del anillo (la cámara está dentro) con su altura de verdad, 5,5 m como en p11.1, y
# almenas encima: arriba queda una franja de cielo de noche. En la tanda h la muralla medía
# 16 m y llenaba el fondo entero: la IA la pintó como la pared de ladrillo de un cuarto, con
# la antorcha como una lámpara (tanda k, 07-10-2026).
CY, R_ = 6.0, 22.0
H_MURO = 5.5
cilindro(0.0, CY, R_, 0.0, H_MURO)
for k in range(110):  # almenas sobre el borde interno, como en p11.1
    ang = 2 * np.pi * k / 110
    cilindro(R_ * 1.012 * np.cos(ang), CY + R_ * 1.012 * np.sin(ang), 0.5, H_MURO, H_MURO + 0.8)

# ---- Alejandro: de frente, a la derecha, a ~2,1 m (1,78 m, ancho de hombros) ----------------
# mira hacia Nerea: su frente (-y propio) se gira hacia la izquierda de la imagen
AX, AY = 0.25, 2.10
NX, NY = -0.15, 0.85
ang_A = np.degrees(np.arctan2(NX - AX, -(NY - AY)))  # gira su -y hacia Nerea
A = [
    # peto (linotórax) en V: va más abajo, en el bucle de rodajas finas (revisor, 07-10)
    # hombros: trapecio que baja del cuello a las hombreras, y las hombreras
    ((0.0, 0.02, 1.37), (0.23, 0.115, 0.075)),
    ((0.0, 0.025, 1.43), (0.15, 0.09, 0.055)),
    ((-0.225, 0.0, 1.375), (0.095, 0.10, 0.075)),
    ((0.225, 0.0, 1.375), (0.095, 0.10, 0.075)),
    # cuello
    ((0.0, 0.0, 1.49), (0.055, 0.055, 0.07)),
    # melena ondulada hasta los hombros: UN solo bloque alto detrás de la cara, de la coronilla
    # a los hombros, más ancho a la altura de la mandíbula (partido en mechones sueltos parecían
    # coletas, y en dos bloques, una barba o una bufanda bajo la cabeza)
    ((0.0, 0.035, 1.585), (0.118, 0.085, 0.172)),
    ((-0.072, 0.04, 1.46), (0.055, 0.06, 0.05)),  # puntas onduladas que se abren un poco
    ((0.072, 0.04, 1.46), (0.055, 0.06, 0.05)),  # sobre los hombros
    # volumen del pelo en la coronilla (revisor, 07-10): sin él la cabeza terminaba en punta,
    # como un huevo, y cabeza + melena + manto oscuro se leían como una capucha. Queda detrás
    # de la frente (no tapa la cara) y no cuelga: no son mechones sueltos ni coletas
    ((0.0, 0.02, 1.67), (0.10, 0.09, 0.10)),
    # cabeza y cara
    ((0.0, 0.0, 1.655), (0.085, 0.098, 0.112)),
    ((0.0, -0.068, 1.70), (0.062, 0.03, 0.016)),  # cejas / frente
    ((0.0, -0.097, 1.645), (0.016, 0.026, 0.03)),  # nariz
    ((-0.034, -0.080, 1.632), (0.026, 0.02, 0.018)),  # pómulos
    ((0.034, -0.080, 1.632), (0.026, 0.02, 0.018)),
    ((0.0, -0.060, 1.575), (0.052, 0.04, 0.035)),  # mandíbula cuadrada
]
# manto que cae por detrás desde los hombros, como una campana: arriba no pasa de los hombros
# (si sube, cabeza y manto forman una capucha) y abajo se abre
# Rodajas cada 8 mm (revisor, 07-10): cada 25 mm dejaban el borde dentado, como una sierra,
# que la IA puede volver flecos o placas.
for zc in np.arange(0.50, 1.40, 0.008):
    ancho = 0.30 + (1.40 - zc) / 0.90 * 0.08
    A.append(((0.0, 0.10, zc), (ancho, 0.08, 0.05)))
# peto (linotórax) en V, ancho arriba y estrecho en la cintura, hecho con rodajas finas que
# se estrechan poco a poco (revisor, 07-10). Antes eran tres elipsoides montados: en el mapa
# se veían tres bultos redondos en el pecho, uno sobre otro, que la IA puede pintar como
# discos o placas redondas en la coraza.
for zc in np.arange(0.78, 1.335, 0.008):
    f = (zc - 0.78) / (1.335 - 0.78)
    A.append(((0.0, -0.005 * f, zc), (0.16 + 0.04 * f, 0.11 + 0.01 * f, 0.05)))
figura((AX, AY, 0.0), ang_A, A)
RA = girar_z(ang_A)
for lado in (-1, 1):  # brazos colgando junto al cuerpo, codo apenas separado
    h = np.array([AX, AY, 0.0]) + RA @ np.array([lado * 0.265, 0.0, 1.33])
    c = np.array([AX, AY, 0.0]) + RA @ np.array([lado * 0.29, 0.01, 1.06])
    m = np.array([AX, AY, 0.0]) + RA @ np.array([lado * 0.27, -0.05, 0.84])
    capsula(h, c, 0.058)
    capsula(c, m, 0.05)

# ---- Nerea: de espaldas, en primer plano abajo a la izquierda (1,50 m, menuda) -------------
# mira hacia Alejandro: su espalda queda hacia la cámara
# su -y hacia él (162°), corrido 4° hacia «espalda justo a la cámara» (180°): queda de
# espaldas, mirándolo, y el moño asoma por el borde de la nuca (se lee como moño, no como mancha)
ang_hacia_el = np.degrees(np.arctan2(AX - NX, -(AY - NY)))
ang_N = ang_hacia_el + 4.0
N = [
    # espalda y hombros estrechos, algo encorvados, con la túnica remendada
    ((0.0, 0.0, 1.00), (0.18, 0.11, 0.26)),
    ((0.0, 0.02, 1.16), (0.175, 0.095, 0.075)),
    ((-0.16, 0.01, 1.13), (0.06, 0.08, 0.06)),
    ((0.16, 0.01, 1.13), (0.06, 0.08, 0.06)),
    # cuello
    ((0.0, 0.0, 1.24), (0.045, 0.045, 0.06)),
    # cabeza con el pelo gris recogido hacia atrás (lisa por detrás: es nuca, no cara)
    ((0.0, 0.0, 1.37), (0.077, 0.088, 0.104)),
    # moño: bulto redondo en la parte de atrás, hacia la cámara
    ((0.0, 0.092, 1.40), (0.049, 0.047, 0.047)),
    ((0.01, 0.115, 1.41), (0.028, 0.028, 0.028)),
]
figura((NX, NY, 0.0), ang_N, N)

# ---- profundidad -> gris (cerca = blanco) ----------------------------------------------------
cielo = ~np.isfinite(best)
dmin = float(np.min(best[~cielo]))
dmax = 70.0
inv = (1 / np.where(cielo, dmax, best) - 1 / dmax) / (1 / dmin - 1 / dmax)
g = np.clip(inv, 0, 1) ** 0.6
g[cielo] = 0
img = (
    Image.fromarray((g * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)).convert("RGB")
)
img.save(os.path.join(AQUI, "mapa_p12.2k_depth.png"))

# ---- copia de revisión con las zonas de la maqueta ----------------------------------------
vin = None
for pag in json.load(open(MAQUETA, encoding="utf-8"))["paginas"]:
    for vi in pag["vinetas"]:
        if vi["id"] == "p12.2":
            vin = vi
# ventana que deja ver el marco: la imagen llena el alto y se recorta a lo ancho
(mx0, my0), (mx1, _), (_, my1) = vin["marco"][0], vin["marco"][1], vin["marco"][2]
bw, bh = mx1 - mx0, my1 - my0
vis = min(1.0, (bw / bh) * H / W) / vin.get("zoom", 1.0)
wx0 = vin["foco"][0] - vis / 2
rev = img.copy()
dr = ImageDraw.Draw(rev)
dr.rectangle([wx0 * W, 0, (wx0 + vis) * W - 1, H - 1], outline=(0, 200, 0), width=3)
for z in vin["no_tapar"]:
    cx, cy, rx, ry = z["elipse"]
    dr.ellipse(
        [(cx - rx) * W, (cy - ry) * H, (cx + rx) * W, (cy + ry) * H], outline=(255, 0, 0), width=3
    )
for gl in vin["globos"]:  # pos y cola van en fracciones del MARCO: se llevan a la imagen
    px, py = wx0 + gl["pos"][0] * vis, gl["pos"][1]
    dr.ellipse(
        [px * W - 125, py * H - 105, px * W + 125, py * H + 105], outline=(0, 120, 255), width=3
    )
    qx, qy = wx0 + gl["cola"][0] * vis, gl["cola"][1]
    dr.line([px * W, py * H, qx * W, qy * H], fill=(0, 120, 255), width=3)
rev.save(os.path.join(AQUI, "mapa_p12.2k_vista.png"))

RN = girar_z(ang_N)
for nombre, p in (
    ("cara Alejandro (nariz)", np.array([AX, AY, 0.0]) + RA @ np.array([0.0, -0.097, 1.645])),
    ("coronilla Alejandro", (AX, AY, 1.78)),
    ("cintura Alejandro", (AX, AY, 0.85)),
    ("moño Nerea", np.array([NX, NY, 0.0]) + RN @ np.array([0.0, 0.085, 1.385])),
    ("coronilla Nerea", (NX, NY, 1.48)),
    (
        "hombro der. Nerea (sale a la izquierda)",
        np.array([NX, NY, 0.0]) + RN @ np.array([0.16, 0.01, 1.13]),
    ),
):
    x, y = proyectar(p)
    print(f"{nombre:38s} x={x / W:.2f} y={y / H:.2f}")
print(
    f"giro Alejandro {ang_A:.0f}°, giro Nerea {ang_N:.0f}°; marco deja ver x {wx0:.2f}-{wx0 + vis:.2f}"
)
print("ok", W, H, "distancia mínima", round(dmin, 2), "m")
