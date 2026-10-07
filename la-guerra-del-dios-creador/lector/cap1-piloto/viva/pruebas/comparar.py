#!/usr/bin/env python3
"""Compara cada página viva (capturada quieta por fidelidad.js) con la página impresa del piloto.

Para cada globo, cartela, onomatopeya y título mide:
  - la diferencia media de gris dentro de su caja (0 = idéntico, 255 = opuesto);
  - el desplazamiento (dx, dy) en px de página que mejor alinea la viva con la impresa: si el globo
    está en su sitio, sale (0, 0) o a 1 px.
Además, la diferencia media de toda la página y una imagen de diferencias por página.
"""

import json
import os
import sys

import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
VIVA = os.path.dirname(AQUI)
PILOTO = os.path.join(os.path.dirname(VIVA), "paginas")
datos = json.load(open(os.path.join(VIVA, "datos.json"), encoding="utf-8"))
W, H = datos["pagina"]["ancho"], datos["pagina"]["alto"]


def gris(p, tam=None):
    im = Image.open(p).convert("L")
    if tam and im.size != tam:
        im = im.resize(tam, Image.LANCZOS)
    return np.asarray(im, dtype=np.float32)


def mejor_desplazamiento(a, b, x, y, w, h, r=4, g=(0, 0)):
    """Mejor (dx, dy) relativo al desplazamiento global g de la captura."""
    m = r + 3
    x0, y0, x1, y1 = max(m, int(x)), max(m, int(y)), min(W - m, int(x + w)), min(H - m, int(y + h))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return (0, 0), 0.0, 0.0
    ref = b[y0:y1, x0:x1]
    mejor, base = None, None
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            ex, ey = dx + g[0], dy + g[1]
            d = float(np.abs(a[y0 + ey : y1 + ey, x0 + ex : x1 + ex] - ref).mean())
            if dx == 0 and dy == 0:
                base = d
            if mejor is None or d < mejor[1]:
                mejor = ((dx, dy), d)
    return mejor[0], base, mejor[1]


def main():
    filas, peor = [], 0
    recortes = json.load(open(os.path.join(AQUI, "fidelidad", "cajas.json")))
    os.makedirs(os.path.join(AQUI, "fidelidad"), exist_ok=True)
    for p in datos["paginas"]:
        n = p["n"]
        cj = recortes[str(n)]
        pant = Image.open(os.path.join(AQUI, "fidelidad", f"pantalla_{n:02d}.png")).convert("L")
        # recorte exacto (con decimales) de la página dentro de la pantalla, llevado a 1654 x 2339
        viva = pant.transform(
            (W, H),
            Image.EXTENT,
            (cj["x"], cj["y"], cj["x"] + cj["w"], cj["y"] + cj["h"]),
            Image.BICUBIC,
        )
        viva.save(os.path.join(AQUI, "fidelidad", f"viva_{n:02d}.png"))
        a = np.asarray(viva, dtype=np.float32)
        b = gris(os.path.join(PILOTO, f"pagina_{n:02d}.webp"))
        d = np.abs(a - b)
        Image.fromarray(np.clip(d * 3, 0, 255).astype(np.uint8)).resize((W // 3, H // 3)).save(
            os.path.join(AQUI, "fidelidad", f"dif_{n:02d}.png")
        )
        cajas = [(g["id"], g["caja"]) for g in p["globos"]] + [
            (c["id"], c["caja"]) for c in p["cartelas"]
        ]
        if p["titulo"]:
            cajas.append((p["titulo"]["id"], p["titulo"]["caja"]))
        for s in p["sfx"]:
            T = datos["trazos"][s["trazo"]]
            w, h = T["w"] * s["sc"], T["h"] * s["sc"]
            cajas.append((s["id"], [s["cx"] - w / 2, s["cy"] - h / 2, w, h]))
        res = []
        for k, (x, y, w, h) in cajas:
            (dx, dy), base, best = mejor_desplazamiento(a, b, x, y, w, h)
            res.append((k, dx, dy, base))
            peor = max(peor, abs(dx), abs(dy))
        filas.append((n, float(d.mean()), res))
    # Toda la captura cae corrida igual (el recorte de la pantalla no coincide al píxel con el borde de la
    # página): ese corrimiento común se toma como el cero, y se mide cuánto se aparta cada pieza de él.
    from collections import Counter

    comun = Counter((dx, dy) for _, _, res in filas for _, dx, dy, _ in res).most_common(1)[0][0]
    peor = 0
    print(f"corrimiento común de la captura: {comun} px de página")
    print("página  dif.media  piezas  piezas que se apartan del corrimiento común")
    for n, m, res in filas:
        raros = []
        for k, dx, dy, base in res:
            dev = max(abs(dx - comun[0]), abs(dy - comun[1]))
            peor = max(peor, dev)
            if dev:
                raros.append(f"{k}:({dx - comun[0]},{dy - comun[1]})")
        print(f"{n:>6}  {m:9.2f}  {len(res):>6}  {'; '.join(raros) or '-'}")
    print(
        "desviación máxima de una pieza respecto de la página impresa:",
        peor,
        "px de página (de 1654 de ancho)",
    )
    print(
        "diferencia media de gris dentro de las piezas (0-255):",
        round(float(np.mean([base for _, _, r in filas for _, _, _, base in r])), 2),
    )
    return 0 if peor <= 2 else 1


if __name__ == "__main__":
    sys.exit(main())
