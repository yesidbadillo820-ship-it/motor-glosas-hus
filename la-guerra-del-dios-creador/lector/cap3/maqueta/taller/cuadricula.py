"""Cuadrícula para medir a ojo dónde poner globos y qué caras no tapar.

  python3 cuadricula.py imagen p4.2 p5.2 ...   la imagen escogida de cada viñeta con una cuadrícula en
                                              fracciones de la IMAGEN (así se miden no_tapar y foco)
  python3 cuadricula.py caja p4.2 p5.2 ...     la viñeta tal como sale en la página armada
                                              (salida/pagina_NN.png), con la cuadrícula en fracciones
                                              de la CAJA de su marco (así se miden pos y cola)
Escribe una sola hoja con todas en ../../revision/cuadricula_<modo>.png. Solo es para mirar.
"""

import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
PAG = os.path.dirname(AQUI)
OUT = os.path.join(os.path.dirname(PAG), "revision")
os.makedirs(OUT, exist_ok=True)
modo, ids = sys.argv[1], sys.argv[2:]
maq = json.load(open(os.path.join(PAG, "maqueta.json"), encoding="utf-8"))
esc = json.load(open(os.path.join(PAG, "escogidas.json"), encoding="utf-8"))
try:
    fuente = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
except OSError:
    fuente = ImageFont.load_default()

hojas = []
for vid in ids:
    if modo == "imagen":
        r = esc[vid]["ruta"] if isinstance(esc[vid], dict) else esc[vid]
        im = Image.open(os.path.normpath(os.path.join(PAG, r))).convert("RGB")
    else:
        pag = next(p for p in maq["paginas"] if any(v["id"] == vid for v in p["vinetas"]))
        v = next(v for v in pag["vinetas"] if v["id"] == vid)
        xs, ys = [x for x, _ in v["marco"]], [y for _, y in v["marco"]]
        im = Image.open(os.path.join(PAG, "salida", f"pagina_{pag['numero']:02d}.png")).convert(
            "RGB"
        )
        im = im.crop((min(xs), min(ys), max(xs), max(ys)))
    lado = 720
    k = lado / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    for i in range(1, 10):
        x, y = im.width * i / 10, im.height * i / 10
        col = (255, 40, 40) if i == 5 else (255, 160, 0)
        d.line([(x, 0), (x, im.height)], fill=col, width=1)
        d.line([(0, y), (im.width, y)], fill=col, width=1)
        d.text((x + 2, 2), f".{i}", fill=col, font=fuente, stroke_width=2, stroke_fill=(0, 0, 0))
        d.text((2, y + 2), f".{i}", fill=col, font=fuente, stroke_width=2, stroke_fill=(0, 0, 0))
    d.text(
        (8, im.height - 24),
        vid,
        fill=(80, 255, 80),
        font=fuente,
        stroke_width=2,
        stroke_fill=(0, 0, 0),
    )
    hojas.append(im)

ancho = sum(h.width for h in hojas) + 10 * (len(hojas) - 1)
alto = max(h.height for h in hojas)
hoja = Image.new("RGB", (ancho, alto), "white")
x = 0
for h in hojas:
    hoja.paste(h, (x, 0))
    x += h.width + 10
dest = os.path.join(OUT, f"cuadricula_{modo}.png")
hoja.save(dest)
print(dest)
