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

# p4.1 — los cuatro parten (clave, splash, con mapa). Tanda a (5201-5203): los cinco que miran partir,
# de pie junto al parapeto a unos 4 m en el mapa, salieron como pilares y jarrones (a esa distancia la
# silueta de una persona de pie se lee como un poste), y los cuatro, a 11-12 m, quedaron diminutos;
# 5202 además tiene una figura volando delante del sol. Va con un mapa nuevo (mapa_p4.1r.py: dos de los
# que miran, cerca y a los lados de abajo, de cabeza y hombros; los cuatro a 7-9 m, más grandes), el
# sol bajo del amanecer y pilares, columnas, jarrones, estatuas, volar y saltar al negativo. La
# escogida provisional es 5203 (los cuatro en una loma, más allá del muro).
reintento(
    "p4.1",
    [5204, 5205, 5206],
    "Reintento de p4.1 (los cuatro parten, splash). Tanda a (5201-5203): los que miran partir salieron como pilares y jarrones, y los cuatro diminutos; en 5202 una figura vuela delante del sol. Ahora con un mapa nuevo (gen/mapas/mapa_p4.1r.py: dos de los que miran cerca y a los lados de abajo, de cabeza y hombros, de espaldas; los cuatro más cerca y más grandes), el sol bajo del amanecer, y pilares, columnas, jarrones, estatuas, volar y saltar al negativo. Provisional: 5203.",
    cambiar=[
        (
            "four figures walking away toward the horizon,",
            "(four travelers seen from behind walking away toward the horizon:1.2),",
        ),
        (
            "(other warriors standing at the low stone parapet in the foreground watching them leave, seen from behind:1.1),",
            "(two people in the foreground at the bottom corners seen from behind, heads and shoulders, watching them leave:1.2), low stone parapet,",
        ),
        ("dawn, long shadows,", "dawn, (rising sun low on the horizon:1.1), long shadows,"),
    ],
    negativo_mas="pillars, columns, vases, urns, statues, flying, jumping, light beam",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p4.1r_depth.png"),
)

# p4.2 — la tierra cansada (paisaje). Tanda a (5211-5213): la tierra sale bien (5211: árboles muertos,
# dunas pálidas y huellas), pero la IA no cuenta a los cuatro: 5211 trae dos figuras (se leen como una
# pareja), 5212 un adulto con un niño y 5213 unas ocho. Va con un mapa (mapa_p4.2r.py: los cuatro de
# espaldas en fila, separados, a 11-16 m) y niño, multitud y pareja al negativo. Provisional: 5211.
reintento(
    "p4.2",
    [5214, 5215, 5216],
    "Reintento de p4.2 (la tierra cansada). Tanda a (5211-5213): la tierra bien, pero la IA no cuenta a los cuatro (dos figuras que se leen como una pareja, un adulto con un niño, unas ocho). Ahora con un mapa de composición (gen/mapas/mapa_p4.2r.py: los cuatro de espaldas en fila, bien separados) y niño, multitud y pareja al negativo. Provisional: 5211.",
    cambiar=[
        (
            "(four tiny figures walking in a line:1.1),",
            "(four small travelers walking in a line, seen from behind, well apart from each other:1.2),",
        ),
    ],
    negativo_mas="child, crowd, couple, holding hands",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p4.2r_depth.png"),
    control_scale=0.4,
    control_end=0.45,
)

# p5.3 — el Velo del Edén (paisaje; el Velo aparece aquí por primera vez y vuelve en seis viñetas).
# Tanda a (5251-5253): «vertical curtain of energy» salió como un rayo de luz que baja del cielo (5251,
# 5252) o como un planeta enorme (5253); ninguna tiene la cortina de lado a lado del horizonte. Va con
# un mapa (mapa_p5.3r.py: una pared altísima a 40 m que cruza todo el fondo, con una franja de cielo
# arriba, y los cuatro delante), la cortina descrita como una pared de luz que sube del suelo y se ve a
# través, y rayo de luz, columna de luz, planeta, luna, esfera y cúpula al negativo. Provisional: 5251.
reintento(
    "p5.3",
    [5254, 5255, 5256],
    "Reintento de p5.3 (el Velo del Edén). Tanda a (5251-5253): la cortina salió como un rayo de luz que baja del cielo o como un planeta; ninguna la tiene de lado a lado del horizonte. Ahora con un mapa (gen/mapas/mapa_p5.3r.py: una pared altísima que cruza todo el fondo y los cuatro delante), la cortina descrita como una pared de luz translúcida que sube del suelo, y rayo, columna de luz, planeta, luna, esfera y cúpula al negativo. Provisional: 5251.",
    cambiar=[
        (
            "(a vertical curtain of translucent energy stretching across the whole horizon:1.4), rippling, wavy, shimmering, glowing,",
            "(a colossal translucent wall of rippling light rising from the ground and stretching across the entire horizon from left to right:1.4), like a sheer silk curtain, wavy folds, shimmering, glowing, the land faintly visible through it,",
        ),
    ],
    negativo_mas="light beam, pillar of light, planet, moon, sphere, dome",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p5.3r_depth.png"),
    control_scale=0.4,
    control_end=0.45,
)

json.dump(
    R,
    open(os.path.join(AQUI, "gen", "trabajos_cap4_c.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)
print(f"{len(R)} reintento(s): {[t['id'] for t in R]}")
