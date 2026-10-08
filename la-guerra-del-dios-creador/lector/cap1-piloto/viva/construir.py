#!/usr/bin/env python3
"""Arma la versión viva de un capítulo de «La Guerra del Dios Creador».

Nació para el capítulo 1 y desde el 08-10-2026 sirve para cualquier capítulo. Lee la carpeta del
capítulo (sin escribir nada en maqueta/ ni en vinetas/) y produce, en <capítulo>/viva/:
  datos.json            la geometría de las páginas lista para dibujar (marcos, recortes,
                        globos, cartelas, onomatopeyas) y los efectos de ambiente por viñeta
  vinetas/*.webp        copia exacta de las viñetas escogidas del capítulo
  fuentes/*.woff2       copia exacta de las fuentes de rotulación (SIL OFL)
  luces/*.png           el brillo de las viñetas con efecto de luz (en el capítulo 1, los círculos
                        de p3.1, p3.2 y p10.3 y el centro del anillo de p1.1), sacado de las partes
                        más claras de la misma imagen
  index.html            la página para publicar como Artifact (sin doctype: lo pone la plataforma)
  capituloN-vivo.html   copia autónoma de un solo archivo, con todo embebido, para abrir sin internet

Lo propio de cada capítulo (efectos de ambiente, entradas de las onomatopeyas, grabaciones, sonido de
fondo) está en <capítulo>/viva/puesta_en_escena.py; las grabaciones, en <capítulo>/viva/sonidos/. El
lector (src/: plantilla, estilo, lector.js, sfx.js) es uno solo, el de esta carpeta.

La geometría de globos y cartelas NO se recalcula aquí: se llama a las mismas funciones de
maqueta/componer.py que dibujan las páginas planas, así que cada globo cae exactamente donde está
en paginas/pagina_NN.webp.

Uso:  python3 construir.py                          el capítulo 1 (lector/cap1-piloto)
      python3 construir.py --capitulo ../../cap2    otro capítulo (solo necesita Pillow; segundos)
"""

import argparse
import base64
import html
import importlib.util
import json
import os
import shutil
import sys

from PIL import Image, ImageChops, ImageFilter

sys.dont_write_bytecode = True  # no dejar __pycache__ dentro del piloto al importar componer.py

AQUI = os.path.dirname(os.path.abspath(__file__))
PILOTO = os.path.dirname(AQUI)  # esta carpeta vive dentro del piloto: lector/cap1-piloto/viva
LECTOR = os.path.dirname(PILOTO)
SRC = os.path.join(
    AQUI, "src"
)  # el lector (plantilla, estilo, lector.js, sfx.js) es uno para todos

_a = argparse.ArgumentParser(description="Arma la versión viva de un capítulo.")
_a.add_argument(
    "--capitulo",
    default=PILOTO,
    help="carpeta del capítulo, con maqueta/, vinetas/ y viva/ (por omisión, el capítulo 1: lector/cap1-piloto)",
)
CAP = os.path.abspath(_a.parse_args().capitulo)
MAQ = os.path.join(CAP, "maqueta")
SALIDA = os.path.join(CAP, "viva")  # todo lo que se arma va aquí

# componer.py: el del capítulo si tiene uno propio; si no, el del piloto (sirve para cualquier
# capítulo desde el 07-10-2026: lee las rutas desde la carpeta de la maqueta que se le dé en BASE).
_comp = os.path.join(MAQ, "componer.py")
if not os.path.exists(_comp):
    _comp = os.path.join(PILOTO, "maqueta", "componer.py")
spec = importlib.util.spec_from_file_location("componer_piloto", _comp)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
C.BASE = MAQ
C.SFX_ARCHIVO = C.leer_json("maqueta.json")["fuentes"].get("trazos_sfx", "sfx_cap1.json")

R = lambda v: round(float(v), 1)  # noqa: E731


def path_cerrado(pts):
    return "M" + "L".join(f"{R(x)},{R(y)}" for x, y in pts) + "Z"


def path_abierto(pts):
    return "M" + "L".join(f"{R(x)},{R(y)}" for x, y in pts)


# ------------------------------------------------------------------ puesta en escena del capítulo
# Efectos de ambiente, entradas de las onomatopeyas, sonidos y fondo: propios de cada capítulo, en
# <capítulo>/viva/puesta_en_escena.py (el del capítulo 1, junto a este programa).
spec = importlib.util.spec_from_file_location(
    "puesta_en_escena", os.path.join(SALIDA, "puesta_en_escena.py")
)
PE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PE)
EFECTOS = getattr(PE, "EFECTOS", {})
ENTRADA_SIN_IMPACTO = getattr(PE, "ENTRADA_SIN_IMPACTO", {})
FUERTES = getattr(PE, "FUERTES", set())
FAMILIA_SONIDO = getattr(PE, "FAMILIA_SONIDO", {})
GRABACIONES = getattr(PE, "GRABACIONES", {})
AMBIENTE = getattr(PE, "AMBIENTE", None)
FECHA = getattr(PE, "FECHA", "")

LUZ_COLOR = (205, 222, 255)  # luz fría, apenas azulada


def mascara_luz(img_path, ef, destino):
    """Brillo a partir de lo más claro de la imagen: umbral suave, un poco de dilatación y dos
    desenfoques (núcleo y halo). Se guarda como PNG con alfa y color fijo, del mismo encuadre que
    la imagen, para colocarlo encima con el mismo recorte."""
    im = Image.open(img_path).convert("L")
    W = 480
    H = round(im.height * W / im.width)
    im = im.resize((W, H), Image.LANCZOS)
    t0, t1 = ef["t0"], ef["t1"]
    lut = []
    for v in range(256):
        u = min(1.0, max(0.0, (v - t0) / (t1 - t0)))
        lut.append(int(255 * u * u * (3 - 2 * u)))
    a = im.point(lut)
    if ef.get("zona"):
        zx, zy, zw, zh = ef["zona"]
        m = Image.new("L", (W, H), 0)
        from PIL import ImageDraw

        ImageDraw.Draw(m).ellipse([zx * W, zy * H, (zx + zw) * W, (zy + zh) * H], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(W * 0.04))
        a = ImageChops.multiply(a, m)
    a = a.filter(ImageFilter.MaxFilter(3))
    nucleo = a.filter(ImageFilter.GaussianBlur(3))
    halo = a.filter(ImageFilter.GaussianBlur(13)).point(lambda v: min(255, int(v * 1.6)))
    alfa = ImageChops.add(nucleo.point(lambda v: int(v * 0.75)), halo.point(lambda v: int(v * 0.7)))
    out = Image.new("RGBA", (W, H), LUZ_COLOR + (0,))
    out.putalpha(alfa)
    out.save(destino, optimize=True)


def detectar_circulos(img_path, ef):
    """Encuentra los círculos de la imagen para apagarlos uno a uno. Cada círculo es un disco claro
    sobre el suelo oscuro: a 480 px, con un desenfoque leve, lo que pasa de gris 85 dentro de
    zona_circulos se separa en manchas, y se quedan las redondas de un círculo (entre 20 y 34 px de
    lado, casi cuadradas). Devuelve [cx, cy, r] en fracciones de la imagen (r, del ancho), en el orden
    en que se apagan: al azar fijo, y el del centro de último."""
    import random

    im = Image.open(img_path).convert("L")
    W = 480
    H = round(im.height * W / im.width)
    px = im.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.5)).load()
    zx, zy, zw, zh = ef["zona_circulos"]
    x0, y0, x1, y1 = int(zx * W), int(zy * H), int((zx + zw) * W), int((zy + zh) * H)
    claro = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if px[x, y] > 85}
    circulos, vistos = [], set()
    for semilla in sorted(claro):
        if semilla in vistos:
            continue
        pila, mancha = [semilla], []
        vistos.add(semilla)
        while pila:
            x, y = pila.pop()
            mancha.append((x, y))
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in claro and q not in vistos:
                    vistos.add(q)
                    pila.append(q)
        xs, ys = [q[0] for q in mancha], [q[1] for q in mancha]
        w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        if not (20 <= w <= 34 and 20 <= h <= 34 and 0.8 <= w / h <= 1.25 and len(mancha) >= 250):
            continue  # textura del suelo, brillos sueltos o manchas que no son un disco
        cx, cy = (min(xs) + max(xs) + 1) / 2 / W, (min(ys) + max(ys) + 1) / 2 / H
        circulos.append([round(cx, 4), round(cy, 4), round(max(w, h) / 2 / W, 4)])
    centro = min(circulos, key=lambda c: (c[0] - 0.5) ** 2 + (c[1] - 0.5) ** 2)
    resto = [c for c in circulos if c is not centro]
    random.Random(1003).shuffle(resto)
    return resto + [centro]


# ------------------------------------------------------------------ geometría
def exportar():
    maq = C.leer_json("maqueta.json")
    esc = {k: v for k, v in C.leer_json("escogidas.json").items() if not k.startswith("_")}
    rot = maq["rotulacion"]
    W, H = maq["pagina"]["ancho"], maq["pagina"]["alto"]
    calle = maq["pagina"]["calle"]["entre_columnas"]
    os.makedirs(os.path.join(SALIDA, "luces"), exist_ok=True)
    paginas, trazos_usados = [], {}

    for pag in maq["paginas"]:
        P, globos, sfx = C.geometria_pagina(maq, pag, dict(esc))
        out = {
            "n": pag["numero"],
            "lado": pag["lado"],
            "vinetas": [],
            "calles": [],
            "bordes": {"normal": [], "sobre": []},
            "sfx": [],
            "globos": [],
            "cartelas": [],
            "titulo": None,
            "folio": None,
            "transcripcion": [],
        }
        for v in pag["vinetas"]:
            path, e = P.imagen(v["id"])
            with Image.open(path) as im:
                tam = im.size
            e["_tam"] = tam
            bx, by, bw, bh = C.caja(v["marco"])
            rect = len(v["marco"]) == 4 and all(
                (abs(x - bx) < 0.5 or abs(x - bx - bw) < 0.5)
                and (abs(y - by) < 0.5 or abs(y - by - bh) < 0.5)
                for x, y in v["marco"]
            )
            nombre = os.path.basename(path)
            efs = [dict(x) for x in EFECTOS.get(v["id"], [])]
            for k, ef in enumerate(efs):
                if ef["tipo"] in ("luz", "apagado"):
                    dest = f"luces/luz_{v['id']}.png"
                    mascara_luz(path, ef, os.path.join(SALIDA, dest))
                    ef["src"] = dest
                if ef["tipo"] == "apagado":
                    ef["circulos"] = detectar_circulos(path, ef)
                    print(f"{v['id']}: {len(ef['circulos'])} círculos para apagar uno a uno")
            out["vinetas"].append(
                {
                    "id": v["id"],
                    "capa": v.get("capa", "normal"),
                    "marco": [[R(x), R(y)] for x, y in v["marco"]],
                    "caja": [R(bx), R(by), R(bw), R(bh)],
                    "rect": rect,
                    "ventana": [round(x, 5) for x in P.ventana(v["id"])],
                    "img": f"vinetas/{nombre}",
                    "tam": list(tam),
                    "titulo": v.get("titulo", ""),
                    "que_muestra": v.get("que_muestra", ""),
                    "vida": v.get("vida", {}),
                    "efectos": efs,
                }
            )
            # bordes de tinta: los lados que no caen sobre el corte de la hoja (los demás sangran)
            n = len(v["marco"])
            for i in range(n):
                a, b = v["marco"][i], v["marco"][(i + 1) % n]
                sobre_corte = (
                    (abs(a[0]) < 1 and abs(b[0]) < 1)
                    or (abs(a[0] - W) < 1 and abs(b[0] - W) < 1)
                    or (abs(a[1]) < 1 and abs(b[1]) < 1)
                    or (abs(a[1] - H) < 1 and abs(b[1] - H) < 1)
                )
                if not sobre_corte:
                    out["bordes"]["sobre" if v.get("capa") == "sobre" else "normal"].append(
                        [R(a[0]), R(a[1]), R(b[0]), R(b[1])]
                    )
            if v.get("capa") == "sobre":
                out["calles"].append(path_cerrado(C.expandir(v["marco"], calle)))

        for G in sfx:
            s = G["def_"]
            t = C.trazo_sfx(s["trazo"])
            trazos_usados[s["trazo"]] = {"d": t["d"], "k": t.get("k", ""), "w": t["w"], "h": t["h"]}
            out["sfx"].append(
                {
                    "id": s["id"],
                    "vineta": G["vineta"],
                    "trazo": s["trazo"],
                    "texto": s["texto"],
                    "cx": R(G["cx"]),
                    "cy": R(G["cy"]),
                    "sc": round(s["ancho"] / t["w"], 5),
                    "rot": s.get("rotacion", 0),
                    "estilo": s.get("estilo", "negro"),
                    "impacto": s.get("impacto") or ENTRADA_SIN_IMPACTO.get(s["id"], "suave"),
                    "impacto_maqueta": s.get("impacto"),
                    "fuerte": s["id"] in FUERTES,
                    "sonido": s.get("sonido"),
                    "familia": FAMILIA_SONIDO.get(s["id"]),
                    "grabacion": GRABACIONES.get(s["id"]),
                }
            )

        for G in globos:
            d = G["def_"]
            if G["tipo"] == "titulo":
                x, y, w, h = G["caja"]
                yy, lineas = y, []
                for ln in d["lineas_titulo"]:
                    lineas.append(
                        {
                            "t": ln["texto"],
                            "x": R(x + w / 2),
                            "y": R(yy + ln["cuerpo"]),
                            "fs": ln["cuerpo"],
                            "fuente": os.path.basename(ln["fuente"]),
                            "filete": ln.get("filete", 5),
                            "w": R(C.medir(ln["fuente"], ln["cuerpo"], ln["texto"])),
                        }
                    )
                    yy += ln["cuerpo"] * ln.get("interlinea", 1.25)
                out["titulo"] = {
                    "id": G["id"],
                    "vineta": G["vineta"],
                    "lineas": lineas,
                    "caja": [R(x), R(y), R(w), R(h)],
                }
                continue
            if G["tipo"] == "cartela":
                x, y, w, h = G["caja"]
                ch = C.alto_mayus(G["archivo"], G["fs"])
                lineas = []
                for i, s in enumerate(G["lineas"]):
                    by_ = y + G["pad"] * 0.65 + ch + i * G["fs"] * 1.2
                    if G["alinear"] == "centro":
                        lineas.append({"t": s, "x": R(x + w / 2), "y": R(by_), "w": R(G["ws"][i])})
                    else:
                        lineas.append(
                            {"t": s, "x": R(x + G["pad"]), "y": R(by_), "w": R(G["ws"][i])}
                        )
                out["cartelas"].append(
                    {
                        "id": G["id"],
                        "vineta": G["vineta"],
                        "orden": G["orden"],
                        "caja": [R(x), R(y), R(w), R(h)],
                        "estilo": G["estilo"],
                        "ancla": "middle" if G["alinear"] == "centro" else "start",
                        "fs": G["fs"],
                        "lineas": lineas,
                    }
                )
                continue
            # globos de diálogo, pensamiento, grito y murmullo
            sw = G["sw"]
            negro, blanco, linea = [], [], []
            t = G["tipo"]
            if t in ("pensamiento", "grito"):
                negro.append({"d": path_cerrado(G["cuerpo"]), "sw": R(sw * 2)})
            elif t != "murmullo":
                negro.append({"d": path_cerrado(G["borde"]), "sw": 0})
            if G.get("cola") and t != "murmullo":
                negro.append({"d": path_cerrado(G["cola"]), "sw": R(sw * 2)})
            burb = [[R(x), R(y), R(r)] for x, y, r in G["burbujas"]]
            if G.get("cuello"):
                negro.append({"d": path_cerrado(G["cuello"]), "sw": R(sw * 2)})
            blanco.append(path_cerrado(G["cuerpo"]))
            if G.get("cola"):
                blanco.append(path_cerrado(G["cola"]))
            if G.get("cuello"):
                blanco.append(path_cerrado(G["cuello"]))
            if t == "murmullo":
                k = sw * 0.6
                linea.append(
                    {
                        "d": path_cerrado(G["cuerpo"]),
                        "w": R(sw * 0.8),
                        "dash": [R(10 * 1.654), R(7 * 1.654)],
                    }
                )
                if G.get("cola"):
                    linea.append(
                        {
                            "d": path_abierto(G["cola"]),
                            "w": R(sw * 0.8),
                            "dash": [R(8 * 1.654), R(6 * 1.654)],
                            "fuera_de": [R(G["cx"]), R(G["cy"]), R(G["rx"] - k), R(G["ry"] - k)],
                        }
                    )
            ch = C.alto_mayus(G["archivo"], G["fs"])
            n = len(G["lineas"])
            lineas = []
            for i, s in enumerate(G["lineas"]):
                yb = G["cy"] - (n - 1) * G["lh"] / 2 + i * G["lh"] + ch / 2
                lineas.append(
                    {"t": s, "x": R(G["cx"]), "y": R(yb), "w": R(C.medir(G["archivo"], G["fs"], s))}
                )
            out["globos"].append(
                {
                    "id": G["id"],
                    "vineta": G["vineta"],
                    "orden": G["orden"],
                    "tipo": t,
                    "negro": negro,
                    "burbujas": burb,
                    "bsw": R(sw * 1.7),
                    "blanco": blanco,
                    "linea": linea,
                    "fs": R(G["fs"]),
                    "fuente": os.path.basename(G["archivo"]),
                    "lineas": lineas,
                    "caja": [R(x) for x in G["caja"]],
                    "centro": [R(G["cx"]), R(G["cy"])],
                }
            )

        # folio (número de página), igual que componer.py
        x = 70 if pag["lado"] == "izquierda" else W - 70
        if pag.get("folio") and not any(
            C.dentro_poligono(x, H - 80, v["marco"]) for v in pag["vinetas"]
        ):
            out["folio"] = {"t": str(pag["numero"]), "x": x, "y": H - 70, "fs": 26}

        # transcripción en orden de lectura (para lectores de pantalla)
        for v in pag["vinetas"]:
            textos = []
            for g in sorted(v.get("globos", []), key=lambda g: g["orden"]):
                quien = (g.get("quien") or "").strip()
                tipo = {
                    "dialogo": "",
                    "pensamiento": " (piensa)",
                    "murmullo": " (murmura)",
                    "grito": " (grita)",
                    "cartela": "",
                }[g["tipo"]]
                pref = (
                    (quien.capitalize() + tipo + ": ")
                    if quien
                    else ("Cartela: " if g["tipo"] == "cartela" else "")
                )
                textos.append(pref + C.tipografia(g["texto"]))
            out["transcripcion"].append(
                {"vineta": v["id"], "que_muestra": v.get("que_muestra", ""), "textos": textos}
            )
        paginas.append(out)

    datos = {
        "obra": maq["obra"],
        "capitulo": maq["capitulo"],
        "titulo": maq["titulo"],
        "pagina": {"ancho": W, "alto": H, "borde": maq["pagina"]["borde_tinta"]},
        "rotulacion": {"trazo_globo": rot["trazo_globo"]},
        "trazos": trazos_usados,
        "ambiente": AMBIENTE,
        "paginas": paginas,
        "origen": f"Generado por construir.py desde lector/{os.path.relpath(MAQ, LECTOR).replace(os.sep, '/')} (maqueta.json, escogidas.json, {C.SFX_ARCHIVO}) con las funciones de componer.py.",
    }
    return datos


def copiar_recursos():
    for sub in ("vinetas", "fuentes"):
        os.makedirs(os.path.join(SALIDA, sub), exist_ok=True)
    for f in sorted(os.listdir(os.path.join(CAP, "vinetas"))):
        if f.endswith(".webp"):
            shutil.copyfile(os.path.join(CAP, "vinetas", f), os.path.join(SALIDA, "vinetas", f))
    for f in (
        "kalam-400.woff2",
        "kalam-700.woff2",
        "eb-garamond.woff2",
        "eb-garamond-italic.woff2",
    ):
        shutil.copyfile(C.ruta(f"fuentes/{f}"), os.path.join(SALIDA, "fuentes", f))
    shutil.copyfile(C.ruta("fuentes/LEEME.txt"), os.path.join(SALIDA, "fuentes", "LEEME.txt"))


def b64(path, mime):
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


RESET = "<style>:root{color-scheme:light;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui,sans-serif;background:#fafaf7}img{max-width:100%}[hidden]{display:none!important}</style>\n"


def armar_html(datos):
    plantilla = open(os.path.join(SRC, "plantilla.html"), encoding="utf-8").read()
    css = open(os.path.join(SRC, "estilo.css"), encoding="utf-8").read()
    js = open(os.path.join(SRC, "lector.js"), encoding="utf-8").read()
    sfx = (
        open(os.path.join(SRC, "sfx.min.js"), encoding="utf-8")
        .read()
        .replace("</script", "<\\/script")
    )
    fuentes_css = open(os.path.join(SRC, "fuentes.css"), encoding="utf-8").read()
    # lo que cambia de un capítulo a otro en la plantilla y en el lector
    archivo_vivo = f"capitulo{datos['capitulo']}-vivo.html"
    for marca, valor in (
        ("__TITULO__", html.escape(datos["titulo"])),
        ("__CAPITULO__", str(datos["capitulo"])),
        ("__PAGINAS__", str(len(datos["paginas"]))),
        ("__FECHA__", FECHA),
        ("__RUTA_MAQUETA__", os.path.relpath(MAQ, LECTOR).replace(os.sep, "/")),
    ):
        plantilla = plantilla.replace(marca, valor)
    js = js.replace("__ARCHIVO_VIVO__", archivo_vivo)

    def armar(fuentes, datos_js, cabeza, cuerpo, pie):
        return (
            plantilla.replace("/*__FUENTES__*/", fuentes)
            .replace("/*__CSS__*/", css)
            .replace("/*__SFX__*/", sfx)
            .replace("/*__LECTOR__*/", js)
            .replace("/*__DATOS__*/", datos_js)
            .replace("<!--__CABEZA__-->", cabeza)
            .replace("<!--__CUERPO__-->", cuerpo)
            .replace("<!--__PIE__-->", pie)
        )

    head = (
        '<!doctype html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n<link rel="icon" href="data:,">\n'
        + RESET
    )

    # 1) index.html: recursos aparte (vinetas/, fuentes/, luces/, datos.json); sin doctype, <head> ni
    #    <body>, porque la plataforma de Artifacts pone ese esqueleto al publicar.
    idx = armar(fuentes_css, "null", "", "", "")
    open(os.path.join(SALIDA, "index.html"), "w", encoding="utf-8").write(idx)

    # 2) copia autónoma: mismas piezas, con las imágenes, las luces, las grabaciones y las fuentes en
    #    base64.
    d2 = json.loads(json.dumps(datos))
    for p in d2["paginas"]:
        for v in p["vinetas"]:
            v["img"] = b64(os.path.join(SALIDA, v["img"]), "image/webp")
            for ef in v["efectos"]:
                if ef.get("src"):
                    ef["src"] = b64(os.path.join(SALIDA, ef["src"]), "image/png")
    for p in d2["paginas"]:
        for s in p["sfx"]:
            if s.get("grabacion"):
                s["grabacion"]["archivo"] = b64(
                    os.path.join(SALIDA, s["grabacion"]["archivo"]), "audio/mpeg"
                )
    if d2.get("ambiente"):
        d2["ambiente"]["archivo"] = b64(
            os.path.join(SALIDA, d2["ambiente"]["archivo"]), "audio/mpeg"
        )
    f2 = fuentes_css
    for f in (
        "kalam-400.woff2",
        "kalam-700.woff2",
        "eb-garamond.woff2",
        "eb-garamond-italic.woff2",
    ):
        f2 = f2.replace(f"fuentes/{f}", b64(os.path.join(SALIDA, "fuentes", f), "font/woff2"))
    datos_js = json.dumps(d2, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    aut = armar(f2, datos_js, head, "</head>\n<body>\n", "</body>\n</html>\n")
    open(os.path.join(SALIDA, archivo_vivo), "w", encoding="utf-8").write(aut)

    # 3) solo para las pruebas locales (no se publica): index.html tal cual, dentro de un esqueleto
    #    igual al que pone la plataforma (doctype, metas y su pequeño reset, con img{max-width:100%}).
    open(os.path.join(SALIDA, "_prueba_index.html"), "w", encoding="utf-8").write(
        head + "</head>\n<body>\n" + idx + "</body>\n</html>\n"
    )


def main():
    copiar_recursos()
    datos = exportar()
    with open(os.path.join(SALIDA, "datos.json"), "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
    armar_html(datos)
    tam = lambda p: os.path.getsize(os.path.join(SALIDA, p))  # noqa: E731
    total = (
        sum(
            tam(os.path.join(s, f))
            for s in ("vinetas", "fuentes", "luces", "sonidos")
            if os.path.isdir(os.path.join(SALIDA, s))
            for f in os.listdir(os.path.join(SALIDA, s))
            if not f.endswith((".txt", ".md"))
        )
        + tam("index.html")
        + tam("datos.json")
    )
    print(
        f"datos.json {tam('datos.json') / 1024:.0f} KB · index.html {tam('index.html') / 1024:.0f} KB · publicado (index + datos + vinetas + fuentes + luces + sonidos) {total / 1048576:.2f} MB"
    )
    vivo = f"capitulo{datos['capitulo']}-vivo.html"
    print(f"{vivo} {tam(vivo) / 1048576:.2f} MB")


if __name__ == "__main__":
    main()
