#!/usr/bin/env python3
"""Compone las 14 páginas de un capítulo de «La Guerra del Dios Creador» (libro impreso, B5).

Nació para el capítulo 1 y desde el 07-10-2026 sirve para cualquier capítulo: se le da la maqueta de
ese capítulo con --maqueta (ruta absoluta). Las rutas de esa maqueta (escogidas, arte, trazos de las
onomatopeyas, salida) se leen desde la carpeta de la maqueta; las fuentes de rotulación, si no están
ahí, desde la carpeta de este programa. Con la maqueta del capítulo 1, todo sale igual que antes.

Lee  maqueta.json   (marcos, globos, cartelas y onomatopeyas de cada página)
y    escogidas.json (qué imagen va en cada viñeta; si falta, pone un marcador gris)
y escribe salida/pagina_01.png … pagina_14.png y salida/hoja_miniaturas.png.

Uso (desde esta carpeta, con la sesión normal, sin permisos especiales):
  python3 componer.py                 arma las 14 páginas y la hoja de miniaturas
  python3 componer.py --pagina 5      arma solo la página 5 (y rehace la hoja)
  python3 componer.py --guias         dibuja encima la zona segura, las caras a no tapar y el foco
  python3 componer.py --revisar       solo revisa (textos contra el guion, choques, recortes); no dibuja
  python3 componer.py --disponibles   lista las versiones generadas que hay para cada viñeta
  python3 componer.py --pagina-viva DIR   exporta la maqueta al formato de la página viva

Solo usa Pillow. Cada página se dibuja con letras y trazos al doble de resolución y luego se
reduce (para que los bordes salgan suaves); el proceso no pasa de ~350 MB de memoria.
Todo lo que escribe queda en salida/ (o en la carpeta que se le dé a --pagina-viva).
"""

import argparse
import json
import math
import os
import re

from PIL import Image, ImageChops, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = AQUI  # carpeta de la maqueta en uso (main la cambia si la maqueta está en otra carpeta)
SFX_ARCHIVO = "sfx_cap1.json"  # trazos de las onomatopeyas (main lo toma de la maqueta)
SS = 2  # sobremuestreo de la capa de tinta
TINTA = (17, 17, 17, 255)
BLANCO = (255, 255, 255, 255)
PAPEL = (255, 255, 255)
CREMA = (246, 241, 227, 255)  # caja de cartela (la misma de la página viva)
PERGAMINO = (239, 230, 207, 255)


# ---------------------------------------------------------------------------- utilidades
def ruta(p):
    """Ruta relativa a la carpeta de la maqueta (o absoluta, tal cual). Solo las fuentes de rotulación
    («fuentes/...»), si no están junto a la maqueta, se toman de la carpeta de este programa: así los
    capítulos comparten las fuentes, y nada más (ni escogidas, ni imágenes, ni la salida) se cruza
    entre capítulos."""
    if os.path.isabs(p):
        return p
    c = os.path.normpath(os.path.join(BASE, p))
    if BASE != AQUI and p.replace("\\", "/").startswith("fuentes/") and not os.path.exists(c):
        return os.path.normpath(os.path.join(AQUI, p))
    return c


def leer_json(p):
    with open(ruta(p), encoding="utf-8") as f:
        return json.load(f)


def caja(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def rnd(n):
    x = math.sin(n * 127.1 + 311.7) * 43758.5453
    return x - math.floor(x)


def tipografia(s):
    """Comillas rectas del guion -> comillas tipográficas (no cambia palabras)."""
    out, abre = [], True
    for ch in s:
        if ch == '"':
            out.append("“" if abre else "”")
            abre = not abre
        else:
            out.append(ch)
    return "".join(out)


def tipografia_lineas(lineas):
    """Como tipografia(), pero llevando la cuenta de comillas abiertas de un renglón al otro."""
    junto = tipografia("\n".join(lineas))
    return junto.split("\n")


def mayus(s):
    return s.upper()  # en Python, upper() respeta tildes y eñes del español


# ---------------------------------------------------------------------------- guion
RX_PAG = re.compile(r"^###\s+P[ÁA]GINA\s+(\d+)")
RX_PAN = re.compile(r"^\*\*PANEL\s+(\d+)\*\*")
# Con diéresis también: «SIMO HÄYHÄ» (capítulo 3) se perdía entero sin la Ä (12-10-2026).
RX_HABLA = re.compile(r"^([A-ZÁÉÍÓÚÑÄËÏÖÜ][A-ZÁÉÍÓÚÑÄËÏÖÜ ]*?)(?:\s*\(([^)]*)\))?:\s*(.*)$")
RX_FINAL = re.compile(r"^\*\*TEXTO FINAL DE CAP[ÍI]TULO:\*\*\s*(.*)$")


def limpiar(t):
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) >= 2 and t[0] == "*" and t[-1] == "*":
        t = t[1:-1].strip()
    return t


def leer_guion(md):
    """Devuelve {"p2.1": [{"quien", "paren", "texto"}, ...], ..., "_final": texto}.

    Bloques del guion: párrafos separados por línea en blanco. Un párrafo que empieza con
    NOMBRE: o NOMBRE (acotación): es texto rotulable (diálogo, pensamiento o CAPTION)."""
    out, pag, pan = {}, None, None
    with open(ruta(md), encoding="utf-8") as f:
        parrafos = re.split(r"\n\s*\n", f.read())
    for par in parrafos:
        lineas = [x.strip() for x in par.strip().splitlines() if x.strip()]
        if not lineas:
            continue
        m = RX_PAG.match(lineas[0])
        if m:
            pag, pan = int(m.group(1)), None
            continue
        m = RX_PAN.match(lineas[0])
        if m:
            pan = int(m.group(1))
            lineas = lineas[1:]
            if not lineas:
                continue
        m = RX_FINAL.match(lineas[0])
        if m:
            out["_final"] = limpiar(" ".join([m.group(1)] + lineas[1:]))
            continue
        if pag is None or pan is None:
            continue
        m = RX_HABLA.match(lineas[0])
        if m and not lineas[0].startswith("**"):
            texto = limpiar(" ".join([m.group(3)] + lineas[1:]))
            out.setdefault(f"p{pag}.{pan}", []).append(
                {"quien": m.group(1).strip(), "paren": m.group(2), "texto": texto}
            )
    return out


# ---------------------------------------------------------------------------- letras
_FUENTES = {}


def fuente(archivo, tam):
    k = (archivo, int(round(tam)))
    if k not in _FUENTES:
        _FUENTES[k] = ImageFont.truetype(ruta(archivo), k[1])
    return _FUENTES[k]


def medir(archivo, tam, s):
    """Ancho en px de página (1x) medido a la resolución de dibujo."""
    return fuente(archivo, tam * SS).getlength(s) / SS


def alto_mayus(archivo, tam):
    f = fuente(archivo, tam * SS)
    return -f.getbbox("HÉ", anchor="ls")[1] / SS


CORTAS = set(
    "a y e o u de la el en que con los las un una del al su sus mi se no lo por para ni le me".split()
)


def partir_lineas(
    texto, archivo, tam, ancho_max, forma="ovalo", mayusculas=True, solo_tras_punto=False
):
    """Parte el texto (sin cambiar una letra) en renglones de ancho <= ancho_max, buscando la
    silueta del globo: renglones del medio más largos (óvalo) o parejos (cartela). Prefiere cortar
    al final de una frase; con solo_tras_punto=True solo corta después de un punto (lista de nombres)."""
    pal = texto.split(" ")
    m = len(pal)
    t = mayus if mayusculas else (lambda s: s)
    W = [[0.0] * (m + 1) for _ in range(m + 1)]
    for i in range(m):
        for j in range(i + 1, m + 1):
            W[i][j] = medir(archivo, tam, t(" ".join(pal[i:j])))
    for n in range(1, m + 1):
        # perfil deseado de cada renglón
        def perfil(k):
            if forma != "ovalo" or n == 1:
                return 1.0
            u = (k + 0.5) / n * 2 - 1
            return math.sqrt(max(0.15, 1 - 0.55 * u * u))

        tope = ancho_max * 1.04
        INF = float("inf")
        best = [[INF] * (n + 1) for _ in range(m + 1)]
        prev = [[-1] * (n + 1) for _ in range(m + 1)]
        best[0][0] = 0.0
        objetivo = min(
            ancho_max, max(W[0][m] / n * 1.15, max(medir(archivo, tam, t(p)) for p in pal))
        )
        for k in range(1, n + 1):
            for j in range(1, m + 1):
                for i in range(k - 1, j):
                    if best[i][k - 1] == INF:
                        continue
                    w = W[i][j]
                    if w > tope:
                        continue
                    fin_frase = pal[j - 1][-1] in ".?!:;"
                    if solo_tras_punto and j < m and not fin_frase:
                        continue
                    c = (w - objetivo * perfil(k - 1)) ** 2
                    if j < m and pal[j - 1].lower().strip("¿¡,.") in CORTAS:
                        c += (0.35 * objetivo) ** 2
                    if j < m and fin_frase:
                        c -= (0.2 * objetivo) ** 2
                    if best[i][k - 1] + c < best[j][k]:
                        best[j][k] = best[i][k - 1] + c
                        prev[j][k] = i
        if best[m][n] < INF:
            cortes, j = [], m
            for k in range(n, 0, -1):
                i = prev[j][k]
                cortes.append(" ".join(pal[i:j]))
                j = i
            return cortes[::-1]
    return [texto]


# ---------------------------------------------------------------------------- geometría de globos
# Traducción directa de las funciones de la página viva (pagina-viva/src/app.js), para que el
# globo impreso y el de la pantalla tengan la misma forma.
def cubica(p0, c1, c2, p1, n=6):
    out = []
    for i in range(1, n + 1):
        t = i / n
        u = 1 - t
        out.append(
            (
                u**3 * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t**3 * p1[0],
                u**3 * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t**3 * p1[1],
            )
        )
    return out


def cuadratica(p0, c, p1, n=10):
    out = []
    for i in range(1, n + 1):
        t = i / n
        u = 1 - t
        out.append(
            (
                u * u * p0[0] + 2 * u * t * c[0] + t * t * p1[0],
                u * u * p0[1] + 2 * u * t * c[1] + t * t * p1[1],
            )
        )
    return out


def suave_cerrada(pts):
    n = len(pts)
    out = [pts[0]]
    for i in range(n):
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out += cubica(p1, c1, c2, p2)
    return out


def ovalo(cx, cy, rx, ry, seed, ext=0.0):
    pts = []
    N = 30
    for i in range(N):
        a = i / N * math.pi * 2
        w = (
            1
            + 0.022 * math.sin(3 * a + seed)
            + 0.013 * math.sin(5 * a + seed * 1.7)
            + 0.006 * math.sin(9 * a + seed * 0.3)
        )
        e = (
            ext * (1 + 0.32 * math.sin(2 * a + seed * 2.1) + 0.18 * math.sin(5 * a + seed))
            if ext
            else 0
        )
        pts.append((cx + math.cos(a) * (rx * w + e), cy + math.sin(a) * (ry * w + e)))
    return suave_cerrada(pts)


def ajustar_elipse(ws, lh, padX, padY):
    n = len(ws)
    half = n * lh / 2
    wmax = max(ws)
    best = None
    k = 1.1
    while k <= 2.0001:
        ry = half * k + padY
        rx = 0.0
        for i in range(n):
            yT = -half + i * lh + lh * 0.14
            yB = -half + (i + 1) * lh - lh * 0.14
            ym = max(abs(yT), abs(yB))
            f = 1 - (ym / ry) ** 2
            if f <= 0.04:
                rx = float("inf")
                break
            rx = max(rx, (ws[i] / 2 + padX) / math.sqrt(f))
        rx = max(rx, wmax * 0.66)
        asp = rx / ry
        s = rx * ry * (1 + 0.35 * max(0, asp - 2.0) + 0.35 * max(0, 0.8 - asp))
        if best is None or s < best[2]:
            best = (rx, ry, s)
        k += 0.02
    return best[0], best[1]


def e_pt(cx, cy, rx, ry, a, k=1.0):
    return (cx + math.cos(a) * rx * k, cy + math.sin(a) * ry * k)


def cola_curva(cx, cy, rx, ry, tx, ty, base, bend):
    phi = math.atan2((ty - cy) / ry, (tx - cx) / rx)
    R = (rx + ry) / 2
    dp = base / 2 / R
    b1 = e_pt(cx, cy, rx, ry, phi - dp, 0.94)
    b2 = e_pt(cx, cy, rx, ry, phi + dp, 0.94)
    em = e_pt(cx, cy, rx, ry, phi, 0.98)
    vx, vy = tx - em[0], ty - em[1]
    LL = math.hypot(vx, vy) or 1
    nx, ny = -vy / LL, vx / LL
    bb = bend * LL
    c1 = ((b1[0] + tx) / 2 + nx * bb, (b1[1] + ty) / 2 + ny * bb)
    c2 = ((b2[0] + tx) / 2 + nx * bb * 0.7, (b2[1] + ty) / 2 + ny * bb * 0.7)
    return [b1] + cuadratica(b1, c1, (tx, ty)) + cuadratica((tx, ty), c2, b2)


def nube(cx, cy, rx, ry, seed):
    N = max(10, round(math.pi * (rx + ry) / (min(rx, ry) * 0.5)))
    pts = []
    for i in range(N):
        a = (i + (rnd(seed + i) - 0.5) * 0.35) / N * math.pi * 2
        pts.append(e_pt(cx, cy, rx, ry, a))
    out = []
    for i in range(N):
        p, q = pts[i], pts[(i + 1) % N]
        ch = math.hypot(q[0] - p[0], q[1] - p[1])
        r = max(ch / 2 + 0.01, ch * (0.56 + rnd(seed * 3 + i) * 0.14))
        # centro del arco: del lado de adentro, para que la burbuja abombe hacia afuera
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        d = math.sqrt(max(0.0, r * r - (ch / 2) ** 2))
        ux, uy = -(q[1] - p[1]) / ch, (q[0] - p[0]) / ch
        c1, c2 = (mx + ux * d, my + uy * d), (mx - ux * d, my - uy * d)
        c = c1 if math.hypot(c1[0] - cx, c1[1] - cy) < math.hypot(c2[0] - cx, c2[1] - cy) else c2
        a0 = math.atan2(p[1] - c[1], p[0] - c[0])
        a1 = math.atan2(q[1] - c[1], q[0] - c[0])
        # recorrer el arco que pasa por fuera (lejos del centro del globo)
        da = (a1 - a0) % (2 * math.pi)
        mid = a0 + da / 2
        if math.hypot(c[0] + math.cos(mid) * r - cx, c[1] + math.sin(mid) * r - cy) < math.hypot(
            mx - cx, my - cy
        ):
            da = da - 2 * math.pi
        for k in range(10):
            a = a0 + da * k / 10
            out.append((c[0] + math.cos(a) * r, c[1] + math.sin(a) * r))
    return out


def estallido(cx, cy, rx, ry, seed):
    N = round(13 + (rx + ry) / 34)
    pasos = [0.62 + rnd(seed * 3 + i) * 0.76 for i in range(N)]
    tot = sum(pasos)
    pts = []
    a = rnd(seed) * 0.5
    for i in range(N):
        paso = pasos[i] / tot * math.pi * 2
        largo = rnd(seed * 7 + i)
        k = 1.07 + largo * largo * 0.42 + (0.12 if i % 4 == 1 else 0)
        pts.append(e_pt(cx, cy, rx, ry, a + paso * 0.5, k))
        pts.append(e_pt(cx, cy, rx, ry, a + paso, 0.95 + rnd(seed * 5 + i) * 0.05))
        a += paso
    return pts


def cola_zigzag(cx, cy, rx, ry, tx, ty, base):
    phi = math.atan2((ty - cy) / ry, (tx - cx) / rx)
    R = (rx + ry) / 2
    dp = base / 2 / R
    b1 = e_pt(cx, cy, rx, ry, phi - dp, 0.95)
    b2 = e_pt(cx, cy, rx, ry, phi + dp, 0.95)
    em = e_pt(cx, cy, rx, ry, phi, 1)
    vx, vy = tx - em[0], ty - em[1]
    L = math.hypot(vx, vy) or 1
    nx, ny = -vy / L, vx / L
    m1 = (em[0] + vx * 0.45 + nx * base * 0.5, em[1] + vy * 0.45 + ny * base * 0.5)
    m2 = (em[0] + vx * 0.55 - nx * base * 0.05, em[1] + vy * 0.55 - ny * base * 0.05)
    return [
        b1,
        m1,
        (m2[0] + nx * base * 0.22, m2[1] + ny * base * 0.22),
        (tx, ty),
        (m2[0] - nx * base * 0.1, m2[1] - ny * base * 0.1),
        b2,
    ]


def al_borde(poly, tx, ty, cx, cy):
    """Una cola que apunta fuera del cuadro muere en el borde del cuadro."""
    best = None
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        d1x, d1y = tx - cx, ty - cy
        d2x, d2y = b[0] - a[0], b[1] - a[1]
        den = d1x * d2y - d1y * d2x
        if abs(den) < 1e-6:
            continue
        t = ((a[0] - cx) * d2y - (a[1] - cy) * d2x) / den
        u = ((a[0] - cx) * d1y - (a[1] - cy) * d1x) / den
        if t > 0 and 0 <= u <= 1 and (best is None or t < best):
            best = t
    if best is None or best > 1:
        return tx, ty
    k = best - 4 / math.hypot(tx - cx, ty - cy)
    return cx + (tx - cx) * k, cy + (ty - cy) * k


def circulo(x, y, r, n=28):
    return [
        (x + math.cos(i / n * 2 * math.pi) * r, y + math.sin(i / n * 2 * math.pi) * r)
        for i in range(n)
    ]


def dentro_poligono(x, y, poly):
    dentro = False
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            dentro = not dentro
    return dentro


def rect_pts(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def expandir(poly, d):
    """Polígono convexo agrandado d px hacia afuera (para la calle blanca de un inserto)."""
    n = len(poly)
    area = sum(
        poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n)
    )
    s = 1 if area > 0 else -1
    lineas = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1
        nx, ny = s * dy / L, -s * dx / L
        lineas.append(((a[0] + nx * d, a[1] + ny * d), (b[0] + nx * d, b[1] + ny * d)))
    out = []
    for i in range(n):
        (p1, p2), (p3, p4) = lineas[i - 1], lineas[i]
        den = (p1[0] - p2[0]) * (p3[1] - p4[1]) - (p1[1] - p2[1]) * (p3[0] - p4[0])
        if abs(den) < 1e-9:
            out.append(p3)
            continue
        t = ((p1[0] - p3[0]) * (p3[1] - p4[1]) - (p1[1] - p3[1]) * (p3[0] - p4[0])) / den
        out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
    return out


# ---------------------------------------------------------------------------- maqueta: medidas
class Pagina:
    """Ayuda a leer una página de la maqueta: viñetas por id, cajas, recortes."""

    def __init__(self, maq, pag, escogidas):
        self.maq, self.pag, self.esc = maq, pag, escogidas
        g = maq["pagina"]
        self.W, self.H = g["ancho"], g["alto"]
        self.vin = {v["id"]: v for v in pag["vinetas"]}

    def caja(self, vid):
        return caja(self.vin[vid]["marco"])

    def punto(self, vid, f):
        bx, by, bw, bh = self.caja(vid)
        return bx + f[0] * bw, by + f[1] * bh

    def imagen(self, vid):
        e = self.esc.get(vid)
        if not e:
            return None, None
        if isinstance(e, str):
            e = self.esc[vid] = {"ruta": e}
        p = ruta(e["ruta"])
        return (p if os.path.exists(p) else None), e

    def ventana(self, vid):
        """Parte de la imagen que se ve en el marco: (x, y, w, h) en fracciones de la imagen."""
        v = self.vin[vid]
        _, e = self.imagen(vid)
        iw, ih = v["resolucion"]
        path, _ = self.imagen(vid)
        if e is not None and path and not e.get("_tam"):
            with Image.open(
                path
            ) as im:  # solo lee la cabecera: el tamaño real de la imagen escogida
                e["_tam"] = im.size
        if e and e.get("_tam"):
            iw, ih = e["_tam"]
        foco = (e or {}).get("foco") or v.get("foco") or [0.5, 0.5]
        zoom = (e or {}).get("zoom") or v.get("zoom") or 1.0
        bx, by, bw, bh = self.caja(vid)
        esc = max(bw / iw, bh / ih) * zoom
        w, h = bw / esc, bh / esc
        x = clamp(foco[0] * iw - w / 2, 0, iw - w)
        y = clamp(foco[1] * ih - h / 2, 0, ih - h)
        return x / iw, y / ih, w / iw, h / ih

    def img_a_pagina(self, vid, fx, fy):
        """Un punto de la imagen (fracciones) llevado a la página, según el recorte actual."""
        wx, wy, ww, wh = self.ventana(vid)
        bx, by, bw, bh = self.caja(vid)
        return bx + (fx - wx) / ww * bw, by + (fy - wy) / wh * bh, bw / ww, bh / wh


# ---------------------------------------------------------------------------- globos: forma
def geom_globo(P, g, rot):
    """Calcula la forma de un globo o cartela en px de página (1x). Devuelve un dict con
    'cuerpo' (polígono), 'cola' (polígono o None), 'burbujas', 'lineas', 'caja' (x,y,w,h) ..."""
    v = P.vin[g["vineta"]]
    tipo = g["tipo"]
    if tipo == "cartela":
        return geom_cartela(P, g, rot)
    est = rot["dialogo"] if tipo != "murmullo" else rot["murmullo"]
    archivo = est["fuente"]
    fs = g.get("cuerpo") or est["cuerpo"]
    if tipo == "grito":
        fs *= 36 / 34
    lineas = [
        mayus(x)
        for x in (
            g.get("lineas")
            or partir_lineas(
                g["texto"],
                archivo,
                fs,
                g.get("ancho", 420),
                solo_tras_punto=g.get("romper") == "frases",
            )
        )
    ]
    lh = fs * 1.08
    ws = [medir(archivo, fs, s) for s in lineas]
    padX = fs * (0.8 if tipo == "pensamiento" else 0.55 if tipo == "grito" else 0.6)
    padY = fs * (0.6 if tipo == "pensamiento" else 0.36)
    rx, ry = ajustar_elipse(ws, lh, padX, padY)
    if tipo == "grito":
        rx *= 1.04
        ry *= 1.1
    cx, cy = P.punto(v["id"], g["pos"])
    seed = len(g["id"]) * 7.3 + cx * 0.006
    sw = rot["trazo_globo"] * (1.14 if tipo == "grito" else 1.0)
    out = {
        "tipo": tipo,
        "cx": cx,
        "cy": cy,
        "rx": rx,
        "ry": ry,
        "fs": fs,
        "lh": lh,
        "lineas": lineas,
        "archivo": archivo,
        "sw": sw,
        "seed": seed,
        "cola": None,
        "burbujas": [],
    }
    if tipo == "pensamiento":
        out["cuerpo"] = nube(cx, cy, rx * 1.02, ry * 1.04, seed)
    elif tipo == "grito":
        out["cuerpo"] = estallido(cx, cy, rx, ry, seed)
    else:
        out["cuerpo"] = ovalo(cx, cy, rx, ry, seed)
        out["borde"] = ovalo(cx, cy, rx, ry, seed, sw)
    if g.get("cola"):
        tx, ty = P.punto(v["id"], g["cola"])
        if g.get("cola_fuera"):
            tx, ty = al_borde(v["marco"], tx, ty, cx, cy)
        if tipo == "pensamiento":
            phi = math.atan2((ty - cy) / ry, (tx - cx) / rx)
            ed = e_pt(cx, cy, rx * 1.12, ry * 1.14, phi)
            vx, vy = tx - ed[0], ty - ed[1]
            L = math.hypot(vx, vy) or 1
            rs = [fs * 0.36, fs * 0.25, fs * 0.16]
            acc = rs[0] * 0.6
            for i, r in enumerate(rs):
                dd = min(acc + r, L * (0.35 + i * 0.3))
                out["burbujas"].append((ed[0] + vx / L * dd, ed[1] + vy / L * dd, r))
                acc = dd + r + fs * 0.12
        elif tipo == "grito":
            out["cola"] = cola_zigzag(cx, cy, rx, ry, tx, ty, min(rx, ry) * 0.6)
        else:
            fuera = bool(g.get("cola_fuera"))
            base = min(rx, ry) * (0.46 if fuera else 0.36 if tipo == "murmullo" else 0.42)
            out["cola"] = cola_curva(cx, cy, rx, ry, tx, ty, base, 0.06 if fuera else 0.12)
    xs = [p[0] for p in out["cuerpo"]]
    ys = [p[1] for p in out["cuerpo"]]
    out["caja"] = (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
    return out


ANCLAS = {
    "arriba-izquierda": (0, 0),
    "arriba-centro": (0.5, 0),
    "arriba-derecha": (1, 0),
    "centro-izquierda": (0, 0.5),
    "centro": (0.5, 0.5),
    "centro-derecha": (1, 0.5),
    "abajo-izquierda": (0, 1),
    "abajo-centro": (0.5, 1),
    "abajo-derecha": (1, 1),
}


def geom_cartela(P, g, rot):
    est = rot["cartela"]
    archivo = est["fuente"]
    size = g.get("cuerpo") or est["cuerpo"]
    lineas = g.get("lineas") or partir_lineas(
        g["texto"],
        archivo,
        size,
        g.get("ancho", 620),
        forma="parejo",
        mayusculas=False,
        solo_tras_punto=g.get("romper") == "frases",
    )
    lineas = tipografia_lineas(lineas)
    ws = [medir(archivo, size, s) for s in lineas]
    pad = size * 0.5
    w = max(ws) + pad * 2
    h = len(lineas) * size * 1.2 + pad * 1.3
    px, py = P.punto(g["vineta"], g["pos"])
    ax, ay = ANCLAS[g.get("ancla", "arriba-izquierda")]
    x, y = px - ax * w, py - ay * h
    return {
        "tipo": "cartela",
        "estilo": g.get("estilo", "normal"),
        "caja": (x, y, w, h),
        "lineas": lineas,
        "ws": ws,
        "fs": size,
        "pad": pad,
        "archivo": archivo,
        "alinear": g.get("alinear", "izquierda"),
        "cuerpo": rect_pts(x, y, w, h),
    }


# ---------------------------------------------------------------------------- dibujo
def S(pts):
    return [(x * SS, y * SS) for x, y in pts]


def linea_cerrada(d, pts, color, ancho):
    if ancho <= 0:
        return
    d.line(S(pts + [pts[0]]), fill=color, width=max(1, int(round(ancho * SS))), joint="curve")


def discontinua(d, pts, color, ancho, on, off, cerrada=True, dentro=None):
    seq = pts + ([pts[0]] if cerrada else [])
    acum, pinta = 0.0, True
    lim = on
    for i in range(len(seq) - 1):
        a, b = seq[i], seq[i + 1]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        t = 0.0
        while t < L:
            paso = min(lim - acum, L - t)
            p0 = (a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L)
            p1 = (a[0] + (b[0] - a[0]) * (t + paso) / L, a[1] + (b[1] - a[1]) * (t + paso) / L)
            if pinta and not (dentro and dentro(p0) and dentro(p1)):
                d.line(S([p0, p1]), fill=color, width=max(1, int(round(ancho * SS))))
            t += paso
            acum += paso
            if acum >= lim - 1e-6:
                acum = 0.0
                pinta = not pinta
                lim = on if pinta else off


def dibujar_globos_negro(d, G):
    """Primera pasada: todo el negro (borde de grosor variable, colas, cuellos)."""
    t = G["tipo"]
    sw = G["sw"]
    if t == "murmullo":
        return
    if t in ("pensamiento", "grito"):
        d.polygon(S(G["cuerpo"]), fill=TINTA)
        linea_cerrada(d, G["cuerpo"], TINTA, sw * 2)
    else:
        d.polygon(S(G["borde"]), fill=TINTA)
    if G.get("cola"):
        d.polygon(S(G["cola"]), fill=TINTA)
        linea_cerrada(d, G["cola"], TINTA, sw * 2)
    for x, y, r in G["burbujas"]:
        c = circulo(x, y, r)
        d.polygon(S(c), fill=TINTA)
        linea_cerrada(d, c, TINTA, sw * 1.7)
    if G.get("cuello"):
        linea_cerrada(d, G["cuello"], TINTA, sw * 2)
        d.polygon(S(G["cuello"]), fill=TINTA)


def dibujar_globos_blanco(d, G):
    d.polygon(S(G["cuerpo"]), fill=BLANCO)
    if G.get("cola"):
        d.polygon(S(G["cola"]), fill=BLANCO)
    for x, y, r in G["burbujas"]:
        d.polygon(S(circulo(x, y, r)), fill=BLANCO)
    if G.get("cuello"):
        d.polygon(S(G["cuello"]), fill=BLANCO)
    if G["tipo"] == "murmullo":
        cx, cy, rx, ry, sw = G["cx"], G["cy"], G["rx"], G["ry"], G["sw"]
        k = sw * 0.6
        dentro = lambda p: ((p[0] - cx) / (rx - k)) ** 2 + ((p[1] - cy) / (ry - k)) ** 2 < 1  # noqa: E731
        discontinua(d, G["cuerpo"], TINTA, sw * 0.8, 10 * 1.654, 7 * 1.654)
        if G.get("cola"):
            discontinua(
                d, G["cola"], TINTA, sw * 0.8, 8 * 1.654, 6 * 1.654, cerrada=False, dentro=dentro
            )


def dibujar_texto_globo(d, G):
    f = fuente(G["archivo"], G["fs"] * SS)
    ch = alto_mayus(G["archivo"], G["fs"])
    n = len(G["lineas"])
    color = (42, 42, 42, 255) if G["tipo"] == "murmullo" else TINTA
    for i, s in enumerate(G["lineas"]):
        y = G["cy"] - (n - 1) * G["lh"] / 2 + i * G["lh"] + ch / 2
        d.text((G["cx"] * SS, y * SS), s, font=f, fill=color, anchor="ms")


def dibujar_cartela(d, G):
    x, y, w, h = G["caja"]
    est = G["estilo"]
    if est == "lectura":
        d.rectangle(
            [x * SS, y * SS, (x + w) * SS, (y + h) * SS],
            fill=PERGAMINO,
            outline=TINTA,
            width=int(3.5 * SS),
        )
        m = 7
        d.rectangle(
            [(x + m) * SS, (y + m) * SS, (x + w - m) * SS, (y + h - m) * SS],
            outline=TINTA,
            width=int(1.5 * SS),
        )
    else:
        d.rectangle(
            [x * SS, y * SS, (x + w) * SS, (y + h) * SS],
            fill=CREMA,
            outline=TINTA,
            width=int(3.5 * SS),
        )
    f = fuente(G["archivo"], G["fs"] * SS)
    ch = alto_mayus(G["archivo"], G["fs"])
    for i, s in enumerate(G["lineas"]):
        by = y + G["pad"] * 0.65 + ch + i * G["fs"] * 1.2
        if G["alinear"] == "centro":
            d.text(((x + w / 2) * SS, by * SS), s, font=f, fill=(22, 22, 26, 255), anchor="ms")
        else:
            d.text(((x + G["pad"]) * SS, by * SS), s, font=f, fill=(22, 22, 26, 255), anchor="ls")


def poligonos_svg(dtxt):
    out = []
    for parte in dtxt.split("M")[1:]:
        parte = parte.replace("Z", " ").strip()
        pts = []
        for par in parte.split():
            a, b = par.split(",")
            pts.append((float(a), float(b)))
        if len(pts) >= 3:
            out.append(pts)
    return out


SFX_TRAZOS = {}


def trazo_sfx(clave):
    if not SFX_TRAZOS:
        SFX_TRAZOS.update(leer_json(SFX_ARCHIVO))
    t = SFX_TRAZOS[clave]
    if "_d" not in t:
        t["_d"] = poligonos_svg(t["d"])
        t["_k"] = poligonos_svg(t.get("k", ""))
    return t


def geom_sfx(P, s):
    t = trazo_sfx(s["trazo"])
    cx, cy = P.punto(s["vineta"], s["pos"])
    sc = s["ancho"] / t["w"]
    a = math.radians(s.get("rotacion", 0))
    ca, sa = math.cos(a), math.sin(a)

    def tr(p):
        x, y = (p[0] - t["w"] / 2) * sc, (p[1] - t["h"] / 2) * sc
        return (cx + x * ca - y * sa, cy + x * sa + y * ca)

    d = [[tr(p) for p in pol] for pol in t["_d"]]
    k = [[tr(p) for p in pol] for pol in t["_k"]]
    marco = [tr(p) for p in [(0, 0), (t["w"], 0), (t["w"], t["h"]), (0, t["h"])]]
    return {"d": d, "k": k, "marco": marco, "cx": cx, "cy": cy}


def dibujar_sfx(ink, s, G):
    est = s.get("estilo", "negro")
    xs = [p[0] for p in G["marco"]]
    ys = [p[1] for p in G["marco"]]
    m = 40
    x0, y0 = int(min(xs) - m), int(min(ys) - m)
    w, h = int(max(xs) - min(xs) + 2 * m), int(max(ys) - min(ys) + 2 * m)
    tile = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)

    def mov(pol):
        return [(x - x0, y - y0) for x, y in pol]

    D = [mov(p) for p in G["d"]]
    K = [mov(p) for p in G["k"]]
    u = 1.654  # unidades de la página viva (ancho 1000) -> px de esta página (ancho 1654)

    def capa(polys, relleno, linea=None, ancho=0):
        for p in polys:
            if linea:
                linea_cerrada(d, p, linea, ancho)
            if relleno:
                d.polygon(S(p), fill=relleno)

    def rayas(color, alfa):
        if not K:
            return
        k = Image.new("RGBA", tile.size, (0, 0, 0, 0))
        dk = ImageDraw.Draw(k)
        for p in K:
            dk.polygon(S(p), fill=color[:3] + (int(255 * alfa),))
        tile.alpha_composite(k)

    if est == "blanco":
        capa(D, TINTA, TINTA, 9 * u)
        capa(D, (244, 242, 238, 255))
        rayas(TINTA, 0.85)
    elif est == "luz":
        capa(D, (12, 13, 18, 255), (12, 13, 18, 255), 6 * u)
        capa(D, (238, 243, 255, 255))
        rayas((12, 13, 18, 255), 0.55)
    elif est == "tinta":
        capa(D, TINTA, (242, 239, 232, 255), 4 * u)
        capa(D, TINTA)
    else:  # negro: letra negra con contorno blanco y filete negro por fuera
        capa(D, TINTA, TINTA, 18 * u)
        capa(D, None, BLANCO, 11 * u)
        capa(D, TINTA)
        rayas(BLANCO, 0.9)
    ink.alpha_composite(tile, (x0 * SS, y0 * SS))


def borde_marco(d, poly, W, H, ancho):
    """Borde de tinta del marco, sin los lados que caen sobre el corte de la hoja (sangrado)."""
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        sobre_corte = (
            (abs(a[0]) < 1 and abs(b[0]) < 1)
            or (abs(a[0] - W) < 1 and abs(b[0] - W) < 1)
            or (abs(a[1]) < 1 and abs(b[1]) < 1)
            or (abs(a[1] - H) < 1 and abs(b[1] - H) < 1)
        )
        if not sobre_corte:
            d.line(S([a, b]), fill=TINTA, width=int(round(ancho * SS)))
            for p in (a, b):  # esquinas limpias
                r = ancho / 2
                d.rectangle(
                    [(p[0] - r) * SS, (p[1] - r) * SS, (p[0] + r) * SS, (p[1] + r) * SS], fill=TINTA
                )


def envolver(texto, archivo, tam, ancho):
    pal, out, cur = texto.split(), [], ""
    for p in pal:
        prueba = (cur + " " + p).strip()
        if medir(archivo, tam, prueba) <= ancho or not cur:
            cur = prueba
        else:
            out.append(cur)
            cur = p
    if cur:
        out.append(cur)
    return out


def marcador(base, P, v, rot):
    """Recuadro gris con el id de la viñeta, lo que muestra y las caras que no hay que tapar."""
    bx, by, bw, bh = caja(v["marco"])
    W, H = P.W, P.H
    tile = Image.new("RGB", (int(bw), int(bh)), (196, 196, 196))
    d = ImageDraw.Draw(tile)
    for k in range(-int(bh), int(bw), 46):
        d.line([(k, 0), (k + bh, bh)], fill=(186, 186, 186), width=2)
    # zona que de verdad se ve en la hoja (las partes que sangran fuera del corte no cuentan)
    vx0, vy0 = max(bx, 0), max(by, 0)
    vx1, vy1 = min(bx + bw, W), min(by + bh, H)
    cxv, cyv = (vx0 + vx1) / 2 - bx, (vy0 + vy1) / 2 - by
    fid = fuente(rot["cartela"]["fuente"].replace("-italic", ""), 120 if bw > 500 else 84)
    d.text((cxv, cyv - 40), v["id"], font=fid, fill=(120, 120, 120), anchor="ms")
    fpe = fuente(rot["cartela"]["fuente"], 30)
    iw, ih = v["resolucion"]
    wx, wy, ww, wh = P.ventana(v["id"])
    vis = f"{iw}×{ih} · {v['formato']} · se ve {round(ww * 100)}% del ancho y {round(wh * 100)}% del alto"
    lineas = [v.get("titulo", "")] + envolver(vis, rot["cartela"]["fuente"], 22, bw - 60)
    y = cyv + 10
    for i, s in enumerate(lineas):
        f = fpe if i == 0 else fuente(rot["cartela"]["fuente"], 22)
        d.text((cxv, y), s, font=f, fill=(90, 90, 90), anchor="ma")
        y += 38 if i == 0 else 28
    q = envolver(v.get("que_muestra", ""), rot["cartela"]["fuente"], 20, min(bw - 60, 760))
    for s in q[:6]:
        d.text(
            (cxv, y + 6),
            s,
            font=fuente(rot["cartela"]["fuente"], 20),
            fill=(110, 110, 110),
            anchor="ma",
        )
        y += 25
    base.paste(tile, (int(bx), int(by)), mascara(v["marco"], bx, by, bw, bh))


def mascara(poly, bx, by, bw, bh):
    m = Image.new("L", (int(bw) * SS, int(bh) * SS), 0)
    ImageDraw.Draw(m).polygon([((x - bx) * SS, (y - by) * SS) for x, y in poly], fill=255)
    return m.resize((int(bw), int(bh)), Image.LANCZOS)


def pegar_imagen(base, P, v, path):
    bx, by, bw, bh = caja(v["marco"])
    with Image.open(path) as im:
        im.load()
        e = P.esc.get(v["id"])
        if isinstance(e, dict):
            e["_tam"] = im.size
        else:
            P.esc[v["id"]] = {"ruta": e, "_tam": im.size}
        wx, wy, ww, wh = P.ventana(v["id"])
        iw, ih = im.size
        region = im.convert("L").crop(
            (
                int(wx * iw),
                int(wy * ih),
                int(math.ceil((wx + ww) * iw)),
                int(math.ceil((wy + wh) * ih)),
            )
        )
    region = region.resize((int(bw), int(bh)), Image.LANCZOS).convert("RGB")
    base.paste(region, (int(bx), int(by)), mascara(v["marco"], bx, by, bw, bh))


def cuellos(globos):
    """Une con un cuello los globos partidos de un mismo parlamento (campo 'enlace')."""
    por_id = {G["id"]: G for G in globos}
    for G in globos:
        A = por_id.get(G.get("enlace"))
        if not A or G["tipo"] == "cartela" or A["tipo"] == "cartela":
            continue
        vx, vy = G["cx"] - A["cx"], G["cy"] - A["cy"]
        L = math.hypot(vx, vy) or 1
        k = G["fs"] * 0.26
        nx, ny = -vy / L * k, vx / L * k
        G["cuello"] = [
            (A["cx"] + nx, A["cy"] + ny),
            (G["cx"] + nx, G["cy"] + ny),
            (G["cx"] - nx, G["cy"] - ny),
            (A["cx"] - nx, A["cy"] - ny),
        ]


def geometria_pagina(maq, pag, escogidas):
    P = Pagina(maq, pag, escogidas)
    rot = maq["rotulacion"]
    globos, sfx = [], []
    for v in pag["vinetas"]:
        for g in v.get("globos", []):
            g = dict(g, vineta=v["id"])
            G = geom_globo(P, g, rot)
            G.update(id=g["id"], orden=g["orden"], vineta=v["id"], enlace=g.get("enlace"), def_=g)
            globos.append(G)
        for s in v.get("onomatopeyas", []):
            s = dict(s, vineta=v["id"])
            G = geom_sfx(P, s)
            G.update(id=s["id"], vineta=v["id"], def_=s)
            sfx.append(G)
    for e in pag.get("rotulos", []):  # título del capítulo (no es texto de un personaje)
        G = (
            geom_titulo(P, e)
            if e.get("tipo") == "titulo"
            else geom_cartela(P, dict(e, tipo="cartela"), rot)
        )
        G.update(
            id=e["id"],
            orden=e.get("orden", 0),
            vineta=e["vineta"],
            enlace=None,
            def_=e,
            rotulo=True,
        )
        globos.append(G)
    globos.sort(key=lambda G: G["orden"])
    cuellos(globos)
    return P, globos, sfx


def dibujar_rotulo_titulo(d, G):
    """Título del capítulo en la splash: letra clara con filete negro, sin caja."""
    e = G["def_"]
    x, y, w, h = G["caja"]
    yy = y
    for ln in e["lineas_titulo"]:
        f = fuente(ln["fuente"], ln["cuerpo"] * SS)
        d.text(
            ((x + w / 2) * SS, (yy + ln["cuerpo"]) * SS),
            ln["texto"],
            font=f,
            fill=(244, 242, 238, 255),
            anchor="ms",
            stroke_width=int(ln.get("filete", 5) * SS),
            stroke_fill=TINTA,
        )
        yy += ln["cuerpo"] * ln.get("interlinea", 1.25)


def geom_titulo(P, e):
    alto = sum(ln["cuerpo"] * ln.get("interlinea", 1.25) for ln in e["lineas_titulo"])
    ancho = max(medir(ln["fuente"], ln["cuerpo"], ln["texto"]) for ln in e["lineas_titulo"])
    px, py = P.punto(e["vineta"], e["pos"])
    ax, ay = ANCLAS[e.get("ancla", "centro")]
    x, y = px - ax * ancho, py - ay * alto
    return {"tipo": "titulo", "caja": (x, y, ancho, alto), "cuerpo": rect_pts(x, y, ancho, alto)}


def componer_pagina(maq, pag, escogidas, guias=False):
    P, globos, sfx = geometria_pagina(maq, pag, escogidas)
    W, H = P.W, P.H
    rot = maq["rotulacion"]
    base = Image.new("RGB", (W, H), PAPEL)
    faltan = []
    orden_capas = [v for v in pag["vinetas"] if v.get("capa") != "sobre"] + [
        v for v in pag["vinetas"] if v.get("capa") == "sobre"
    ]
    for v in orden_capas:
        if v.get("capa") == "sobre":
            calle = maq["pagina"]["calle"]["entre_columnas"]
            ImageDraw.Draw(base).polygon(expandir(v["marco"], calle), fill=PAPEL)
        path, _ = P.imagen(v["id"])
        if path:
            pegar_imagen(base, P, v, path)
        else:
            faltan.append(v["id"])
            marcador(base, P, v, rot)
    ink = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(ink)
    for v in orden_capas:
        if v.get("capa") == "sobre":
            # la calle blanca del inserto borra (deja transparente) el borde de la viñeta de abajo
            d.polygon(
                S(expandir(v["marco"], maq["pagina"]["calle"]["entre_columnas"] - 0.5)),
                fill=(0, 0, 0, 0),
            )
        borde_marco(d, v["marco"], W, H, maq["pagina"]["borde_tinta"])
    fz = fuente(rot["cartela"]["fuente"], 19 * SS)
    for v in pag["vinetas"]:
        if v["id"] not in faltan:
            continue
        for z in v.get("no_tapar", []):
            pts = elipse_no_tapar(P, v["id"], z)
            discontinua(d, pts, (95, 95, 95, 255), 2.2, 10, 7)
            top = min(pts, key=lambda p: p[1])
            d.text(
                (top[0] * SS, (top[1] - 6) * SS),
                z["que"] + (" (estimada)" if z.get("estimada", True) else ""),
                font=fz,
                fill=(80, 80, 80, 255),
                anchor="ms",
            )
    for s, G in [(G["def_"], G) for G in sfx]:
        dibujar_sfx(ink, s, G)
    d = ImageDraw.Draw(ink)
    dialogos = [G for G in globos if G["tipo"] not in ("cartela", "titulo")]
    for G in dialogos:
        dibujar_globos_negro(d, G)
    for G in dialogos:
        dibujar_globos_blanco(d, G)
    for G in dialogos:
        dibujar_texto_globo(d, G)
    for G in globos:
        if G["tipo"] == "titulo":
            dibujar_rotulo_titulo(d, G)
        elif G["tipo"] == "cartela":
            dibujar_cartela(d, G)
    x = 70 if pag["lado"] == "izquierda" else W - 70
    if pag.get("folio") and not any(dentro_poligono(x, H - 80, v["marco"]) for v in pag["vinetas"]):
        f = fuente(rot["cartela"]["fuente"].replace("-italic", ""), 26 * SS)
        d.text((x * SS, (H - 70) * SS), str(pag["numero"]), font=f, fill=TINTA, anchor="ms")
    if guias:
        dibujar_guias(d, P, pag, maq)
    ink = ink.convert("RGBa").resize((W, H), Image.LANCZOS).convert("RGBA")
    out = base.convert("RGBA")
    out.alpha_composite(ink)
    return out.convert("RGB"), faltan


def dibujar_guias(d, P, pag, maq):
    s = maq["pagina"]["zona_segura"]
    W, H = P.W, P.H
    d.rectangle([s * SS, s * SS, (W - s) * SS, (H - s) * SS], outline=(0, 160, 200, 255), width=3)
    x0, y0, x1, y1 = pag["area_viva"]
    d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], outline=(0, 160, 200, 120), width=2)
    for v in pag["vinetas"]:
        fx, fy = v.get("foco") or [0.5, 0.5]
        e = P.esc.get(v["id"])
        if isinstance(e, dict) and e.get("foco"):
            fx, fy = e["foco"]
        x, y, _, _ = P.img_a_pagina(v["id"], fx, fy)
        d.line([((x - 18) * SS, y * SS), ((x + 18) * SS, y * SS)], fill=(30, 90, 255, 255), width=4)
        d.line([(x * SS, (y - 18) * SS), (x * SS, (y + 18) * SS)], fill=(30, 90, 255, 255), width=4)
        for z in v.get("no_tapar", []):
            pts = elipse_no_tapar(P, v["id"], z)
            discontinua(d, pts, (220, 30, 30, 255), 2.5, 12, 8)


def elipse_no_tapar(P, vid, z):
    cx, cy, rx, ry = z["elipse"]
    out = []
    for i in range(36):
        a = i / 36 * 2 * math.pi
        x, y, _, _ = P.img_a_pagina(vid, cx + math.cos(a) * rx, cy + math.sin(a) * ry)
        out.append((x, y))
    return out


# ---------------------------------------------------------------------------- revisión
def revisar(maq, escogidas, paginas=None, silencioso=False):
    guion = leer_guion(maq["fuentes"]["guion"])
    avisos, notas = [], []
    usados = {}
    Q = 4  # escala de las máscaras de choque (1/4)
    for pag in maq["paginas"]:
        if paginas and pag["numero"] not in paginas:
            continue
        n = pag["numero"]
        P, globos, sfx = geometria_pagina(maq, pag, escogidas)
        W, H = P.W, P.H
        # 1) textos contra el guion (lo partido en varios globos se junta antes de comparar)
        for v in pag["vinetas"]:
            bloques = {}
            for g in v.get("globos", []):
                bloques.setdefault(g["bloque"], []).append(g)
            esperado = guion.get(v["id"], [])
            for b, gs in bloques.items():
                gs.sort(key=lambda g: g.get("parte", 1))
                junto = " ".join(g["texto"] for g in gs)
                if b == "_final":
                    ok = guion.get("_final") == junto
                else:
                    ok = 0 <= b < len(esperado) and esperado[b]["texto"] == junto
                if not ok:
                    avisos.append(
                        f"pág. {n} {v['id']}: el texto del bloque {b} NO coincide con el guion: «{junto[:60]}…»"
                    )
                for g in gs:
                    if g.get("lineas") and " ".join(g["lineas"]) != g["texto"]:
                        avisos.append(f"pág. {n} {g['id']}: los renglones no suman el texto exacto")
                usados[(v["id"], b)] = True
            for i, e in enumerate(esperado):
                if (v["id"], i) not in usados:
                    avisos.append(
                        f"pág. {n} {v['id']}: falta rotular «{e['texto'][:50]}…» ({e['quien']})"
                    )
            # 2) recorte de la imagen
            wx, wy, ww, wh = P.ventana(v["id"])
            vis = min(ww, wh)
            if vis < v.get("recorte_minimo", 0.7) - 1e-6:
                avisos.append(
                    f"pág. {n} {v['id']}: se ve solo el {round(ww * 100)}% del ancho y el {round(wh * 100)}% del alto de la imagen"
                )
            notas.append(
                f"pág. {n} {v['id']}: marco {round(caja(v['marco'])[2])}×{round(caja(v['marco'])[3])} px; se ve {round(ww * 100)}% del ancho y {round(wh * 100)}% del alto"
            )

        # 3) choques entre globos, cartelas y onomatopeyas, y con las caras
        def masc(pols):
            m = Image.new("L", (W // Q + 1, H // Q + 1), 0)
            dm = ImageDraw.Draw(m)
            for pol in pols:
                dm.polygon([(x / Q, y / Q) for x, y in pol], fill=255)
            return m

        def area(m):
            return sum(m.histogram()[128:])

        piezas, cuerpos = [], []
        for G in globos:
            burb = [circulo(x, y, r) for x, y, r in G.get("burbujas", [])]
            pols = [G["cuerpo"]] + ([G["cola"]] if G.get("cola") else []) + burb
            piezas.append((G["id"], masc(pols), G))
            cuerpos.append(
                (G["id"], masc([G["cuerpo"]] + burb), G)
            )  # la punta de la cola sí puede llegar a la cara
        for G in sfx:
            piezas.append((G["id"], masc([G["marco"]]), G))
            cuerpos.append(piezas[-1])
        for i in range(len(piezas)):
            for j in range(i + 1, len(piezas)):
                a, b = piezas[i], piezas[j]
                if a[2].get("enlace") == b[0] or b[2].get("enlace") == a[0]:
                    continue
                c = area(ImageChops.multiply(a[1], b[1]))
                if c > 6:
                    avisos.append(f"pág. {n}: {a[0]} y {b[0]} se montan (~{c * Q * Q} px²)")
        for v in pag["vinetas"]:
            for z in v.get("no_tapar", []):
                mz = masc([elipse_no_tapar(P, v["id"], z)])
                for nom, m, G in cuerpos:
                    c = area(ImageChops.multiply(mz, m))
                    if c > 6:
                        tipo = "estimada" if z.get("estimada", True) else "medida"
                        avisos.append(
                            f"pág. {n}: {nom} tapa «{z['que']}» de {v['id']} (zona {tipo}, ~{c * Q * Q} px²)"
                        )
        # 4) texto dentro de la zona segura (lejos del corte de la hoja)
        s = maq["pagina"]["zona_segura"]
        for G in globos:
            x, y, w, h = G["caja"]
            if x < s - 1 or y < s - 1 or x + w > W - s + 1 or y + h > H - s + 1:
                avisos.append(
                    f"pág. {n}: {G['id']} se sale de la zona segura (se puede cortar al refilar)"
                )
        # 5) orden de lectura dentro de cada viñeta (de izquierda a derecha y de arriba abajo)
        for v in pag["vinetas"]:
            gs = [G for G in globos if G["vineta"] == v["id"] and not G.get("rotulo")]
            for i in range(len(gs)):
                for j in range(i + 1, len(gs)):
                    A, B = gs[i], gs[j]
                    ax, ay, aw, ah = A["caja"]
                    bx, by, bw, bh = B["caja"]
                    if by + bh < ay + ah * 0.35 and bx < ax + aw * 0.5:
                        avisos.append(
                            f"pág. {n}: {B['id']} se lee después de {A['id']} pero está arriba y a la izquierda: orden dudoso"
                        )
    if guion.get("_final") and not paginas and not any(b == "_final" for _, b in usados):
        avisos.append("falta rotular el texto final del capítulo")
    if not silencioso:
        print("\n".join(["REVISIÓN — avisos:"] + (avisos or ["(ninguno)"])))
    return avisos, notas


# ---------------------------------------------------------------------------- hoja de miniaturas
def hoja_miniaturas(maq, carpeta):
    """Las 14 páginas en miniatura, de a pares como se ven en el libro abierto (la 1 sola a la
    derecha; 2-3, 4-5 … 12-13; la 14 sola a la izquierda)."""
    W, H = maq["pagina"]["ancho"], maq["pagina"]["alto"]
    tw = 300
    th = round(tw * H / W)
    n = len(maq["paginas"])
    pares = [(None, 1)] + [(k, k + 1 if k + 1 <= n else None) for k in range(2, n + 1, 2)]
    cols = 4
    filas = math.ceil(len(pares) / cols)
    gx, gy, top = 50, 70, 120
    hoja = Image.new(
        "RGB", (cols * (2 * tw) + (cols + 1) * gx, top + filas * (th + gy) + 20), (54, 54, 58)
    )
    d = ImageDraw.Draw(hoja)
    f = fuente(maq["rotulacion"]["cartela"]["fuente"], 34)
    d.text(
        (gx, 40),
        f"{maq['obra']} — capítulo {maq['capitulo']}: {maq['titulo']}  ·  maqueta de {n} páginas (libro abierto, se lee de izquierda a derecha)",
        font=f,
        fill=(235, 232, 225),
    )
    fn = fuente(maq["rotulacion"]["cartela"]["fuente"].replace("-italic", ""), 22)
    for i, (a, b) in enumerate(pares):
        cx = gx + (i % cols) * (2 * tw + gx)
        cy = top + (i // cols) * (th + gy)
        for k, num in enumerate((a, b)):
            x = cx + k * tw
            if num is None:
                continue
            p = os.path.join(carpeta, f"pagina_{num:02d}.png")
            if os.path.exists(p):
                with Image.open(p) as im:
                    im.thumbnail((tw, th), Image.LANCZOS)
                    hoja.paste(im.convert("RGB"), (x, cy))
            else:
                d.rectangle([x, cy, x + tw - 1, cy + th - 1], outline=(150, 150, 150))
            d.text(
                (x + tw / 2, cy + th + 26),
                f"pág. {num}",
                font=fn,
                fill=(220, 218, 210),
                anchor="ms",
            )
        d.line([(cx + tw, cy), (cx + tw, cy + th)], fill=(30, 30, 32), width=2)  # lomo
    dest = os.path.join(carpeta, "hoja_miniaturas.png")
    hoja.save(dest, optimize=True)
    return dest


# ---------------------------------------------------------------------------- versiones disponibles
def disponibles(maq, escogidas):
    arte = ruta(maq["fuentes"]["arte"])
    for pag in maq["paginas"]:
        for v in pag["vinetas"]:
            carpeta = os.path.join(arte, f"c{maq['capitulo']:02d}_{v['id']}")
            versiones = (
                sorted(x for x in os.listdir(carpeta) if re.search(r"_s\d+_gris\.png$", x))
                if os.path.isdir(carpeta)
                else []
            )
            hoja = os.path.exists(
                os.path.join(carpeta, f"c{maq['capitulo']:02d}_{v['id']}_hoja.png")
            )
            e = escogidas.get(v["id"])
            elegida = (e if isinstance(e, str) else (e or {}).get("ruta")) or "-"
            print(
                f"pág. {pag['numero']:>2} {v['id']:<6} versiones en gris: {len(versiones):>2}{'  (hay hoja)' if hoja else ''}   escogida: {elegida}"
            )
            for x in versiones:
                print(f"            {os.path.relpath(os.path.join(carpeta, x), BASE)}")


# ---------------------------------------------------------------------------- exportar a la página viva
def exportar_pagina_viva(maq, escogidas, carpeta):
    """Escribe layout.json, tex_info.json y sfx_paths.json en el formato que lee la página viva
    (pagina-viva/src/app.js): unidades de página de ancho 1000, globos con centro y cola,
    cartelas con esquina superior izquierda, onomatopeyas con centro, ancho y giro."""
    os.makedirs(carpeta, exist_ok=True)
    W = maq["pagina"]["ancho"]
    k = 1000 / W
    TIPO = {
        "dialogo": "habla",
        "pensamiento": "pensamiento",
        "grito": "grito",
        "murmullo": "murmullo",
        "cartela": "cartela",
    }
    pages, tex, usados = [], {}, {}
    for pag in maq["paginas"]:
        P, globos, sfx = geometria_pagina(maq, pag, escogidas)
        panels, balloons, sfxs = [], [], []
        for v in pag["vinetas"]:
            pid = "c1p" + v["id"][1:].replace(".", "_")
            panel = {
                "id": pid,
                "poly": [[round(x * k, 1), round(y * k, 1)] for x, y in v["marco"]],
                "etiqueta": v.get("titulo", ""),
                "fx": {},
                "vida": v.get("vida", {}),
            }
            if v.get("capa") == "sobre":
                panel["capa"] = "sobre"
            panels.append(panel)
            path, _ = P.imagen(v["id"])
            tex[pid] = {
                "win": [round(x, 5) for x in P.ventana(v["id"])],
                "src": os.path.relpath(path, BASE) if path else None,
            }
        for G in globos:
            g = G["def_"]
            if G.get("rotulo"):
                continue
            pid = "c1p" + G["vineta"][1:].replace(".", "_")
            b = {
                "id": G["id"],
                "kind": TIPO[g["tipo"]],
                "lines": tipografia_lineas(g.get("lineas") or G["lineas"]),
                "panel": pid,
                "speaker": g.get("quien"),
                "paren": g.get("acotacion"),
                "link": g.get("enlace"),
                "tail": None,
                "size": None,
                "texto": g["texto"],
            }
            if g["tipo"] == "cartela":
                x, y, w, h = G["caja"]
                # app.js escala el cuerpo de la cartela con el del diálogo (size 34 = cuerpo de diálogo)
                b.update(
                    x=round(x * k, 1),
                    y=round(y * k, 1),
                    size=round(G["fs"] / maq["rotulacion"]["dialogo"]["cuerpo"] * 34, 1),
                )
            else:
                b.update(x=round(G["cx"] * k, 1), y=round(G["cy"] * k, 1))
                if g.get("cola"):
                    tx, ty = P.punto(G["vineta"], g["cola"])
                    b["tail"] = (
                        ["off", round(tx * k, 1), round(ty * k, 1)]
                        if g.get("cola_fuera")
                        else [round(tx * k, 1), round(ty * k, 1)]
                    )
            balloons.append(b)
        for G in sfx:
            s = G["def_"]
            usados[s["trazo"]] = True
            sfxs.append(
                {
                    "id": s["id"],
                    "panel": "c1p" + G["vineta"][1:].replace(".", "_"),
                    "path": s["trazo"],
                    "x": round(G["cx"] * k, 1),
                    "y": round(G["cy"] * k, 1),
                    "w": round(s["ancho"] * k, 1),
                    "rot": s.get("rotacion", 0),
                    "estilo": s.get("estilo", "negro"),
                    "impacto": s.get("impacto"),
                    "sonido": s.get("sonido"),
                }
            )
        pages.append(
            {
                "id": f"pag{pag['numero']}",
                "h": round(maq["pagina"]["alto"] * k, 1),
                "panels": panels,
                "balloons": balloons,
                "sfx": sfxs,
            }
        )
    layout = {
        "ancho": 1000,
        "version": f"cap{maq['capitulo']}-libro",
        "letra": round(maq["rotulacion"]["dialogo"]["cuerpo"] * k, 1),
        "pages": pages,
    }
    json.dump(layout, open(os.path.join(carpeta, "layout.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(tex, open(os.path.join(carpeta, "tex_info.json"), "w"), ensure_ascii=False, indent=1)
    trazos = leer_json(SFX_ARCHIVO)
    json.dump(
        {c: {kk: vv for kk, vv in trazos[c].items() if kk in ("d", "k", "w", "h")} for c in usados},
        open(os.path.join(carpeta, "sfx_paths.json"), "w"),
    )
    print("exportado a", carpeta)


# ---------------------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(
        description="Compone las páginas de un capítulo a partir de maqueta.json y escogidas.json."
    )
    ap.add_argument(
        "--pagina", type=int, action="append", help="número de página (se puede repetir)"
    )
    ap.add_argument("--maqueta", default="maqueta.json")
    ap.add_argument("--escogidas", default="escogidas.json")
    ap.add_argument("--salida", default="salida")
    ap.add_argument(
        "--guias", action="store_true", help="dibuja zona segura, caras a no tapar y foco"
    )
    ap.add_argument("--revisar", action="store_true", help="solo revisa, no dibuja")
    ap.add_argument(
        "--disponibles", action="store_true", help="lista las versiones generadas de cada viñeta"
    )
    ap.add_argument("--pagina-viva", metavar="DIR", help="exporta al formato de la página viva")
    a = ap.parse_args()
    global BASE, SFX_ARCHIVO
    BASE = os.path.dirname(ruta(a.maqueta))
    maq = leer_json(a.maqueta)
    SFX_ARCHIVO = maq["fuentes"].get("trazos_sfx", SFX_ARCHIVO)
    esc = (
        {k: v for k, v in leer_json(a.escogidas).items() if not k.startswith("_")}
        if os.path.exists(ruta(a.escogidas))
        else {}
    )
    if a.disponibles:
        disponibles(maq, esc)
        return
    if a.pagina_viva:
        exportar_pagina_viva(
            maq,
            esc,
            a.pagina_viva if os.path.isabs(a.pagina_viva) else os.path.join(BASE, a.pagina_viva),
        )
        return
    if a.revisar:
        av, notas = revisar(maq, esc, a.pagina)
        print("\n".join(["", "RECORTES:"] + notas))
        return
    carpeta = (
        a.salida if os.path.isabs(a.salida) else os.path.join(BASE, a.salida)
    )  # salida: siempre junto a la maqueta
    os.makedirs(carpeta, exist_ok=True)
    total_faltan = []
    for pag in maq["paginas"]:
        if a.pagina and pag["numero"] not in a.pagina:
            continue
        print(f"página {pag['numero']:>2} …", end=" ", flush=True)
        im, faltan = componer_pagina(maq, pag, dict(esc), guias=a.guias)
        dest = os.path.join(carpeta, f"pagina_{pag['numero']:02d}.png")
        im.save(dest, optimize=True)
        total_faltan += faltan
        print(f"lista ({len(pag['vinetas']) - len(faltan)} con imagen, {len(faltan)} con marcador)")
    print("hoja:", hoja_miniaturas(maq, carpeta))
    av, notas = revisar(maq, esc, a.pagina, silencioso=True)
    with open(os.path.join(carpeta, "revision.txt"), "w", encoding="utf-8") as f:
        f.write(
            "AVISOS\n"
            + ("\n".join(av) or "(ninguno)")
            + "\n\nRECORTES\n"
            + "\n".join(notas)
            + "\n\nVIÑETAS SIN IMAGEN (marcador gris)\n"
            + (", ".join(total_faltan) or "(ninguna)")
            + "\n"
        )
    print(f"revisión: {len(av)} avisos (ver {os.path.join(a.salida, 'revision.txt')})")
    for x in av:
        print("  -", x)


if __name__ == "__main__":
    main()
