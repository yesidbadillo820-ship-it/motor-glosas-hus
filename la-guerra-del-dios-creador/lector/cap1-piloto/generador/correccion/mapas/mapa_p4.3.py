"""Mapa de profundidad (cerca = blanco, lejos = negro) para p4.3, plano por encima del hombro. 1216x832.

QUÉ VIÑETA ES
  Capítulo 1, página 4, viñeta 3: Nerea se acerca a Alejandro, guardando distancia, con las
  manos abiertas para mostrar que no es una amenaza («Su ejército murió hace más de dos mil
  años, mi señor. Igual que usted.»). El autor la quiere con Alejandro DE ESPALDAS y en PRIMER
  PLANO (plano por encima del hombro) y Nerea DE FRENTE, más atrás.

POR QUÉ HACE FALTA (07-10-2026)
  En las cuatro candidatas de c01_p4.3 (s4101-s4104), Nerea sale grande y de espaldas, mirando
  por encima del hombro, y Alejandro diminuto al fondo o ausente. Con solo texto la IA no arma
  esta composición. Este mapa la fuerza: la masa blanca grande a la izquierda es la nuca y los
  hombros de Alejandro; la figura gris a la derecha es Nerea entera, de frente, con los dos
  antebrazos hacia delante y las palmas abiertas; detrás, el piso de piedra que se aleja y,
  arriba, la muralla del anillo.

CÓMO ESTÁ HECHO
  Igual que profundidad_siluetas.py (arte-local): una cámara y rayos contra figuras simples,
  pero con elipsoides y cápsulas en vez de cilindros, para que las figuras salgan redondeadas
  y no como piezas de ajedrez. Cámara a 1,85 m, un poco por encima de la cabeza de Alejandro
  (1,78 m), detrás y a su derecha, inclinada 20° hacia abajo: él queda abajo a la izquierda,
  cortado por el borde, y Nerea (1,50 m, mucho más baja) de cuerpo entero a la derecha.
  Distancias: Alejandro a ~0,9 m de la cámara; Nerea a ~2,9 m (unos 2 m entre los dos:
  la «distancia prudente»); muralla a ~32 m. El gris es la inversa de la distancia (como en
  los otros mapas) elevada a 0,6, para aclarar la media distancia: así Nerea (gris 128) se
  despega del piso que tiene detrás (50-80) y Alejandro queda casi blanco (245-255).
  Nerea va centrada en la zona de cara que la maqueta no deja tapar (x 0,62, y ~0,24) y
  sus dos manos dentro de la zona de manos (x 0,49-0,75, y 0,47-0,63), y se dejó libre el
  rincón de arriba a la izquierda para el primer globo.

REVISIÓN DEL 07-10-2026 (revisor, antes de dibujar; el original quedó en ../revisor/)
  1. La copia de revisión pintaba los globos en el sitio equivocado: la maqueta da su
     posición en fracciones del MARCO de la viñeta (1504x1221 px de página), no de la
     imagen, y además la imagen se recorta ~96 px por cada lado para llenar ese marco. Bien
     calculado (con componer.py), el globo «Igual que usted.» cae en x 899-1054, y 336-414
     de la imagen: encima de los dedos de la mano derecha de Nerea, que estaba en x ~905-950
     y fuera de la zona de manos de la maqueta (x 0,765 contra 0,75). Se corrió a Nerea
     7 cm a la izquierda (NX 0,44 -> 0,37), y las manos un poco más bajas y más cerca del
     cuerpo: ahora quedan dentro de la zona y fuera del globo. La copia de revisión ahora
     pinta los globos reales y las dos franjas que se recortan.
  2. La falda era una pila de discos cada 4 cm y se veía escalonada (anillos y borde
     dentado): la IA la podía dibujar como faldones o platos apilados. Ahora van cada 1 cm,
     y el contorno queda liso.
  3. La cabeza y la melena de Alejandro eran un óvalo liso con un aro alrededor del cuello:
     se leía como capucha, casco o calva. Las puntas de la melena ahora son mechones sueltos
     que caen sobre el cuello y el manto, con el borde ondulado.
  4. Se quitaron las cuatro torres de la muralla: el guion no las nombra (solo «un anillo
     de piedra antigua») y en p8.2 las torres y columnas que puso la IA se descartaron por
     «arquitectura inventada».

QUÉ DEJA
  p4-3_hombro_depth.png      el mapa que va en control_image (1216x832, RGB)
  p4-3_hombro_revision.png   el mismo mapa con las zonas de la maqueta encima (rojo = cara y
                             manos de Nerea que no se tapan, azul = globos donde de verdad
                             caen, amarillo = franjas que el marco recorta): solo para revisar.

USO
  .../arte-local/venv/bin/python mapa_p4.3.py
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
cam = np.array([0.0, 0.0, 1.85])
pitch = np.radians(20.0)  # hacia abajo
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
O = cam
best = np.full((H, W), np.inf)
quien = np.zeros(
    (H, W), np.uint8
)  # qué tapa cada píxel: 0 escenario, 1 Alejandro, 2 Nerea (solo para revisar)
ETIQUETA = 0


def proyectar(p):
    """Punto 3D -> píxel (x, y), para ubicar las figuras contra la maqueta."""
    q = np.asarray(p, float) - O
    z = q @ fwd
    return ((q @ right) / (z * tw) + 1) / 2 * W, (1 - (q @ up) / (z * th)) / 2 * H


def tomar(t, ok):
    global best
    tt = np.where(ok & (t > 1e-3), t, np.inf)
    gana = tt < best
    best = np.where(gana, tt, best)
    quien[gana] = ETIQUETA


def elipsoide(c, r):
    """Elipsoide de centro c y semiejes r (x, y, z)."""
    r = np.asarray(r, float)
    oc = (O - np.asarray(c, float)) / r
    dd = d / r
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


# ---- escenario --------------------------------------------------------------------------
# piso de piedra
t = -O[2] / np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
tomar(t, d[..., 2] < -1e-6)
# muralla del anillo (la cámara está dentro, cerca del borde sur), a ~32 m de frente: así el
# borde de arriba es muralla y no una franja negra que la IA pueda leer como el marco de una
# viñeta. Sin torres (revisión 07-10): el guion no las nombra.
CY, R = 12.0, 20.0
cilindro(0.0, CY, R, 0.0, 9.0)

# ---- Alejandro: de espaldas, cerca, abajo a la izquierda (1,78 m) -------------------------
ETIQUETA = 1
AX, AY = -0.40, 0.95
elipsoide((AX, AY, 1.64), (0.092, 0.10, 0.118))  # cabeza (nuca)
elipsoide(
    (AX, AY - 0.012, 1.575), (0.104, 0.088, 0.14)
)  # melena ondulada hasta los hombros: un solo contorno con la cabeza
# puntas de la melena: mechones sueltos que caen sobre la nuca y el manto (revisión 07-10).
# Antes era un solo elipsoide ancho que dejaba un aro liso alrededor del cuello (capucha/casco).
for ang, dz, rz in (
    (-95, 0.02, 0.07),
    (-62, -0.01, 0.08),
    (-30, -0.03, 0.085),
    (0, -0.04, 0.09),
    (30, -0.025, 0.085),
    (62, 0.0, 0.08),
    (95, 0.025, 0.07),
):
    a_ = np.radians(ang)
    elipsoide((AX + 0.088 * np.sin(a_), AY - 0.07 * np.cos(a_), 1.49 + dz), (0.036, 0.034, rz))
elipsoide((AX, AY, 1.35), (0.28, 0.15, 0.115))  # hombros con el manto
elipsoide((AX, AY + 0.01, 1.00), (0.30, 0.18, 0.40))  # espalda con el manto que cae
capsula((AX + 0.25, AY, 1.31), (AX + 0.31, AY + 0.06, 0.95), 0.075)  # brazo derecho, colgando
capsula((AX - 0.25, AY, 1.31), (AX - 0.31, AY + 0.06, 0.95), 0.075)  # brazo izquierdo

# ---- Nerea: de frente, más atrás, a la derecha (1,50 m, menuda) ---------------------------
ETIQUETA = 2
NX, NY = (
    0.37,
    2.90,
)  # revisión 07-10: antes 0,44 (la cara quedaba a la derecha de su zona y la mano derecha bajo el 2.º globo)
elipsoide((NX, NY, 1.37), (0.08, 0.09, 0.11))  # cabeza
elipsoide((NX, NY + 0.09, 1.42), (0.05, 0.05, 0.05))  # moño (atrás)
elipsoide((NX, NY, 1.23), (0.04, 0.04, 0.06))  # cuello
elipsoide((NX, NY, 1.13), (0.18, 0.10, 0.08))  # hombros
elipsoide((NX, NY, 0.93), (0.16, 0.105, 0.25))  # pecho y cintura (túnica)
for zc in np.arange(0.04, 0.80, 0.01):  # falda larga de la túnica, acampanada hasta el piso
    # cada 1 cm (antes cada 4 cm, que dejaba anillos y borde dentado: platos apilados)
    rr = 0.16 + (0.80 - zc) / 0.80 * 0.11
    elipsoide((NX, NY + 0.02, zc), (rr, rr * 0.75, 0.05))
MANO = (
    0.28,
    -0.28,
    0.76,
)  # (afuera, hacia la cámara, altura) en m. Antes (0,33, -0,30, 0,84): la derecha caía bajo el 2.º globo
for lado in (-1, 1):
    hombro = (NX + lado * 0.16, NY, 1.12)
    codo = (NX + lado * 0.23, NY - 0.05, 0.85)
    mano = (NX + lado * MANO[0], NY + MANO[1], MANO[2])
    capsula(hombro, codo, 0.045)  # brazo, pegado al cuerpo
    capsula(codo, mano, 0.042)  # antebrazo hacia delante y afuera
    elipsoide(
        (mano[0] + lado * 0.01, mano[1] - 0.01, mano[2] + 0.05), (0.05, 0.022, 0.08)
    )  # palma abierta, de frente
    for k, dx in enumerate((-0.03, -0.012, 0.006, 0.024)):  # dedos separados hacia arriba
        capsula(
            (mano[0] + lado * dx, mano[1] - 0.012, mano[2] + 0.11),
            (mano[0] + lado * dx * 1.5, mano[1] - 0.014, mano[2] + 0.17 - 0.012 * abs(k - 1.5)),
            0.011,
            n=6,
        )
    capsula(
        (mano[0] - lado * 0.045, mano[1] - 0.012, mano[2] + 0.05),
        (mano[0] - lado * 0.08, mano[1] - 0.016, mano[2] + 0.10),
        0.013,
        n=6,
    )  # pulgar

# ---- profundidad -> gris (escala logarítmica, cerca = blanco) ------------------------------
cielo = ~np.isfinite(best)
dmin = float(np.min(best[~cielo]))
dmax = 70.0
inv = (1 / np.where(cielo, dmax, best) - 1 / dmax) / (
    1 / dmin - 1 / dmax
)  # inversa, como los otros mapas
g = np.clip(inv, 0, 1) ** 0.6  # aclara la media distancia: Nerea se despega del piso de atrás
g[cielo] = 0
img = (
    Image.fromarray((g * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)).convert("RGB")
)
img.save(os.path.join(AQUI, "p4-3_hombro_depth.png"))

# ---- copia de revisión con las zonas de la maqueta ----------------------------------------
rev = img.copy()
dr = ImageDraw.Draw(rev)
viñeta = None
for pag in json.load(open(MAQUETA, encoding="utf-8"))["paginas"]:
    for vi in pag["vinetas"]:
        if vi["id"] == "p4.3":
            viñeta = vi
for z in viñeta[
    "no_tapar"
]:  # «no_tapar» viene en fracciones de la IMAGEN (maqueta.json, «unidades»)
    cx, cy, rx, ry = z["elipse"]
    dr.ellipse(
        [(cx - rx) * W, (cy - ry) * H, (cx + rx) * W, (cy + ry) * H], outline=(255, 0, 0), width=3
    )
# Lo que el marco recorta: misma cuenta que Pagina.ventana() de componer.py (llenar el marco, centrado en «foco»).
bx0, by0 = min(p[0] for p in viñeta["marco"]), min(p[1] for p in viñeta["marco"])
bw = max(p[0] for p in viñeta["marco"]) - bx0
bh = max(p[1] for p in viñeta["marco"]) - by0
esc = max(bw / W, bh / H) * viñeta.get("zoom", 1.0)
vw, vh = bw / esc, bh / esc
fx, fy = viñeta.get("foco", [0.5, 0.5])
vx = min(max(fx * W - vw / 2, 0), W - vw)
vy = min(max(fy * H - vh / 2, 0), H - vh)
for x0, x1 in ((0, vx), (vx + vw, W)):
    if x1 - x0 > 1:
        dr.rectangle([x0, 0, x1, H], outline=(255, 210, 0), width=3)


def marco_a_imagen(fxm, fym):
    """«pos» y «cola» de los globos vienen en fracciones del MARCO de la viñeta, no de la imagen."""
    return vx + fxm * vw, vy + fym * vh


globos_img = []
try:  # forma real de cada globo (texto, cuerpo de letra, cola), con la misma cuenta que la maqueta
    import sys

    sys.path.insert(0, os.path.dirname(MAQUETA))
    import componer

    _maq = componer.leer_json("maqueta.json")
    _pag = next(p for p in _maq["paginas"] if any(v["id"] == "p4.3" for v in p["vinetas"]))
    _P, _gs, _ = componer.geometria_pagina(_maq, _pag, componer.leer_json("escogidas.json"))
    for G in _gs:
        if G["vineta"] == "p4.3":
            cuerpo = [marco_a_imagen((x - bx0) / bw, (y - by0) / bh) for x, y in G["cuerpo"]]
            cola = [
                marco_a_imagen((x - bx0) / bw, (y - by0) / bh) for x, y in (G.get("cola") or [])
            ]
            globos_img.append((G["id"], cuerpo, cola))
except Exception as e:  # sin componer.py: un óvalo aproximado en el sitio correcto
    print("aviso: no pude usar componer.py para la forma exacta de los globos:", e)
    for gl in viñeta["globos"]:
        cx, cy = marco_a_imagen(*gl["pos"])
        globos_img.append(
            (
                gl["id"],
                [(cx + 80 * np.cos(a), cy + 40 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 40)],
                [],
            )
        )
for _, cuerpo, cola in globos_img:
    dr.polygon(cuerpo, outline=(0, 120, 255), width=3)
    if cola:
        dr.polygon(cola, outline=(0, 120, 255), width=2)
rev.save(os.path.join(AQUI, "p4-3_hombro_revision.png"))

for nombre, p in (
    ("cabeza Alejandro", (AX, AY, 1.64)),
    ("hombro der. Alejandro", (AX + 0.28, AY, 1.35)),
    ("cabeza Nerea", (NX, NY, 1.37)),
    ("mano izq. Nerea (a la izq. de la imagen)", (NX - MANO[0], NY + MANO[1], MANO[2] + 0.05)),
    ("mano der. Nerea", (NX + MANO[0], NY + MANO[1], MANO[2] + 0.05)),
    ("pies Nerea", (NX, NY, 0.0)),
):
    x, y = proyectar(p)
    print(f"{nombre:42s} x={x / W:.2f} y={y / H:.2f}")
print(f"el marco deja ver x {vx:.0f}-{vx + vw:.0f} e y {vy:.0f}-{vy + vh:.0f} de la imagen")
# comprobación: ningún globo encima de la figura de Nerea (cara, manos, cuerpo)
silueta = quien == 2
for gid, cuerpo, _ in globos_img:
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(cuerpo, fill=255)
    n = int(np.count_nonzero(silueta & (np.array(m) > 0)))
    print(f"globo {gid}: {n} px encima de Nerea" + ("  <-- REVISAR" if n > 50 else ""))
print("ok", W, H, "distancia mínima", round(dmin, 2), "m")
