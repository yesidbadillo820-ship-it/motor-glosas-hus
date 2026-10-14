"""Mapa de profundidad (cerca = blanco, lejos = negro) para p12.2, plano por encima del hombro. 1216x832.

QUÉ VIÑETA ES
  Capítulo 1, página 12, viñeta 2: «Nerea lo mira, esperando la pregunta», y Alejandro pregunta
  «¿Cuánto tiempo tenemos antes de que ellos sepan que ya despertamos?». El autor la quiere con
  NEREA DE ESPALDAS en PRIMER PLANO (plano por encima del hombro: su moño gris y sus ropas
  remendadas, de espaldas) y ALEJANDRO DE FRENTE, más atrás, mirándola hacia abajo.
  Es el espejo de p4.3 (allá Alejandro de espaldas y Nerea de frente).

POR QUÉ HACE FALTA (07-10-2026)
  En las cuatro candidatas de c01_p12.2 (s1101-s1104, escogida s1104) sale Alejandro de frente,
  pero detrás aparecen dos o tres caras de guerreros y Nerea no está. Con solo texto la IA no
  arma esta composición. Este mapa la fuerza: la masa blanca grande abajo a la izquierda es la
  cabeza de Nerea vista por detrás, con el moño que asoma por el borde de la nuca, y sus hombros
  menudos cortados por el borde de abajo; la figura gris a la derecha es Alejandro de medio
  cuerpo, de frente: cabeza con la melena hasta los hombros en un solo bloque, hombreras, peto
  en V, brazos junto al cuerpo y el manto que cae detrás. Al fondo, la muralla del anillo llena
  todo el alto: sin franja de cielo negro arriba (la IA la lee como el borde de otra viñeta) y
  sin huecos oscuros donde vuelva a pintar caras de guerreros.

CÓMO ESTÁ HECHO
  Igual que mapa_p4.3.py: una cámara y rayos contra figuras simples (elipsoides y cápsulas,
  aquí además giradas, para que cada uno mire al otro). Cámara horizontal a 1,42 m, a la altura
  de la oreja de Nerea (1,50 m de alto), 0,85 m detrás de ella y a su derecha: ella queda abajo
  a la izquierda y Alejandro (1,78 m) a ~2,1 m de la cámara (1,3 m de ella), a la derecha y un
  poco más arriba, de modo que la mira hacia abajo: la diferencia de estatura es parte de la
  escena. Alejandro gira 18° hacia ella; Nerea mira hacia él, corrida 4° hacia la cámara, para
  que se lea de espaldas. Muralla a ~28 m.
  El gris es la inversa de la distancia elevada a 0,6 (como en p4.3): Nerea sale casi blanca
  (230-255), Alejandro gris medio (~135) y la muralla gris oscura (~20).
  Lo que se probó y se descartó al armarlo: mechones de pelo sueltos a los lados de la cara
  (parecían coletas: riesgo de volverlo mujer), la melena en dos bloques (parecía barba o
  bufanda) y el manto subiendo hasta la cabeza (cabeza y manto formaban una capucha).
  Ajustes de la revisión (07-10-2026), mirando el mapa con el contraste subido: (1) el peto
  eran tres elipsoides montados y en el pecho se veían tres bultos redondos, uno sobre otro,
  que la IA puede pintar como discos o placas: ahora es una pila de rodajas finas que se
  estrecha hacia la cintura, lisa; (2) el manto iba en rodajas cada 25 mm y dejaba el borde
  dentado, como una sierra: ahora van cada 8 mm; (3) la cabeza de Alejandro terminaba en
  punta, como un huevo, y con la melena y el manto oscuro se leía como una capucha: se le
  puso volumen de pelo en la coronilla, detrás de la frente. La composición no cambió: las
  posiciones que imprime el script son las mismas.
  Se puso la cara de Alejandro donde la maqueta espera que esté (no_tapar: x 0,60, y 0,30) y se
  dejó libre el rincón de arriba a la izquierda, donde va su globo (la posición del globo está en
  fracciones del MARCO y aquí se lleva a la imagen). Todo lo importante cae dentro de la franja
  que el marco casi cuadrado deja ver (x 0,16-0,84). Al correrlo imprime dónde caen la cara de
  Alejandro y el moño de Nerea, para comprobarlo con números.

QUÉ DEJA
  mapa_p12.2_depth.png    el mapa que va en control_image (1216x832, RGB)
  mapa_p12.2_vista.png    el mismo mapa con las zonas de la maqueta encima (rojo = cara de
                          Alejandro que no se tapa, azul = globo y su cola, verde = lo que deja
                          ver el marco): solo para revisar, no se le da al generador.

USO
  .../arte-local/venv/bin/python mapa_p12.2.py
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
# muralla del anillo (la cámara está dentro), tan alta que llena el fondo de arriba abajo:
# sin franja de cielo negro arriba (la IA la lee como el borde de otra viñeta) y sin huecos
# oscuros donde vuelva a pintar caras de guerreros, como en s1101-s1104
CY, R_ = 6.0, 22.0
cilindro(0.0, CY, R_, 0.0, 16.0)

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
img.save(os.path.join(AQUI, "mapa_p12.2_depth.png"))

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
rev.save(os.path.join(AQUI, "mapa_p12.2_vista.png"))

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
