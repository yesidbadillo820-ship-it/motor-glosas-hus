#!/usr/bin/env python3
"""Arma la versión viva del capítulo 1 de «La Guerra del Dios Creador».

Lee la maqueta del piloto (sin escribir nada en esa carpeta) y produce, en esta carpeta:
  datos.json            la geometría de las 14 páginas lista para dibujar (marcos, recortes,
                        globos, cartelas, onomatopeyas) y los efectos de ambiente por viñeta
  vinetas/*.webp        copia exacta de las viñetas escogidas del piloto
  fuentes/*.woff2       copia exacta de las fuentes de rotulación (SIL OFL)
  luces/*.png           el brillo frío de los círculos (p3.1, p3.2, p10.3) y el centro del anillo
                        (p1.1), sacado de las partes más claras de la misma imagen
  index.html            la página para publicar como Artifact (sin doctype: lo pone la plataforma)
  capitulo1-vivo.html   copia autónoma de un solo archivo, con todo embebido, para abrir sin internet

La geometría de globos y cartelas NO se recalcula aquí: se llama a las mismas funciones de
maqueta/componer.py que dibujan las páginas planas, así que cada globo cae exactamente donde está
en paginas/pagina_NN.webp.

Uso:  python3 construir.py          (solo necesita Pillow; tarda unos segundos)
"""

import base64
import importlib.util
import json
import os
import shutil
import sys

from PIL import Image, ImageChops, ImageFilter

sys.dont_write_bytecode = True  # no dejar __pycache__ dentro del piloto al importar componer.py

AQUI = os.path.dirname(os.path.abspath(__file__))
PILOTO = os.path.dirname(AQUI)  # esta carpeta vive dentro del piloto: lector/cap1-piloto/viva
MAQ = os.path.join(PILOTO, "maqueta")
SRC = os.path.join(AQUI, "src")

spec = importlib.util.spec_from_file_location("componer_piloto", os.path.join(MAQ, "componer.py"))
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

R = lambda v: round(float(v), 1)  # noqa: E731


def path_cerrado(pts):
    return "M" + "L".join(f"{R(x)},{R(y)}" for x, y in pts) + "Z"


def path_abierto(pts):
    return "M" + "L".join(f"{R(x)},{R(y)}" for x, y in pts)


# ------------------------------------------------------------------ efectos de ambiente
# Coordenadas en fracciones de la IMAGEN de la viñeta (no del marco), medidas a ojo sobre cada
# imagen con una cuadrícula (ver README). Son decisiones de puesta en escena de la versión viva.
EFECTOS = {
    # p1.1: la luz del centro del anillo respira y sube un hilo de humo por la columna.
    "p1.1": [
        {
            "tipo": "luz",
            "zona": [0.3, 0.36, 0.4, 0.2],
            "t0": 175,
            "t1": 245,
            "min": 0.12,
            "max": 0.42,
            "periodo": 6.0,
        },
        {"tipo": "humo", "origen": [0.5, 0.47], "ancho": 0.08, "hasta": 0.24, "n": 14},
    ],
    # p3.1 y p3.2: los círculos encendidos respiran con luz fría; en p3.1 se encienden con FWOOOM.
    "p3.1": [
        {
            "tipo": "luz",
            "t0": 160,
            "t1": 232,
            "min": 0.18,
            "max": 0.55,
            "periodo": 4.4,
            "golpe": True,
        }
    ],
    "p3.2": [{"tipo": "luz", "t0": 178, "t1": 242, "min": 0.12, "max": 0.42, "periodo": 5.2}],
    # p10.2 (desde el 07-10 en la noche, la imagen c01_p10.2k_s4354; antes, c01_p10.2i_s4327): el polvo
    # del libro cae de sus manos abiertas y se desprende de la última página, que flota a la derecha. Las
    # dos zonas sirven igual para las dos imágenes: el mapa de composición pone las manos y la hoja en el
    # mismo sitio.
    "p10.2": [
        {"tipo": "polvo", "zona": [0.24, 0.62, 0.52, 0.12], "n": 28},
        {"tipo": "polvo", "zona": [0.58, 0.2, 0.16, 0.16], "n": 10},
    ],
    # p10.3: «los últimos círculos restantes empiezan, uno a uno, a apagarse» (guion, pág. 10, panel 3).
    # Decisión del autor (07-10-2026): se apagan uno a uno. Cada círculo se separa de la máscara de luz
    # (detectar_circulos) y el lector lo apaga en orden: primero titila, luego pierde la luz y se oscurece.
    # El primero empieza a los «inicio» s de entrar la página y cada «paso» s se apaga el siguiente; el del
    # centro va de último. zona_circulos: la parte de la imagen donde están los círculos (x, y, ancho, alto).
    "p10.3": [
        {
            "tipo": "apagado",
            "t0": 168,
            "t1": 238,
            "min": 0.18,
            "max": 0.55,
            "periodo": 4.9,
            "inicio": 1.6,
            "paso": 0.95,
            "dur": 1.5,
            "zona_circulos": [0.28, 0.17, 0.44, 0.66],
        }
    ],
    # p13.1: aire deformado sobre las dunas (calima). El VMMMMM la hace temblar más un momento.
    "p13.1": [{"tipo": "calima", "banda": [0.0, 0.58, 1.0, 0.36], "amp": 0.0045}],
    # p13.2: KACHIK, un destello que pasa por la empuñadura y la guarda.
    "p13.2": [{"tipo": "destello", "zona": [0.2, 0.58, 0.44, 0.3]}],
    # p14.1: las figuras avanzan (acercamiento muy lento hacia el horizonte), calima sobre la
    # llanura del fondo y arena que cruza entre las filas.
    "p14.1": [
        {"tipo": "avance", "origen": [0.5, 0.27], "escala": 1.04, "dur": 30},
        {"tipo": "calima", "banda": [0.0, 0.15, 1.0, 0.24], "amp": 0.003},
        {"tipo": "arena", "zona": [0.0, 0.3, 1.0, 0.5], "n": 16},
    ],
}

# Cómo entra cada onomatopeya que la maqueta no marca con «impacto» (decisión de la versión viva).
ENTRADA_SIN_IMPACTO = {
    "p4.1_sfx_hah1": "suave",  # jadeo: sin sonido (sería una voz)
    "p4.1_sfx_hah2": "suave",
    "p13.1_sfx_vmmmmm": "zumbido",
    "p14.1_sfx_zsh1": "paso",
    "p14.1_sfx_zsh2": "paso",
    "p14.1_sfx_zsh3": "paso",
}

# Golpes que además sacuden fuerte su viñeta (el grito de guerra de Boudica).
FUERTES = {"p7.1_sfx_graaaah"}

# Familia de sonido escogida a mano cuando la que sfx.js deduce de las letras no sirve.
# 07-10-2026, decisión del autor: el ¡GRAAAAH! suena como un golpe sordo, no como un grito
# (el grito sintetizado se parecía a una garganta).
FAMILIA_SONIDO = {"p7.1_sfx_graaaah": "golpe"}

# Grabaciones reales (CC0) que el autor escogió de oído el 07-10-2026 en el probador de sonidos
# (créditos en sonidos/CREDITOS.md). La onomatopeya que tiene grabación suena con ella y no con el
# motor; si la grabación no alcanzó a cargar, suena la del motor. TUM sigue con el motor: el autor
# prefirió el sonido actual. La ganancia deja cada grabación igual de fuerte que el sonido del motor
# al que reemplaza, medida pasando los dos por la misma cadena (pruebas/medir_volumen.py, 07-10-2026;
# resultado en pruebas/volumen_grabaciones.json).
GRABACIONES = {
    "p3.1_sfx_fwooom": {"archivo": "sonidos/fwooom_2.mp3", "ganancia": 1.332},
    "p7.1_sfx_graaaah": {"archivo": "sonidos/golpe_sordo_1.mp3", "ganancia": 1.299},
    "p13.1_sfx_vmmmmm": {"archivo": "sonidos/vmmmmm_2.mp3", "ganancia": 0.883},
    "p13.2_sfx_kachik": {"archivo": "sonidos/kachik_3.mp3", "ganancia": 1.497},
    "p14.1_sfx_zsh1": {"archivo": "sonidos/zsh_3_a.mp3", "ganancia": 0.552},
    "p14.1_sfx_zsh2": {"archivo": "sonidos/zsh_3_b.mp3", "ganancia": 0.552},
    "p14.1_sfx_zsh3": {"archivo": "sonidos/zsh_3_c.mp3", "ganancia": 0.552},
}
# El viento de fondo: grabación en bucle, en vez del ambiente «desierto» del motor.
AMBIENTE = {"archivo": "sonidos/viento_1.mp3", "ganancia": 0.76}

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
    os.makedirs(os.path.join(AQUI, "luces"), exist_ok=True)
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
                    mascara_luz(path, ef, os.path.join(AQUI, dest))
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
        "origen": "Generado por construir.py desde lector/cap1-piloto/maqueta (maqueta.json, escogidas.json, sfx_cap1.json) con las funciones de componer.py.",
    }
    return datos


def copiar_recursos():
    for sub in ("vinetas", "fuentes"):
        os.makedirs(os.path.join(AQUI, sub), exist_ok=True)
    for f in sorted(os.listdir(os.path.join(PILOTO, "vinetas"))):
        if f.endswith(".webp"):
            shutil.copyfile(os.path.join(PILOTO, "vinetas", f), os.path.join(AQUI, "vinetas", f))
    for f in (
        "kalam-400.woff2",
        "kalam-700.woff2",
        "eb-garamond.woff2",
        "eb-garamond-italic.woff2",
    ):
        shutil.copyfile(os.path.join(MAQ, "fuentes", f), os.path.join(AQUI, "fuentes", f))
    shutil.copyfile(
        os.path.join(MAQ, "fuentes", "LEEME.txt"), os.path.join(AQUI, "fuentes", "LEEME.txt")
    )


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
    open(os.path.join(AQUI, "index.html"), "w", encoding="utf-8").write(idx)

    # 2) copia autónoma: mismas piezas, con las imágenes, las luces, las grabaciones y las fuentes en
    #    base64.
    d2 = json.loads(json.dumps(datos))
    for p in d2["paginas"]:
        for v in p["vinetas"]:
            v["img"] = b64(os.path.join(AQUI, v["img"]), "image/webp")
            for ef in v["efectos"]:
                if ef.get("src"):
                    ef["src"] = b64(os.path.join(AQUI, ef["src"]), "image/png")
    for p in d2["paginas"]:
        for s in p["sfx"]:
            if s.get("grabacion"):
                s["grabacion"]["archivo"] = b64(
                    os.path.join(AQUI, s["grabacion"]["archivo"]), "audio/mpeg"
                )
    if d2.get("ambiente"):
        d2["ambiente"]["archivo"] = b64(os.path.join(AQUI, d2["ambiente"]["archivo"]), "audio/mpeg")
    f2 = fuentes_css
    for f in (
        "kalam-400.woff2",
        "kalam-700.woff2",
        "eb-garamond.woff2",
        "eb-garamond-italic.woff2",
    ):
        f2 = f2.replace(f"fuentes/{f}", b64(os.path.join(AQUI, "fuentes", f), "font/woff2"))
    datos_js = json.dumps(d2, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    aut = armar(f2, datos_js, head, "</head>\n<body>\n", "</body>\n</html>\n")
    open(os.path.join(AQUI, "capitulo1-vivo.html"), "w", encoding="utf-8").write(aut)

    # 3) solo para las pruebas locales (no se publica): index.html tal cual, dentro de un esqueleto
    #    igual al que pone la plataforma (doctype, metas y su pequeño reset, con img{max-width:100%}).
    open(os.path.join(AQUI, "_prueba_index.html"), "w", encoding="utf-8").write(
        head + "</head>\n<body>\n" + idx + "</body>\n</html>\n"
    )


def main():
    copiar_recursos()
    datos = exportar()
    with open(os.path.join(AQUI, "datos.json"), "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
    armar_html(datos)
    tam = lambda p: os.path.getsize(os.path.join(AQUI, p))  # noqa: E731
    total = (
        sum(
            tam(os.path.join(s, f))
            for s in ("vinetas", "fuentes", "luces", "sonidos")
            for f in os.listdir(os.path.join(AQUI, s))
            if not f.endswith((".txt", ".md"))
        )
        + tam("index.html")
        + tam("datos.json")
    )
    print(
        f"datos.json {tam('datos.json') / 1024:.0f} KB · index.html {tam('index.html') / 1024:.0f} KB · publicado (index + datos + vinetas + fuentes + luces + sonidos) {total / 1048576:.2f} MB"
    )
    print(f"capitulo1-vivo.html {tam('capitulo1-vivo.html') / 1048576:.2f} MB")


if __name__ == "__main__":
    main()
