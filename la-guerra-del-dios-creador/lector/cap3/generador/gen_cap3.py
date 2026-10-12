"""Arma las indicaciones de las 39 viñetas del capítulo 3, «El Rey que No Pidió Corona».

QUÉ HACE
  Escribe vinetas_cap3.json, con el mismo formato que vinetas-clave.json, y gen/trabajos_cap3_a.json
  (y, cuando estén escogidas las caras que necesita, gen/trabajos_cap3_b.json), que es lo que dibuja el
  generador del capítulo 1 (cap1-piloto/generador/generador.py).

DE DÓNDE SALE CADA COSA
  - Qué pasa en cada viñeta y qué dicen: el guion, capitulos/arco-01-.../capitulo-03-el-rey-que-no-pidio-corona.md.
  - Plano, foco, efecto y onomatopeya: lector/datos/direccion.json, capítulo «3».
  - Cara, pelo y ropa de cada personaje: biblia-visual/animagine/personajes.json (el bloque de
    identidad es el prompt_retrato hasta la primera etiqueta de ropa, como en los capítulos 1 y 2).
  - Las 12 viñetas clave del capítulo: biblia-visual/animagine/vinetas-clave.json, con su prompt tal
    cual, salvo los cambios anotados en cada una (por lo aprendido en el capítulo 2).

LAS DOS TANDAS
  Aparecen por primera vez quince de los veinte, cada uno con su viñeta de presentación. No se les
  hace retrato aparte: la presentación escogida es su cara. Cinco vuelven a salir más adelante en este
  mismo capítulo (Gengis Kan, Espartaco, Vlad III, Ricardo I y Simo Häyhä): esas viñetas van en la
  tanda b, con la cara de su presentación como referencia (IP-Adapter), para que sea la misma persona.
  La tanda a empieza por esas cinco presentaciones, para poder armar la b cuanto antes.
  Las caras escogidas se anotan en refs_cap3.json ({"gengis_kan": {"ruta": ..., "recorte": [...]}}).

LO APRENDIDO EN LOS CAPÍTULOS 1 Y 2 QUE SE APLICA AQUÍ (ver la bitácora del frente)
  1. «facing viewer» en una imagen de grupo se les pega a todos: en los grupos, «looking at another»
     y «looking at viewer» en el negativo.
  2. El negativo de hombre trae «1girl, female»: si en la viñeta hay una mujer, ese negativo la borra.
  3. «solo focus» es «un protagonista con gente alrededor»: solo donde de verdad hay gente alrededor.
  4. La frase «ancient ring-shaped stone fortress» en una viñeta de gente hace que la IA dibuje
     paisaje: en las de gente va «stone walls in the background» (capítulo 2, p8.1, p11.1, p12.2).
  5. Las viñetas de grupo no salen sin mapa de composición: p1.1, p12.1 y p14.1 llevan el suyo desde
     el principio (gen/mapas/), con fuerza 0,4 hasta el 45 % (con más, de cerca, salían «momias»).
  6. Con cara de referencia, la gente de alrededor va borrosa y sin rasgos («faceless background
     figures, blurry background»); si no, todos salen con la cara del personaje (capítulo 2, p7.1).
     En esas viñetas se quitan «blurry» y «out of focus» del negativo común.
  7. «multiple views» se queda siempre en el negativo: sin él, la imagen sale partida en recuadros.
  8. Este capítulo pasa DE DÍA (el guion lo dice en p1.1); termina al atardecer (p14.1).

Uso:  python3 gen_cap3.py
"""

import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = "/home/user/motor-glosas-hus/la-guerra-del-dios-creador"
S = os.path.dirname(AQUI)
S1 = os.path.join(S, "cap1")
S2 = os.path.join(S, "cap2")

P = json.load(open(f"{BASE}/biblia-visual/animagine/personajes.json", encoding="utf-8"))
CLAVE = {
    x["id"]: x
    for x in json.load(open(f"{BASE}/biblia-visual/animagine/vinetas-clave.json", encoding="utf-8"))
    if x["ch"] == 3
}
DIR = json.load(open(f"{BASE}/lector/datos/direccion.json", encoding="utf-8"))["3"]
SUF = P["sufijo_manga_bn"]
NEG_COMUN = P["negativo_comun"]
FICHA = {x["id"]: x for x in P["personajes"]}
COLOR = "color, colorful, partially colored, spot color"
STARS = "stars, starry sky"
CUBRIR = "cleavage, revealing clothes, large breasts, bikini armor, midriff"
ARQUI_CORTA = "gothic architecture, cathedral, spires, dome, statue"
BORROSO = ("blurry", "out of focus")  # se quitan del negativo donde el fondo va borroso a propósito

# La primera etiqueta de ropa de cada ficha: el bloque de identidad llega hasta ahí.
ROPA_INICIO = {
    "archivista_nerea": "heavily patched civilian robes",
    "tobias": "simple civilian clothes",
    "alejandro_magno": "(white armor:1.2)",
    "miyamoto_musashi": "worn indigo kimono",
    "catalina_de_erauso": "(dark doublet:1.2)",
    "gengis_kan": "mongolian clothes",
    "espartaco": "ragged tunic",
    "vlad_iii": "black kaftan with gold embroidery",
    "yi_sunsin": "lacquered plate armor over blue robe",
    "anibal_barca": "bronze scale armor",
    "khalid_ibn_al_walid": "light chainmail under long campaign robe",
    "ricardo_i": "chainmail",
    "simo_hayha": "white winter camouflage suit",
}

# Cara de referencia (IP-Adapter): las de los capítulos 1 y 2, mismas rutas y recortes.
REF = {
    "alejandro_magno": (f"{BASE}/lector/assets/art/alejandro_portrait.webp", [160, 70, 460, 370]),
    "juana_de_arco": (f"{BASE}/lector/assets/art/juana_portrait.webp", [155, 15, 455, 315]),
    "miyamoto_musashi": (f"{BASE}/lector/assets/art/musashi_portrait.webp", [200, 45, 400, 245]),
    "archivista_nerea": (
        f"{S1}/arte/personajes/archivista_nerea/hoja_archivista_nerea_s4103.png",
        [250, 100, 770, 620],
    ),
    "tobias": (f"{S1}/arte/personajes/tobias/hoja_tobias_s4204.png", [180, 160, 700, 680]),
}
_c = json.load(open(os.path.join(S2, "catalina_ref.json"), encoding="utf-8"))
REF["catalina_de_erauso"] = (_c["ruta"], _c["recorte"])
# Las de este capítulo: se llenan al escoger cada presentación (refs_cap3.json).
REFS3 = os.path.join(AQUI, "refs_cap3.json")
if os.path.exists(REFS3):
    for pid, r in json.load(open(REFS3, encoding="utf-8")).items():
        REF[pid] = (r["ruta"], r["recorte"])
DE_ESTE_CAPITULO = ("gengis_kan", "espartaco", "vlad_iii", "ricardo_i", "simo_hayha")

# Ropa de cada uno (de su ficha), para las viñetas donde va su bloque de identidad
ALE_ROPA = "(white armor:1.2), linothorax, gold trim, (purple cloak:1.1), faded cloak, dirty cloak"
MUS_ROPA = "worn indigo kimono, patched clothes, dark hakama"
NER_ROPA = "heavily patched civilian robes"
CAT_ROPA_CERCA = (
    "17th century spanish soldier, (dark doublet:1.2), (wide-brimmed hat:1.2), short cape"
)
CAT_ROPA = "17th century spanish soldier, (dark doublet:1.2), breeches, tall boots, (wide-brimmed hat:1.2), short cape"
GEN_ROPA = "mongolian clothes, leather and felt deel, fur hat"
ESP_ROPA = "ragged tunic, torn clothes, gladiator manica on one arm"
VLAD_ROPA = "black kaftan with gold embroidery, fur-trimmed cloak, jeweled cap with feather"
YI_ROPA = "lacquered plate armor over blue robe, pauldrons"
ANI_ROPA = "bronze scale armor, short dark red cloak"
KHA_ROPA = "light chainmail under long campaign robe, turban wrapped over conical helmet"
RIC_ROPA = "chainmail, white surcoat with red cross, torn surcoat, red cape"
SIMO_ROPA = "white winter camouflage suit, hood up"

# Rasgos mínimos para cuando alguien sale en la viñeta de otro (sin su cara de referencia)
MIN = {
    "alejandro_magno": "a man with shoulder-length wavy light brown hair in white armor and a purple cloak",
    "juana_de_arco": "a short young woman with very short black hair in white plate armor",
    "miyamoto_musashi": "a tall man in a dark kimono with two swords",
    "catalina_de_erauso": "a slender woman in a wide-brimmed hat and dark doublet",
    "archivista_nerea": "an old woman with grey hair in a bun and patched robes",
    "tobias": "a thin young man with messy brown hair in a plain tunic",
    "espartaco": "a burly man with short dark brown hair and a short beard in a ragged tunic, shackle scars on his wrists",
    "gengis_kan": "a stocky mongol man in a fur hat with a long thin mustache",
}

DIA = "day, daylight, campfire smoke"
FONDO = "stone walls in the background"
FONDO_GENTE = "(faceless background figures:1.2), (blurry background:1.1), depth of field"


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
            "orden": 3000 + n,
            "ch": 3,
            "id": pid,
            "titulo_es": titulo,
            "que_muestra_es": muestra,
            "personajes": personajes,
            "prompt": prompt,
            "negativo": negativo(foco, neg_propio, sin_negativo_de_ficha, quitar_neg),
            "resolucion": res,
            "semilla": 3100 + 10 * n + 1,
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
    r = res or k["resolucion"]
    nota = k["nota_es"] + (" " + nota_extra if nota_extra else "")
    if res and res != k["resolucion"]:
        nota += f" RESOLUCIÓN: la clave pedía {k['resolucion']}; aquí va {res} para que quepa en su marco."
    d = DIR[pid]
    V.append(
        {
            "orden": 3000 + n,
            "ch": 3,
            "id": pid,
            "titulo_es": k["titulo_es"],
            "que_muestra_es": k["que_muestra_es"],
            "personajes": k["personajes"],
            "prompt": k["prompt"],
            "negativo": k["negativo"],
            "resolucion": r,
            "semilla": 3100 + 10 * n + 1,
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
    cambiar=[
        (
            "inside ancient ring-shaped stone fortress, cracked desert, ",
            "low stone walls in the background, sandy ground, ",
        )
    ],
    neg_mas=ARQUI_CORTA + ", looking at viewer",
    control=mapa("mapa_p1.1_depth.png"),
    nota_extra="CAMBIOS en el capítulo 3: sin la frase de la fortaleza (en el capítulo 2 hacía que la IA dibujara paisaje en vez de gente); 'looking at viewer' y la arquitectura inventada al negativo; y mapa de composición (gen/mapas/mapa_p1.1.py: la fogata en el centro y el círculo irregular, con Gengis de pie y Tobías agachado junto al fuego), con fuerza 0,4 hasta el 45 %.",
)
add(
    2,
    "p1.2",
    "Gengis Kan, de pie",
    "Un hombre de rasgos mongoles, con la mirada de quien ya está calculando la disposición de todos los presentes como si fueran piezas de un tablero, permanece de pie en vez de sentarse: «Veinte guerreros de veinte épocas distintas, sin un solo ejército propio todavía. Interesante manera de empezar una guerra.»",
    ["gengis_kan"],
    "gengis_kan",
    GEN_ROPA
    + ", standing, hands behind back, (calculating gaze:1.2), (looking down at the seated people around him:1.1), narrowed eyes, parted lips, talking, "
    + FONDO_GENTE
    + ", seated figures around a campfire, "
    + DIA
    + ", "
    + FONDO
    + ", from below, cowboy shot",
    "smile, horse, bow \\(weapon\\), sword",
    "768x1344",
    "media",
    [
        "Hombre mongol maduro: bigote largo y fino, barba rala gris, trenzas a los lados, gorro de piel.",
        "De pie, mirando hacia abajo a los que están sentados, calculando.",
        "La gente de alrededor, borrosa y sin rasgos.",
    ],
    "Presentación de Gengis Kan (cartela «Gengis Kan.» al maquetar). Es su cara para el resto del capítulo: la escogida pasa a refs_cap3.json y se usa en p2.2. Lleva 'solo focus' porque hay gente alrededor; el fondo va borroso, así que se quitan 'blurry' y 'out of focus' del negativo común.",
    solo_focus=True,
    quitar_neg=BORROSO,
    ref="",  # presentación: todavía no tiene cara de referencia
)

# =============================================================== PÁGINA 2
add(
    3,
    "p2.1",
    "Espartaco desconfía",
    "Un hombre fornido, con cicatrices de grilletes viejos en las muñecas, lo mira con desconfianza inmediata: «Interesante manera de decir "
    '"sin nadie al mando todavía". No me gusta cómo sonó eso.»',
    ["espartaco"],
    "espartaco",
    ESP_ROPA
    + ", (crossed arms:1.1), (shackle scars on wrists:1.2), (distrustful:1.2), suspicious, glaring, narrowed eyes, looking to the side, parted lips, "
    + DIA
    + ", "
    + FONDO
    + ", dark background, upper body",
    "roman armor, helmet, weapon",
    "832x1216",
    "media",
    [
        "Hombre musculoso, cicatrices por todo el cuerpo, pelo corto castaño oscuro y barba corta.",
        "Las cicatrices de grilletes en las muñecas, a la vista (brazos cruzados).",
        "Desconfianza: mira de lado, con los ojos entrecerrados.",
    ],
    "Presentación de Espartaco (cartela «Espartaco.» al maquetar). Es su cara para p5.2 y p6.2. Mira de lado, hacia Gengis, que queda fuera de cuadro.",
    ref="",  # presentación: todavía no tiene cara de referencia
)
add(
    4,
    "p2.2",
    "Gengis se encoge de hombros",
    "Gengis Kan, sin ofenderse, se encoge de hombros: «No dije que quisiera mandar yo. Dije que alguien lo hará, quiéranlo o no, en cuanto empiece el caos de verdad.»",
    ["gengis_kan", "espartaco"],
    "gengis_kan",
    GEN_ROPA
    + ", (shrugging:1.3), palms up, calm, unbothered, slight smile, looking to the side, talking, "
    + FONDO_GENTE
    + ", "
    + DIA
    + ", "
    + FONDO
    + ", upper body",
    "angry, horse, bow \\(weapon\\), sword",
    "832x1216",
    "facil",
    [
        "La misma cara de p1.2 (su referencia).",
        "Se encoge de hombros, tranquilo, sin ofenderse.",
        "El fondo, borroso.",
    ],
    "Tanda b: lleva la cara de Gengis escogida en p1.2. Espartaco queda fuera de cuadro (le habla a él). Del negativo de ficha se quita 'smile' para la media sonrisa de quien no se ofende ('grin' sigue fuera).",
    solo_focus=True,
    quitar_neg=BORROSO + ("smile",),
)
add(
    5,
    "p2.3",
    "Nerea interviene",
    "Nerea, sentada un poco apartada del círculo, interviene antes de que la tensión escale: «Antes de que decidan quién manda, deberían saber contra quién van a pelear.»",
    ["archivista_nerea"],
    "archivista_nerea",
    NER_ROPA
    + ", sitting on a rock, (a little apart from the group:1.1), raising one hand, talking, worried, serious, "
    + FONDO_GENTE
    + ", a group sitting around a campfire in the distance, "
    + DIA
    + ", "
    + FONDO
    + ", horizontal composition, cowboy shot",
    "book, holding book, young",
    "1216x832",
    "media",
    [
        "La misma Nerea de siempre: anciana, moño gris, ropa remendada. Sin libro.",
        "Sentada aparte, con una mano levantada, hablando.",
        "El grupo, al fondo y borroso.",
    ],
    "Lleva la cara de referencia de Nerea. Su libro se deshizo en el capítulo 1 (p10.2): 'book' va en el negativo.",
    solo_focus=True,
    quitar_neg=BORROSO,
)

# =============================================================== PÁGINA 3
add(
    6,
    "p3.1",
    "El diagrama en la arena",
    "Nerea dibuja en la arena, con un palo, un diagrama simple: un punto central (Apeiron), doce líneas alrededor (los Hermanos), y veinte puntos más alejados (los Generales).",
    ["archivista_nerea", "multitud"],
    "archivista_nerea",
    NER_ROPA
    + ", crouching, (drawing in the sand with a stick:1.3), (simple diagram drawn in the sand:1.2), a dot in the center with lines radiating around it and many small dots further out, looking down, talking, (feet and legs of people standing around the edges:1.1), sandy ground, "
    + DIA
    + ", from above, wide shot, horizontal composition",
    "book, young, magic circle, runes, glowing",
    "1216x832",
    "dificil",
    [
        "Nerea agachada dibujando con un palo en la arena.",
        "Un diagrama simple: un punto en el centro, líneas alrededor y puntos más lejos. No un círculo mágico.",
        "Alrededor, piernas y pies de los que miran (la dirección pide líneas de foco: van al maquetar si hace falta).",
    ],
    "Lleva la cara de Nerea. 'magic circle, runes, glowing' al negativo: el diagrama es de palo en la arena, sin magia. Si el diagrama sale confuso, se puede retocar a mano (es la viñeta que explica la cosmología).",
    solo_focus=True,
)
clave(7, "p3.2")
add(
    8,
    "p3.3",
    "Nerea duda",
    "Nerea lo mira, y por primera vez duda antes de responder: «No lo sabemos. Nadie lo sabe con certeza. Hay teorías. Ninguna confirmada.»",
    ["archivista_nerea"],
    "archivista_nerea",
    NER_ROPA
    + ", (hesitant:1.2), uncertain, (looking up:1.1), worried, frown, parted lips, "
    + DIA
    + ", "
    + FONDO
    + ", dark background, upper body",
    "book, young, smile",
    "832x1216",
    "facil",
    [
        "La misma Nerea.",
        "Duda: mira hacia arriba (a Vlad, que está de pie), preocupada.",
        "Sin libro.",
    ],
    "Primer plano con su cara de referencia.",
)

# =============================================================== PÁGINA 4
clave(9, "p4.1")
clave(10, "p4.2")
clave(11, "p4.3")

# =============================================================== PÁGINA 5
add(
    12,
    "p5.1",
    "Alejandro se pone de pie",
    "Alejandro, que hasta ahora ha escuchado en silencio, se pone de pie —no de forma dramática, simplemente el gesto natural de alguien acostumbrado a que su postura misma organice una conversación—: «Entonces empecemos por ahí. Sobrevivir.»",
    ["alejandro_magno"],
    "alejandro_magno",
    ALE_ROPA
    + ", (standing up:1.2), calm, composed, natural posture, looking ahead, parted lips, talking, "
    + FONDO_GENTE
    + ", seated figures around a campfire, "
    + DIA
    + ", "
    + FONDO
    + ", cowboy shot",
    "sword, weapon, horse, crown",
    "768x1344",
    "media",
    [
        "El Alejandro de siempre (su referencia): pelo castaño claro ondulado, armadura blanca, manto morado.",
        "Se pone de pie con calma, sin dramatismo.",
        "Los que están sentados alrededor, borrosos.",
    ],
    "Lleva la cara de Alejandro y 'solo focus' (hay gente alrededor). 'crown' al negativo: el capítulo es justamente que no busca corona.",
    solo_focus=True,
    quitar_neg=BORROSO,
)
add(
    13,
    "p5.2",
    "Espartaco entrecierra los ojos",
    "Espartaco lo mira con los ojos entrecerrados: «Habla como si ya diera por hecho que le vamos a hacer caso.»",
    ["espartaco", "alejandro_magno"],
    "espartaco",
    ESP_ROPA
    + ", (narrowed eyes:1.3), suspicious, frown, looking up, parted lips, talking, "
    + DIA
    + ", "
    + FONDO
    + ", dark background, upper body",
    "roman armor, helmet, weapon",
    "832x1216",
    "facil",
    [
        "La misma cara de p2.1 (su referencia).",
        "Ojos entrecerrados, mirando hacia arriba (a Alejandro, de pie).",
        "Sin armas.",
    ],
    "Tanda b: lleva la cara de Espartaco escogida en p2.1. Alejandro queda fuera de cuadro.",
)
add(
    14,
    "p5.3",
    "Alejandro se gira hacia él",
    "Alejandro, sin perder la calma, se gira hacia él directamente: «No doy nada por hecho. Solo digo lo que cualquiera con sentido común diría en este momento. Si tienes una idea mejor, la escucho con gusto.»",
    ["alejandro_magno", "espartaco"],
    "alejandro_magno",
    ALE_ROPA
    + ", (turning toward someone:1.1), calm, composed, open hand, gesturing, talking, (a burly man with short dark hair seen from behind in the foreground:1.1), over-the-shoulder shot, "
    + DIA
    + ", "
    + FONDO
    + ", horizontal composition, upper body",
    "sword, weapon, crown, angry",
    "1216x832",
    "media",
    [
        "Alejandro de frente, tranquilo, con la mano abierta.",
        "En primer plano, de espaldas, la nuca y los hombros de un hombre fornido (Espartaco).",
        "Que no se le pegue la cara de Alejandro al de espaldas (no se le ve la cara).",
    ],
    "Plano por encima del hombro: Espartaco va de espaldas y con pocos rasgos, así que no hace falta su cara. Lleva la de Alejandro.",
    solo_focus=True,
)

# =============================================================== PÁGINA 6
clave(
    15,
    "p6.1",
    cambiar=[("inside ancient ring-shaped stone fortress, ", "stone walls in the background, ")],
    neg_mas="looking at viewer",
    nota_extra="CAMBIOS en el capítulo 3: sin la frase de la fortaleza (hacía que la IA dibujara paisaje) y 'looking at viewer' al negativo. Va en la tanda a, sin cara de referencia: sus presentaciones (Yi en p7.2, Khalid en p9.2 y Ricardo en p10.1) se dibujan en la misma tanda.",
)
add(
    16,
    "p6.2",
    "No vine para servir a otro rey",
    "Espartaco, tras un momento, gruñe algo que no es del todo una rendición: «No tengo una idea mejor todavía. Pero quiero que quede claro desde ahora: no vine de vuelta de la muerte para servir a otro rey. Ni a ti, ni a nadie.»",
    ["espartaco"],
    "espartaco",
    ESP_ROPA
    + ", (shackle scars on wrists:1.1), clenched fist, (growling:1.1), clenched teeth, frown, intense, glaring, looking to the side, (emphasis lines:1.2), "
    + DIA
    + ", dark background, upper body",
    "roman armor, helmet, weapon",
    "832x1216",
    "facil",
    [
        "La misma cara de p2.1.",
        "Gruñe con los dientes apretados; el puño cerrado.",
        "Líneas de foco (las pide la dirección).",
    ],
    "Tanda b: lleva la cara de Espartaco escogida en p2.1.",
)
add(
    17,
    "p6.3",
    "No busco corona",
    "Alejandro asiente, sin ninguna ironía visible en el gesto: «No busco corona, Espartaco. Ya tuve una. No me interesa una segunda. Busco, nada más, no volver a morir sin haber elegido cómo.»",
    ["alejandro_magno", "espartaco"],
    "alejandro_magno",
    ALE_ROPA
    + ", (nodding:1.2), sincere, calm, serious, gentle eyes, looking at another, parted lips, talking, "
    + DIA
    + ", "
    + FONDO
    + ", dark background, upper body",
    "crown, smirk, smile, sword",
    "832x1216",
    "facil",
    [
        "El Alejandro de siempre.",
        "Asiente, sincero, sin ironía (nada de sonrisa ladeada).",
        "Sin corona.",
    ],
    "Primer plano con su cara de referencia.",
)

# =============================================================== PÁGINA 7
clave(18, "p7.1")
add(
    19,
    "p7.2",
    "Yi Sun-sin asiente en silencio",
    "Yi Sun-sin, que sí lo escuchó, asiente en silencio.",
    ["yi_sunsin"],
    "yi_sunsin",
    YI_ROPA
    + ", (nodding:1.2), silent, closed mouth, calm, stoic, glancing to the side, "
    + DIA
    + ", "
    + FONDO
    + ", dark background, upper body",
    "japanese armor, samurai, katana, kabuto",
    "832x1216",
    "facil",
    [
        "Coreano maduro: moño, barba larga y cuidada, bigote, canas, ojeras.",
        "Armadura lacada sobre túnica (no samurái japonés).",
        "Asiente callado, mirando de lado (hacia Simo).",
    ],
    "Presentación de Yi Sun-sin en primer plano (la viñeta no lleva texto). 'samurai, katana, kabuto' al negativo: el modelo tiende a vestir de samurái a un general del este de Asia.",
)
clave(20, "p7.3")

# =============================================================== PÁGINA 8
add(
    21,
    "p8.1",
    "Aníbal está de acuerdo",
    "Un hombre cartaginés, con una cicatriz vieja que le cruza medio rostro, asiente de acuerdo con Nakano: «Estoy de acuerdo. He visto muchas alianzas romperse por discutir el mando antes de haber peleado ni una sola batalla juntos.»",
    ["anibal_barca"],
    "anibal_barca",
    ANI_ROPA
    + ", (old scar across half of his face:1.2), nodding, serious, calculating, parted lips, talking, "
    + DIA
    + ", "
    + FONDO
    + ", dark background, upper body",
    "elephant, helmet, smile",
    "832x1216",
    "media",
    [
        "Cartaginés de piel oscura, delgado, barba corta y rizada.",
        "Tuerto (párpado cerrado) Y una cicatriz vieja que le cruza medio rostro.",
        "Asiente, serio.",
    ],
    "Presentación de Aníbal (cartela «Aníbal Barca.»). OJO, para el autor: el guion le da 'una cicatriz vieja que le cruza medio rostro' y su ficha lo hace tuerto (como el Aníbal histórico, que perdió un ojo); aquí van las dos cosas. Si prefiere solo una, es decisión suya.",
)
clave(22, "p8.2")
add(
    23,
    "p8.3",
    "Nerea señala el horizonte",
    "Nerea, aprovechando la pregunta, señala hacia el horizonte, más allá de Fortaleza Cero: «Eso es lo que todavía no saben. Hay un mapa entero de guerra esperándolos ahí afuera. Y una decisión que tendrán que tomar pronto: cómo dividirse para cubrirlo.»",
    ["archivista_nerea"],
    "archivista_nerea",
    NER_ROPA
    + ", standing, (pointing into the distance:1.3), outstretched arm, from side, talking, serious, (the top of a low stone wall and an endless desert beyond it:1.1), horizon, "
    + DIA
    + ", wide shot, horizontal composition",
    "book, young, " + ARQUI_CORTA,
    "1216x832",
    "media",
    [
        "Nerea de pie, de perfil, con el brazo extendido señalando lejos.",
        "Más allá, el borde del muro y el desierto hasta el horizonte.",
        "Sin libro.",
    ],
    "Lleva la cara de Nerea.",
)

# =============================================================== PÁGINA 9
clave(24, "p9.1")
add(
    25,
    "p9.2",
    "Khalid aprueba",
    "Khalid ibn al-Walid, asintiendo con aprobación táctica genuina: «Es la única forma sensata de pelear una guerra de este tamaño. Ningún ejército gana dividiendo mal sus fuerzas, pero tampoco gana fingiendo que todos deben marchar en la misma formación.»",
    ["khalid_ibn_al_walid"],
    "khalid_ibn_al_walid",
    KHA_ROPA
    + ", (nodding:1.2), approving, serious, intense eyes, parted lips, talking, "
    + DIA
    + ", "
    + FONDO
    + ", dark background, upper body",
    "scimitar, golden armor, crown, smile",
    "832x1216",
    "facil",
    [
        "General maduro, alto, barba larga y espesa con canas, cara larga curtida, cicatrices.",
        "Cota de malla bajo la túnica de campaña; turbante sobre el casco cónico.",
        "Asiente con aprobación.",
    ],
    "Presentación de Khalid (cartela «Khalid ibn al-Walid.»).",
)
clave(26, "p9.3")

# =============================================================== PÁGINA 10
add(
    27,
    "p10.1",
    "Ricardo se pone de pie",
    "Ricardo I de Inglaterra, poniéndose de pie con la energía física de alguien que no soporta estar sentado mucho tiempo discutiendo: «Bien dicho. Yo me ofrezco para lo que sea que necesite pelearse de frente, sin rodeos.»",
    ["ricardo_i"],
    "ricardo_i",
    RIC_ROPA
    + ", (standing up abruptly:1.2), energetic, (speed lines:1.2), motion lines, fearless, eager, grin, open mouth, talking, "
    + FONDO_GENTE
    + ", "
    + DIA
    + ", "
    + FONDO
    + ", from below, cowboy shot",
    "crown, helmet, plate armor",
    "768x1344",
    "media",
    [
        "Muy alto y corpulento, pelo rubio rojizo a los hombros, barba corta, cara quemada por el sol.",
        "Cota de malla, sobreveste blanca con cruz roja, capa roja.",
        "Se levanta de golpe, con líneas de velocidad.",
    ],
    "Presentación de Ricardo I (cartela «Ricardo I de Inglaterra.»). Es su cara para p10.3. La dirección pide líneas de velocidad. Del negativo de ficha se respeta todo; 'grin' no está en él.",
    solo_focus=True,
    quitar_neg=BORROSO,
    ref="",  # presentación: todavía no tiene cara de referencia
)
add(
    28,
    "p10.2",
    "Vlad sonríe sin los ojos",
    "Vlad III lo mira con una sonrisa que no llega a los ojos: «Algunos preferimos que el enemigo tenga miedo antes de que llegue el combate de frente. Ahorra vidas propias.»",
    ["vlad_iii", "ricardo_i"],
    "vlad_iii",
    VLAD_ROPA
    + ", (thin smile:1.2), closed-mouth smile, (cold eyes:1.3), unblinking, staring, looking to the side, "
    + DIA
    + ", wooden stakes in background, dark background, upper body",
    "vampire, fangs, red eyes, grin",
    "832x1216",
    "facil",
    [
        "La misma cara de p3.2 (su referencia).",
        "Sonrisa fina con la boca cerrada; los ojos fríos, sin sonreír.",
        "Sin colmillos ni nada de vampiro.",
    ],
    "Tanda b: lleva la cara de Vlad escogida en p3.2. Del negativo de ficha se quita 'smile' (el guion pide una sonrisa); 'grin' frena la grande. Las estacas al fondo, como pide su ficha.",
    quitar_neg=("smile",),
)
add(
    29,
    "p10.3",
    "Ricardo, incómodo",
    "Ricardo I, sin ocultar su incomodidad con esa filosofía: «Ahorra vidas propias a cambio de qué, exactamente.»",
    ["ricardo_i", "vlad_iii"],
    "ricardo_i",
    RIC_ROPA
    + ", (uncomfortable:1.2), frown, distaste, (disapproving look:1.1), looking to the side, parted lips, talking, "
    + DIA
    + ", "
    + FONDO
    + ", dark background, upper body",
    "crown, helmet, plate armor, smile, smirk",
    "832x1216",
    "facil",
    [
        "La misma cara de p10.1.",
        "Incómodo, con el ceño fruncido, mirando de lado (a Vlad).",
        "Sin casco.",
    ],
    "Tanda b: lleva la cara de Ricardo escogida en p10.1. Del bloque se quitan 'fearless' y 'smirk' si los trae (no van con la incomodidad).",
    quitar_bloque=tuple(t for t in ("fearless", "smirk") if t in tags(bloque("ricardo_i"))),
)

# =============================================================== PÁGINA 11
add(
    30,
    "p11.1",
    "Alejandro busca una salida",
    "Alejandro, sintiendo que la conversación está a punto de fracturarse otra vez, interviene —no como un rey dando una orden, sino como alguien que genuinamente busca una salida práctica—: «Esa pregunta la vamos a tener que responder todos, tarde o temprano, cada uno a su manera. Hoy no.»",
    ["alejandro_magno"],
    "alejandro_magno",
    ALE_ROPA
    + ", (raising one hand:1.1), open palm, calm, conciliatory, serious, parted lips, talking, "
    + DIA
    + ", "
    + FONDO
    + ", upper body",
    "crown, sword, weapon, angry",
    "832x1216",
    "facil",
    [
        "El Alejandro de siempre.",
        "Levanta una mano abierta, conciliador, no autoritario.",
        "Sin corona ni espada.",
    ],
    "Lleva su cara de referencia.",
)
add(
    31,
    "p11.2",
    "Alejandro se gira hacia Nerea",
    "Se gira hacia Nerea: «Hoy necesitamos un mapa, una lista de quién está dispuesto a pelear codo a codo con quién, y una razón para no matarnos entre nosotros antes de que lo intente cualquier dios.»",
    ["alejandro_magno", "archivista_nerea"],
    "alejandro_magno",
    ALE_ROPA
    + ", (turning to an old woman:1.1), talking, serious, determined, (an old woman with grey hair in a bun and patched robes, sitting, listening:1.1), "
    + DIA
    + ", "
    + FONDO
    + ", horizontal composition, upper body",
    "crown, sword, weapon",
    "1216x832",
    "media",
    [
        "Alejandro, girado hacia una anciana sentada (Nerea), hablándole.",
        "La anciana con su moño gris y la ropa remendada, escuchando.",
        "Que la anciana no salga con la cara de Alejandro.",
    ],
    "Dos personajes: Alejandro lleva su bloque y su cara; Nerea, pocos rasgos. Del negativo de hombre de Alejandro no hace falta quitar nada (la anciana no es '1girl'); si la borra, repetir sin el negativo de ficha.",
    solo_focus=True,
)
add(
    32,
    "p11.3",
    "El mapa de tela",
    "Nerea, con algo parecido al alivio, saca un rollo de tela gastada —un mapa dibujado a mano, incompleto en los bordes—: «Eso puedo dárselos. El resto, me temo, va a tener que decidirlo cada uno de ustedes solo.»",
    ["archivista_nerea"],
    None,
    "close-up, (old wrinkled hands unrolling a worn cloth map:1.3), (hand-drawn map:1.2), rough ink lines, mountains, rivers, (unfinished edges:1.1), frayed cloth, patched sleeves, "
    + DIA
    + ", vertical composition",
    "face, book, young, smooth skin, glowing, magic",
    "832x1216",
    "media",
    [
        "Solo las manos de una anciana (arrugadas) desenrollando un mapa de tela.",
        "El mapa dibujado a mano, con los bordes sin terminar.",
        "Mangas remendadas: son las de Nerea.",
    ],
    "Detalle de las manos: sin cara, así que sin referencia. La semilla va por orden.",
    cabeza="safe, hands, solo focus",
)

# =============================================================== PÁGINA 12
add(
    33,
    "p12.1",
    "Veinte cabezas sobre el mapa",
    "El grupo se inclina sobre el mapa extendido en el suelo, veinte cabezas distintas mirando el mismo territorio desconocido por primera vez, cada una ya empezando, sin decirlo en voz alta, a imaginar en qué parte de ese mapa quiere pelear su propia guerra.",
    ["alejandro_magno", "espartaco", "miyamoto_musashi", "juana_de_arco", "gengis_kan", "multitud"],
    None,
    "(group of warriors from different historical eras:1.3), (kneeling and leaning over a cloth map spread on the ground:1.3), heads close together, (looking down at the map:1.2), "
    + MIN["alejandro_magno"]
    + ", "
    + MIN["espartaco"]
    + ", "
    + MIN["miyamoto_musashi"]
    + ", "
    + MIN["juana_de_arco"]
    + ", "
    + MIN["gengis_kan"]
    + ", each in different armor and clothes, "
    + DIA
    + ", sandy ground, from above, wide shot, horizontal composition",
    "looking at viewer, facing viewer, " + ARQUI_CORTA + ", " + CUBRIR,
    "1216x832",
    "dificil",
    [
        "Un corro de guerreros de épocas distintas, inclinados sobre un mapa en el suelo, visto desde arriba.",
        "Que miren el mapa, no a la cámara.",
        "Épocas distintas (armaduras, túnicas, kimono).",
    ],
    "La cartela larga («Cuatro visiones distintas…») va al maquetar. Viñeta de grupo: lleva mapa de composición (gen/mapas/mapa_p12.1.py: el corro de dos filas, asomado al mapa), con fuerza 0,4 hasta el 45 %. Sin cara de referencia (no se puede una por cabeza).",
    cabeza="multiple boys, multiple girls, safe",
    control=mapa("mapa_p12.1_depth.png"),
)
add(
    34,
    "p12.2",
    "Ahí",
    "Espartaco, mirando el mapa, señala una región alejada, en el borde: «Ahí. Lejos de cualquiera que quiera darme órdenes.»",
    ["espartaco"],
    None,
    "close-up, (muscular male hand with old shackle scars on the wrist:1.3), (pointing finger at the edge of a hand-drawn cloth map:1.3), map on the ground, rough ink lines, frayed edge, ragged sleeve, "
    + DIA
    + ", vertical composition",
    "face, female, slender fingers, ring, jewelry, glowing",
    "832x1216",
    "media",
    [
        "La mano de Espartaco: musculosa, con la cicatriz del grillete en la muñeca.",
        "El dedo señala el borde del mapa.",
        "Sin cara.",
    ],
    "Detalle de la mano: sin cara, así que va en la tanda a y sin referencia. La cicatriz del grillete basta para saber de quién es.",
    cabeza="1boy, safe, hands, solo focus, male focus",
)
add(
    35,
    "p12.3",
    "Musashi: ya empezó",
    "Musashi, sin levantar la vista del mapa, murmura, casi para sí mismo: «Ya empezó. Y ni siquiera hemos visto todavía a un solo dios de cerca.»",
    ["miyamoto_musashi"],
    "miyamoto_musashi",
    MUS_ROPA
    + ", (looking down:1.3), eyes on the map, murmuring, parted lips, serious, tired, "
    + DIA
    + ", dark background, upper body",
    "japanese armor, helmet",
    "832x1216",
    "facil",
    [
        "El Musashi de siempre (su referencia): barba de días, moño desordenado.",
        "Mira hacia abajo, al mapa, murmurando.",
        "Sin armadura.",
    ],
    "Lleva su cara de referencia; del bloque se quita 'closed mouth', porque habla.",
    quitar_bloque=tuple(t for t in ("closed mouth",) if t in tags(bloque("miyamoto_musashi"))),
)

# =============================================================== PÁGINA 13
add(
    36,
    "p13.1",
    "Catalina, aparte",
    "Catalina de Erauso, apartada del grupo principal, observando la escena completa desde cierta distancia —una costumbre que no piensa abandonar solo porque ahora tiene aliados—. Piensa: «Veinte personas que murieron creyendo que ya habían terminado su historia. Ninguna de ellas pidió esto. Y aun así, ya empiezan a pelearse por cómo va a terminar esta vez.»",
    ["catalina_de_erauso", "multitud"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", (leaning against a stone wall:1.1), arms crossed, watching from a distance, observing, serious, closed mouth, "
    + FONDO_GENTE
    + ", (a group of tiny figures around a map in the distance:1.1), "
    + DIA
    + ", wide shot, horizontal composition",
    "smile, weapon drawn",
    "1216x832",
    "media",
    [
        "La misma Catalina del capítulo 2 (su referencia): sombrero de ala ancha, jubón oscuro.",
        "Apoyada en un muro, de brazos cruzados, mirando de lejos.",
        "El grupo, chico y borroso al fondo, sin su cara.",
    ],
    "Lleva su cara de referencia. El grupo del fondo va sin rasgos (lección del capítulo 2, p7.1). Su pensamiento va en globo de pensamiento al maquetar.",
    solo_focus=True,
    quitar_neg=BORROSO,
)
add(
    37,
    "p13.2",
    "Simo, a su lado",
    "A su lado, Simo Häyhä, tan silencioso como ella, observando lo mismo: «¿Cree que sobreviviremos los veinte?»",
    ["simo_hayha", "catalina_de_erauso"],
    "simo_hayha",
    SIMO_ROPA
    + ", standing, looking ahead, observing, quiet, parted lips, talking, (looking to the side at someone out of frame:1.1), "
    + DIA
    + ", "
    + FONDO
    + ", horizontal composition, upper body",
    "scope, telescopic sight, helmet, goggles, tall, 2boys, multiple boys, other people, twins",
    "1216x832",
    "media",
    [
        "La misma cara de p7.1 (su referencia): bajo, cara corriente, traje blanco con capucha.",
        "Solo él, mirando de lado a alguien fuera de cuadro (Catalina).",
        "Sin gemelos ni otra persona con su cara.",
    ],
    "Tanda b: lleva la cara de Simo escogida en p7.1. CAMBIO del 10-10-2026: va solo, mirando de lado a Catalina, que queda fuera de cuadro (sale en p13.1 y p13.3). Con ella al lado, la cara de referencia de él se le pegaría a ella (pasó en p11.2 de este capítulo y en p7.1 del capítulo 2).",
)
add(
    38,
    "p13.3",
    "No, pero vale la pena",
    "Catalina lo mira, sin suavizar la respuesta: «No. Pero eso no significa que no valga la pena intentarlo.»",
    ["catalina_de_erauso", "simo_hayha"],
    "catalina_de_erauso",
    CAT_ROPA_CERCA
    + ", looking to the side, serious, blunt, calm, parted lips, talking, (emphasis lines:1.1), "
    + DIA
    + ", dark background, upper body",
    "smile",
    "832x1216",
    "facil",
    [
        "La misma Catalina.",
        "Mira de lado (a Simo), seria, sin suavizar.",
        "Líneas de foco (las pide la dirección).",
    ],
    "Primer plano con su cara de referencia.",
)

# =============================================================== PÁGINA 14
clave(
    39,
    "p14.1",
    neg_mas=ARQUI_CORTA,
    control=mapa("mapa_p14.1_depth.png", escala=0.45, hasta=0.55),
    nota_extra="CAMBIOS en el capítulo 3: mapa de composición (gen/mapas/mapa_p14.1.py: el anillo visto desde arriba en diagonal, el mapa en el centro y cuatro grupos de cinco con huecos entre ellos), con fuerza 0,45 hasta el 55 % (vista lejana: no hay riesgo de «momias»), y la arquitectura inventada al negativo. Aquí la frase de la fortaleza se deja: es una vista de paisaje.",
)

# ------------------------------------------------------------------ comprobaciones y salida
ids = [v["id"] for v in V]
esperados = list(DIR.keys())
assert ids == esperados, (set(esperados) - set(ids), set(ids) - set(esperados))
assert len(V) == 39
for v in V:
    assert "?" not in v["prompt"], v["id"]

json.dump(
    V,
    open(os.path.join(AQUI, "vinetas_cap3.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)

ARTE = os.path.join(AQUI, "arte")
trabajos = []
for v in V:
    w, h = (int(x) for x in v["resolucion"].split("x"))
    t = {
        "id": "c03_" + v["id"],
        "prompt": v["prompt"],
        "negative": v["negativo"],
        "width": w,
        "height": h,
        "seeds": [v["semilla"], v["semilla"] + 1, v["semilla"] + 2],
        "out_dir": os.path.join(ARTE, "c03_" + v["id"]),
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

# Tanda b: las que llevan la cara de un personaje que se presenta en este capítulo.
b_ids = {"c03_" + v["id"] for v in V if v["ref"] in DE_ESTE_CAPITULO}
a = [t for t in trabajos if t["id"] not in b_ids]
b = [t for t in trabajos if t["id"] in b_ids]
# La tanda a empieza por las cinco presentaciones que necesita la b.
PRIMERO = ["c03_p1.2", "c03_p2.1", "c03_p3.2", "c03_p10.1", "c03_p7.1"]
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
    open(os.path.join(AQUI, "gen", "trabajos_cap3_a.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)
if listas:
    json.dump(
        listas,
        open(os.path.join(AQUI, "gen", "trabajos_cap3_b.json"), "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=1,
    )
print(
    f"{len(V)} viñetas · tanda a: {len(a)} ({3 * len(a)} candidatas) · tanda b: {len(listas)} de {len(b)} listas"
    + (f" (faltan las caras de: {', '.join(faltan)})" if faltan else "")
)
