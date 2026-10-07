"""Mapa de profundidad (cerca = blanco, lejos = negro) para la viñeta p8.2 «Contra dioses».

QUÉ ES
  La imagen que se le da al ControlNet de profundidad para que la IA respete la
  composición del guion (pág. 8, viñeta 2, panel vertical e imponente): Nerea,
  PEQUEÑA, señala hacia un cielo enorme y sin estrellas, hacia el humo blanco que
  sube desde los veinte círculos.

POR QUÉ (07-10-2026)
  Con solo texto, la IA no la hacía pequeña (la escogida, c01_p8.2r s4122, la pone
  de medio cuerpo llenando la viñeta) y, cuando sí la hacía pequeña, llenaba el
  cielo con torres, obeliscos, columnas de piedra, un sol negro o una cruz de luz.
  Este mapa le dice a la IA tres cosas que el texto no logra:
    1. Cámara a ras del piso mirando hacia arriba: el horizonte queda abajo (~83 %
       de la altura) y el cielo ocupa las tres cuartas partes de la viñeta.
    2. Nerea mide ~13 % del alto de la viñeta (con el brazo alzado, ~17 %), de
       perfil mirando a la derecha, con el brazo derecho apuntando arriba y el
       libro contra el pecho. Su cabeza y su brazo quedan recortados contra el
       cielo, por encima de la muralla.
    3. El cielo vale 0 (lo más lejos posible): ahí no hay NADA sólido. Una torre, un
       obelisco o una columna de piedra contradirían el mapa. OJO: un sol, una luna o
       un eclipse NO lo contradicen (en un mapa de profundidad están tan lejos como
       el cielo, valen 0 igual); contra esos solo trabajan el negativo y haber
       quitado del prompt las líneas de foco. Del humo solo se marca el ARRANQUE:
       bocanadas tenues e irregulares que salen de algunos círculos (uno justo detrás
       de Nerea, para que su silueta oscura se recorte contra el humo blanco) y se
       borran antes de la mitad del cielo. Más arriba lo sube el texto. Un humo
       marcado hasta arriba se leía como una columnata (v1 de este mapa) y la IA ya
       había convertido el humo en columnas de piedra (p8.2r s4121 y s4123); en p1.1
       se vio además que el humo no se fuerza con el mapa.

  Los círculos son aros finos y bajos (no discos: los discos salían como platos
  blancos en p1.1 y p3.1). La muralla del anillo es una franja baja y lejana, sin
  torres.

CÓMO SE USA
  ../../../../arte-local/venv/bin/python mapa_p8.2.py
  Deja mapa_p8.2_depth.png (768x1344, el tamaño exacto del trabajo c01_p8.2h) y
  mapa_p8.2_vista.png (el mismo mapa con el marco de la maqueta y los globos,
  solo para revisarlo a ojo; NO se le da a la IA).

UNIDADES
  Metros. Cámara a 0,45 m del piso, inclinada 26° hacia arriba, campo vertical de
  74°. Nerea (1,5 m) a ~9 m. Muralla interior del anillo a ~51 m y de 3 m de alto:
  más baja y lejana que la de p1.1 a propósito, para que la cabeza y el brazo de
  Nerea queden contra el cielo y no contra la piedra.

RESULTADO (lo imprime al final)
  cielo ~78 % de la imagen · Nerea ~178 px de alto (13 %; ~17 % con el brazo) ·
  pies en y=0,87, x=0,66 · gris de Nerea 0,37 contra cielo 0 y muralla ~0,07.
"""

import os

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 768, 1344
SS = 4  # sobremuestreo para la silueta (bordes suaves)

# ---------------------------------------------------------------- cámara
CAM = np.array([0.0, 0.0, 0.45])
PITCH = np.radians(26.0)
VFOV = np.radians(74.0)
FWD = np.array([0.0, np.cos(PITCH), np.sin(PITCH)])  # mira hacia ARRIBA
RIGHT = np.array([1.0, 0.0, 0.0])
UP = np.cross(RIGHT, FWD)
TH = np.tan(VFOV / 2)
TW = TH * W / H

# profundidad -> gris: inversa de la distancia, normalizada, con gamma para abrir los medios
NEAR, FAR, GAMMA = 2.5, 140.0, 0.75


def gris(t):
    v = (1.0 / np.maximum(t, 1e-6) - 1.0 / FAR) / (1.0 / NEAR - 1.0 / FAR)
    return np.clip(v, 0, 1) ** GAMMA


def proyectar(p):
    rel = np.asarray(p, dtype=float) - CAM
    zc = rel @ FWD
    u = (rel @ RIGHT) / (zc * TW)
    v = (rel @ UP) / (zc * TH)
    return (u + 1) / 2 * W, (1 - v) / 2 * H, zc


# ---------------------------------------------------------------- rayos de la escena
ys, xs = np.mgrid[0:H, 0:W]
u = (xs + 0.5) / W * 2 - 1
v = 1 - (ys + 0.5) / H * 2
D = FWD[None, None] + u[..., None] * TW * RIGHT + v[..., None] * TH * UP
D /= np.linalg.norm(D, axis=-1, keepdims=True)
best = np.full((H, W), np.inf)


def tomar(t, ok):
    global best
    best = np.minimum(best, np.where(ok & (t > 1e-3), t, np.inf))


def plano(z):
    dz = np.where(np.abs(D[..., 2]) > 1e-9, D[..., 2], 1e-9)
    t = (z - CAM[2]) / dz
    return t, CAM[0] + t * D[..., 0], CAM[1] + t * D[..., 1]


def pared_dentro(cx, cy, r, z0, z1):
    """Cara interior de un cilindro que rodea a la cámara (la muralla del anillo)."""
    ox, oy = CAM[0] - cx, CAM[1] - cy
    a = D[..., 0] ** 2 + D[..., 1] ** 2
    b = 2 * (ox * D[..., 0] + oy * D[..., 1])
    c = ox**2 + oy**2 - r**2
    disc = np.maximum(b * b - 4 * a * c, 0)
    t = (-b + np.sqrt(disc)) / (2 * np.maximum(a, 1e-9))
    z = CAM[2] + t * D[..., 2]
    tomar(t, (z >= z0) & (z <= z1))


# piso de piedra
t, gx, gy = plano(0.0)
tomar(t, D[..., 2] < -1e-6)

# el anillo: centro del ritual delante de la cámara
CENTRO = np.array([0.0, 11.0])
pared_dentro(CENTRO[0], CENTRO[1], 40.0, 0.0, 3.0)  # muralla baja y lejana (~51 m), sin torres

# veinte círculos rituales: 8 en un anillo interior, 12 en uno exterior (como profundidad_circulos.py)
R_CIRC, ALTO_AROS = 1.25, 0.07
circulos = [(4.5, 2 * np.pi * k / 8 + np.pi / 8) for k in range(8)] + [
    (8.5, 2 * np.pi * k / 12) for k in range(12)
]
circulos = [(CENTRO[0] + r * np.cos(a), CENTRO[1] + r * np.sin(a)) for r, a in circulos]
t, px, py = plano(ALTO_AROS)
for cx, cy in circulos:
    rr = np.hypot(px - cx, py - cy)
    tomar(t, (rr <= R_CIRC) & (rr >= R_CIRC - 0.22) & (D[..., 2] < 0))  # aro fino, no disco

cielo = ~np.isfinite(best)
escena = gris(np.where(cielo, FAR, best))
escena[cielo] = 0.0

# ---------------------------------------------------------------- humo (muy tenue)
# Solo el ARRANQUE de cada penacho: bocanadas suaves e irregulares que salen de los círculos y se
# borran antes de los ~12 m de altura. Más arriba el cielo queda en 0 y el humo lo sube el texto.
# (v1 del 07-10 marcaba los penachos hasta arriba: quince franjas parejas que se leían como una
# columnata, justo lo que la IA ya había inventado en p8.2r s4121 y s4123.)
rng = np.random.default_rng(812)
humo = Image.new("L", (W, H), 0)
GANANCIA_HUMO = 0.55  # relativo al gris que tendría algo sólido a esa distancia
NERE = np.array([1.1, 9.0])  # dónde está parada Nerea (x, y) en metros
penachos = []
for n, (cx, cy) in enumerate(circulos):
    # no se ponen penachos ENTRE la cámara y Nerea (la taparían): solo detrás o a los lados
    if cy < NERE[1] + 1.0 and abs(cx - NERE[0]) < 3.5:
        continue
    if cy < 4.0:  # los de muy cerca quedan fuera de cuadro o tapan todo
        continue
    detras = abs(cx - NERE[0]) < 2.0 and cy > NERE[1]
    if not detras and rng.random() < 0.45:  # no todos: así no queda una fila pareja
        continue
    penachos.append(
        (cx, cy, rng.uniform(0, 2 * np.pi), rng.uniform(0.3, 0.8), rng.uniform(7.0, 12.0))
    )
for cx, cy, fase, amp, alto in penachos:
    capa = Image.new("L", (W, H), 0)
    dh = ImageDraw.Draw(capa)
    # de arriba hacia abajo: lo de abajo (más claro) queda encima de lo de arriba
    for z in np.arange(alto, 0.05, -0.12):
        x = cx + amp * np.sin(z / 3.5 + fase) * min(1.0, z / 4.0)
        r = 0.32 + 0.06 * z  # hilos que se abren poco: separados, no una masa
        r *= 1.0 + 0.3 * np.sin(z / 1.1 + 3 * fase)  # bocanadas
        sx, sy, zc = proyectar((x, cy, z))
        if zc <= 0.5:
            continue
        rad = r / (zc * TW) * W / 2
        dist = np.linalg.norm(np.array([x, cy, z]) - CAM)
        val = float(gris(dist)) * GANANCIA_HUMO * (1 - z / alto) ** 1.5
        if val * 255 >= 1:
            dh.ellipse([sx - rad, sy - rad, sx + rad, sy + rad], fill=int(round(val * 255)))
    humo = ImageChops.lighter(humo, capa)
humo_a = np.asarray(humo.filter(ImageFilter.GaussianBlur(7)), dtype=np.float32) / 255.0
# el humo solo se ve donde lo de atrás está más lejos (cielo, muralla, piso lejano)
escena = np.where(humo_a > escena, humo_a, escena)

# ---------------------------------------------------------------- Nerea (silueta de perfil, en pantalla)
ALTO_NEREA = 1.5
pie_x, pie_y, zc_pie = proyectar((NERE[0], NERE[1], 0.0))
cab_x, cab_y, _ = proyectar((NERE[0], NERE[1], ALTO_NEREA))
alto_px = pie_y - cab_y
val_nerea = float(gris(np.linalg.norm(np.array([NERE[0], NERE[1], 0.9]) - CAM)))


def P(x, y):
    """Coordenadas de la figura (0 = pies, 1 = coronilla; x>0 = hacia donde mira) -> píxeles sobremuestreados."""
    return ((pie_x + x * alto_px) * SS, (pie_y - y * alto_px) * SS)


fig = Image.new("L", (W * SS, H * SS), 0)
df = ImageDraw.Draw(fig)
# túnica remendada de anciana: acampanada abajo, hombros estrechos y caídos, apenas encorvada
df.polygon([P(-0.21, 0.0), P(-0.06, 0.015), P(0.08, 0.0), P(0.20, 0.0), P(0.15, 0.18), P(0.12, 0.36),
            P(0.10, 0.50), P(0.11, 0.66), P(0.10, 0.76), P(0.06, 0.81), P(0.0, 0.825), P(-0.08, 0.80),
            P(-0.13, 0.73), P(-0.14, 0.64), P(-0.12, 0.52), P(-0.12, 0.40), P(-0.15, 0.20)], fill=255)  # fmt: skip
# cuello, cabeza y moño (el moño atrás, a la izquierda: mira a la derecha)
df.polygon([P(-0.03, 0.79), P(0.06, 0.79), P(0.07, 0.87), P(-0.01, 0.87)], fill=255)
for x, y, r in ((0.045, 0.905, 0.072), (-0.045, 0.945, 0.038)):
    df.ellipse([*P(x - r, y + r), *P(x + r, y - r)], fill=255)
# brazo derecho alzado (el de adelante), apuntando arriba y a la derecha (~62°)
hombro, codo, mano, dedo = (0.05, 0.77), (0.14, 0.97), (0.23, 1.15), (0.25, 1.195)
df.line([P(*hombro), P(*codo)], fill=255, width=int(0.06 * alto_px * SS))
df.line([P(*codo), P(*mano)], fill=255, width=int(0.04 * alto_px * SS))  # antebrazo flaco, al aire
df.ellipse([*P(mano[0] - 0.026, mano[1] + 0.026), *P(mano[0] + 0.026, mano[1] - 0.026)], fill=255)
df.line([P(*mano), P(*dedo)], fill=255, width=max(2, int(0.016 * alto_px * SS)))  # índice
# la manga ancha, al alzar el brazo, se escurre hasta el codo y cuelga como una bolsa
df.polygon([P(0.00, 0.78), P(0.10, 0.94), P(0.16, 1.00), P(0.19, 0.93), P(0.17, 0.84),
            P(0.12, 0.74), P(0.07, 0.66)], fill=255)  # fmt: skip
# brazo izquierdo: aprieta el libro viejo contra el pecho
df.polygon([P(0.08, 0.54), P(0.155, 0.555), P(0.145, 0.655), P(0.07, 0.645)], fill=255)  # libro
fig = fig.resize((W, H), Image.LANCZOS)
masc = np.asarray(fig, dtype=np.float32) / 255.0
# volumen: un poco más clara en el centro del cuerpo que en los bordes
borde = np.asarray(fig.filter(ImageFilter.GaussianBlur(4)), dtype=np.float32) / 255.0
cuerpo = val_nerea * (0.9 + 0.1 * borde)
escena = escena * (1 - masc) + np.maximum(escena, cuerpo) * masc

out = (np.clip(escena, 0, 1) * 255).astype(np.uint8)
Image.fromarray(out).convert("RGB").save(os.path.join(AQUI, "mapa_p8.2_depth.png"))

# ---------------------------------------------------------------- vista de revisión (no va a la IA)
vista = Image.fromarray(out).convert("RGB")
dv = ImageDraw.Draw(vista)
# marco de la maqueta: 760x1330 dentro de 768x1344, foco 0,5/0,5 y zoom 1 -> casi toda la imagen
mx0, my0 = (W - 760) / 2, (H - 1330) / 2
dv.rectangle([mx0, my0, mx0 + 760, my0 + 1330], outline=(255, 60, 60), width=2)
for gx_, gy_, gw, gh in (
    (0.27, 0.17, 0.30, 0.13),
    (0.34, 0.62, 0.42, 0.26),
):  # globos de la maqueta (aprox.)
    cx_, cy_ = mx0 + gx_ * 760, my0 + gy_ * 1330
    dv.ellipse(
        [cx_ - gw * 380, cy_ - gh * 665, cx_ + gw * 380, cy_ + gh * 665],
        outline=(80, 160, 255),
        width=2,
    )
dv.line([(0, pie_y), (W, pie_y)], fill=(60, 200, 60))
vista.save(os.path.join(AQUI, "mapa_p8.2_vista.png"))

print(f"ok {W}x{H} · cielo {cielo.mean():.0%} · Nerea {alto_px:.0f} px de alto ({alto_px / H:.0%}) "
      f"· pies en y={pie_y / H:.2f}, x={pie_x / W:.2f} · gris Nerea {val_nerea:.2f} · penachos {len(penachos)} "
      f"· humo máx {humo_a.max():.2f}")  # fmt: skip
