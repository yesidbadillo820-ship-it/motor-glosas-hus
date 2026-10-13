"""Arma las indicaciones de las 42 viñetas del capítulo 4, «El Primer Frente» (cierre del Arco 1).

QUÉ HACE
  Escribe vinetas_cap4.json, con el mismo formato que vinetas-clave.json, y gen/trabajos_cap4_a.json
  (y, cuando esté escogida la cara de Zeus, gen/trabajos_cap4_b.json), que es lo que dibuja el
  generador del capítulo 1 (cap1-piloto/generador/generador.py).

DE DÓNDE SALE CADA COSA
  - Qué pasa en cada viñeta y qué dicen: el guion, capitulos/arco-01-.../capitulo-04-el-primer-frente.md.
  - Plano, foco, efecto y onomatopeya: lector/datos/direccion.json, capítulo «4».
  - Cara, pelo y ropa de cada personaje: biblia-visual/animagine/personajes.json (el bloque de
    identidad es el prompt_retrato hasta la primera etiqueta de ropa, como en los capítulos 1 a 3).
  - Las 6 viñetas clave del capítulo: biblia-visual/animagine/vinetas-clave.json, con su prompt tal
    cual, salvo los cambios anotados en cada una.

CARAS DE REFERENCIA
  Alejandro, Juana, Catalina, Nerea y Tobías llevan las de los capítulos 1 y 2; Espartaco, la de su
  presentación en el capítulo 3 (p2.1 s3133), y Leónidas, la de la suya (p4.1 r2 s3198). El único que
  aparece por primera vez es Zeus: su presentación es p14.2 (primer plano, la cara) y su cara pasa a
  refs_cap4.json para p14.1 y p14.3, que van en la tanda b. La tanda a empieza por p14.2.

LO APRENDIDO EN LOS CAPÍTULOS 1 A 3 QUE SE APLICA AQUÍ (ver la bitácora del frente)
  1. «facing viewer» en una imagen de grupo se les pega a todos: en los grupos, «looking at viewer»
     va en el negativo.
  2. El negativo de hombre trae «1girl, female»: si en la viñeta hay una mujer, ese negativo la borra.
  3. «solo focus» es «un protagonista con gente alrededor»: solo donde de verdad hay gente alrededor.
  4. La frase «ancient ring-shaped stone fortress» en una viñeta de gente hace que la IA dibuje
     paisaje: en las de gente va «stone walls in the background» o «low stone parapet».
  5. Las viñetas de grupo no salen sin mapa de composición: p1.1, p4.1, p9.2, p11.2 y p13.3 llevan el
     suyo desde el principio (gen/mapas/), con fuerza 0,4 hasta el 45 %.
  6. Con cara de referencia, la gente de alrededor va borrosa y sin rasgos o de espaldas; si no, todos
     salen con la cara del personaje. Los soldados de bronce llevan el casco cerrado: no tienen cara
     que copiar.
  7. «multiple views» se queda siempre en el negativo: sin él, la imagen sale partida en recuadros.
  8. Leónidas: la IA no conoce el casco corintio y le pone cuernos; «spartan» lo vuelve un soldado de
     videojuego. Va con la cabeza descubierta, sin esas palabras, y cuernos, vikingo y armadura de
     ciencia ficción al negativo (capítulo 3, p4.1).
  9. No escribir «crown» para otra cosa que una corona: «low round crown» (la copa de un sombrero)
     dibujó una corona de rey (capítulo 3, p13.1r2). La corona de laurel de Zeus sí es una corona.
  11. MONTAJES (13-10-2026, 01:00): en la tanda a salieron partidas en recuadros, como varias viñetas en
      una, dos de las tres de p2.1 y las tres de p3.1, aunque «multiple views» está en el negativo; en el
      capítulo 3 pasó lo mismo con p2.2 y p13.1. Todas tenían «solo focus» y «faceless background
      figures». Desde entonces, en las que faltaban por dibujar, el negativo suma MONTAJE (recuadros, borde de viñeta, pantalla
      partida), y p3.3 y p8.2 van con «solo» y el fondo borroso, sin figuras. Lo ya dibujado no cambia.
  10. Amanecer de la página 1 a la 4.1; de día en el camino y en el Velo; el salón de Zeus es interior
      y el final, de noche y con tormenta (la dirección lo marca así).

Uso:  python3 gen_cap4.py
"""

import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = "/home/user/motor-glosas-hus/la-guerra-del-dios-creador"
S = os.path.dirname(AQUI)
S1 = os.path.join(S, "cap1")
S2 = os.path.join(S, "cap2")
S3 = os.path.join(S, "cap3")

P = json.load(open(f"{BASE}/biblia-visual/animagine/personajes.json", encoding="utf-8"))
CLAVE = {
    x["id"]: x
    for x in json.load(open(f"{BASE}/biblia-visual/animagine/vinetas-clave.json", encoding="utf-8"))
    if x["ch"] == 4
}
DIR = json.load(open(f"{BASE}/lector/datos/direccion.json", encoding="utf-8"))["4"]
SUF = P["sufijo_manga_bn"]
NEG_COMUN = P["negativo_comun"]
FICHA = {x["id"]: x for x in P["personajes"]}
COLOR = "color, colorful, partially colored, spot color"
STARS = "stars, starry sky"
CUBRIR = "cleavage, revealing clothes, large breasts, bikini armor, midriff"
BORROSO = ("blurry", "out of focus")  # se quitan del negativo donde el fondo va borroso a propósito
CASCO_MAL = "horns, horned helmet, viking, power armor, sci-fi, mecha"  # capítulo 3, p4.1
MONTAJE = "comic panels, panel border, split screen, inset, multiple panels, border"
# lección 11: las ya dibujadas cuando se agregó no lo llevan (su trabajo queda como se dibujó)
YA_DIBUJADAS = {"p1.1", "p1.2", "p1.3", "p2.1", "p2.2", "p2.3", "p3.1", "p3.2", "p14.2"}
NEG_HOMBRE = "1girl, female, feminine, androgynous, bishounen, genderswap, breasts, long eyelashes, makeup, lipstick"

# La primera etiqueta de ropa de cada ficha: el bloque de identidad llega hasta ahí.
ROPA_INICIO = {
    "archivista_nerea": "heavily patched civilian robes",
    "tobias": "simple civilian clothes",
    "alejandro_magno": "(white armor:1.2)",
    "juana_de_arco": "(white plate armor:1.3)",
    "catalina_de_erauso": "(dark doublet:1.2)",
    "espartaco": "ragged tunic",
    "leonidas_i": "bronze corinthian helmet pushed back on head",
    "zeus": "(white toga:1.2)",
}

# Cara de referencia (IP-Adapter): las de los capítulos 1 a 3, mismas rutas y recortes.
REF = {
    "alejandro_magno": (f"{BASE}/lector/assets/art/alejandro_portrait.webp", [160, 70, 460, 370]),
    "juana_de_arco": (f"{BASE}/lector/assets/art/juana_portrait.webp", [155, 15, 455, 315]),
    "archivista_nerea": (
        f"{S1}/arte/personajes/archivista_nerea/hoja_archivista_nerea_s4103.png",
        [250, 100, 770, 620],
    ),
    "tobias": (f"{S1}/arte/personajes/tobias/hoja_tobias_s4204.png", [180, 160, 700, 680]),
    # Leónidas: su presentación del capítulo 3 (p4.1 r2 s3198), recortada a la cara
    "leonidas_i": (f"{S3}/arte/c03_p4.1/c03_p4.1r2_s3198_gris.png", [345, 175, 595, 425]),
}
_c = json.load(open(os.path.join(S2, "catalina_ref.json"), encoding="utf-8"))
REF["catalina_de_erauso"] = (_c["ruta"], _c["recorte"])
_r3 = json.load(open(os.path.join(S3, "refs_cap3.json"), encoding="utf-8"))
REF["espartaco"] = (_r3["espartaco"]["ruta"], _r3["espartaco"]["recorte"])
# La de este capítulo: se llena al escoger la presentación de Zeus (refs_cap4.json).
REFS4 = os.path.join(AQUI, "refs_cap4.json")
if os.path.exists(REFS4):
    for pid, r in json.load(open(REFS4, encoding="utf-8")).items():
        REF[pid] = (r["ruta"], r["recorte"])
DE_ESTE_CAPITULO = ("zeus",)

# Ropa de cada uno (de su ficha), para las viñetas donde va su bloque de identidad
ALE_ROPA = "(white armor:1.2), linothorax, gold trim, (purple cloak:1.1), faded cloak, dirty cloak"
JUA_ROPA = "(white plate armor:1.3), breastplate, pauldrons, gambeson"
JUA_ROPA_CUERPO = JUA_ROPA + ", gauntlets, rolled-up white banner on back"
NER_ROPA = "heavily patched civilian robes"
CAT_ROPA_CERCA = (
    "17th century spanish soldier, (dark doublet:1.2), (wide-brimmed hat:1.2), short cape"
)
CAT_ROPA = "17th century spanish soldier, (dark doublet:1.2), breeches, tall boots, (wide-brimmed hat:1.2), short cape, rapier"
ESP_ROPA = "ragged tunic, torn clothes, gladiator manica on one arm"
LEO_ROPA = "(bareheaded:1.2), bronze muscle cuirass, crimson exomis, red chiton"
LEO_ROPA_CUERPO = LEO_ROPA + ", bronze greaves, round bronze shield, long spear"
ZEUS_ROPA = "(white toga:1.2), white robe, white himation draped over one shoulder, single bare shoulder, gold trim, greek key pattern"

AMANECER = "dawn, early morning light, long shadows, campfire smoke"
DIA = "day, pale daylight"
FONDO = "stone walls in the background"
FONDO_GENTE = "(faceless background figures:1.2), (blurry background:1.1), depth of field"
TIERRA = "pale barren land, bleached cracked earth"
VELO = "(translucent shimmering curtain of energy:1.2) in the background, wavy light"
SOLDADOS = "bronze hoplite soldiers, bronze helmets with cheek guards covering their faces, tall round shields, long spears"


def bloque(pid, solo_focus=False):
    r = FICHA[pid]["prompt_retrato"]
    i = r.index(", " + ROPA_INICIO[pid])
    b = r[:i]
    if solo_focus:
        assert ", solo, " in b
        b = b.replace(", solo, ", ", solo focus, ", 1)
    return b


def tags(s):
    return [t.strip() for t in s.split(",") if t.strip()]


def dedupe(parts):
    seen, out = set(), []
    for p in parts:
        for t in tags(p):
            if t not in seen:
                seen.add(t)
                out.append(t)
    return ", ".join(out)


def negativo(foco, propio="", sin_negativo_de_ficha=False, quitar=()):
    parts = [NEG_COMUN]
    if foco and not sin_negativo_de_ficha:
        parts.append(FICHA[foco]["negativo_extra"])
    if propio:
        parts.append(propio)
    parts += [COLOR, STARS]
    return ", ".join(t for t in tags(dedupe(parts)) if t not in quitar)


def sin(texto, quitar):
    """El texto sin las etiquetas de quitar (para bloques de identidad que traen algo que choca)."""
    q = set(quitar)
    out = [t for t in tags(texto) if t not in q]
    assert len(out) == len(tags(texto)) - len(q), (quitar, texto[:60])
    return ", ".join(out)


V = []
V = []


def mapa(nombre, escala=0.4, hasta=0.45):
    return {"mapa": os.path.join(AQUI, "gen", "mapas", nombre), "escala": escala, "hasta": hasta}


def add(
    n,
    pid,
    titulo,
    muestra,
    personajes,
    foco,
    resto,
    neg_propio,
    res,
    dif,
    revisar,
    nota,
    solo_focus=False,
    cabeza=None,
    ref=None,
    sin_negativo_de_ficha=False,
    quitar_neg=(),
    quitar_bloque=(),
    control=None,
):
    """Una viñeta. foco = personaje cuyo bloque de identidad va al principio (o None y se usa cabeza).
    ref = personaje cuya cara de referencia se usa (por defecto, el foco, si tiene)."""
    if foco:
        b = bloque(foco, solo_focus)
        if quitar_bloque:
            b = sin(b, quitar_bloque)
        prompt = b + ", " + resto + ", " + SUF
    else:
        prompt = cabeza + ", " + resto + ", " + SUF
    d = DIR[pid]
    if ref is None and foco and (foco in REF or foco in DE_ESTE_CAPITULO):
        ref = foco
    V.append(
        {
            "orden": 4000 + n,
            "ch": 4,
            "id": pid,
            "titulo_es": titulo,
            "que_muestra_es": muestra,
            "personajes": personajes,
            "prompt": prompt,
            "negativo": (
                dedupe([negativo(foco, neg_propio, sin_negativo_de_ficha, quitar_neg), MONTAJE])
                if pid not in YA_DIBUJADAS
                else negativo(foco, neg_propio, sin_negativo_de_ficha, quitar_neg)
            ),
            "resolucion": res,
            "semilla": 5100 + 10 * n + 1,
            "ref": ref or None,
            "control": control,
            "dificultad": dif,
            "que_revisar_es": revisar,
            "nota_es": nota,
            "direccion": {k: d[k] for k in ("shot", "effect", "focus", "sfx", "mood", "accent")},
        }
    )


def clave(n, pid, res=None, nota_extra="", ref=None, cambiar=(), neg_mas="", control=None):
    """Una viñeta clave: su prompt de vinetas-clave.json, con los cambios anotados (pares viejo/nuevo)."""
    k = dict(CLAVE[pid])
    for viejo, nuevo in cambiar:
        assert k["prompt"].count(viejo) == 1, viejo
        k["prompt"] = k["prompt"].replace(viejo, nuevo)
    if neg_mas:
        k["negativo"] = dedupe([k["negativo"], neg_mas])
    if pid not in YA_DIBUJADAS:
        k["negativo"] = dedupe([k["negativo"], MONTAJE])
    r = res or k["resolucion"]
    nota = k["nota_es"] + (" " + nota_extra if nota_extra else "")
    if res and res != k["resolucion"]:
        nota += f" RESOLUCIÓN: la clave pedía {k['resolucion']}; aquí va {res} para que quepa en su marco."
    d = DIR[pid]
    V.append(
        {
            "orden": 4000 + n,
            "ch": 4,
            "id": pid,
            "titulo_es": k["titulo_es"],
            "que_muestra_es": k["que_muestra_es"],
            "personajes": k["personajes"],
            "prompt": k["prompt"],
            "negativo": k["negativo"],
            "resolucion": r,
            "semilla": 5100 + 10 * n + 1,
            "ref": ref,
            "control": control,
            "dificultad": k["dificultad"],
            "que_revisar_es": k["que_revisar_es"],
            "nota_es": (
                "VIÑETA CLAVE (vinetas-clave.json). "
                if (cambiar or neg_mas or control)
                else "VIÑETA CLAVE (vinetas-clave.json, prompt sin cambios). "
            )
            + nota,
            "direccion": {kk: d[kk] for kk in ("shot", "effect", "focus", "sfx", "mood", "accent")},
        }
    )


# =============================================================== PÁGINA 1
clave(
    1,
    "p1.1",
    neg_mas="looking at viewer, close-up",
    control=mapa("mapa_p1.1_depth.png"),
    nota_extra="CAMBIO en el capítulo 4: mapa de composición (gen/mapas/mapa_p1.1.py: el anillo visto desde arriba en diagonal y, en cada cuadrante, un racimo de carpas con su forma: en cuadrícula, en corro alrededor de un fuego, sueltas junto al muro y en fila larga), con fuerza 0,4 hasta el 45 %; en el capítulo 3, la vista aérea de los cuatro grupos solo salió con mapa. Aquí sí va la frase de la fortaleza: es una viñeta de paisaje.",
)
add(
    2,
    "p1.2",
    "El mapa en la piel",
    "Nerea y Tobías, junto a una piel de animal estirada sobre el suelo, con un mapa dibujado a carbón: Fortaleza Cero al centro y una línea ondulada más allá («VELO»). Nerea: «Sobrevivir aquí adentro no les ha demostrado nada a los dioses, salvo que pueden sobrevivir aquí adentro.»",
    ["archivista_nerea", "tobias"],
    "archivista_nerea",
    NER_ROPA
    + ", kneeling, (an animal hide stretched flat on the ground:1.3), (a crude charcoal map drawn on the hide:1.2), a small circle in the center, a long wavy line across it, pointing at the map, looking down, talking, (a thin young man kneeling beside her seen from behind:1.1), messy brown hair, "
    + AMANECER
    + ", "
    + FONDO
    + ", from above, horizontal composition, cowboy shot",
    "book, holding book, young",
    "1216x832",
    "media",
    [
        "Nerea de siempre: anciana, moño gris, ropa remendada.",
        "Una piel de animal estirada en el suelo, con un mapa tosco a carbón (un círculo y una línea ondulada).",
        "Tobías junto a ella, de espaldas (sin cara que se le pegue la de Nerea).",
    ],
    "Lleva la cara de referencia de Nerea; Tobías va de espaldas, porque con una cara de referencia las otras caras se copian (capítulo 3, p11.2). La palabra «VELO» que escribió Tobías no se pide: la IA no escribe; si hace falta, se agrega al maquetar o con un retoque.",
)
add(
    3,
    "p1.3",
    "Nerea levanta la vista",
    "Nerea levanta la vista hacia los veinte, reunidos alrededor: «Si esto va a ser una guerra de verdad, alguien tiene que plantarse más allá del anillo y no retroceder. En algún punto del Velo del Edén.»",
    ["archivista_nerea", "multitud"],
    "archivista_nerea",
    NER_ROPA
    + ", kneeling, (looking up:1.2), raising her head, serious, talking, (faceless background figures standing around her:1.2), (blurry background:1.1), depth of field, "
    + AMANECER
    + ", from above, cowboy shot",
    "book, holding book, young",
    "832x1216",
    "facil",
    [
        "Nerea arrodillada, mirando hacia arriba.",
        "Alrededor, de pie, figuras borrosas y sin rasgos.",
    ],
    "Lleva la cara de referencia de Nerea. Los veinte, borrosos y sin rasgos alrededor (lección 6).",
    solo_focus=True,
    quitar_neg=BORROSO,
)

# =============================================================== PÁGINA 2
add(
    4,
    "p2.1",
    "Alejandro da un paso al frente",
    "Alejandro da un paso al frente antes de que nadie más hable: «Las Llanuras del Horizonte son el punto más cercano a Fortaleza Cero en todo el mapa. Y ya sé exactamente contra quién dan la cara al otro lado del Velo.»",
    ["alejandro_magno"],
    "alejandro_magno",
    ALE_ROPA
    + ", (stepping forward:1.2), one step ahead of the others, confident, calm, talking, "
    + FONDO_GENTE
    + ", "
    + AMANECER
    + ", "
    + FONDO
    + ", cowboy shot",
    "",
    "832x1216",
    "facil",
    [
        "Alejandro de siempre (su cara de referencia), dando un paso al frente.",
        "Detrás, la gente borrosa y sin rasgos.",
    ],
    "Lleva la cara de referencia de Alejandro.",
    solo_focus=True,
    quitar_neg=BORROSO,
)
add(
    5,
    "p2.2",
    "Espartaco sospecha",
    "Espartaco, cruzado de brazos, sin disimular la sospecha: «Qué casualidad. El terreno más cercano resulta ser el suyo. ¿Va a plantar una bandera para la coalición, Alejandro, o va a plantar una bandera para usted?»",
    ["espartaco"],
    "espartaco",
    ESP_ROPA
    + ", (crossed arms:1.2), (shackle scars on wrists:1.1), suspicious, narrowed eyes, frown, looking to the side, talking, "
    + AMANECER
    + ", "
    + FONDO
    + ", upper body",
    "roman armor, helmet, weapon, shackles, chain",
    "832x1216",
    "facil",
    [
        "Espartaco de su presentación (cap. 3): pelo corto oscuro, barba corta, cicatrices.",
        "Brazos cruzados, sospecha, sin grilletes puestos.",
    ],
    "Lleva la cara de su presentación del capítulo 3 (p2.1 s3133). Grilletes y cadenas al negativo: el guion habla de cicatrices de grilletes viejos (capítulo 3, p6.2).",
)
add(
    6,
    "p2.3",
    "Alejandro no se ofende",
    "Alejandro no se ofende, ni lo niega del todo: «Las dos cosas pueden ser ciertas a la vez, Espartaco. Pero solo una de ellas importa si fallamos [...]. Eso lo pienso hacer, me acompañe alguien o no.»",
    ["alejandro_magno"],
    "alejandro_magno",
    ALE_ROPA
    + ", calm, (slight smile:1.1), unbothered, looking to the side, talking, "
    + AMANECER
    + ", "
    + FONDO
    + ", upper body",
    "angry",
    "832x1216",
    "facil",
    [
        "Alejandro de cerca, tranquilo, una media sonrisa: no se ofende.",
    ],
    "Lleva la cara de referencia de Alejandro. Mira de lado, hacia Espartaco, fuera de cuadro.",
)

# =============================================================== PÁGINA 3
add(
    7,
    "p3.1",
    "Juana lo acompaña",
    "Juana de Arco, de pie, con una calma que corta la tensión sin subir la voz: «Entonces lo acompaño yo. Si de verdad es por la coalición, no le molestará que alguien más esté ahí para verlo.»",
    ["juana_de_arco"],
    "juana_de_arco",
    JUA_ROPA_CUERPO
    + ", standing, calm, composed, steady gaze, talking, "
    + FONDO_GENTE
    + ", "
    + AMANECER
    + ", "
    + FONDO
    + ", cowboy shot",
    CUBRIR,
    "832x1216",
    "facil",
    [
        "Juana de siempre (su cara de referencia): pelo negro muy corto, armadura blanca.",
        "De pie, tranquila. Sin aura blanca (esa es para p10.3).",
    ],
    "Lleva la cara de referencia de Juana.",
    solo_focus=True,
    quitar_neg=BORROSO,
)
add(
    8,
    "p3.2",
    "Leónidas, apoyado en su lanza",
    "Leónidas I, apoyado en su lanza, con una sonrisa breve y seca: «Y no estaría de más alguien que sepa sostener una línea sin moverse de ella. Aunque reconozco la ironía de que me pidan precisamente a mí para eso.»",
    ["leonidas_i"],
    "leonidas_i",
    LEO_ROPA
    + ", (leaning on a long spear:1.2), (brief dry smile:1.2), wry smile, talking, "
    + AMANECER
    + ", "
    + FONDO
    + ", upper body",
    CASCO_MAL + ", helmet on head, full face helmet",
    "832x1216",
    "media",
    [
        "Leónidas de su presentación (cap. 3): viejo, pelo y barba grises largos, cabeza descubierta.",
        "Apoyado en la lanza, media sonrisa seca. Sin cuernos.",
    ],
    "Lleva la cara de su presentación del capítulo 3 (p4.1 r2 s3198). Sin la palabra «spartan» ni el casco corintio (lección 8).",
)
add(
    9,
    "p3.3",
    "Catalina se apunta",
    "Catalina de Erauso, ya de pie, ajustándose el cinto sin haber sido invitada: «Los Lobos Solitarios vamos donde se nos da la gana, y a mí se me ha dado la gana de ver cómo es el borde del mundo. Cuéntenme dentro.»",
    ["catalina_de_erauso"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", standing, (adjusting her sword belt:1.3), hands on belt, smirk, talking, (blurry background:1.1), "
    + AMANECER
    + ", "
    + FONDO
    + ", cowboy shot",
    "",
    "832x1216",
    "facil",
    [
        "Catalina de siempre (su cara de referencia): pelo corto, cicatriz en la ceja, sombrero de ala ancha.",
        "Ajustándose el cinto, con media sonrisa.",
    ],
    "Lleva la cara de referencia de Catalina. Sola y con el fondo borroso, sin figuras (lección 11).",
    quitar_neg=BORROSO,
)

# =============================================================== PÁGINA 4
clave(
    10,
    "p4.1",
    cambiar=[
        (
            "crossing the outer edge of the ancient ring-shaped stone fortress",
            "walking away from a low stone parapet",
        ),
        (
            "other warriors standing at the fortress edge watching them leave",
            "(other warriors standing at the low stone parapet in the foreground watching them leave, seen from behind:1.1)",
        ),
    ],
    neg_mas="looking at viewer, facing viewer, " + CASCO_MAL,
    control=mapa("mapa_p4.1_depth.png"),
    nota_extra="CAMBIOS en el capítulo 4: sin la frase de la fortaleza (en una viñeta de gente hace dibujar paisaje), los que miran partir de espaldas en el parapeto de adelante, 'looking at viewer' y los cuernos al negativo, y mapa de composición (gen/mapas/mapa_p4.1.py: el parapeto abajo con cinco figuras a los lados y los cuatro de espaldas en el medio), con fuerza 0,4 hasta el 45 %.",
)
add(
    11,
    "p4.2",
    "La tierra cansada",
    "El paisaje cambia conforme avanzan: el desierto agrietado da paso a una tierra más pálida, casi sin color, como si algo le hubiera drenado el pigmento. Juana: «Nunca había visto una tierra tan cansada.»",
    ["alejandro_magno", "juana_de_arco", "leonidas_i", "catalina_de_erauso"],
    None,
    "(the cracked desert giving way to pale washed-out land:1.3), bleached earth, dead grass, cracks fading into pale dust, a few dead leafless trees, distant low hills, wind blowing dust, footprints in the dust, desolate, silent, (four tiny figures walking in a line:1.1), long shadows, from behind, far away, endless flat plain, "
    + DIA
    + ", overcast sky, very wide shot",
    "close-up, detailed face, looking at viewer, " + CASCO_MAL,
    "1216x832",
    "media",
    [
        "Paisaje: el desierto agrietado se vuelve una tierra pálida, sin color.",
        "Los cuatro, diminutos, caminando de espaldas.",
    ],
    "Viñeta de paisaje: los cuatro diminutos, sin bloques de identidad.",
    cabeza="2boys, 2girls, safe, scenery",
)
add(
    12,
    "p4.3",
    "Catalina, al frente",
    "Catalina, caminando al frente, escaneando el horizonte con la mirada entrenada de quien ha sobrevivido fingiendo ser otra persona toda su vida: «Yo he visto tierras cansadas. Ninguna se rendía tan completamente como esta.»",
    ["catalina_de_erauso"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", walking, (scanning the horizon:1.2), looking into the distance, alert, wary, talking, "
    + TIERRA
    + ", "
    + DIA
    + ", cowboy shot",
    "",
    "832x1216",
    "facil",
    [
        "Catalina caminando, mirando el horizonte con desconfianza.",
        "Tierra pálida y vacía.",
    ],
    "Lleva la cara de referencia de Catalina.",
)

# =============================================================== PÁGINA 5
add(
    13,
    "p5.1",
    "Alejandro rompe el silencio",
    "Alejandro, caminando junto a Juana, rompiendo el silencio: «Espartaco no se equivoca del todo, ¿sabe? Esas llanuras las reclamé en vida, en un imperio que ya no existe. Una parte de mí quiere volver a pisarlas como algo suyo.»",
    ["alejandro_magno", "juana_de_arco"],
    "alejandro_magno",
    ALE_ROPA
    + ", walking, side view, talking, looking ahead, thoughtful, (a short figure in white plate armor walking beside him, seen from behind:1.2), (blurry:1.0), "
    + TIERRA
    + ", "
    + DIA
    + ", horizontal composition, cowboy shot",
    "beard, curly hair, very long hair, ponytail",
    "1216x832",
    "media",
    [
        "Alejandro caminando de perfil, hablando.",
        "A su lado, Juana de espaldas (armadura blanca), sin cara.",
    ],
    "Lleva la cara de referencia de Alejandro. Juana va de espaldas para que no se le pegue su cara (lección 6), y el negativo de ficha de Alejandro no va, porque trae «1girl, female» y la borraría (lección 2).",
    solo_focus=True,
    sin_negativo_de_ficha=True,
    quitar_neg=BORROSO,
)
add(
    14,
    "p5.2",
    "Juana pregunta por la otra parte",
    "Juana, sin juzgarlo, solo observando: «¿Y la otra parte?» Alejandro: «La otra parte sabe que si no las sostenemos, los diecinueve que se quedaron atrás no tienen ni un solo palmo de tierra fuera de un círculo de tiza [...].»",
    ["juana_de_arco", "alejandro_magno"],
    "juana_de_arco",
    JUA_ROPA
    + ", walking, looking to the side at someone, attentive, calm, gentle, not judging, parted lips, "
    + TIERRA
    + ", "
    + DIA
    + ", upper body",
    CUBRIR,
    "832x1216",
    "facil",
    [
        "Juana de cerca, mirando de lado a Alejandro (fuera de cuadro), sin juzgar.",
    ],
    "Lleva la cara de referencia de Juana. Alejandro habla desde fuera del cuadro.",
)
add(
    15,
    "p5.3",
    "El Velo del Edén",
    "Ante ellos, al fin, aparece una cortina de energía vertical que recorre el horizonte de un extremo a otro, translúcida, ondulante, del color exacto de un cielo que no ha decidido todavía si es de día o de noche.",
    ["alejandro_magno", "juana_de_arco", "leonidas_i", "catalina_de_erauso"],
    None,
    "(a vertical curtain of translucent energy stretching across the whole horizon:1.4), rippling, wavy, shimmering, glowing, faint light reflected on the ground, dust drifting in the air, distant low hills on both sides, eerie, silent, vast, (four tiny figures standing before it, seen from behind:1.1), "
    + TIERRA
    + ", flat plain, dusky sky, "
    + DIA
    + ", very wide shot",
    "close-up, detailed face, looking at viewer, aurora, " + CASCO_MAL,
    "1216x832",
    "media",
    [
        "Una cortina de energía vertical y translúcida, de lado a lado del horizonte.",
        "Los cuatro, diminutos, de espaldas, delante.",
    ],
    "Viñeta de paisaje. «aurora» va al negativo: la cortina sale del suelo, no está en el cielo.",
    cabeza="2boys, 2girls, safe, scenery",
)

# =============================================================== PÁGINA 6
add(
    16,
    "p6.1",
    "El Olimpo Suspendido",
    "Los cuatro se detienen a una distancia prudente, mirando hacia arriba. Sobre la cortina de energía, muy alto, flota una masa de tierra imposible: columnas blancas, terrazas doradas, un brillo que no viene del sol.",
    ["alejandro_magno", "juana_de_arco", "leonidas_i", "catalina_de_erauso"],
    None,
    "(a floating island of rock high in the sky:1.3), (white greek columns and golden terraces on top of it:1.2), marble temples, long stairways carved into the rock, glowing from within, light spilling from its edges, clouds drifting around it, rocks hanging below it, (a translucent curtain of energy rising from the ground below it:1.1), (four tiny figures at the bottom looking up, seen from behind:1.1), from below, "
    + DIA
    + ", vertical composition",
    "close-up, detailed face, looking at viewer, " + CASCO_MAL,
    "768x1344",
    "media",
    [
        "Una isla de roca flotando muy alto, con columnas blancas y terrazas doradas.",
        "Abajo, la cortina de energía y los cuatro diminutos mirando hacia arriba.",
    ],
    "Viñeta de paisaje, vertical e imponente.",
    cabeza="2boys, 2girls, safe, scenery",
)
add(
    17,
    "p6.2",
    "Leónidas, en voz baja",
    "Leónidas, con una mano en la lanza, en voz baja: «Así que eso es lo que hay al otro lado de perder una guerra contra un dios que se cree rey.»",
    ["leonidas_i"],
    "leonidas_i",
    LEO_ROPA
    + ", hand on spear, (looking up:1.1), grim, quiet, speaking softly, "
    + VELO
    + ", "
    + DIA
    + ", upper body",
    CASCO_MAL + ", helmet on head, full face helmet",
    "832x1216",
    "facil",
    [
        "Leónidas de cerca, mirando hacia arriba, sombrío.",
        "Detrás, la luz de la cortina.",
    ],
    "Lleva la cara de su presentación del capítulo 3.",
)
add(
    18,
    "p6.3",
    "Un trono en el cielo",
    "Alejandro no aparta la vista de la isla flotante, con una expresión que mezcla desprecio y una fascinación incómoda. Piensa: «Un trono en el cielo. Nunca me molesté en construir uno tan alto. Debería haberlo hecho.»",
    ["alejandro_magno"],
    "alejandro_magno",
    ALE_ROPA
    + ", (looking up:1.2), (contempt:1.1), (fascinated:1.1), conflicted, narrowed eyes, light on face, closed mouth, "
    + DIA
    + ", from below, upper body",
    "",
    "832x1216",
    "media",
    [
        "Alejandro de cerca, mirando hacia arriba, entre desprecio y fascinación.",
        "La luz de arriba en la cara.",
    ],
    "Lleva la cara de referencia de Alejandro. Lo que dice es pensamiento: boca cerrada.",
)

# =============================================================== PÁGINA 7
add(
    19,
    "p7.1",
    "Leónidas encuentra el paso",
    "Leónidas encuentra el punto: una grieta antigua en la roca, justo donde el Velo toca el suelo, lo bastante estrecha para que solo quepa un cuerpo a la vez: «Aquí. Si alguien quiere cruzar desde el otro lado, tiene que pasar exactamente por aquí.»",
    ["leonidas_i"],
    "leonidas_i",
    LEO_ROPA_CUERPO
    + ", crouching, (pointing at a narrow crevice in the rock:1.3), narrow gap between two rocks, rocky ground, talking, "
    + VELO
    + ", "
    + DIA
    + ", cowboy shot",
    CASCO_MAL + ", helmet on head, full face helmet",
    "832x1216",
    "media",
    [
        "Leónidas agachado, señalando una grieta estrecha entre rocas.",
        "Detrás, la cortina de energía tocando el suelo.",
    ],
    "Lleva la cara de su presentación del capítulo 3.",
)
add(
    20,
    "p7.2",
    "Alto",
    "Catalina, agazapada un poco más adelante, levanta una mano cerrada, la señal de «alto». Susurra: «Movimiento. Al otro lado del Velo. No son Cambiantes. Se mueven distinto, como soldados de verdad, no como espejos de nadie.»",
    ["catalina_de_erauso"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", crouching, (raising a closed fist:1.3), hand signal, whispering, alert, looking ahead, rocky ground, "
    + VELO
    + ", "
    + DIA
    + ", cowboy shot",
    "",
    "832x1216",
    "facil",
    [
        "Catalina agazapada, con el puño cerrado en alto (la señal de alto).",
        "Mirando hacia adelante, alerta.",
    ],
    "Lleva la cara de referencia de Catalina.",
)
clave(
    21,
    "p7.3",
    cambiar=[
        (
            "cold disciplined march,",
            "cold disciplined march, rows behind rows, spear tips glinting, horsehair crests on some helmets, dust rising from their feet, ominous, vast,",
        )
    ],
    neg_mas=CASCO_MAL,
    nota_extra="CAMBIOS en el capítulo 4: más detalle de la marcha (con el negativo de los montajes, el negativo ocupaba más que la indicación); cuernos y vikingo al negativo (con 'bronze helmets', en el capítulo 3 salieron cascos de cuernos). La resolución de la clave (1344x768) se deja: es un panel ancho.",
)

# =============================================================== PÁGINA 8
add(
    22,
    "p8.1",
    "Cruzan el Velo",
    "El primer grupo de Olímpicos cruza el Velo sin ceremonia, como quien pisa un charco, y avanza directamente hacia los cuatro.",
    ["ejercito_divino"],
    None,
    "("
    + SOLDADOS
    + ":1.1), (stepping through a shimmering curtain of energy:1.3), ripples spreading where they pass, advancing toward viewer, marching, cold, disciplined, spear tips glinting, horsehair crests on some helmets, dust kicked up by their feet, rows behind rows, ominous, "
    + TIERRA
    + ", "
    + DIA
    + ", wide shot",
    "detailed face, close-up, looking at viewer, " + CASCO_MAL,
    "1216x832",
    "media",
    [
        "Soldados de bronce saliendo de la cortina de energía, que hace ondas donde la cruzan.",
        "Avanzan hacia el que mira; las caras, tapadas por el casco.",
    ],
    "Sin el nombre del bando (el modelo lo asocia a personajes de juegos): basta con 'bronze hoplite', como en la clave p7.3.",
    cabeza="multiple boys, safe",
)
add(
    23,
    "p8.2",
    "¿Retrocedemos?",
    "Juana, sin retroceder ni un paso, mirando a Alejandro: «¿Retrocedemos?» Alejandro: «No vinimos hasta aquí para que nos vean huir la primera vez que un dios manda una patrulla a mirarnos de cerca.»",
    ["juana_de_arco", "alejandro_magno"],
    "juana_de_arco",
    JUA_ROPA_CUERPO
    + ", standing firm, looking to the side at someone, asking, determined, talking, (blurry background:1.1), "
    + DIA
    + ", cowboy shot",
    CUBRIR,
    "832x1216",
    "facil",
    [
        "Juana firme, preguntándole a alguien de lado (Alejandro, fuera de cuadro).",
        "El fondo borroso, sin figuras.",
    ],
    "Lleva la cara de referencia de Juana. Alejandro contesta desde fuera del cuadro. Sola y con el fondo borroso, sin los soldados (lección 11).",
    quitar_neg=BORROSO,
)
add(
    24,
    "p8.3",
    "Leónidas clava la lanza",
    "Leónidas clava el regatón de su lanza en el suelo, exactamente en el centro de la grieta, con una determinación tranquila: «Entonces no hace falta que retrocedamos. Hace falta que alguien se quede clavado en un solo punto, y da la casualidad de que a mí se me da bastante bien.»",
    ["leonidas_i"],
    "leonidas_i",
    LEO_ROPA_CUERPO
    + ", (driving the butt of his spear into the ground:1.3), both hands on the spear, determined, calm, talking, (emphasis lines:1.2), narrow rocky pass, "
    + DIA
    + ", from below, cowboy shot",
    CASCO_MAL + ", helmet on head, full face helmet",
    "832x1216",
    "media",
    [
        "Leónidas clavando la lanza al suelo por el regatón (la punta hacia arriba).",
        "Calma decidida; líneas de énfasis.",
    ],
    "Lleva la cara de su presentación del capítulo 3. El ¡TAC! va al maquetar.",
)

# =============================================================== PÁGINA 9
add(
    25,
    "p9.1",
    "El Paso Caliente",
    "Una presión invisible se extiende desde el punto donde Leónidas clavó su lanza, comprimiendo el terreno detrás de él en un sendero de un único cuerpo de ancho, una ladera imposible que empuja hacia los costados a cualquiera que intente rodearlo.",
    ["leonidas_i"],
    "leonidas_i",
    LEO_ROPA_CUERPO
    + ", standing firm, spear planted in the ground, (invisible pressure wave spreading from the spear:1.2), (the ground warping into a narrow ridge path:1.2), steep slopes on both sides, shockwave, (distortion:1.1), ripples in the air, dust, imposing, "
    + DIA
    + ", from below, full body, vertical composition",
    CASCO_MAL + ", helmet on head, full face helmet",
    "768x1344",
    "dificil",
    [
        "Leónidas de pie, imponente, con la lanza clavada.",
        "El terreno deformado en un sendero estrecho entre laderas; ondas de presión en el aire.",
    ],
    "Lleva la cara de su presentación del capítulo 3. La presión no se ve: se sugiere con el terreno doblado y ondas. El BRUUUM va al maquetar.",
)
add(
    26,
    "p9.2",
    "En fila, uno a uno",
    "Los Olímpicos que intentan flanquear se encuentran obligados a formarse en fila frente a él, uno a uno. El oficial: «¿Qué clase de brujería es esta?» Leónidas: «No es brujería. Es un desfiladero. Ustedes solo tienen la mala suerte de que decidí que este es el mío.»",
    ["leonidas_i", "ejercito_divino"],
    None,
    "(an old warrior with long grey hair in a bronze cuirass and a crimson exomis seen from behind in the foreground:1.2), holding a long spear planted in the ground, ("
    + SOLDADOS
    + ":1.1), (forced into a single file:1.3), one behind another, on a narrow path between steep rocky slopes, confused, "
    + DIA
    + ", from behind",
    "detailed face, looking at viewer, " + CASCO_MAL,
    "832x1216",
    "dificil",
    [
        "Leónidas de espaldas, adelante, con la lanza clavada.",
        "Los soldados de bronce en fila india por un sendero estrecho entre laderas.",
    ],
    "Leónidas de espaldas: no lleva bloque ni cara. Mapa de composición (gen/mapas/mapa_p9.2.py: él de espaldas abajo a la derecha y la fila india entre dos laderas), con fuerza 0,4 hasta el 45 %: una fila la IA la abre en abanico si no se le pone.",
    cabeza="multiple boys, safe",
    control=mapa("mapa_p9.2_depth.png"),
)
add(
    27,
    "p9.3",
    "El Grito de Esparta",
    "El primer Olímpico cruza el primer paso del sendero, y el Grito de Esparta sale de la garganta de Leónidas con una fuerza que hace vacilar la formación entera por un instante completo.",
    ["leonidas_i", "ejercito_divino"],
    "leonidas_i",
    LEO_ROPA_CUERPO
    + ", (screaming:1.3), war cry, wide open mouth, shouting, veins, (emphasis lines:1.2), (a bronze hoplite soldier in front of him flinching back:1.1), helmet covering his face, narrow rocky pass, "
    + DIA
    + ", upper body",
    CASCO_MAL + ", helmet on head, full face helmet, calm, closed mouth",
    "832x1216",
    "media",
    [
        "Leónidas gritando con toda la fuerza, la boca abierta.",
        "Delante, un soldado de bronce que retrocede.",
    ],
    "Lleva la cara de su presentación del capítulo 3; el soldado lleva el casco cerrado, así que no hay otra cara que se copie. Del bloque de ficha queda «calm, serene», que choca con el grito: van al negativo «calm» y «closed mouth», y el grito con peso. El ¡HAAAAAH! va al maquetar.",
    quitar_bloque=("calm", "serene"),
)

# =============================================================== PÁGINA 10
add(
    28,
    "p10.1",
    "Catalina entre los flancos",
    "Catalina se mueve entre los flancos de la formación, sin dudar nunca sobre a quién golpear. Piensa: «Estos sí dudan. Estos sí sangran de verdad. Eso, al menos, hace las cosas más honestas.»",
    ["catalina_de_erauso", "ejercito_divino"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", (lunging with a rapier:1.3), thrusting, fighting, (speed lines:1.1), between "
    + SOLDADOS
    + ", dust, closed mouth, "
    + DIA
    + ", dynamic angle, cowboy shot",
    "",
    "832x1216",
    "media",
    [
        "Catalina lanzándose con el estoque entre soldados de bronce.",
        "Líneas de velocidad; los soldados con el casco cerrado.",
    ],
    "Lleva la cara de referencia de Catalina; los soldados, con el casco cerrado, no tienen cara que se copie. Lo que dice es pensamiento: boca cerrada. El ZASS va al maquetar.",
    solo_focus=True,
)
add(
    29,
    "p10.2",
    "El golpe por la espalda",
    "Un Olímpico intenta alcanzar a Catalina por la espalda mientras ella está distraída rematando a otro: el golpe que la mataría, de no ser interceptado.",
    ["catalina_de_erauso", "ejercito_divino"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", (stabbing a bronze soldier in front of her with a rapier:1.2), focused, (a bronze hoplite soldier raising a spear behind her back:1.3), danger from behind, (speed lines:1.1), helmets covering their faces, dust, "
    + DIA
    + ", cowboy shot",
    "",
    "832x1216",
    "dificil",
    [
        "Catalina rematando a un soldado de bronce delante de ella.",
        "Detrás, otro soldado alzando la lanza contra su espalda; ella no lo ve.",
    ],
    "Lleva la cara de referencia de Catalina. El FSHHH va al maquetar.",
    solo_focus=True,
)
clave(
    30,
    "p10.3",
    ref="juana_de_arco",
    neg_mas=CASCO_MAL,
    nota_extra="CAMBIO en el capítulo 4: lleva la cara de referencia de Juana (IP-Adapter, 0,4), para que sea la misma de las demás viñetas; Catalina va de espaldas y el soldado con el casco cerrado, así que no hay otra cara que se copie. Cuernos al negativo.",
)

# =============================================================== PÁGINA 11
add(
    31,
    "p11.1",
    "No le pedí que hiciera eso",
    "Catalina, girándose justo a tiempo para ver a Juana sosteniéndose el brazo herido, sin una sola gota de arrepentimiento en la cara. Catalina: «No le pedí que hiciera eso.» Juana: «No lo hice porque me lo pidiera.»",
    ["catalina_de_erauso", "juana_de_arco"],
    "juana_de_arco",
    JUA_ROPA
    + ", (holding her wounded arm:1.3), bleeding arm, blood on gauntlet, calm, no regret, steady gaze, looking at another, talking, (a slender figure in a wide-brimmed hat and a short cape seen from behind in the foreground:1.2), over-the-shoulder shot, narrow rocky pass, "
    + DIA
    + ", horizontal composition, cowboy shot",
    CUBRIR,
    "1216x832",
    "media",
    [
        "Juana sosteniéndose el brazo herido, tranquila, sin arrepentimiento.",
        "Adelante, de espaldas, Catalina (sombrero de ala ancha).",
    ],
    "Lleva la cara de referencia de Juana; Catalina va de espaldas, por encima del hombro, para que no se le pegue la cara de Juana (lección 6). Las dos hablan: los globos apuntan a cada una.",
    solo_focus=True,
)
add(
    32,
    "p11.2",
    "Se repliegan",
    "Con el flanco protegido por Leónidas y el centro sostenido por Catalina y Juana, los Olímpicos restantes, sin forma de avanzar sin cruzar uno a uno bajo el Grito de Esparta, empiezan a replegarse hacia el Velo.",
    ["leonidas_i", "catalina_de_erauso", "juana_de_arco", "ejercito_divino"],
    None,
    "(three warriors holding the line in the foreground, seen from behind:1.2), an old warrior with long grey hair and a long spear in the center, a slender figure in a wide-brimmed hat on the left, a short young woman in white plate armor on the right, ("
    + SOLDADOS
    + " retreating:1.2), backs turned, walking away toward a translucent shimmering curtain of energy in the distance, scattered, "
    + TIERRA
    + ", "
    + DIA
    + ", wide shot",
    "detailed face, looking at viewer, " + CASCO_MAL,
    "1216x832",
    "dificil",
    [
        "Adelante, de espaldas, los tres sosteniendo la línea.",
        "Al fondo, los soldados de bronce retirándose hacia la cortina.",
    ],
    "Los tres de espaldas: sin bloques ni caras. Mapa de composición (gen/mapas/mapa_p11.2.py: los tres adelante y los soldados sueltos más lejos), con fuerza 0,4 hasta el 45 %.",
    cabeza="multiple boys, multiple girls, safe, from behind",
    control=mapa("mapa_p11.2_depth.png"),
)
add(
    33,
    "p11.3",
    "Solo una patrulla",
    "El oficial olímpico, antes de retirarse del todo, se detiene un instante a mirar a los cuatro: «Esto era solo una patrulla de reconocimiento. Lo que manden después no se parecerá en nada a esto.»",
    ["ejercito_divino"],
    None,
    "(bronze-armored greek officer:1.2), crested bronze helmet with a horsehair plume, cheek guards, stern eyes visible under the helmet, bronze cuirass, scratches on the armor, battle-worn red cloak, holding a long spear, (looking back over his shoulder:1.2), glaring, warning, talking, (translucent shimmering curtain of energy behind him:1.2), soldiers walking into the curtain in the distance, dust in the air, "
    + DIA
    + ", cowboy shot",
    NEG_HOMBRE + ", " + CASCO_MAL + ", smile",
    "832x1216",
    "media",
    [
        "Un oficial de bronce con cresta de crin, mirando hacia atrás por encima del hombro.",
        "Detrás, la cortina de energía.",
    ],
    "El oficial no tiene ficha: se describe con su casco con cresta y su capa. Se le ven los ojos bajo el casco, para que la advertencia se lea.",
    cabeza="1boy, safe, solo, male focus",
)

# =============================================================== PÁGINA 12
add(
    34,
    "p12.1",
    "El Velo se cierra",
    "El oficial cruza de vuelta el Velo, y la cortina de energía se cierra tras él como si nunca hubiera sido tocada.",
    ["ejercito_divino"],
    None,
    "from behind, (a bronze-armored officer with a plumed crest helmet and a red cloak walking into a translucent curtain of energy:1.3), half of his body already through, (ripples closing behind him:1.2), shimmering, the curtain glowing brighter where he passes, footprints in the dust leading into it, the other soldiers already gone, silent, "
    + TIERRA
    + ", "
    + DIA
    + ", wide shot",
    NEG_HOMBRE + ", " + CASCO_MAL + ", looking at viewer",
    "832x1216",
    "media",
    [
        "El oficial de espaldas, metiéndose en la cortina de energía, medio cuerpo ya adentro.",
        "Ondas que se cierran detrás de él.",
    ],
    "Viñeta muda.",
    cabeza="1boy, safe, solo",
)
add(
    35,
    "p12.2",
    "Solo el peaje",
    "Leónidas, todavía clavado en su punto, deja escapar el aire que llevaba conteniendo. Cuando por fin da un paso, la pierna con la que sostuvo el sendero cede un instante: «Nada grave. Solo el peaje.»",
    ["leonidas_i"],
    "leonidas_i",
    LEO_ROPA_CUERPO
    + ", exhausted, exhaling, sweat, (leaning heavily on his spear:1.2), (one knee buckling:1.2), wince, tired smile, talking, narrow rocky pass, dust, "
    + DIA
    + ", cowboy shot",
    CASCO_MAL + ", helmet on head, full face helmet",
    "832x1216",
    "media",
    [
        "Leónidas cansado, sudando, apoyado con todo el peso en la lanza.",
        "Una rodilla que cede; media sonrisa cansada.",
    ],
    "Lleva la cara de su presentación del capítulo 3. La dirección lo pide de cerca; va de medio cuerpo para que se vea la rodilla que cede.",
    quitar_bloque=("calm", "serene"),
)
add(
    36,
    "p12.3",
    "Alejandro camina hacia el punto",
    "Alejandro, que apenas ha tenido que dar un golpe él mismo, ocupado todo el combate leyendo el terreno y gritando posiciones, camina hacia el punto exacto donde comenzó el sendero de Leónidas.",
    ["alejandro_magno"],
    "alejandro_magno",
    ALE_ROPA
    + ", walking, looking down at the ground, thoughtful, (broken spears and dented bronze shields on the ground:1.1), dust settling, narrow rocky pass, "
    + DIA
    + ", cowboy shot",
    "",
    "832x1216",
    "facil",
    [
        "Alejandro caminando, mirando el suelo, pensativo.",
        "Lanzas rotas y escudos de bronce abollados en el suelo.",
    ],
    "Lleva la cara de referencia de Alejandro. Viñeta muda.",
)

# =============================================================== PÁGINA 13
add(
    37,
    "p13.1",
    "El mojón",
    "Alejandro clava, en ese mismo lugar, un mojón improvisado: una lanza olímpica capturada, hundida en la tierra hasta la mitad, con su propio anillo de sello presionado contra la madera: «Esto no es una bandera para mí. Es un punto que no va a olvidar dónde estamos, aunque todos nosotros muramos aquí mañana.»",
    ["alejandro_magno"],
    "alejandro_magno",
    ALE_ROPA
    + ", kneeling, (pressing his signet ring against the wooden shaft of a spear:1.3), (a bronze-tipped spear planted upright in the earth:1.2), solemn, talking, narrow rocky pass, "
    + DIA
    + ", cowboy shot",
    "",
    "832x1216",
    "media",
    [
        "Alejandro arrodillado junto a una lanza clavada en la tierra.",
        "Aprieta su anillo de sello contra la madera.",
    ],
    "Lleva la cara de referencia de Alejandro.",
)
add(
    38,
    "p13.2",
    "Piedra de Alejandría",
    "Un brillo tenue recorre el mojón, casi imperceptible, y se asienta ahí como si echara raíces.",
    [],
    None,
    "close-up, (a wooden spear shaft planted upright in the ground:1.3), (a faint glow running down the wood into the earth like roots:1.3), (a royal seal pressed into the wood:1.1), glowing lines spreading through cracks in the dry earth, small pebbles, dust, dry grass, the light softly pulsing, fine detailed wood grain, still, quiet, "
    + DIA
    + ", vertical composition",
    "1boy, 1girl, hands, person, face, " + CASCO_MAL,
    "832x1216",
    "media",
    [
        "De cerca: la lanza clavada y un brillo que baja por la madera hasta la tierra, como raíces.",
        "La marca del sello en la madera.",
    ],
    "Detalle sin personajes.",
    cabeza="no humans, safe",
)
add(
    39,
    "p13.3",
    "Primer frente",
    "Los cuatro, de pie junto al mojón, mirando hacia el Velo del Edén, respirando el aire de una tierra que, por primera vez, la coalición puede llamar suya. Catalina: «Primer frente. Ya no se puede decir que solo sabemos escondernos detrás de un círculo de tiza.»",
    ["alejandro_magno", "juana_de_arco", "leonidas_i", "catalina_de_erauso"],
    None,
    "from behind, (four figures standing beside a spear planted in the ground:1.2), looking at a translucent shimmering curtain of energy stretching across the horizon, a man with wavy light brown hair and a purple cloak, a short young woman in white plate armor, an old man with long grey hair and a long spear, a slender figure in a wide-brimmed hat, "
    + TIERRA
    + ", "
    + DIA
    + ", wide shot",
    "looking at viewer, facing viewer, " + CASCO_MAL,
    "1216x832",
    "media",
    [
        "Los cuatro de espaldas, de pie junto a la lanza clavada.",
        "Mirando la cortina de energía en el horizonte.",
    ],
    "Los cuatro de espaldas: sin bloques ni caras, cada uno con sus rasgos de espaldas. Mapa de composición (gen/mapas/mapa_p13.3.py: los cuatro de espaldas y el mojón a la derecha), con fuerza 0,4 hasta el 45 %.",
    cabeza="2boys, 2girls, safe",
    control=mapa("mapa_p13.3_depth.png"),
)

# =============================================================== PÁGINA 14
clave(
    40,
    "p14.1",
    ref="zeus",
    cambiar=[
        (
            "a kneeling bronze-armored officer reporting before him",
            "a kneeling bronze-armored officer seen from behind reporting before him, helmet covering his face",
        )
    ],
    nota_extra="CAMBIO en el capítulo 4: lleva la cara de Zeus escogida en p14.2 (tanda b), y el oficial va de espaldas y con el casco puesto, para que no se le pegue la cara de Zeus.",
)
add(
    41,
    "p14.2",
    "La decisión de Zeus",
    "El rostro de Zeus no muestra furia: muestra algo más frío, la decisión tranquila de alguien que acaba de terminar de decidir algo: «Loki quiso probarlos con espejos y mentiras, y fracasó. Yo no necesito espejos.»",
    ["zeus_general"],
    "zeus",
    ZEUS_ROPA
    + ", (cold calm expression:1.2), expressionless, decided, looking down, sitting on a throne, white greek columns in the background, light rays, talking, upper body",
    "angry, shouting, furious",
    "832x1216",
    "media",
    [
        "Zeus de cerca: anciano de barba y melena blancas, ojos de luz blanca sin pupila, piel de mármol con vetas.",
        "Frío, tranquilo, decidido; sin furia.",
    ],
    "Presentación de Zeus: es su cara para p14.1 y p14.3 (tanda b); la escogida pasa a refs_cap4.json. El bloque es el de su ficha validada (piel blanca de mármol, túnica blanca, 'giant' en el negativo).",
    ref="",  # presentación: todavía no tiene cara de referencia
)
clave(
    42,
    "p14.3",
    ref="zeus",
    nota_extra="CAMBIO en el capítulo 4: lleva la cara de Zeus escogida en p14.2 (tanda b).",
)

# ------------------------------------------------------------------ comprobaciones y salida
ids = [v["id"] for v in V]
esperados = list(DIR.keys())
assert ids == esperados, (set(esperados) - set(ids), set(ids) - set(esperados))
assert len(V) == 42
for v in V:
    assert "?" not in v["prompt"], v["id"]

json.dump(
    V,
    open(os.path.join(AQUI, "vinetas_cap4.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)

ARTE = os.path.join(AQUI, "arte")
trabajos = []
for v in V:
    w, h = (int(x) for x in v["resolucion"].split("x"))
    t = {
        "id": "c04_" + v["id"],
        "prompt": v["prompt"],
        "negative": v["negativo"],
        "width": w,
        "height": h,
        "seeds": [v["semilla"], v["semilla"] + 1, v["semilla"] + 2],
        "out_dir": os.path.join(ARTE, "c04_" + v["id"]),
        "nota": v["titulo_es"] + ". " + v["nota_es"],
    }
    if v["ref"] and v["ref"] in REF:
        ruta, recorte = REF[v["ref"]]
        t.update(
            ref_image=ruta, ref_crop=recorte, ref_gray=True, ref_scale=0.4, ref_weights="plus-face"
        )
    if v["control"]:
        t.update(
            control_image=v["control"]["mapa"],
            control_scale=v["control"]["escala"],
            control_end=v["control"]["hasta"],
        )
    t["_ref"] = v["ref"]
    trabajos.append(t)

# Tanda b: las que llevan la cara de Zeus, que se presenta en este capítulo (p14.2).
b_ids = {"c04_" + v["id"] for v in V if v["ref"] in DE_ESTE_CAPITULO}
a = [t for t in trabajos if t["id"] not in b_ids]
b = [t for t in trabajos if t["id"] in b_ids]
# La tanda a empieza por la presentación que necesita la b.
PRIMERO = ["c04_p14.2"]
a.sort(
    key=lambda t: (
        PRIMERO.index(t["id"]) if t["id"] in PRIMERO else len(PRIMERO),
        ids.index(t["id"][4:]),
    )
)
listas = [t for t in b if t["_ref"] in REF]
faltan = sorted({t["_ref"] for t in b if t["_ref"] not in REF})
for t in trabajos:
    t.pop("_ref")
json.dump(
    a,
    open(os.path.join(AQUI, "gen", "trabajos_cap4_a.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)
if listas:
    json.dump(
        listas,
        open(os.path.join(AQUI, "gen", "trabajos_cap4_b.json"), "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=1,
    )
print(
    f"{len(V)} viñetas · tanda a: {len(a)} ({3 * len(a)} candidatas) · tanda b: {len(listas)} de {len(b)} listas"
    + (f" (faltan las caras de: {', '.join(faltan)})" if faltan else "")
)
