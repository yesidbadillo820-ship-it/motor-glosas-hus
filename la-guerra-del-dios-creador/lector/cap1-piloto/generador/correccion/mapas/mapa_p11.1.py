"""Mapa de profundidad (cerca = blanco, lejos = negro) para la viñeta p11.1 «Los veinte, de pie».

QUÉ ES
  La imagen que se le da al ControlNet de profundidad para que la IA respete la
  composición del guion (pág. 11, viñeta 1, página completa): los veinte
  resucitados de pie, dispersos por el anillo de Fortaleza Cero, mirándose entre
  ellos por primera vez. La dirección (direccion.json) pone el foco en Alejandro:
  en el CENTRO tiene que distinguirse el hombre de armadura blanca y manto.

POR QUÉ (07-10-2026)
  El mapa anterior (arte-local/profundidad_grupo_cerca.py -> p11-1_cerca_depth.png)
  ponía veinte cilindros IGUALES: la figura del centro medía lo mismo que las
  demás, tenía otras pegadas detrás y ninguna tenía frente ni espalda. La IA hizo
  lo que el mapa decía: veinte personas parejas, casi todas de espaldas caminando
  hacia el fondo, y nadie distinto en el centro (escogida c01_p11.1e s1141).
  Este mapa le dice a la IA lo que el texto no logra:
    1. En el centro de la imagen, una figura MÁS GRANDE que todas (es la más cercana
       entera), de frente, con un manto que se abre en trapecio detrás de ella, y
       con un claro alrededor: nadie pegado detrás ni a los lados, para que su
       silueta se lea contra el piso y la muralla.
    2. Los otros diecinueve, más pequeños, regados por el patio a distancias
       distintas y GIRADOS unos hacia otros (de perfil, en parejas y tríos): la
       silueta angosta es una figura de lado; la ancha, una de frente. Así se pide
       «mirándose» con la forma y no solo con la palabra.
    3. Las siluetas cambian (abrigos anchos, un gorro de piel, un casco con cresta,
       un moño de samurái, lanzas, un estandarte, una naginata, mujeres algo más
       bajas, piernas o ropa hasta el piso) para que no salgan veinte túnicas iguales.
    4. La muralla circular es lejana, con almenas y solo dos torres cortas a los
       lados: el centro del muro queda liso (en la v3 anterior ahí salieron una
       cúpula y dos estatuas gigantes). El cielo es una franja de ~17 % arriba (ahí
       va la cartela con los veinte nombres) y vale 0: ahí no hay nada sólido, ni
       sol, ni cúpula, ni estatua, ni nadie sobre el muro.
    5. Nadie está más cerca de la cámara que Alejandro. Se probó con dos figuras
       grandes en las esquinas de abajo (para «meter» al lector en el grupo) y se
       quitó: medían casi el doble que él y le robaban el protagonismo, que fue
       justo lo que pasó en s1141 (dos espaldas grandes delante).

  Resultado (lo imprime el script): Alejandro ocupa x 0,36-0,64 e y 0,50-0,82 de la
  imagen (32 % del alto), con la cara hacia (0,50; 0,52); los otros diecinueve se ven
  todos, entre el 6 % y el 34 % del alto.

CÓMO SE USA
  ../../../../arte-local/venv/bin/python mapa_p11.1.py     (unos 10 s, sin PyTorch)
  Deja mapa_p11.1_depth.png (832x1216, el tamaño exacto del trabajo c01_p11.1h) y
  mapa_p11.1_vista.png (el mismo mapa con las cartelas de la maqueta, la franja de
  caras que no se tapa y la caja de Alejandro, solo para revisarlo a ojo; NO se le
  da a la IA). Imprime dónde quedó Alejandro en la imagen (para maqueta.json).

UNIDADES
  Metros. Alejandro en (0, 0), mirando a la cámara (hacia -y), 1,86 m. La cámara
  está en (0, -4,4, 3,2): a 4,4 m de él y a 3,2 m del piso (como desde una
  escalinata), inclinada 17° hacia abajo, campo vertical de 58°. El patio es un
  círculo de radio 30 m con centro en (0, 9); el muro mide 5,5 m y las torres 9 m.
  Las figuras se ubican por su x EN LA IMAGEN (fracción del ancho) y su profundidad
  en metros (función x_en_imagen), para que caigan donde se las quiere ver.
"""

import os

import numpy as np
from PIL import Image, ImageDraw

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 832, 1216

# ---------------------------------------------------------------- cámara
CAM_D, CAM_H = 4.4, 3.2  # distancia horizontal a Alejandro y altura de la cámara
PITCH = np.radians(17.0)  # inclinada hacia abajo
VFOV = np.radians(58.0)
cam = np.array([0.0, -CAM_D, CAM_H])
fwd = np.array([0.0, np.cos(PITCH), -np.sin(PITCH)])
right = np.array([1.0, 0.0, 0.0])
up = np.cross(right, fwd)
th = np.tan(VFOV / 2)
tw = th * W / H
ys, xs = np.mgrid[0:H, 0:W]
u = (xs + 0.5) / W * 2 - 1
v = 1 - (ys + 0.5) / H * 2
d = fwd[None, None] + u[..., None] * tw * right + v[..., None] * th * up
d /= np.linalg.norm(d, axis=-1, keepdims=True)
O = cam
best = np.full((H, W), np.inf)
quien = np.full((H, W), -1, dtype=np.int32)  # qué figura se ve en cada píxel (-1 = escenario)


def tomar(t, ok, idx=-1):
    global best
    t = np.where(ok & (t > 1e-3), t, np.inf)
    mejor = t < best
    best = np.where(mejor, t, best)
    quien[mejor] = idx


def proyectar(p):
    """Punto 3D -> (x, y) en fracción de la imagen."""
    q = np.asarray(p, float) - O
    zc = q @ fwd
    return 0.5 + (q @ right) / zc / tw / 2, 0.5 - (q @ up) / zc / th / 2


# ---------------------------------------------------------------- primitivas
def cilindro(cx, cy, r, z0, z1, tapa=True, idx=-1):
    ox, oy = O[0] - cx, O[1] - cy
    a = d[..., 0] ** 2 + d[..., 1] ** 2
    b = 2 * (ox * d[..., 0] + oy * d[..., 1])
    c = ox**2 + oy**2 - r**2
    disc = b * b - 4 * a * c
    okd = disc >= 0
    sq = np.sqrt(np.where(okd, disc, 0))
    for t in ((-b - sq) / (2 * a), (-b + sq) / (2 * a)):
        z = O[2] + t * d[..., 2]
        tomar(t, okd & (z >= z0) & (z <= z1), idx)
    if tapa:
        dz = np.where(np.abs(d[..., 2]) > 1e-9, d[..., 2], -1e-9)
        t = (z1 - O[2]) / dz
        px, py = O[0] + t * d[..., 0] - cx, O[1] + t * d[..., 1] - cy
        tomar(t, px**2 + py**2 <= r**2, idx)


def esfera(cx, cy, cz, r, idx=-1):
    oc = O - np.array([cx, cy, cz])
    b = 2 * (d @ oc)
    c = oc @ oc - r * r
    disc = b * b - 4 * c
    ok = disc >= 0
    tomar((-b - np.sqrt(np.where(ok, disc, 0))) / 2, ok, idx)


def _local(cx, cy, phi):
    """Origen y dirección del rayo en ejes de la figura: l = costado, f = hacia donde mira."""
    f = np.array([np.cos(phi), np.sin(phi)])
    lat = np.array([-np.sin(phi), np.cos(phi)])
    o = np.array([O[0] - cx, O[1] - cy])
    return (
        o @ lat,
        o @ f,
        d[..., 0] * lat[0] + d[..., 1] * lat[1],
        d[..., 0] * f[0] + d[..., 1] * f[1],
    )


def elipse(cx, cy, phi, a, b, z0, z1, idx=-1):
    """Cilindro de sección elíptica: a = media anchura de hombro a hombro, b = de pecho a espalda."""
    ol, of, dl, df = _local(cx, cy, phi)
    A = (dl / a) ** 2 + (df / b) ** 2
    B = 2 * (ol * dl / a**2 + of * df / b**2)
    C = (ol / a) ** 2 + (of / b) ** 2 - 1
    disc = B * B - 4 * A * C
    ok = disc >= 0
    sq = np.sqrt(np.where(ok, disc, 0))
    for t in ((-B - sq) / (2 * A), (-B + sq) / (2 * A)):
        z = O[2] + t * d[..., 2]
        tomar(t, ok & (z >= z0) & (z <= z1), idx)
    dz = np.where(np.abs(d[..., 2]) > 1e-9, d[..., 2], -1e-9)
    t = (z1 - O[2]) / dz
    tomar(t, ((ol + t * dl) / a) ** 2 + ((of + t * df) / b) ** 2 <= 1, idx)


def elipsoide(cx, cy, cz, phi, rl, rf, rz, idx=-1):
    """Elipsoide girado: rl de costado, rf de frente a espalda, rz de alto (cresta de casco)."""
    ol, of, dl, df = _local(cx, cy, phi)
    oz, dzz = O[2] - cz, d[..., 2]
    A = (dl / rl) ** 2 + (df / rf) ** 2 + (dzz / rz) ** 2
    B = 2 * (ol * dl / rl**2 + of * df / rf**2 + oz * dzz / rz**2)
    C = (ol / rl) ** 2 + (of / rf) ** 2 + (oz / rz) ** 2 - 1
    disc = B * B - 4 * A * C
    ok = disc >= 0
    tomar((-B - np.sqrt(np.where(ok, disc, 0))) / (2 * A), ok, idx)


def manto(cx, cy, phi, a1, b1, z1, abre, idx=-1):
    """Manto: medio cono elíptico DETRÁS de la figura, que se abre desde los hombros (z1) hasta el piso."""
    ol, of, dl, df = _local(cx, cy, phi)
    s0 = 1 + abre * (z1 - O[2])
    s1 = -abre * d[..., 2]
    ql0, ql1, qf0, qf1 = ol / a1, dl / a1, of / b1, df / b1
    A = ql1**2 + qf1**2 - s1**2
    A = np.where(np.abs(A) < 1e-9, 1e-9, A)
    B = 2 * (ql0 * ql1 + qf0 * qf1 - s0 * s1)
    C = ql0**2 + qf0**2 - s0**2
    disc = B * B - 4 * A * C
    ok = disc >= 0
    sq = np.sqrt(np.where(ok, disc, 0))
    for t in ((-B - sq) / (2 * A), (-B + sq) / (2 * A)):
        z = O[2] + t * d[..., 2]
        qf = qf0 + t * qf1
        tomar(t, ok & (z >= 0.05) & (z <= z1) & (qf <= 0.15) & (s0 + s1 * t > 0), idx)


def persona(i, x, y, phi, alto=1.75, ancho=1.0, arma=None, tunica=False, cabeza=None):
    """Una figura de pie: piernas (o túnica larga), torso, cabeza, brazos y, si toca, un arma larga."""
    a, b = 0.21 * ancho, 0.13 * ancho
    lat = np.array([-np.sin(phi), np.cos(phi)])
    if tunica:  # ropa hasta el piso (túnica, abrigo largo, kimono)
        elipse(x, y, phi, a, b, 0.0, 0.81 * alto, i)
    else:
        for s in (-1, 1):  # piernas
            px, py = np.array([x, y]) + s * 0.085 * ancho * lat
            cilindro(px, py, 0.075 * ancho, 0.0, 0.5 * alto, True, i)
        elipse(x, y, phi, a * 1.02, b * 1.05, 0.38 * alto, 0.52 * alto, i)  # faldón, cinturón
        elipse(x, y, phi, a, b, 0.5 * alto, 0.81 * alto, i)  # torso
    elipse(x, y, phi, a * 0.62, b * 0.75, 0.81 * alto, 0.86 * alto, i)  # cuello y hombros
    rc = 0.105 * alto / 1.75
    esfera(x, y, 0.925 * alto, rc, i)  # cabeza
    if cabeza == "cresta":  # casco con cresta de crin, de adelante hacia atrás
        elipsoide(x, y, 0.925 * alto + rc * 1.1, phi, 0.03, rc * 1.5, rc * 0.7, i)
    elif cabeza == "gorro":  # gorro de piel, más ancho que la cabeza
        cilindro(x, y, rc * 1.25, 0.925 * alto + rc * 0.2, 0.925 * alto + rc * 1.7, True, i)
    elif cabeza == "mono":  # moño alto (samurái)
        esfera(
            *(np.array([x, y]) - 0.35 * rc * np.array([np.cos(phi), np.sin(phi)])),
            0.925 * alto + rc * 1.05,
            rc * 0.42,
            i,
        )
    for s in (-1, 1):  # brazos colgando a los costados
        bx, by = np.array([x, y]) + s * (a + 0.05) * lat
        cilindro(bx, by, 0.055 * ancho, 0.44 * alto, 0.8 * alto, True, i)
    if arma:  # lanza, estandarte o naginata, apoyada en el piso a un costado
        largo = {"lanza": 2.5, "estandarte": 2.9, "naginata": 2.2}[arma]
        bx, by = np.array([x, y]) + (a + 0.16) * lat
        cilindro(bx, by, 0.028, 0.0, largo, True, i)
        if arma == "estandarte":  # tela enrollada arriba del asta
            cilindro(bx, by, 0.09, largo - 0.9, largo - 0.1, True, i)


def x_en_imagen(fx, y):
    """x del mundo para que los pies de una figura a profundidad y caigan en la fracción fx del ancho."""
    q = np.array([0.0, y, 0.0]) - O
    return (fx - 0.5) * 2 * tw * (q @ fwd)


# ---------------------------------------------------------------- escenario
# piso
dz = np.where(d[..., 2] < -1e-6, d[..., 2], -1e-6)
tomar(-O[2] / dz, d[..., 2] < -1e-6)

# muralla circular (la cámara está DENTRO del patio: se ve la cara interna del muro)
ANILLO_Y, R_IN, H_MURO = 9.0, 30.0, 5.5
cilindro(0.0, ANILLO_Y, R_IN, 0.0, H_MURO, tapa=False)
for k in range(72):  # almenas sobre el borde interno
    ang = 2 * np.pi * k / 72
    cilindro(
        R_IN * 1.012 * np.cos(ang),
        ANILLO_Y + R_IN * 1.012 * np.sin(ang),
        0.55,
        H_MURO,
        H_MURO + 0.8,
        True,
    )
for ang_g in (66, 114):  # dos torres cortas al fondo, a los lados (el centro del muro queda liso)
    ang = np.radians(ang_g)
    cilindro(R_IN * 1.03 * np.cos(ang), ANILLO_Y + R_IN * 1.03 * np.sin(ang), 2.6, 0.0, 9.0, True)

# ---------------------------------------------------------------- los veinte
# 0 = Alejandro: el más cercano entero, en el centro, de frente, con manto y un claro alrededor.
ALE_ALTO = 1.86
persona(0, 0.0, 0.0, -np.pi / 2, alto=ALE_ALTO, ancho=1.08)
manto(0.0, 0.0, -np.pi / 2, 0.27, 0.22, 0.83 * ALE_ALTO, 0.65, 0)


def mira(desde, hacia):
    return np.arctan2(hacia[1] - desde[1], hacia[0] - desde[0])


# Los otros diecinueve: (nombre, x en la imagen [0-1], profundidad y [m], a quién mira, alto, anchura, arma, túnica[, cabeza]).
# Se miran entre ellos: parejas y tríos girados unos hacia otros. Nadie queda pegado detrás de
# Alejandro (franja x 0,36-0,64 libre desde su cabeza hasta sus pies).
G = [
    # dos en los bordes, un poco detrás de él, cortados por el marco pero con la cabeza dentro:
    # de perfil, mirando hacia dentro (nadie más cerca de la cámara que Alejandro)
    ("e_izq", 0.03, 2.6, "b_izq2", 1.78, 1.2, None, True),  # abrigo de piel
    ("e_der", 0.97, 3.4, "b_der1", 1.74, 1.0, None, False),
    # a su altura, a los lados: de perfil, mirándolo
    ("a_izq", 0.17, 1.0, "ALE", 1.66, 0.95, "naginata", False),  # mujer con naginata
    ("a_der", 0.84, 1.8, "ALE", 1.80, 1.1, None, False, "cresta"),  # casco con cresta
    # pareja de la izquierda, cara a cara
    ("b_izq1", 0.12, 5.0, "b_izq2", 1.76, 1.0, None, False, "mono"),  # samurái
    ("b_izq2", 0.29, 6.2, "b_izq1", 1.64, 0.92, None, True),  # mujer de pelo largo
    # trío de la derecha
    ("b_der1", 0.70, 5.2, "b_der2", 1.78, 1.2, None, True, "gorro"),  # abrigo y gorro de piel
    ("b_der2", 0.88, 6.6, "b_der1", 1.72, 1.0, "lanza", False),
    ("b_der3", 0.77, 8.4, "b_der1", 1.76, 1.0, None, False),
    # segunda línea
    ("c_izq", 0.05, 9.5, "c_izq2", 1.75, 1.1, None, True),
    ("c_izq2", 0.22, 11.0, "c_izq", 1.68, 0.95, None, False),
    ("c_der", 0.95, 11.5, "b_der3", 1.80, 1.0, "lanza", False),
    # fondo (por encima de la cabeza de Alejandro en la imagen, o a los lados)
    ("f1", 0.33, 14.0, "f2", 1.74, 1.0, None, False),
    ("f2", 0.43, 16.5, "f1", 1.70, 1.0, None, True),
    ("f3", 0.58, 15.0, "f4", 1.82, 1.05, "estandarte", False),
    ("f4", 0.70, 13.5, "f3", 1.72, 1.1, None, True),
    ("f5", 0.13, 17.0, "f1", 1.76, 1.0, None, False),
    ("f6", 0.88, 18.0, "f4", 1.70, 1.0, None, False),
    ("f7", 0.52, 21.0, "ALE", 1.80, 1.0, None, False),
]
POS = {"ALE": (0.0, 0.0)}
for nom, fx, y, *_ in G:
    POS[nom] = (x_en_imagen(fx, y), y)
for i, (nom, fx, y, objetivo, alto, ancho, arma, tunica, *cab) in enumerate(G, start=1):
    persona(
        i,
        *POS[nom],
        mira(POS[nom], POS[objetivo]),
        alto=alto,
        ancho=ancho,
        arma=arma,
        tunica=tunica,
        cabeza=(cab or [None])[0],
    )

# ---------------------------------------------------------------- a gris (inverso de la distancia, como MiDaS)
cielo = ~np.isfinite(best)
dmin = float(np.min(best[~cielo]))
dmax = 60.0
inv = (1 / np.where(cielo, dmax, np.minimum(best, dmax)) - 1 / dmax) / (1 / dmin - 1 / dmax)
inv = np.clip(inv, 0, 1) ** 0.85
inv[cielo] = 0
out = (inv * 255).astype(np.uint8)
Image.fromarray(out).convert("RGB").save(os.path.join(AQUI, "mapa_p11.1_depth.png"))

# ---------------------------------------------------------------- informe: dónde quedó cada uno
yy, xx = np.nonzero(quien == 0)
caja = (xx.min() / W, yy.min() / H, xx.max() / W, yy.max() / H)
cara = proyectar((0.0, 0.0, 0.925 * ALE_ALTO))
alturas = []
for i in range(1, 20):
    yi, xi = np.nonzero(quien == i)
    if len(yi):
        alturas.append((yi.max() - yi.min()) / H)
print(
    f"Alejandro: caja x {caja[0]:.2f}-{caja[2]:.2f}, y {caja[1]:.2f}-{caja[3]:.2f} (alto {caja[3] - caja[1]:.2f}); cara en ({cara[0]:.2f}; {cara[1]:.2f})"
)
print(
    f"Los otros: {len(alturas)} visibles, alto visible entre {min(alturas):.2f} y {max(alturas):.2f}"
)
print(
    f"cielo {cielo.mean():.3f} de la imagen; línea más baja del cielo y={np.nonzero(cielo.any(axis=1))[0].max() / H:.2f}"
)

# ---------------------------------------------------------------- vista de revisión (no va a la IA)
vista = Image.fromarray(out).convert("RGB")
dv = ImageDraw.Draw(vista)
dv.rectangle(
    [0.06 * W, 0.015 * H, 0.94 * W, 0.105 * H], outline=(255, 80, 80), width=3
)  # cartela de nombres
dv.rectangle(
    [0.12 * W, 0.935 * H, 0.88 * W, 0.985 * H], outline=(255, 80, 80), width=3
)  # cartela del pie
cx_, cy_, rx_, ry_ = 0.5, 0.56, 0.44, 0.2  # no_tapar de la maqueta (estimada)
dv.ellipse(
    [(cx_ - rx_) * W, (cy_ - ry_) * H, (cx_ + rx_) * W, (cy_ + ry_) * H],
    outline=(80, 200, 255),
    width=2,
)
dv.rectangle([caja[0] * W, caja[1] * H, caja[2] * W, caja[3] * H], outline=(255, 220, 0), width=2)
vista.save(os.path.join(AQUI, "mapa_p11.1_vista.png"))
