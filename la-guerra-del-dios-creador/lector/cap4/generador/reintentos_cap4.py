"""Reintentos del capítulo 4: las viñetas cuya primera tanda (a o b) no sirvió.

Escribe gen/trabajos_cap4_c.json. Cada reintento parte del trabajo original (gen/trabajos_cap4_a.json
o _b.json), con el id terminado en «r» y una nota que dice qué falló y qué se cambia. Las razones
quedan además en decisiones_vinetas.json del capítulo. Es el mismo esquema de los capítulos 2 y 3
(cap3/generador/reintentos_cap3.py).

Uso:  python3 reintentos_cap4.py
"""

import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
ORIG = {}
for f in ("trabajos_cap4_a.json", "trabajos_cap4_b.json"):
    p = os.path.join(AQUI, "gen", f)
    if os.path.exists(p):
        ORIG.update({t["id"]: t for t in json.load(open(p, encoding="utf-8"))})

SUF = json.load(
    open(
        "/home/user/motor-glosas-hus/la-guerra-del-dios-creador/biblia-visual/animagine/personajes.json",
        encoding="utf-8",
    )
)["sufijo_manga_bn"]

R = []


def reintento(vid, semillas, nota, cambiar=(), prompt=None, negativo_mas="", sufijo="r", **cambios):
    """cambiar = pares (viejo, nuevo) sobre el prompt original; prompt = uno nuevo entero."""
    t = dict(ORIG["c04_" + vid])
    t["id"] = "c04_" + vid + sufijo
    t["seeds"] = semillas
    if prompt:
        t["prompt"] = prompt
    for viejo, nuevo in cambiar:
        assert t["prompt"].count(viejo) == 1, (vid, viejo)
        t["prompt"] = t["prompt"].replace(viejo, nuevo)
    if negativo_mas:
        t["negative"] = t["negative"] + ", " + negativo_mas
    if cambios.pop("sin_ref", False):
        for k in ("ref_image", "ref_crop", "ref_gray", "ref_scale", "ref_weights"):
            t.pop(k, None)
    t.update(cambios)
    t["nota"] = nota
    R.append(t)


# p1.1 — la fortaleza habitada (clave, con mapa). Tanda a (5111-5113): con el muro de 4 m del mapa, la IA
# llenó el anillo de construcciones: 5111, una ciudad apretada de chozas de madera; 5112, una meseta de
# roca con picos y un rayo de luz; 5113, un castillo con torre. Ninguna tiene los cuatro campamentos
# separados. Se pide «cuatro campamentos chicos de carpas y refugios, con arena vacía entre ellos», con
# un mapa de muro más bajo y carpas más grandes (mapa_p1.1r.py), y ciudad, casas, chozas, castillo,
# torre, meseta, acantilados y rayo de luz al negativo.
reintento(
    "p1.1",
    [5114, 5115, 5116],
    "Reintento de p1.1 (la fortaleza habitada). Tanda a (5111-5113): la IA llenó el anillo de construcciones (una ciudad de chozas, una meseta de roca con un rayo de luz, un castillo con torre), sin los cuatro campamentos. Ahora: cuatro campamentos chicos de carpas y refugios, con arena vacía entre ellos, dentro de un anillo bajo de piedra; mapa con el muro más bajo y las carpas más grandes (gen/mapas/mapa_p1.1r.py); ciudad, casas, chozas, castillo, torre, meseta, acantilados y rayo de luz al negativo.",
    cambiar=[
        (
            "ancient ring-shaped stone fortress, cracked desert,",
            "(inside a low ring of stone walls:1.1), flat sandy ground, cracked desert outside the ring,",
        ),
        (
            "(improvised shelters grouped in four separate clusters:1.2), tents, lean-to,",
            "(four small separate camps of canvas tents and lean-to shelters:1.3), (wide empty sandy ground between the camps:1.2),",
        ),
    ],
    negativo_mas="city, town, buildings, houses, wooden huts, castle, tower, spires, rocky plateau, cliffs, mountains, light beam",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p1.1r_depth.png"),
)

# p1.2 — el mapa en la piel. Tanda a (5121-5123): Nerea sale bien (la cara de su referencia), pero en
# ninguna hay piel de animal ni mapa ni Tobías: 5121 la pone de cerca en un pozo de baldosas; 5122,
# gateando sobre un suelo con manchas; 5123, apoyada en un piso de piedra. La IA no entiende «una piel
# estirada con un mapa dibujado». Se pide la piel grande, clara y LISA en el centro, Nerea arrodillada a
# un lado señalándola y la mano de Tobías con un carbón en el borde; el mapa (el círculo, la línea
# ondulada y la palabra VELO) se dibuja después encima, con un retoque, como el diagrama de la arena
# del capítulo 3.
reintento(
    "p1.2",
    [5124, 5125, 5126],
    "Reintento de p1.2 (el mapa en la piel). Tanda a (5121-5123): Nerea bien, pero sin piel, sin mapa y sin Tobías (un pozo de baldosas, un suelo con manchas, un piso de piedra). Ahora la piel grande, clara y lisa en el centro, Nerea arrodillada a un lado señalándola y la mano de Tobías con un carbón en el borde; el mapa (círculo, línea ondulada y la palabra VELO) se dibuja después encima, con un retoque.",
    cambiar=[
        (
            "kneeling, (an animal hide stretched flat on the ground:1.3), (a crude charcoal map drawn on the hide:1.2), a small circle in the center, a long wavy line across it, pointing at the map,",
            "kneeling at the left, (a large pale blank animal skin spread flat on the ground in the center:1.4), rough fur edges, pegs at the corners, pointing at the skin,",
        ),
        (
            "(a thin young man kneeling beside her seen from behind:1.1), messy brown hair,",
            "(a young man's hand holding a piece of charcoal at the edge of the skin:1.2),",
        ),
    ],
    negativo_mas="tiles, well, writing, symbols, drawing on the skin",
)

# p3.1 — Juana lo acompaña. Tanda a (5171-5173): las tres salieron como montajes, varias viñetas en una
# (5171, su cara enorme detrás de ella entera; 5172 y 5173, partidas en recuadros), aunque «multiple
# views» está en el negativo. Tenían «solo focus» y figuras de fondo (lección 11 de gen_cap4.py). Va
# con «solo», el fondo borroso sin figuras y recuadros, bordes de viñeta y pantalla partida al
# negativo.
reintento(
    "p3.1",
    [5174, 5175, 5176],
    "Reintento de p3.1 (Juana lo acompaña). Tanda a (5171-5173): las tres como montajes (su cara enorme detrás de ella entera, o partidas en recuadros), con 'solo focus' y figuras de fondo. Ahora con 'solo', el fondo borroso sin figuras, y recuadros, bordes de viñeta y pantalla partida al negativo.",
    cambiar=[
        ("1girl, safe, solo focus,", "1girl, safe, solo,"),
        (
            "(faceless background figures:1.2), (blurry background:1.1), depth of field,",
            "(blurry background:1.1),",
        ),
    ],
    negativo_mas="comic panels, panel border, split screen, inset, multiple panels, border",
)

json.dump(
    R,
    open(os.path.join(AQUI, "gen", "trabajos_cap4_c.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)
print(f"{len(R)} reintento(s): {[t['id'] for t in R]}")
