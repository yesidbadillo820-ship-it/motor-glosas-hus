"""Mapa de profundidad (cerca = blanco, lejos = negro) para p10.2, «La última página». 1216x832.

QUÉ VIÑETA ES
  Capítulo 1, página 10, viñeta 2 (panel ancho): Nerea abre las manos y el libro que sostenía,
  ya casi polvo, termina de deshacerse en el aire; solo queda UNA última página flotando frente
  a ella, que lee en voz alta («Veinte guerreros. Veinte ecos de lo que fueron en vida…», en
  dos cartelas).

POR QUÉ HACE FALTA (07-10-2026)
  En las seis candidatas anteriores (c01_p10.2 s4101-s4103 y c01_p10.2r s4111-s4113) vuelan
  DECENAS de hojas y lascas grandes alrededor de ella; en la escogida (r s4112) además tiene el
  libro entero y abierto en las manos. Con solo texto la IA no cuenta: «single», «one page» no
  le dicen «una», y subirle el peso a «paper/page» le pidió MÁS papel. Este mapa obliga la
  composición: UNA sola lámina, la cosa más cercana a la cámara (la más blanca), en el centro
  de la imagen, a la altura del pecho, separada de ella; Nerea de frente detrás, con las manos
  abiertas a los lados, más abajo y por fuera de la hoja (para que no parezca que la sostiene);
  alrededor, aire vacío (cielo negro y piso que se aleja), donde no cabe otra hoja grande.

CÓMO ESTÁ HECHO
  Igual que mapa_p4.3.py: una cámara y rayos contra figuras simples (elipsoides, cápsulas y una
  lámina curva). Cámara a 1,35 m (la altura de los ojos de Nerea, que mide 1,50 m), a 2,6 m de
  ella, mirando 5,8° hacia abajo, con un ángulo de 23° (encuadre «cowboy shot»: de la cabeza a
  medio muslo). La hoja está a ~0,45 m delante del pecho, a 1,145 m del piso, mide 16 x 22 cm,
  inclinada 30° (la cara escrita mira hacia los ojos de ella; a la cámara le da el reverso,
  en blanco), girada 9° y apenas curvada, corrida 1 cm a la derecha del eje del cuerpo (una
  prenda sería simétrica), para que flote y no parezca una tabla.
  La hoja queda DENTRO de la silueta del cuerpo pero sin tocar su contorno: hay al menos
  28 px de túnica entre la hoja y el cielo (borde de los hombros, cuello, brazos). Así no
  comparte borde con el escote (eso la volvía babero o pechera) ni con el brazo (eso la
  volvía hoja sujeta bajo el brazo). Se mide con medir_p10.2.py.
  El gris es la inversa de la distancia normalizada y elevada a 1,6: así se separan bien los
  tres planos cercanos (hoja ~240-253, manos ~205, cuerpo ~170) y el fondo queda oscuro
  (piso 20-70 abajo, cielo 0).
  Se puso la cara y la hoja donde la maqueta ya las espera (no_tapar de p10.2: cara en
  x 0,5 / y 0,22 y hoja en x 0,5 / y 0,5 de la imagen) y se dejaron libres las dos cartelas de
  la derecha y el inserto de p10.1 (arriba a la izquierda).

QUÉ DEJA
  mapa_p10.2_depth.png    el mapa que va en control_image (1216x832, RGB)
  mapa_p10.2_vista.png    el mismo mapa con la puesta en página encima, solo para revisar:
                          gris punteado = lo que el recorte del marco deja fuera; amarillo = el
                          inserto de p10.1 que tapa esa esquina; azul = las dos cartelas;
                          rojo = cara y hoja que la maqueta no deja tapar.

USO
  .../arte-local/venv/bin/python mapa_p10.2.py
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
cam = np.array([0.0, 0.0, 1.35])
pitch = np.radians(5.8)  # hacia abajo
vfov = np.radians(23.3)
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


def proyectar(p):
    """Punto 3D -> píxel (x, y), para ubicar las figuras contra la maqueta."""
    q = np.asarray(p, float) - O
    z = q @ fwd
    return ((q @ right) / (z * tw) + 1) / 2 * W, (1 - (q @ up) / (z * th)) / 2 * H


def tomar(t, ok):
    global best
    best = np.minimum(best, np.where(ok & (t > 1e-3), t, np.inf))


def elipsoide(c, r, rot=None):
    """Elipsoide de centro c y semiejes r (x, y, z); rot = matriz 3x3 opcional (giro del cuerpo)."""
    r = np.asarray(r, float)
    R = np.eye(3) if rot is None else np.asarray(rot, float)
    oc = ((O - np.asarray(c, float)) @ R) / r
    dd = (d @ R) / r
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


def giro(eje, grados):
    a = np.radians(grados)
    c, s = np.cos(a), np.sin(a)
    if eje == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if eje == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def lamina(centro, ancho, alto, R, curva=0.012, n=1):
    """Hoja de papel: rectángulo ancho x alto, con una curva suave (las orillas izquierda y derecha
    se doblan `curva` metros hacia atrás). R lleva los ejes locales (x = ancho, z = alto,
    y = normal) a los del mundo. Se resuelve por pasos: el plano y luego la corrección de la curva."""
    c = np.asarray(centro, float)
    nrm = R[:, 1]
    ex, ez = R[:, 0], R[:, 2]
    den = d @ nrm
    t = ((c - O) @ nrm) / np.where(np.abs(den) < 1e-9, 1e-9, den)
    for _ in range(3):  # la curva: desplaza el plano según la distancia al eje vertical de la hoja
        p = O + t[..., None] * d
        lx = (p - c) @ ex
        desp = curva * (2 * lx / ancho) ** 2
        t = ((c + 0 * ex - O) @ nrm + desp) / np.where(np.abs(den) < 1e-9, 1e-9, den)
    p = O + t[..., None] * d
    lx = (p - c) @ ex
    lz = (p - c) @ ez
    ok = (np.abs(lx) <= ancho / 2) & (np.abs(lz) <= alto / 2)
    tomar(t, ok)


# ---- escenario --------------------------------------------------------------------------
# piso de piedra del anillo, que se aleja detrás de ella (sin muralla: arriba solo cielo negro,
# para que la cabeza y el moño se recorten contra la noche)
t_piso = -O[2] / np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
tomar(t_piso, (d[..., 2] < -1e-6) & (t_piso < 60))

# ---- Nerea: de frente, 1,50 m, menuda ------------------------------------------------------
NX, NY = 0.0, 2.60
elipsoide((NX, NY, 1.40), (0.075, 0.085, 0.108))  # cabeza
elipsoide((NX, NY + 0.035, 1.50), (0.042, 0.04, 0.036))  # moño (arriba y atrás)
elipsoide((NX, NY, 1.27), (0.042, 0.04, 0.06))  # cuello
elipsoide((NX, NY + 0.01, 1.205), (0.175, 0.095, 0.065))  # hombros (caídos, frágiles)
elipsoide((NX, NY + 0.01, 1.04), (0.155, 0.10, 0.20))  # pecho y cintura (túnica remendada)
elipsoide(
    (NX, NY + 0.025, 0.45), (0.205, 0.135, 0.56)
)  # la túnica de la cintura para abajo: una sola campana lisa
# (antes eran aros apilados y dejaban rebordes que la IA podía dibujar como anillos)
for lado in (-1, 1):  # lado -1 = su derecha (a la izquierda de la imagen)
    hombro = (NX + lado * 0.16, NY + 0.01, 1.19)
    codo = (
        NX + lado * 0.178,
        NY + 0.0,
        0.99,
    )  # codo pegado al costado (si sale hacia afuera parece «en jarra»)
    muneca = (NX + lado * 0.19, NY - 0.28, 0.985)  # el antebrazo viene hacia la cámara
    capsula(hombro, codo, 0.041)  # brazo, junto al cuerpo
    capsula(codo, muneca, 0.035)  # antebrazo
    # Mano abierta que suelta el polvo: palma hacia arriba, volcada hacia la cámara (así se ve la
    # palma y no el canto), dedos cortos abiertos en abanico hacia delante, afuera y un poco abajo,
    # y el pulgar hacia afuera (con la palma arriba, el pulgar queda del lado de afuera).
    # Probado el 07-10: con la palma horizontal salía un palito; volcada 50° con dedos largos, garras
    # colgando; con el codo a la altura de la muñeca, brazos en jarra.
    nrm = np.array([lado * 0.10, -0.62, 0.78])
    nrm /= np.linalg.norm(nrm)
    dd0 = np.array([lado * 0.45, -0.75, -0.35])
    dirk = dd0 - (dd0 @ nrm) * nrm
    dirk /= np.linalg.norm(dirk)
    anc = np.cross(nrm, dirk)
    if anc[0] * lado < 0:  # que «anc» apunte hacia afuera del cuerpo (donde va el pulgar)
        anc = -anc
    R_palma = (
        np.column_stack([anc, -dirk, nrm])
        if np.linalg.det(np.column_stack([anc, -dirk, nrm])) > 0
        else np.column_stack([-anc, -dirk, nrm])
    )
    pc = np.asarray(muneca) + dirk * 0.045
    elipsoide(pc, (0.04, 0.046, 0.014), R_palma)  # palma
    for k, ang in enumerate(
        (-30, -12, 6, 24)
    ):  # índice a meñique, en abanico (el índice, del lado del pulgar)
        a_ = np.radians(ang)
        dk = np.cos(a_) * dirk - np.sin(a_) * anc
        base = pc + dirk * 0.038 + anc * (0.026 - 0.017 * k)
        capsula(base, base + dk * (0.052 - 0.007 * abs(k - 1)) + nrm * 0.008, 0.0092, n=6)
    pulgar0 = pc + anc * 0.034 - dirk * 0.012
    capsula(
        pulgar0, pulgar0 + anc * 0.03 + dirk * 0.028 + nrm * 0.01, 0.0105, n=6
    )  # pulgar, hacia afuera

# ---- LA hoja: una sola, delante del pecho, flotando -----------------------------------------
# Revisión del 07-10: antes iba en (0.03, 2.08, 1.17) y girada 12°, y sus dos esquinas de arriba
# tocaban el contorno de la figura (la izquierda, la línea de los hombros junto al cuello; la
# derecha quedaba a 6 px del cielo, sobre el brazo). Bajada 2,5 cm, más al centro y girada 9°:
# 28 px de túnica alrededor, y su centro cae en el no_tapar de la maqueta (0,5 / 0,5).
# Segundo intento (07-10, tanda i): dentro de la silueta, la IA la dibujó como un parche de la túnica
# (un peto o un cuadro estampado en el pecho) en las cuatro candidatas de c01_p10.2h. Ahora flota
# FUERA del cuerpo: a la derecha de la imagen (su izquierda), un poco más abajo que la cara y
# delante, girada y torcida, con aire alrededor; ella la mira de lado. No va a la izquierda porque
# ahí la tapa el inserto p10.1, ni más arriba porque ahí va la primera cartela.
HOJA_C = (0.34, 2.22, 1.29)
R_hoja = giro("z", 16) @ giro("y", -24) @ giro("x", 18)
lamina(HOJA_C, 0.16, 0.22, R_hoja, curva=0.012)

# ---- profundidad -> gris (inversa normalizada, cerca = blanco) -----------------------------
cielo = ~np.isfinite(best)
dmin = float(np.min(best[~cielo]))
dmax = 60.0
inv = (1 / np.where(cielo, dmax, best) - 1 / dmax) / (1 / dmin - 1 / dmax)
g = np.clip(inv, 0, 1) ** 1.6  # separa los tres planos cercanos (hoja, manos, cuerpo)
g[cielo] = 0
img = (
    Image.fromarray((g * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)).convert("RGB")
)
img.save(os.path.join(AQUI, "mapa_p10.2i_depth.png"))

# ---- copia de revisión con la puesta en página ----------------------------------------------
vin = {}
for pag in json.load(open(MAQUETA, encoding="utf-8"))["paginas"]:
    for vi in pag["vinetas"]:
        vin[vi["id"]] = vi
v10 = vin["p10.2"]
(bx0, by0), _, (bx1, by1), _ = v10["marco"]
bw, bh = bx1 - bx0, by1 - by0
esc = max(bw / W, bh / H) * (v10.get("zoom") or 1.0)
vw, vh = bw / esc, bh / esc  # parte de la imagen que se ve en el marco (en píxeles de la imagen)
fx, fy = v10.get("foco") or [0.5, 0.5]
wx = min(max(fx * W - vw / 2, 0), W - vw)
wy = min(max(fy * H - vh / 2, 0), H - vh)


def marco_a_img(px, py):
    """Punto en fracciones del MARCO (como «pos» de los globos) -> píxel de la imagen."""
    return wx + px * vw, wy + py * vh


rev = img.copy()
dr = ImageDraw.Draw(rev)
for x0 in range(0, int(wx), 6):  # lo que el recorte deja fuera, a la izquierda y a la derecha
    dr.line([(x0, 0), (x0, H)], fill=(90, 90, 90))
for x0 in range(int(wx + vw), W, 6):
    dr.line([(x0, 0), (x0, H)], fill=(90, 90, 90))
(ix0, iy0), _, (ix1, iy1), _ = vin["p10.1"]["marco"]  # el inserto de p10.1, encima de p10.2
a = marco_a_img((ix0 - bx0) / bw, (iy0 - by0) / bh)
b = marco_a_img((ix1 - bx0) / bw, (iy1 - by0) / bh)
dr.rectangle([a, b], outline=(255, 210, 0), width=4)
dr.text((a[0] + 8 + max(0, wx - a[0]), b[1] - 18), "inserto p10.1", fill=(255, 210, 0))
for gl, ancho, alto in zip(
    v10["globos"], (0.343, 0.357), (0.077, 0.146)
):  # medidas tomadas de pagina_10.webp
    px, py = gl["pos"]  # ancla arriba-izquierda, en fracciones del marco
    dr.rectangle(
        [marco_a_img(px, py), marco_a_img(px + ancho, py + alto)], outline=(0, 120, 255), width=3
    )
for z in v10["no_tapar"]:
    cx, cy, rx, ry = z["elipse"]  # en fracciones de la IMAGEN
    dr.ellipse(
        [(cx - rx) * W, (cy - ry) * H, (cx + rx) * W, (cy + ry) * H], outline=(255, 0, 0), width=3
    )
rev.save(os.path.join(AQUI, "mapa_p10.2i_vista.png"))

for nombre, p in (
    ("moño de Nerea (arriba)", (NX, NY + 0.035, 1.54)),
    ("cara de Nerea", (NX, NY - 0.08, 1.40)),
    ("mentón", (NX, NY - 0.07, 1.30)),
    ("hoja, centro", HOJA_C),
    ("mano der. de ella (izq. de la imagen)", (NX - 0.21, NY - 0.35, 0.965)),
    ("mano izq. de ella (der. de la imagen)", (NX + 0.21, NY - 0.35, 0.965)),
):
    x, y = proyectar(p)
    print(f"{nombre:40s} x={x:6.0f} ({x / W:.2f})  y={y:6.0f} ({y / H:.2f})")
hoja = np.asarray(img.convert("L"))
print("ventana visible del marco: x", round(wx), "a", round(wx + vw), "de", W)
print(
    "gris: hoja",
    hoja[int(proyectar(HOJA_C)[1]), int(proyectar(HOJA_C)[0])],
    "| cuerpo",
    hoja[700, 608],
    "| cara",
    hoja[int(proyectar((0, NY - 0.08, 1.40))[1]), 608],
    "| piso abajo a la izq.",
    hoja[820, 200],
    "| cielo",
    hoja[40, 300],
)
print("ok", W, H, "distancia mínima", round(dmin, 2), "m")
