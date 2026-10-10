"""Arma las indicaciones de las 40 viñetas del capítulo 2, «Mil rostros, ninguna verdad».

QUÉ HACE
  Escribe vinetas_cap2.json, con el mismo formato que vinetas-clave.json, y gen/trabajos_cap2_a.json,
  que es lo que dibuja el generador del capítulo 1 (cap1-piloto/generador/generador.py).

DE DÓNDE SALE CADA COSA
  - Qué pasa en cada viñeta y qué dicen: el guion, capitulos/arco-01-.../capitulo-02-mil-rostros-ninguna-verdad.md.
  - Plano, foco, efecto y onomatopeya: lector/datos/direccion.json, capítulo «2».
  - Cara, pelo y ropa de cada personaje: biblia-visual/animagine/personajes.json (el bloque de
    identidad es el prompt_retrato hasta la primera etiqueta de ropa, igual que en el capítulo 1).
  - Las 4 viñetas clave del capítulo (p1.1, p2.1, p7.3 y p14.1): biblia-visual/animagine/vinetas-clave.json,
    con su prompt tal cual. Solo se les cambia la resolución donde la maqueta lo pide (anotado).

LO APRENDIDO EN EL CAPÍTULO 1 QUE SE APLICA AQUÍ (ver la bitácora del frente)
  1. «facing viewer» en una imagen de grupo se les pega a todos: en los grupos va «looking at another»
     y «looking at viewer» en el negativo.
  2. El negativo de hombre de Alejandro, Musashi y Tobías trae «1girl, female»: si en la viñeta hay
     una mujer, ese negativo la borra. En esas viñetas no se usa el negativo del hombre.
  3. «solo focus» es «un protagonista con gente alrededor»: solo donde de verdad hay gente alrededor.
  4. El moño de samurái de Musashi se le pega al de al lado: en los grupos va descrito en pocas palabras.
  5. De noche el cielo va «black sky» y sin estrellas; arquitectura inventada (cúpulas, agujas, estatuas)
     va en el negativo de los planos anchos de la fortaleza.
  6. Una sola cara de referencia (IP-Adapter, escala 0,4) por trabajo: la del personaje foco.

LOS CAMBIANTES
  En el capítulo 1 (p14.1, la escogida) se dibujaron calvos, pálidos y envueltos en tela gris. El
  guion del capítulo 2 dice que de cerca su cara es «genérica, casi bonita, sin ninguna marca, como
  el boceto de una cara». Se mantiene la figura del capítulo 1 y se le da esa cara (CAMB). Es una
  decisión de puesta en escena: queda anotada para el autor.

Uso:  python3 gen_cap2.py
"""

import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = "/home/user/motor-glosas-hus/la-guerra-del-dios-creador"
S1 = os.path.join(os.path.dirname(AQUI), "cap1")

P = json.load(open(f"{BASE}/biblia-visual/animagine/personajes.json", encoding="utf-8"))
CLAVE = {
    x["id"]: x
    for x in json.load(open(f"{BASE}/biblia-visual/animagine/vinetas-clave.json", encoding="utf-8"))
    if x["ch"] == 2
}
DIR = json.load(open(f"{BASE}/lector/datos/direccion.json", encoding="utf-8"))["2"]
SUF = P["sufijo_manga_bn"]
NEG_COMUN = P["negativo_comun"]
FICHA = {x["id"]: x for x in P["personajes"]}
COLOR = "color, colorful, partially colored, spot color"
STARS = "stars, starry sky"
CUBRIR = "cleavage, revealing clothes, large breasts, bikini armor, midriff"  # mujeres del grupo, cubiertas
ARQUI = "gothic architecture, cathedral, spires, dome, statue, giant, face in sky, black sun, eclipse, moon"
ARQUI_CORTA = "gothic architecture, cathedral, spires, dome, statue"

ROPA_INICIO = {
    "archivista_nerea": "heavily patched civilian robes",
    "tobias": "simple civilian clothes",
    "alejandro_magno": "(white armor:1.2)",
    "juana_de_arco": "(white plate armor:1.3)",
    "boudica": "multicolored wool tunic",
    "miyamoto_musashi": "worn indigo kimono",
    "catalina_de_erauso": "(dark doublet:1.2)",
}

# Cara de referencia de cada personaje (IP-Adapter). Las del capítulo 1 son las mismas rutas y
# recortes que se usaron allá. La de Catalina se escoge de sus retratos (trabajos_cap2_personajes.json).
REF = {
    "alejandro_magno": (
        "/home/user/motor-glosas-hus/la-guerra-del-dios-creador/lector/assets/art/alejandro_portrait.webp",
        [160, 70, 460, 370],
    ),
    "juana_de_arco": (
        "/home/user/motor-glosas-hus/la-guerra-del-dios-creador/lector/assets/art/juana_portrait.webp",
        [155, 15, 455, 315],
    ),
    "miyamoto_musashi": (
        "/home/user/motor-glosas-hus/la-guerra-del-dios-creador/lector/assets/art/musashi_portrait.webp",
        [200, 45, 400, 245],
    ),
    "archivista_nerea": (
        f"{S1}/arte/personajes/archivista_nerea/hoja_archivista_nerea_s4103.png",
        [250, 100, 770, 620],
    ),
    "tobias": (f"{S1}/arte/personajes/tobias/hoja_tobias_s4204.png", [180, 160, 700, 680]),
    "boudica": (f"{S1}/arte/personajes/boudica/hoja_boudica_s1404.png", [220, 180, 720, 680]),
}
CATALINA_REF = os.path.join(
    AQUI, "catalina_ref.json"
)  # {"ruta": ..., "recorte": [...]} cuando se escoja
if os.path.exists(CATALINA_REF):
    c = json.load(open(CATALINA_REF, encoding="utf-8"))
    REF["catalina_de_erauso"] = (c["ruta"], c["recorte"])

# Ropa de cada uno (de su ficha), para las viñetas donde va su bloque de identidad
ALE_ROPA = "(white armor:1.2), linothorax, gold trim, (purple cloak:1.1), faded cloak, dirty cloak"
JUA_ROPA = "(white plate armor:1.3), breastplate, pauldrons, gambeson"
BOU_ROPA = "multicolored wool tunic, twisted bronze torc necklace, neck ring, cloak with brooch"
MUS_ROPA = "worn indigo kimono, patched clothes, dark hakama"
NER_ROPA = "heavily patched civilian robes"
TOB_ROPA = "simple civilian clothes, plain tunic, trousers"
CAT_ROPA = "17th century spanish soldier, (dark doublet:1.2), breeches, tall boots, (wide-brimmed hat:1.2), short cape"
CAT_ARMAS = "rapier, holding rapier, parrying dagger in left hand"
CAT_ROPA_CERCA = "17th century spanish soldier, (dark doublet:1.2), (wide-brimmed hat:1.2), short cape"  # planos cerrados: sin botas ni calzas

# Los Cambiantes: la figura del capítulo 1 (calva, pálida, envuelta en tela gris) con la cara que pide el guion
CAMB = "bald, pale skin, smooth skin, wrapped in grey cloth, grey robes, (identical generic pretty face:1.2), (empty smile:1.2), blank eyes"
CAMB_MULTITUD = "(crowd of identical humanoid figures:1.3), (same face:1.2), clones"

# Rasgos mínimos para cuando alguien sale en la viñeta de otro (sin su cara de referencia)
MIN = {
    "alejandro_magno": "a man with shoulder-length wavy light brown hair in white armor and a purple cloak",
    "juana_de_arco": "a short young woman with very short black hair in white plate armor",
    "miyamoto_musashi": "a tall man in a dark kimono holding two swords",
    "boudica": "a tall woman with long wild red hair",
    "catalina_de_erauso": "a slender woman in a wide-brimmed hat and dark doublet with a rapier",
    "archivista_nerea": "an old woman with grey hair in a bun and patched robes",
    "tobias": "a thin young man with messy brown hair in a plain tunic",
}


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
    cambiar_bloque=None,
):
    """Una viñeta. foco = personaje cuyo bloque de identidad va al principio (o None y se usa cabeza).
    ref = personaje cuya cara de referencia se usa (por defecto, el foco)."""
    if foco:
        b = bloque(foco, solo_focus)
        if quitar_bloque:
            b = sin(b, quitar_bloque)
        if cambiar_bloque:
            assert b.count(cambiar_bloque[0]) == 1
            b = b.replace(*cambiar_bloque)
        prompt = b + ", " + resto + ", " + SUF
    else:
        prompt = cabeza + ", " + resto + ", " + SUF
    d = DIR[pid]
    V.append(
        {
            "orden": 2000 + n,
            "ch": 2,
            "id": pid,
            "titulo_es": titulo,
            "que_muestra_es": muestra,
            "personajes": personajes,
            "prompt": prompt,
            "negativo": negativo(foco, neg_propio, sin_negativo_de_ficha, quitar_neg),
            "resolucion": res,
            "semilla": 2100 + 10 * n + 1,
            "ref": ref
            if ref is not None
            else (foco if foco in REF or foco == "catalina_de_erauso" else None),
            "dificultad": dif,
            "que_revisar_es": revisar,
            "nota_es": nota,
            "direccion": {k: d[k] for k in ("shot", "effect", "focus", "sfx", "mood", "accent")},
        }
    )


def clave(n, pid, res=None, nota_extra="", ref=None, cambiar=(), neg_mas=""):
    """Una viñeta clave: su prompt de vinetas-clave.json, con los cambios anotados (cambiar = pares viejo/nuevo)."""
    k = dict(CLAVE[pid])
    for viejo, nuevo in cambiar:
        assert k["prompt"].count(viejo) == 1, viejo
        k["prompt"] = k["prompt"].replace(viejo, nuevo)
    if neg_mas:
        k["negativo"] = dedupe([k["negativo"], neg_mas])
    r = res or k["resolucion"]
    nota = k["nota_es"] + (" " + nota_extra if nota_extra else "")
    if res and res != k["resolucion"]:
        nota += f" RESOLUCIÓN: la clave pedía {k['resolucion']}; aquí va {res} para que quepa en su marco de la página."
    d = DIR[pid]
    V.append(
        {
            "orden": 2000 + n,
            "ch": 2,
            "id": pid,
            "titulo_es": k["titulo_es"],
            "que_muestra_es": k["que_muestra_es"],
            "personajes": k["personajes"],
            "prompt": k["prompt"],
            "negativo": k["negativo"],
            "resolucion": r,
            "semilla": 2100 + 10 * n + 1,
            "ref": ref,
            "dificultad": k["dificultad"],
            "que_revisar_es": k["que_revisar_es"],
            "nota_es": (
                "VIÑETA CLAVE (vinetas-clave.json). "
                if (cambiar or neg_mas)
                else "VIÑETA CLAVE (vinetas-clave.json, prompt sin cambios). "
            )
            + nota,
            "direccion": {kk: d[kk] for kk in ("shot", "effect", "focus", "sfx", "mood", "accent")},
        }
    )


NOCHE = "torchlight, night, black sky"
FORT = "ancient ring-shaped stone fortress"

# =============================================================== PÁGINA 1
clave(
    1,
    "p1.1",
    neg_mas=ARQUI_CORTA,
    nota_extra="Los Cambiantes del capítulo 1 (p14.1) salieron calvos, pálidos y envueltos en tela gris: si esta versión no se parece, se repite con CAMB agregado al prompt. Se le agregó al negativo la arquitectura inventada (cúpulas, agujas, estatuas), que salió en los planos anchos de la fortaleza del capítulo 1.",
)
add(
    2,
    "p1.2",
    "Tobías pregunta cuántas son",
    "Tobías, aterrado, mira a Nerea: «¿Cuántas son?». Ella: «No importa cuántas parezcan ser. Importa cuántas son de verdad.»",
    ["tobias", "archivista_nerea"],
    "tobias",
    TOB_ROPA
    + ", (terrified:1.2), scared, wide-eyed, sweat, open mouth, looking to the side, "
    + NOCHE
    + ", dark background, upper body",
    "smile, holding torch",
    "832x1216",
    "facil",
    [
        "Hombre joven adulto con nuez de Adán, no niño.",
        "Cara de terror, mirando a un lado (hacia Nerea, que queda fuera de cuadro).",
        "Sin antorcha y sin armas.",
    ],
    "Nerea queda fuera de cuadro: su respuesta entra en globo desde el borde. Meterla chocaría con el negativo de hombre de Tobías ('1girl, female'), como en el capítulo 1. Del bloque de Tobías se quita 'determined', que va contra el terror.",
    quitar_bloque=("determined",),
)
add(
    3,
    "p1.3",
    "El círculo 6 apenas se enciende",
    "Primer plano de un círculo vacío que nadie había notado: el vigésimo, el último, apenas empieza a brillar, más débil y más lento que los otros diecinueve.",
    [],
    None,
    "close-up, (single chalk circle drawn on cracked stone ground:1.3), chalk lines, ash, (faint glow:1.3), dim cold light rising from the chalk line, glowing faintly from within, dust particles, darkness around, night, (from above:1.1), vertical composition",
    "1girl, 1boy, people, fire, flames, campfire, magic circle, runes, multiple circles",
    "832x1216",
    "media",
    [
        "Un solo círculo de tiza en el suelo agrietado, no un círculo mágico con runas.",
        "Luz débil, apenas empezando: no una llamarada.",
        "Nadie dentro del círculo.",
    ],
    "La cartela «Círculo 6. El último en encenderse.» va al maquetar. 'magic circle, runes' van en el negativo porque los círculos del capítulo 1 son de tiza y ceniza, sin símbolos. Sin personaje: semilla por orden.",
    cabeza="no humans, scenery, safe",
)

# =============================================================== PÁGINA 2
clave(
    4,
    "p2.1",
    res="768x1344",
    ref="catalina_de_erauso",
    nota_extra="Lleva la cara de referencia de Catalina escogida de sus retratos.",
)
add(
    5,
    "p2.2",
    "Catalina evalúa la emboscada",
    "Catalina mira a su alrededor y evalúa la situación —el anillo, las columnas de humo apagándose, las siluetas acercándose en el horizonte— en menos de dos segundos, sin preguntar nada en voz alta.",
    ["catalina_de_erauso", "cambiantes"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", standing, (looking afar:1.2), looking to the side, (narrowed eyes:1.1), alert, calculating, serious, closed mouth, fading columns of white smoke, (tiny identical figures approaching on the distant horizon:1.1), "
    + FORT
    + ", "
    + NOCHE
    + ", cowboy shot",
    "weapon, sword, smile",
    "768x1344",
    "media",
    [
        "La misma cara de p2.1: pelo castaño muy corto, cicatriz en la ceja, jubón oscuro y sombrero.",
        "Mira a lo lejos con los ojos entrecerrados, calculando.",
        "Las siluetas, pequeñas en el horizonte; manos vacías.",
    ],
    "Su pensamiento («Bien. No sé dónde estoy…») va en globo de pensamiento al maquetar. Todavía no tiene arma (la pide en p2.3).",
)
add(
    6,
    "p2.3",
    "Alguien deme un arma",
    "Catalina camina directo hacia el frente, ignorando a Nerea, a Tobías y a todo el que intente detenerla con explicaciones: «Alguien deme un arma. Las preguntas las hago después de que esas cosas dejen de acercarse.»",
    ["catalina_de_erauso", "archivista_nerea", "tobias"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", (walking:1.2), striding, determined, serious, looking ahead, open mouth, talking, holding out hand, (an old woman with grey hair bun and a thin young man in plain tunic behind her, reaching out:1.1), "
    + FORT
    + ", "
    + NOCHE
    + ", cowboy shot, horizontal composition",
    "weapon, sword, smile",
    "1344x768",
    "dificil",
    [
        "Catalina adelante, caminando decidida, con la mano extendida pidiendo un arma.",
        "Detrás, más pequeños, una anciana de moño gris y un joven delgado que intentan detenerla.",
        "Manos vacías.",
    ],
    "Tres personajes: Catalina lleva su bloque y su cara; Nerea y Tobías van detrás con pocos rasgos. Si se les pega la cara de ella, repetir con Catalina sola y componer a los otros dos aparte.",
    solo_focus=True,
)

# =============================================================== PÁGINA 3
add(
    7,
    "p3.1",
    "El mismo rostro exacto",
    "Las siluetas ya están lo bastante cerca para distinguirse: todas tienen el mismo rostro exacto, genérico, casi bonito, sin ninguna marca, como si fuera el boceto de una cara y no una cara real.",
    ["cambiantes"],
    None,
    CAMB_MULTITUD
    + ", "
    + CAMB
    + ", (front row close to the viewer:1.1), many rows behind, approaching, standing, "
    + FORT
    + " in the background, "
    + NOCHE
    + ", horror \\(theme\\), wide shot, horizontal composition",
    "different faces, blood, gore, monster, zombie, skull, " + ARQUI,
    "1216x832",
    "media",
    [
        "Que todas las caras sean la MISMA cara, lisa y casi bonita, sin marcas.",
        "Calvos, pálidos y envueltos en tela gris, como en el capítulo 1.",
        "La misma sonrisa vacía en todas; nada de monstruos ni sangre.",
    ],
    "Sin personaje con ficha: semilla por orden. «Como el boceto de una cara» se pidió con 'identical generic pretty face' ('featureless face' se quitó: el modelo puede leerla como «sin cara», sin ojos ni boca). Si salen monstruosos (como en el capítulo 1), quitar 'horror (theme)'.",
    cabeza="multiple others, safe",
)
add(
    8,
    "p3.2",
    "Musashi entrecierra los ojos",
    "Musashi, ya en posición de combate, entrecierra los ojos: «Ese rostro no pertenece a nadie. Está hecho para no ser recordado.»",
    ["miyamoto_musashi"],
    "miyamoto_musashi",
    MUS_ROPA
    + ", (fighting stance:1.2), katana, holding sword, (narrowed eyes:1.2), serious, expressionless, parted lips, "
    + NOCHE
    + ", dark background, upper body",
    "japanese armor, helmet",
    "832x1216",
    "facil",
    [
        "La cara de Musashi del capítulo 1: barba de días, moño desordenado, ojeras.",
        "Ojos entrecerrados, en guardia.",
        "Sin armadura.",
    ],
    "Primer plano. Lleva su bloque fijo y su cara de referencia; del bloque se quita 'closed mouth', porque habla.",
    quitar_bloque=("closed mouth",),
)
add(
    9,
    "p3.3",
    "El falso Tobías",
    "La silueta que va al frente cambia de cara de golpe: ahora tiene el rostro exacto de Tobías, sonriendo con la misma sonrisa vacía de antes. «Nerea, diles que bajen las armas. Son aliados.»",
    ["cambiantes", "tobias"],
    None,
    "thin young man, early twenties, adam's apple, messy hair, brown hair, (wide empty smile:1.3), closed-mouth smile, (blank eyes:1.2), dead eyes, uncanny, (ripple lines across the face:1.1), wrapped in grey cloth, grey robes, (crowd of identical bald figures behind him:1.1), "
    + NOCHE
    + ", dark background, upper body",
    "scared, nervous, sweat, torch, armor, weapon, beard, 1girl, female",
    "832x1216",
    "media",
    [
        "La cara de Tobías (la referencia), pero con una sonrisa vacía y ojos muertos: inquietante.",
        "La ropa gris de los Cambiantes, no la túnica de Tobías.",
        "Detrás, siluetas iguales y calvas.",
    ],
    "Es un Cambiante con la cara de Tobías: lleva la cara de referencia de Tobías, pero NO su bloque, porque el bloque trae 'scared, nervous, sweat' (su cara de siempre) y aquí tiene que sonreír vacío. La distorsión que pide la dirección se pidió como líneas de onda en la cara ('face distortion' chocaría con 'deformed face', del negativo común).",
    cabeza="1boy, safe, solo focus, male focus, (adult male:1.2)",
    ref="tobias",
)

# =============================================================== PÁGINA 4
add(
    10,
    "p4.1",
    "¡Ese no soy yo!",
    "El Tobías real, a un lado, palidece por completo: «¡Ese no soy yo! ¡Yo soy yo!»",
    ["tobias"],
    "tobias",
    TOB_ROPA
    + ", (pale:1.2), (shocked:1.2), wide-eyed, trembling, sweat, open mouth, shouting, (emphasis lines:1.2), "
    + NOCHE
    + ", dark background, upper body",
    "smile, holding torch",
    "832x1216",
    "facil",
    [
        "El mismo Tobías de p1.2 (hombre joven, nuez de Adán).",
        "Pálido, gritando, con líneas de foco.",
        "Sin antorcha y sin armas.",
    ],
    "La dirección pide líneas de foco: 'emphasis lines'. Del bloque se quita 'determined'.",
    quitar_bloque=("determined",),
)
add(
    11,
    "p4.2",
    "Boudica no duda",
    "Boudica, sin dudar ni un segundo, avanza con el puño ya en movimiento: «A mí me da igual cuál de los dos es real. Ninguno de los dos me ha dado una razón para confiar.»",
    ["boudica"],
    "boudica",
    BOU_ROPA
    + ", (charging:1.2), running, (punching:1.2), clenched hand, fist, (speed lines:1.2), motion lines, angry, glaring, clenched teeth, "
    + NOCHE
    + ", dynamic angle, cowboy shot",
    "weapon, sword, spear",
    "832x1216",
    "media",
    [
        "La misma Boudica del capítulo 1: mujer madura, melena roja larga y suelta, cubierta.",
        "El puño ya en movimiento, con líneas de velocidad.",
        "Sin armas: pega con el puño.",
    ],
    "La dirección pide líneas de velocidad.",
)
add(
    12,
    "p4.3",
    "El puño atraviesa humo",
    "Su puño atraviesa al Falso Tobías, que se deshace en humo negro antes de completar el golpe: era solo una proyección. «Cobardes. Ni siquiera pelean con cuerpos de verdad.»",
    ["boudica", "cambiantes"],
    "boudica",
    BOU_ROPA
    + ", (punching:1.3), fist, (fist passing through a figure that bursts into black smoke:1.3), (black smoke:1.2), disintegration, dissolving figure, (ink splatter:1.1), impact, motion lines, angry, glaring, "
    + NOCHE
    + ", horizontal composition, cowboy shot",
    "blood, gore, weapon",
    "1216x832",
    "dificil",
    [
        "Boudica pegando: el puño entra en una figura que revienta en humo negro.",
        "Humo negro, no sangre.",
        "Salpicadura de tinta (la pide la dirección).",
    ],
    "La onomatopeya FSSHH va al maquetar. La figura que se deshace no lleva cara (es humo): por eso no se pide la de Tobías.",
    solo_focus=True,
)

# =============================================================== PÁGINA 5
add(
    13,
    "p5.1",
    "Una docena de Nereas, una docena de Alejandros",
    "Más siluetas cambian de rostro a la vez: una docena de «Nereas», una docena de «Alejandros», incluso copias de Boudica, todas avanzando y hablando a la vez, un caos de voces superpuestas.",
    ["cambiantes"],
    None,
    "(crowd:1.2), (clones:1.2), many copies of the same few people, (old women with grey hair buns:1.1), (men with shoulder-length wavy light brown hair and purple cloaks:1.1), (tall women with long wild red hair:1.1), (same empty smile on every face:1.2), open mouth, talking, chaos, overlapping figures, (distortion:1.1), "
    + FORT
    + ", "
    + NOCHE
    + ", wide shot, horizontal composition",
    CUBRIR + ", blood, gore, " + ARQUI + ", looking at viewer",
    "1344x768",
    "dificil",
    [
        "Que se reconozcan grupos de copias: ancianas de moño gris, hombres de manto morado, mujeres de melena roja.",
        "Todas con la misma sonrisa vacía, hablando.",
        "Mujeres cubiertas.",
    ],
    "La onomatopeya ZAWA ZAWA y la cartela van al maquetar. Sin cara de referencia: no se puede dar a la vez la de Nerea, la de Alejandro y la de Boudica. El modelo no cuenta «una docena»: acepte varios de cada uno.",
    cabeza="multiple boys, multiple girls, safe",
)
add(
    14,
    "p5.2",
    "Alejandro entre copias de sí mismo",
    "Alejandro, rodeado de copias de sí mismo, con una expresión de disgusto genuino: «Qué manera más patética de hacer la guerra. Ni siquiera se atreven a mostrar su propia cara.»",
    ["alejandro_magno", "cambiantes"],
    "alejandro_magno",
    ALE_ROPA
    + ", (disgust:1.2), frown, v-shaped eyebrows, looking to the side, (surrounded by identical copies of himself:1.3), multiple persona, clones, the copies smiling emptily, "
    + NOCHE
    + ", horizontal composition, cowboy shot",
    ARQUI,
    "1344x768",
    "dificil",
    [
        "El del centro con cara de disgusto; las copias con sonrisa vacía.",
        "Todas las copias con su misma cara, armadura blanca y manto morado.",
        "Hombre adulto, nada de muchacha.",
    ],
    "La cara de referencia de Alejandro se pega a todas las caras de la imagen, y aquí eso ayuda: las copias tienen que ser él. Lleva 'solo focus' porque hay gente alrededor. Del negativo común se quita 'multiple views', que pelearía con las copias.",
    solo_focus=True,
    quitar_neg=("multiple views",),
)
add(
    15,
    "p5.3",
    "La falsa Juana reza",
    "Una copia de Juana de Arco se acerca a la Juana real, con las manos juntas en la misma pose exacta de oración: «Las voces han vuelto. Me están diciendo que la verdadera enemiga eres tú.»",
    ["juana_de_arco", "cambiantes"],
    None,
    "young woman, adult, tomboy, very short hair, boyish haircut, black hair, messy hair, singed hair ends, thick eyebrows, plain peasant face, short stature, slender, "
    + JUA_ROPA
    + ", (two identical women facing each other:1.3), multiple persona, (one with own hands together in prayer and an empty smile:1.2), (the other serious and still:1.1), profile, "
    + NOCHE
    + ", dark background, horizontal composition, upper body",
    "cleavage, revealing clothes, large breasts, bikini armor, midriff, loli, makeup, lipstick, long hair, medium hair, bob cut, blunt bangs, hime cut, heraldry, fleur-de-lis, white aura",
    "1344x768",
    "dificil",
    [
        "Dos Juanas iguales frente a frente, de perfil.",
        "Una con las manos juntas rezando y sonrisa vacía (la falsa); la otra seria, quieta.",
        "Pelo negro muy corto, armadura blanca sin heráldica; mujeres adultas.",
    ],
    "Dos veces la misma persona: lleva la cara de referencia de Juana, que se pega a las dos, y los rasgos de su ficha sin el 'solo'. Sin luz todavía: la luz sale en p6.2. Del negativo común se quita 'multiple views', que pelearía con las dos Juanas.",
    cabeza="2girls, safe",
    ref="juana_de_arco",
    quitar_neg=("multiple views",),
)

# =============================================================== PÁGINA 6
add(
    16,
    "p6.1",
    "Juana no mueve un músculo",
    "La Juana real la mira, sin mover un músculo: «Mis voces se callaron hace un rato. Si las tuyas siguen hablando, entonces tú no eres yo.»",
    ["juana_de_arco"],
    "juana_de_arco",
    JUA_ROPA
    + ", expressionless, (staring:1.2), cold eyes, closed mouth, looking to the side, "
    + NOCHE
    + ", dark background, upper body",
    "white aura, smile",
    "832x1216",
    "facil",
    [
        "La misma Juana del capítulo 1: pelo negro muy corto, armadura blanca, mujer joven adulta.",
        "Quieta, mirada fija y fría.",
        "Sin luz todavía.",
    ],
    "Primer plano.",
)
add(
    17,
    "p6.2",
    "La luz en la mano de Juana",
    "Estalla en la mano de Juana una luz blanca: el primer destello visible de su Eco Primordial, la Voz Inquebrantable, activándose sin que ella sepa todavía cómo llamarlo.",
    ["juana_de_arco"],
    None,
    "close-up, (hand focus:1.2), open hand, palm, (bright white light bursting from the palm:1.3), glowing hand, light rays, radiance, white plate armor gauntlet, armored arm, night, dark background, vertical composition",
    "fire, flames, magic circle, runes, sword, face",
    "832x1216",
    "media",
    [
        "Una mano con guantelete de armadura blanca y una luz blanca que estalla en la palma.",
        "Luz, no fuego.",
        "Cinco dedos.",
    ],
    "La onomatopeya SHIIING va al maquetar. Solo la mano: no lleva cara de referencia.",
    cabeza="solo, safe",
)
add(
    18,
    "p6.3",
    "La falsa Juana grita con voz propia",
    "La luz atraviesa a la Falsa Juana, que grita con una voz que ya no imita a nadie —una voz propia, de dolor genuino— antes de disolverse.",
    ["juana_de_arco", "cambiantes"],
    None,
    "young woman, adult, very short hair, black hair, "
    + JUA_ROPA
    + ", (screaming:1.3), open mouth, (pain:1.2), (pierced by a beam of white light:1.3), light rays, (body dissolving into black smoke:1.2), disintegration, cracks of light on her face, "
    + NOCHE
    + ", dark background, horizontal composition, upper body",
    "cleavage, revealing clothes, large breasts, bikini armor, midriff, loli, long hair, heraldry, fleur-de-lis, blood, gore",
    "1216x832",
    "dificil",
    [
        "La copia de Juana gritando de dolor de verdad, atravesada por un haz de luz blanca.",
        "Se deshace en humo negro.",
        "Sin sangre.",
    ],
    "La onomatopeya ¡AAAAGH! va al maquetar. Lleva la cara de referencia de Juana: la copia tiene su cara.",
    cabeza="1girl, safe, solo",
    ref="juana_de_arco",
)

# =============================================================== PÁGINA 7
add(
    19,
    "p7.1",
    "Catalina se detiene: cálculo",
    "Catalina, en medio del caos de rostros duplicados, se detiene un instante: no por miedo, sino por cálculo.",
    ["catalina_de_erauso", "cambiantes"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", standing still, calm, serious, (narrowed eyes:1.1), thinking, closed mouth, (surrounded by a crowd of identical smiling faces:1.2), bald pale figures, "
    + NOCHE
    + ", cowboy shot",
    "scared",
    "832x1216",
    "media",
    [
        "Catalina quieta en medio de la multitud de caras iguales.",
        "Cara de cálculo, no de miedo.",
        "Su cara de siempre: pelo corto, cicatriz, sombrero.",
    ],
    "Su pensamiento va en globo de pensamiento.",
    solo_focus=True,
)
add(
    20,
    "p7.2",
    "La mirada cambia",
    "Cierra los ojos un segundo. Cuando los abre, algo en su mirada ha cambiado: más aguda, más fría, capaz de ver más allá de la superficie de cada rostro.",
    ["catalina_de_erauso"],
    "catalina_de_erauso",
    CAT_ROPA_CERCA
    + ", close-up, portrait, (sharp eyes:1.3), cold eyes, intense stare, (eye focus:1.1), serious, closed mouth, (emphasis lines:1.2), "
    + NOCHE
    + ", dark background",
    "smile, glowing eyes",
    "832x1216",
    "facil",
    [
        "Primer plano de la cara: mirada aguda y fría.",
        "Cicatriz en la ceja visible.",
        "Líneas de foco.",
    ],
    "La dirección pide líneas de foco. 'glowing eyes' va en el negativo: el cambio es de mirada, no un poder que brille.",
)
clave(
    21,
    "p7.3",
    ref="catalina_de_erauso",
    # 09-10-2026: en p7.1 (tanda b, 2291-2293) la cara de referencia de Catalina se pegó a todas las caras
    # de alrededor y salió rodeada de copias de sí misma. Aquí pasaría igual con «identical smiling figures,
    # same face»: las copias van borrosas y sin rasgos, que no tienen cara donde pegarle la suya.
    cambiar=[
        (
            "(surrounded by crowd of identical smiling figures:1.2), same face, ",
            "(surrounded by blurry bald figures in grey cloth:1.2), (faceless background figures:1.2), ",
        )
    ],
    neg_mas="clones, multiple girls, multiple hats, floating head",
)

# =============================================================== PÁGINA 8
add(
    22,
    "p8.1",
    "El Cambiante líder retrocede",
    "Uno de los Cambiantes, el líder del grupo de infiltración, retrocede al notar que Catalina no falla ni un solo golpe: «Imposible. Nuestros rostros son perfectos.»",
    ["cambiantes", "catalina_de_erauso"],
    None,
    "bald, pale skin, smooth skin, wrapped in grey cloth, grey robes, (identical generic pretty face:1.2), empty smile, blank eyes, (stepping back:1.2), recoiling, (surprised:1.1), raised hand, (emphasis lines:1.2), (a slender woman in a wide-brimmed hat and dark doublet holding a rapier in the foreground, seen from behind:1.1), (identical figures falling into black smoke around them:1.1), "
    + NOCHE
    + ", horizontal composition, cowboy shot",
    "blood, gore, monster, zombie",
    "1216x832",
    "dificil",
    [
        "El líder: la misma figura calva y pálida, retrocediendo, con la sonrisa a punto de romperse.",
        "Catalina de espaldas en primer plano, con la ropera.",
        "Alrededor, copias deshaciéndose en humo.",
    ],
    "Foco en el Cambiante (la dirección). Sin cara de referencia: la del líder es la cara genérica.",
    cabeza="1other, solo focus, safe",
)
add(
    23,
    "p8.2",
    "Todo el que finge, duda",
    "Catalina se detiene frente a él, sin bajar la guardia: «Sus rostros son perfectos. Pero ustedes no dudan nunca, y todo el que finge de verdad, duda. Aunque sea un instante. Aunque sea solo por dentro.»",
    ["catalina_de_erauso", "cambiantes"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", "
    + CAT_ARMAS
    + ", (en garde:1.2), rapier pointed forward, guarded, serious, cold eyes, parted lips, talking, looking ahead, "
    + NOCHE
    + ", dark background, cowboy shot",
    "smile",
    "832x1216",
    "media",
    [
        "En guardia, la ropera apuntando al frente y la daga en la izquierda.",
        "Habla seria, sin bajar la guardia.",
        "Su misma cara.",
    ],
    "El líder queda fuera de cuadro, hacia donde ella apunta.",
)
add(
    24,
    "p8.3",
    "Por primera vez, inseguridad",
    "El Cambiante Líder, por primera vez, muestra una expresión que no es la sonrisa vacía de siempre: algo parecido a la inseguridad real.",
    ["cambiantes"],
    None,
    "bald, pale skin, smooth skin, wrapped in grey cloth, (generic pretty face:1.2), close-up, portrait, (uncertain:1.2), worried, (trembling lips:1.1), sweat, nervous sweating, wavering eyes, frown, "
    + NOCHE
    + ", dark background",
    "smile, blood, gore, monster",
    "832x1216",
    "media",
    [
        "La cara genérica y lisa del líder, ahora sin sonrisa, insegura.",
        "Nada monstruoso.",
        "Primer plano.",
    ],
    "Sin texto. Sin cara de referencia.",
    cabeza="1other, solo, safe",
)

# =============================================================== PÁGINA 9
add(
    25,
    "p9.1",
    "Musashi contra tres",
    "En otro extremo del anillo, Musashi se enfrenta a tres Cambiantes a la vez, moviéndose entre ellos con una economía de movimiento perfecta.",
    ["miyamoto_musashi", "cambiantes"],
    "miyamoto_musashi",
    MUS_ROPA
    + ", dual wielding, katana, wakizashi, (fighting stance:1.2), calm, expressionless, (three bald pale figures in grey cloth surrounding him:1.2), identical faces, "
    + FORT
    + ", "
    + NOCHE
    + ", full body",
    "japanese armor, helmet, blood",
    "832x1216",
    "media",
    [
        "Musashi con las dos espadas, tranquilo.",
        "Tres figuras iguales, calvas y pálidas, alrededor.",
        "Sin armadura.",
    ],
    "Lleva 'solo focus' porque hay tres alrededor. Su negativo de hombre ('1girl') no estorba: los Cambiantes no son mujeres.",
    solo_focus=True,
)
add(
    26,
    "p9.2",
    "No necesito saber cuál es real",
    "Musashi piensa: «No necesito saber cuál es real. Solo necesito que ninguno de los tres termine su ataque.»",
    ["miyamoto_musashi"],
    "miyamoto_musashi",
    MUS_ROPA
    + ", (half-closed eyes:1.1), focused, calm, expressionless, holding sword, "
    + NOCHE
    + ", dark background, upper body",
    "japanese armor, helmet",
    "832x1216",
    "facil",
    ["Primer plano, mirada concentrada y tranquila.", "Su cara del capítulo 1."],
    "El pensamiento va en globo de pensamiento.",
)
add(
    27,
    "p9.3",
    "Tres cortes en un paso",
    "Tres cortes, uno por cada Cambiante, todos en el tiempo que le tomaría a un hombre normal dar un solo paso.",
    ["miyamoto_musashi", "cambiantes"],
    "miyamoto_musashi",
    MUS_ROPA
    + ", katana, (dashing:1.2), (three slashes:1.3), sword slash, slashing, afterimage, (three bald pale figures being cut and bursting into black smoke:1.2), (speed lines:1.3), motion lines, "
    + NOCHE
    + ", full body, horizontal composition",
    "japanese armor, helmet, blood, gore",
    "1344x768",
    "dificil",
    [
        "Tres cortes a la vez, con líneas de velocidad e imagen remanente.",
        "Los tres Cambiantes reventando en humo negro, sin sangre.",
        "Musashi reconocible: moño, kimono índigo.",
    ],
    "La onomatopeya ZAS ZAS ZAS y la cartela van al maquetar.",
    solo_focus=True,
)

# =============================================================== PÁGINA 10
add(
    28,
    "p10.1",
    "Alejandro siente el mapa",
    "Alejandro, rodeado, cierra los ojos un instante y por primera vez extiende su percepción más allá de su cuerpo: siente la posición de Musashi, de Boudica, de Juana, de Catalina, como marcados en un mapa dentro de su cabeza. «¿Qué... es esto?»",
    ["alejandro_magno"],
    "alejandro_magno",
    ALE_ROPA
    + ", close-up, (closed eyes:1.3), concentrating, sweat, serious, (faint glowing lines spreading around his head:1.1), (distortion:1.1), "
    + NOCHE
    + ", dark background, horizontal composition",
    "smile, open eyes",
    "1344x768",
    "media",
    [
        "Ojos cerrados, concentrado.",
        "Algo de distorsión o líneas tenues alrededor, como un mapa que se abre.",
        "Su cara de siempre, hombre adulto.",
    ],
    "La dirección pide distorsión. El «mapa en la cabeza» no se puede dibujar literal: se pidieron líneas tenues que salen de su cabeza; si quedan raras, quitar esa etiqueta y dejar solo los ojos cerrados.",
)
add(
    29,
    "p10.2",
    "¡Boudica, a tu izquierda!",
    "Abre los ojos y por un instante ve el campo de batalla entero. Grita: «¡Boudica, a tu izquierda! ¡Musashi, el del centro es el líder, el resto son copias!»",
    ["alejandro_magno", "boudica", "miyamoto_musashi", "cambiantes"],
    "alejandro_magno",
    ALE_ROPA
    + ", (shouting:1.2), open mouth, wide-eyed, (pointing:1.2), (wide battlefield behind him:1.2), crowd of identical bald figures, (a tall woman with long wild red hair fighting in the distance:1.0), "
    + FORT
    + ", "
    + NOCHE
    + ", horizontal composition, cowboy shot",
    "smile, " + ARQUI,
    "1344x768",
    "dificil",
    [
        "Alejandro gritando y señalando, en primer plano.",
        "Detrás, el campo de batalla con figuras iguales.",
        "Su cara de siempre.",
    ],
    "Boudica va lejos, pequeña, y Musashi sin rasgos. Del negativo de Alejandro se quitan '1girl, female', que borrarían a Boudica; se quedan 'feminine, androgynous, bishounen, genderswap', que cuidan su cara (lo mismo que en p12.2 del capítulo 1). Lleva 'solo focus'.",
    solo_focus=True,
    quitar_neg=("1girl", "female"),
)
add(
    30,
    "p10.3",
    "Boudica gira a tiempo",
    "Boudica, sorprendida por la exactitud de la advertencia, gira justo a tiempo para interceptar a un Cambiante que se le acercaba por la espalda. «¿Cómo sabes eso?» —«No lo sé. Pero lo sé.»",
    ["boudica", "cambiantes", "alejandro_magno"],
    "boudica",
    BOU_ROPA
    + ", (turning around:1.2), (punching:1.2), fist, surprised, open mouth, (a bald pale figure in grey cloth being hit by her fist:1.2), impact, (speed lines:1.2), motion lines, "
    + NOCHE
    + ", horizontal composition, cowboy shot",
    "weapon, sword, spear, blood",
    "1344x768",
    "media",
    [
        "Boudica girando y pegándole al Cambiante que venía por la espalda.",
        "Cara de sorpresa.",
        "Líneas de velocidad.",
    ],
    "La onomatopeya ¡PAM! va al maquetar. Alejandro queda fuera de cuadro: su respuesta entra en globo.",
    solo_focus=True,
)

# =============================================================== PÁGINA 11
add(
    31,
    "p11.1",
    "Todos sobre el líder",
    "Con la información de Alejandro, el grupo entero converge sobre el Cambiante Líder, dejando el resto de las copias sin nadie que las coordine.",
    [
        "alejandro_magno",
        "miyamoto_musashi",
        "boudica",
        "juana_de_arco",
        "catalina_de_erauso",
        "cambiantes",
    ],
    None,
    "(group of warriors converging on one bald pale figure in grey cloth in the center:1.3), surrounding, charging, "
    + MIN["alejandro_magno"]
    + ", "
    + MIN["miyamoto_musashi"]
    + ", "
    + MIN["boudica"]
    + ", "
    + MIN["juana_de_arco"]
    + ", "
    + MIN["catalina_de_erauso"]
    + ", (scattered identical figures standing confused in the background:1.1), (speed lines:1.1), "
    + FORT
    + ", "
    + NOCHE
    + ", wide shot, from above, horizontal composition",
    CUBRIR + ", heraldry, fleur-de-lis, blood, gore, looking at viewer, " + ARQUI,
    "1216x832",
    "dificil",
    [
        "Cinco guerreros distintos cerrando el círculo sobre una figura calva en el centro.",
        "Que se distingan: manto morado, dos espadas, melena roja, armadura blanca, sombrero de ala ancha.",
        "Copias quietas y confundidas al fondo.",
    ],
    "Viñeta de grupo: nadie lleva bloque fijo ni cara de referencia (igual que la de los veinte del capítulo 1). Si no salen distinguibles, va con mapa de composición.",
    cabeza="multiple boys, multiple girls, safe",
)
add(
    32,
    "p11.2",
    "Era una prueba",
    "El Cambiante Líder, acorralado, retrocede hacia el borde del anillo: «Esto no era una invasión. Era una prueba. Loki quería saber si ya sabían mentirse entre ustedes mismos, antes de que él tuviera que hacerlo por ustedes.»",
    ["cambiantes"],
    None,
    CAMB
    + ", (stepping back:1.2), cornered, (back against the stone wall of the fortress:1.2), parted lips, talking, "
    + NOCHE
    + ", full body",
    "blood, gore, monster",
    "832x1216",
    "media",
    [
        "El líder acorralado contra la muralla, retrocediendo.",
        "Sigue con la cara genérica; puede volver a sonreír apenas.",
        "Nada monstruoso.",
    ],
    "Sin cara de referencia.",
    cabeza="1other, solo, safe",
)
add(
    33,
    "p11.3",
    "Dile a Loki",
    "Catalina se detiene frente a él con una calma helada: «Dile a Loki que la próxima vez que quiera robarnos la cara, tendrá que venir él mismo a intentarlo.»",
    ["catalina_de_erauso", "cambiantes"],
    "catalina_de_erauso",
    CAT_ROPA_CERCA
    + ", rapier, calm, (cold eyes:1.2), icy stare, parted lips, talking, looking ahead, "
    + NOCHE
    + ", dark background, upper body",
    "smile",
    "832x1216",
    "facil",
    ["Calma helada, mirada fría.", "Su misma cara.", "Primer plano."],
    "El líder queda fuera de cuadro.",
)

# =============================================================== PÁGINA 12
add(
    34,
    "p12.1",
    "La última sonrisa vacía",
    "El Cambiante Líder sonríe, una última vez, con la sonrisa vacía original: «Él ya sabe eso. Por eso no vino.»",
    ["cambiantes"],
    None,
    "bald, pale skin, smooth skin, wrapped in grey cloth, (identical generic pretty face:1.2), close-up, portrait, (empty smile:1.3), closed-mouth smile, blank eyes, uncanny, (wisps of black smoke at the edges:1.1), "
    + NOCHE
    + ", dark background",
    "blood, gore, monster",
    "832x1216",
    "facil",
    [
        "La sonrisa vacía de siempre, en primer plano.",
        "Empieza a soltar humo negro por los bordes.",
    ],
    "Sin cara de referencia.",
    cabeza="1other, solo, safe",
)
add(
    35,
    "p12.2",
    "El anillo vacío",
    "Se disuelve en humo negro, igual que el resto de las copias, dejando el anillo de Fortaleza Cero vacío de enemigos por primera vez desde que empezó el capítulo.",
    ["cambiantes"],
    None,
    "(trails of black smoke rising from the empty ring:1.3), (last figures disintegrating into black smoke:1.1), disintegration, empty stone ring, cracked stone floor, "
    + FORT
    + ", "
    + NOCHE
    + ", wide shot, vertical composition",
    "1girl, 1boy, fire, flames, gothic architecture, cathedral, spires, dome, statue",
    "832x1216",
    "media",
    [
        "Humo negro subiendo donde estaban las copias.",
        "El anillo quedando vacío.",
        "Cielo sin estrellas.",
    ],
    "La onomatopeya FSHHH va al maquetar. La dirección la pone ancha; en la maqueta va vertical, al lado de p12.1, porque p12.3 necesita el ancho. Sin 'no humans': se ven las últimas figuras deshaciéndose.",
    cabeza="scenery, safe",
)
add(
    36,
    "p12.3",
    "Se miran por primera vez",
    "Silencio. Los veinte —los que pelearon y los que miraron de lejos— se miran entre sí, respirando agitados, todavía sin conocerse, pero habiendo peleado juntos por primera vez.",
    [
        "alejandro_magno",
        "juana_de_arco",
        "miyamoto_musashi",
        "boudica",
        "catalina_de_erauso",
        "ejercito_humano",
    ],
    None,
    "(group of warriors from different historical eras:1.3), standing, scattered, (looking at another:1.3), (facing another:1.2), exhausted, out of breath, sweat, tired, silence, "
    + MIN["alejandro_magno"]
    + ", "
    + MIN["catalina_de_erauso"]
    + ", "
    + MIN["boudica"]
    + ", "
    + MIN["juana_de_arco"]
    + ", "
    + MIN["miyamoto_musashi"]
    + ", each in different armor and clothes, "
    + FORT
    + ", "
    + NOCHE
    + ", wide shot, horizontal composition",
    CUBRIR
    + ", heraldry, fleur-de-lis, looking at viewer, facing viewer, crowd, army, smile, "
    + ARQUI,
    "1216x832",
    "dificil",
    [
        "Que se miren entre ellos, no a la cámara.",
        "Cansados, respirando agitados.",
        "Épocas distintas.",
    ],
    "Es la misma situación que la página completa de los veinte del capítulo 1 (p11.1): ahí 'facing viewer' se les pegó a todos y por eso aquí va 'looking at viewer, facing viewer' en el negativo desde el principio. Si se amontonan o sobran, va con el mapa de p11.1 puesto en horizontal.",
    cabeza="multiple boys, multiple girls, safe",
)

# =============================================================== PÁGINA 13
add(
    37,
    "p13.1",
    "Alivio y preocupación",
    "Nerea, con Tobías (el real) a su lado, observa la escena con una mezcla de alivio y preocupación: «Sobrevivieron a una prueba. Loki no suele enviar pruebas que espera que alguien pase.»",
    ["archivista_nerea", "tobias"],
    "archivista_nerea",
    NER_ROPA
    + ", empty hands, worried, relieved, serious, parted lips, talking, looking afar, (a thin young man with messy brown hair in a plain tunic standing beside her:1.2), "
    + FORT
    + ", "
    + NOCHE
    + ", horizontal composition, cowboy shot",
    "",
    "1216x832",
    "media",
    [
        "La misma Nerea (anciana de moño gris), preocupada, sin libro (se deshizo en el capítulo 1, p10.2).",
        "Tobías a su lado: joven delgado de pelo castaño revuelto.",
        "Miran hacia el anillo.",
    ],
    "Dos personajes: Nerea lleva su bloque y su cara; Tobías va con pocos rasgos. El bloque empieza con '1girl, 1boy' (sin 'solo'), y del negativo de Nerea se quita 'young', que borraría al joven. Si la cara de Nerea se le pega a él, se componen por separado.",
    cambiar_bloque=("1girl, safe, solo,", "1girl, 1boy, safe,"),
    quitar_neg=("young",),
)
add(
    38,
    "p13.2",
    "Esto no es normal",
    "Alejandro, todavía procesando ese mapa mental fugaz que le dio la posición exacta de sus compañeros: «Esto que sentí. Esto no es normal, ni siquiera para mí.»",
    ["alejandro_magno"],
    "alejandro_magno",
    ALE_ROPA
    + ", close-up, serious, thinking, looking down, (furrowed brow:1.1), sweat, closed mouth, "
    + NOCHE
    + ", dark background, upper body",
    "smile",
    "832x1216",
    "facil",
    ["Pensativo, mirando hacia abajo.", "Su cara de siempre."],
    "El pensamiento va en globo de pensamiento.",
)
add(
    39,
    "p13.3",
    "¿Le pasa seguido eso?",
    "Catalina, limpiando su arma, mira a Alejandro de reojo: «Usted gritó nombres y direcciones que no debería haber podido saber. ¿Le pasa seguido eso?»",
    ["catalina_de_erauso", "alejandro_magno"],
    "catalina_de_erauso",
    CAT_ROPA
    + ", (cleaning sword with a cloth:1.3), rapier, (side glance:1.2), looking to the side, calm, parted lips, talking, "
    + NOCHE
    + ", dark background, cowboy shot",
    "smile",
    "832x1216",
    "media",
    ["Limpiando la ropera con un trapo.", "Mirada de reojo, hacia un lado.", "Su misma cara."],
    "Alejandro queda fuera de cuadro: su respuesta entra en globo.",
)

# =============================================================== PÁGINA 14
clave(
    40,
    "p14.1",
    cambiar=(("a samurai with topknot", "a tall man in a dark kimono holding two swords"),),
    neg_mas="looking at viewer, facing viewer, " + ARQUI_CORTA,
    nota_extra="CAMBIOS en el capítulo 2: 'a samurai with topknot' pasa a 'a tall man in a dark kimono holding two swords', porque en el capítulo 1 el moño de Musashi se le pegaba al del centro; y al negativo se agregan 'looking at viewer, facing viewer' (en los grupos, todos terminan mirando a cámara) y la arquitectura inventada.",
)

# ------------------------------------------------------------------ comprobaciones y salida
ids = [v["id"] for v in V]
esperados = list(DIR.keys())
assert ids == esperados, (set(esperados) - set(ids), set(ids) - set(esperados))
assert len(V) == 40
for v in V:
    assert "?" not in v["prompt"], v["id"]

json.dump(
    V,
    open(os.path.join(AQUI, "vinetas_cap2.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)

ARTE = os.path.join(AQUI, "arte")
trabajos = []
for v in V:
    w, h = (int(x) for x in v["resolucion"].split("x"))
    t = {
        "id": "c02_" + v["id"],
        "prompt": v["prompt"],
        "negative": v["negativo"],
        "width": w,
        "height": h,
        "seeds": [v["semilla"], v["semilla"] + 1, v["semilla"] + 2],
        "out_dir": os.path.join(ARTE, "c02_" + v["id"]),
        "nota": v["titulo_es"] + ". " + v["nota_es"],
    }
    if v["ref"]:
        if v["ref"] in REF:
            ruta, recorte = REF[v["ref"]]
            t.update(
                ref_image=ruta,
                ref_crop=recorte,
                ref_gray=True,
                ref_scale=0.4,
                ref_weights="plus-face",
            )
    trabajos.append(t)
# Tanda a: todo lo que no lleva la cara de Catalina (se puede dibujar ya). Tanda b: lo de Catalina,
# solo cuando su cara de referencia está escogida (catalina_ref.json).
cat = {"c02_" + v["id"] for v in V if v["ref"] == "catalina_de_erauso"}
a = [t for t in trabajos if t["id"] not in cat]
b = [t for t in trabajos if t["id"] in cat]
json.dump(
    a,
    open(os.path.join(AQUI, "gen", "trabajos_cap2_a.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)
if "catalina_de_erauso" in REF:
    json.dump(
        b,
        open(os.path.join(AQUI, "gen", "trabajos_cap2_b.json"), "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=1,
    )
print(
    f"{len(V)} viñetas · tanda a: {len(a)} ({3 * len(a)} candidatas) · tanda b (Catalina): {len(b)} "
    + ("lista" if "catalina_de_erauso" in REF else "en espera de su cara")
)
