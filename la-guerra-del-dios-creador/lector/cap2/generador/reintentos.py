"""Reintentos del capítulo 2: las viñetas cuya primera tanda (a o b) no sirvió.

Escribe gen/trabajos_cap2_c.json. Cada reintento parte del trabajo original (gen/trabajos_cap2_a.json
o _b.json), con el id terminado en «r» y una nota que dice qué falló y qué se cambia. Las razones
quedan además en decisiones_vinetas.json del capítulo.

Uso:  python3 reintentos.py
"""

import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
ORIG = {}
for f in ("trabajos_cap2_a.json", "trabajos_cap2_b.json"):
    p = os.path.join(AQUI, "gen", f)
    if os.path.exists(p):
        ORIG.update({t["id"]: t for t in json.load(open(p, encoding="utf-8"))})
SUF = "(monochrome:1.2), (greyscale:1.2), manga, comic, screentones, hatching \\(texture\\), crosshatching, ink \\(medium\\), traditional media, dark fantasy manga style, seinen illustration, dramatic chiaroscuro lighting, heavy ink shading, detailed linework, cinematic composition, high contrast"

R = []


def reintento(vid, semillas, nota, prompt=None, negativo_mas="", sufijo="r", **cambios):
    t = dict(ORIG["c02_" + vid])
    t["id"] = "c02_" + vid + sufijo
    t["seeds"] = semillas
    if prompt:
        t["prompt"] = prompt
    if negativo_mas:
        t["negative"] = t["negative"] + ", " + negativo_mas
    if cambios.pop(
        "sin_ref", False
    ):  # sin cara de referencia (IP-Adapter): ver la nota de cada uno
        for k in ("ref_image", "ref_crop", "ref_gray", "ref_scale", "ref_weights"):
            t.pop(k, None)
    t.update(cambios)
    t["nota"] = nota
    R.append(t)


# p1.1 — en la tanda a (2111-2113) la multitud salió diminuta en el horizonte, o con una figura
# encapuchada con halo en el centro, o con tres soles. Se usa la indicación de la splash final del
# capítulo 1 (c01_p14.1, escogida la semilla 1011), que sí dio la multitud cercana de figuras calvas
# envueltas en tela: el guion dice «retomamos donde termina el capítulo 1». Se le agrega la fortaleza
# hacia la que avanzan y, al negativo, soles, halos y la figura sola en el centro.
reintento(
    "p1.1",
    [1011, 2114, 2115],
    "Reintento de p1.1. Tanda a (2111-2113): la multitud diminuta en el horizonte, una figura encapuchada con halo en el centro, tres soles. Aquí va la indicación de la splash final del capítulo 1 (c01_p14.1, escogida 1011), que sí dio la multitud cercana de figuras calvas y envueltas en tela («retomamos donde termina el capítulo 1»), con la fortaleza a la que avanzan; en el negativo, soles, halos, la capucha y «solo» (la figura sola en el centro). La semilla 1011 es la de aquella splash (a otra resolución sale otra imagen). Además, mapa de composición de una multitud que avanza de lejos (gen/mapas/mapa_multitud.py --lejos), con control suave (0,45 hasta el 55 %).",
    prompt="multiple others, safe, (dozens of identical humanoid figures:1.3), (same face:1.2), identical smiling faces, empty smile, generic pretty face, bald, wrapped in grey cloth, walking slowly, unhurried, approaching, (ancient ring-shaped stone fortress in the distance:1.1), desert, cracked earth, blowing sand, night, black sky, horror \\(theme\\), dread, wide shot, horizontal composition, "
    + SUF,
    negativo_mas="sun, moon, halo, eclipse, solo, hood",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p1.1_depth.png"),
    control_scale=0.45,
    control_end=0.55,
)

# p1.3 — en la tanda a (2131-2133) no salió ningún círculo: piedra agrietada y rayos de luz. Lo mismo
# pasó en el capítulo 1 con los veinte círculos, que solo salieron con un mapa de composición. Aquí
# va un mapa de un solo aro de tiza visto desde arriba (gen/mapas/mapa_p1.3.py).
reintento(
    "p1.3",
    [2134, 2135, 2136],
    "Reintento de p1.3. Tanda a (2131-2133): no salió ningún círculo (piedra agrietada y rayos de luz). Va con mapa de composición (gen/mapas/mapa_p1.3.py): un solo aro de tiza en el centro, visto desde arriba en diagonal, con piso alrededor; control 0,55 hasta el 60 % de los pasos. El brillo débil lo pone el texto.",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p1.3_depth.png"),
    control_scale=0.55,
    control_end=0.6,
)

# p3.1 — en la tanda a (2171-2173) no salió una multitud: cabezas flotando, una cara gigante en el
# cielo, una figura sola en medio. Va con mapa de una multitud en filas, de frente, con la primera
# fila cerca (gen/mapas/mapa_multitud.py), «crowd» al principio y sin «horror (theme)», que empujaba
# a lo abstracto. 2172 tenía la cara que se busca (calvos, pálidos, la misma cara): de ahí se toma.
o = ORIG["c02_p3.1"]["prompt"]
nuevo_p3 = o.replace("multiple others, safe, ", "6+others, crowd, safe, ").replace(
    "horror \\(theme\\), ", ""
)
assert nuevo_p3 != o and "horror" not in nuevo_p3
reintento(
    "p3.1",
    [2174, 2175, 2176],
    "Reintento de p3.1. Tanda a (2171-2173): no salió una multitud (cabezas flotando, una cara gigante en el cielo, una figura sola en medio); 2172 sí tenía la cara que se busca (calvos, pálidos, la misma cara). Va con mapa de composición de una multitud en filas que avanza de frente, con la primera fila cerca (gen/mapas/mapa_multitud.py); 'crowd' al principio y sin 'horror (theme)', que empujaba a lo abstracto. Control 0,5 hasta el 60 %.",
    prompt=nuevo_p3,
    negativo_mas="floating head, giant face, single figure",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p3.1_depth.png"),
    control_scale=0.5,
    control_end=0.6,
)

# p5.1 — en la tanda a (2231-2233) salieron multitudes de siluetas y paisajes raros, sin copias que se
# reconozcan. Va con mapa (gen/mapas/mapa_p5.1.py): primera fila cerca que alterna la anciana baja con
# moño, el hombre alto con hombreras y manto y la mujer alta de melena; detrás, la multitud. El prompt
# nombra las tres copias, cada una en su frase, y pide que hablen todas a la vez.
reintento(
    "p5.1",
    [2234, 2235, 2236],
    "Reintento de p5.1. Tanda a (2231-2233): multitudes de siluetas y paisajes raros, sin copias reconocibles de Nerea, Alejandro ni Boudica. Va con mapa de composición (gen/mapas/mapa_p5.1.py): una primera fila cerca que alterna la anciana baja con moño, el hombre alto con hombreras y manto y la mujer alta de melena; detrás, la multitud. El prompt nombra las tres copias y pide la misma sonrisa vacía y que hablen todas a la vez. Control 0,45 hasta el 55 %.",
    negativo_mas="mummy, bandages, stripes, mannequin, faceless",
    prompt="multiple boys, multiple girls, safe, (crowd of copies:1.3), clones, (the same three people repeated many times:1.2), (old women with grey hair in a bun and patched robes:1.2), (men with shoulder-length wavy light brown hair in white armor and purple cloaks:1.2), (tall women with long wild red hair:1.2), (the same empty smile on every face:1.3), open mouth, talking, approaching, chaos, (distortion:1.1), ancient ring-shaped stone fortress, torchlight, night, black sky, horizontal composition, "
    + SUF,
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p5.1_depth.png"),
    control_scale=0.4,
    control_end=0.45,
)

# p8.1 — en la tanda a (2321-2323) el sombrero de ala ancha de Catalina se le pegó al líder: sale una
# sola figura calva con el sombrero (y a veces la ropera). Va el líder solo, retrocediendo, entre copias
# que se deshacen en humo; Catalina queda fuera de cuadro (su presencia la dice el texto, y en p8.2
# aparece ella). Sombrero y armas al negativo.
reintento(
    "p8.1",
    [2324, 2325, 2326],
    "Reintento de p8.1. Tanda a (2321-2323): el sombrero de ala ancha de Catalina se le pegó al líder (una sola figura calva con sombrero y ropera). Va el líder solo, retrocediendo con la mano en alto, entre copias que se deshacen en humo negro; Catalina queda fuera de cuadro (aparece en p8.2). Sombrero y armas al negativo.",
    prompt="1other, solo focus, safe, bald, pale skin, smooth skin, wrapped in grey cloth, grey robes, (identical generic pretty face:1.2), blank eyes, (stepping back:1.3), recoiling, (surprised:1.2), (raised hand:1.1), (emphasis lines:1.2), (identical bald figures dissolving into black smoke around him:1.2), disintegration, torchlight, night, black sky, horizontal composition, cowboy shot, "
    + SUF,
    negativo_mas="hat, wide-brimmed hat, rapier, sword, weapon",
)

# p9.1 — en la tanda a (2351-2353) Musashi salió bien, pero no los tres Cambiantes: estatuas con caras,
# cabezas en el cielo, una roca. Va con mapa (gen/mapas/mapa_p9.1.py): Musashi en el centro y tres
# figuras envueltas en tela alrededor. SIN cara de referencia: en esta máquina (sin AMX), cara y mapa
# juntos no caben en fp32 y van en bf16, unas 3 veces más lento (~55 min por versión). En un plano de
# cuerpo entero, Musashi se reconoce por el moño, la barba, el pelo largo y el kimono, que van en su bloque.
reintento(
    "p9.1",
    [2354, 2355, 2356],
    "Reintento de p9.1. Tanda a (2351-2353): Musashi bien, pero sin los tres Cambiantes (estatuas con caras, cabezas en el cielo, una roca). Va con mapa de composición (gen/mapas/mapa_p9.1.py): Musashi en el centro y tres figuras envueltas en tela alrededor (una a cada lado y una detrás). Sin cara de referencia: con la cara y el mapa juntos, esta máquina sin AMX tendría que ir en bf16, unas 3 veces más lento; en cuerpo entero lo identifican el moño, la barba, el pelo largo y el kimono de su bloque. Control 0,45 hasta el 55 %.",
    negativo_mas="statue, floating head, giant face, rock formation, mummy, bandages, stripes, mannequin, faceless",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p9.1_depth.png"),
    control_scale=0.4,
    control_end=0.45,
    sin_ref=True,
)

# p11.1 — en la tanda a (2411-2413) salieron bloques y rocas vistos desde arriba, con figuritas: ni el
# grupo ni el líder. «wide shot, from above» con «ancient ring-shaped stone fortress» empujaban a eso.
# Va con mapa (gen/mapas/mapa_p11.1.py): el grupo de espaldas, en media luna, y el líder en el centro;
# «from behind» en vez de «from above», el piso de piedra en vez de la fortaleza, y rocas al negativo.
o = ORIG["c02_p11.1"]["prompt"]
nuevo_p11 = (
    o.replace(
        "multiple boys, multiple girls, safe, ",
        "multiple boys, multiple girls, 6+others, crowd, safe, ",
    )
    .replace("ancient ring-shaped stone fortress, ", "flat stone floor, ")
    .replace("wide shot, from above, ", "wide shot, from behind, ")
)
assert (
    nuevo_p11.count("from behind") == 1 and "fortress" not in nuevo_p11 and "6+others" in nuevo_p11
)
reintento(
    "p11.1",
    [2414, 2415, 2416],
    "Reintento de p11.1. Tanda a (2411-2413): bloques y rocas vistos desde arriba, con figuritas; ni el grupo ni el líder. Va con mapa de composición (gen/mapas/mapa_p11.1.py): el grupo de espaldas a la cámara, en media luna, cada uno con su silueta (Alejandro con capa, Boudica alta, Juana más baja, Catalina con sombrero, Musashi con moño), y el líder en el centro; copias dispersas al fondo. 'from behind' en vez de 'from above', 'flat stone floor' en vez de la fortaleza, y rocas, bloques y vista aérea al negativo. Control 0,5 hasta el 60 %.",
    prompt=nuevo_p11,
    negativo_mas="rock, boulders, stone blocks, cliff, aerial view, mummy, bandages, stripes, mannequin",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p11.1_depth.png"),
    control_scale=0.5,
    control_end=0.6,
)

# p11.2 — en la tanda a (2421-2423) el líder salió de espaldas, con la cabeza negra sin cara, o de perfil
# tranquilo con un halo detrás. En esta viñeta habla («Esto no era una invasión. Era una prueba…»):
# hace falta su cara con la sonrisa vacía. Plano a media pierna, de frente, contra el pretil de piedra
# del borde del anillo, con las sombras de los guerreros cayéndole encima (están ahí, fuera de cuadro).
reintento(
    "p11.2",
    [2424, 2425, 2426],
    "Reintento de p11.2. Tanda a (2421-2423): de espaldas en un pasillo de piedra, con la cabeza negra sin cara, o de perfil tranquilo con un halo detrás; en ninguna se le ve la cara, y en esta viñeta habla. Plano a media pierna y de frente ('facing viewer', 'cowboy shot'), la sonrisa vacía, retrocediendo contra el pretil de piedra del borde del anillo, con las sombras de los guerreros cayéndole encima; espalda, capucha y halo al negativo.",
    prompt="1other, solo, safe, bald, pale skin, smooth skin, wrapped in grey cloth, grey robes, (identical generic pretty face:1.2), (empty smile:1.2), blank eyes, (facing viewer:1.2), (stepping back:1.2), cornered, (back against a low stone parapet:1.1), (shadows of people falling across him:1.1), parted lips, talking, torchlight, night, black sky, cowboy shot, "
    + SUF,
    negativo_mas="from behind, back view, hood, halo, faceless",
)

# p12.2 — en la tanda a (2451-2453), con 'scenery' y el anillo de piedra, salieron una torre entre humo
# con el cielo blanco, una imagen partida en tres franjas y un camino de piedra con una forma flotando.
# Lo que cuenta la viñeta es que el líder «se disuelve en humo negro, igual que el resto de las
# copias»: va él, deshaciéndose de los pies hacia arriba, y las copias igual al fondo. Enlaza con su
# cara de p12.1; el anillo vacío se ve en p12.3.
reintento(
    "p12.2",
    [2454, 2455, 2456],
    "Reintento de p12.2. Tanda a (2451-2453): una torre entre humo con el cielo blanco, una imagen partida en tres franjas y un camino de piedra con una forma flotando; ni el líder ni el anillo. Va el líder deshaciéndose en humo negro de los pies hacia arriba, con las copias igual al fondo (el guion: «se disuelve en humo negro, igual que el resto de las copias»); enlaza con su cara de p12.1, y el anillo vacío se ve en p12.3. Torres, pilares, escaleras y viñetas partidas al negativo.",
    prompt="1other, solo focus, safe, bald, pale skin, smooth skin, wrapped in grey cloth, (identical generic pretty face:1.1), (empty smile:1.1), (disintegrating into black smoke:1.4), (body dissolving from the feet up:1.2), black particles, wisps of black smoke rising, (identical bald figures dissolving into smoke in the background:1.1), flat stone floor, torchlight, night, black sky, cowboy shot, vertical composition, "
    + SUF,
    negativo_mas="tower, pillar, monolith, stairs, split screen, panels",
)

# p12.3 — en la tanda a (2461-2463) el sombrero de Catalina se adueñó de la viñeta: una figura sola con
# sombrero en el centro (2461, 2463) o cabezas flotando en el cielo (2462). Va con mapa
# (gen/mapas/mapa_p12.3.py): un corro suelto de siete con el centro vacío y, más atrás, los que
# miraban de lejos. «6+others, crowd» al principio, el sombrero con menos peso y sin la fortaleza.
o = ORIG["c02_p12.3"]["prompt"]
nuevo_p12 = (
    o.replace(
        "multiple boys, multiple girls, safe, ",
        "multiple boys, multiple girls, 6+others, crowd, safe, ",
    )
    .replace(
        "a slender woman in a wide-brimmed hat and dark doublet with a rapier, ",
        "(a slender woman in a wide-brimmed hat and dark doublet:0.8), ",
    )
    .replace("ancient ring-shaped stone fortress, ", "flat stone floor, ")
)
assert "6+others" in nuevo_p12 and "fortress" not in nuevo_p12 and ":0.8)" in nuevo_p12
reintento(
    "p12.3",
    [2464, 2465, 2466],
    "Reintento de p12.3. Tanda a (2461-2463): el sombrero de Catalina se adueñó de la viñeta (una figura sola con sombrero en el centro, o cabezas flotando en el cielo). Va con mapa de composición (gen/mapas/mapa_p12.3.py): un corro suelto de siete con el centro vacío y, más atrás, a los lados, los que miraban de lejos. '6+others, crowd' al principio, el sombrero con menos peso (0,8), el piso en vez de la fortaleza; cabezas flotando y figura sola al negativo. Control 0,5 hasta el 60 %.",
    prompt=nuevo_p12,
    negativo_mas="floating head, solo, lone figure, silhouette, mummy, bandages, stripes, mannequin, faceless",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p12.3_depth.png"),
    control_scale=0.4,
    control_end=0.45,
)

# p13.1 — en la tanda a (2471-2473) Nerea salió joven en dos de tres (se le quitó 'young' del negativo
# para no borrar a Tobías, y con '1girl' la IA la rejuveneció); en la que salió anciana (2473), el
# hombre de al lado era un bruto de dientes apretados, no Tobías. Más peso a la vejez, Tobías descrito
# como el joven flaco y asustadizo que es, y al negativo mujer joven, rubia, enojado, musculoso y marco.
o = ORIG["c02_p13.1"]["prompt"]
nuevo_p13 = (
    o.replace(
        "safe, old woman, elderly, wrinkles, ",
        "safe, (old woman:1.3), (elderly:1.3), (wrinkles:1.2), ",
    )
    .replace(
        "(a thin young man with messy brown hair in a plain tunic standing beside her:1.2), ",
        "(a thin timid young man with messy wavy brown hair in a plain tunic standing beside her:1.2), (he looks worried:1.1), ",
    )
    .replace("ancient ring-shaped stone fortress, ", "")
)
assert "(old woman:1.3)" in nuevo_p13 and "timid" in nuevo_p13 and "fortress" not in nuevo_p13
reintento(
    "p13.1",
    [2474, 2475, 2476],
    "Reintento de p13.1. Tanda a (2471-2473): Nerea joven en dos de tres (sin 'young' en el negativo, para no borrar a Tobías, y con '1girl', la IA la rejuveneció); en la tercera, Nerea bien (anciana, moño gris), pero el hombre de al lado era un bruto de dientes apretados, no Tobías; 2472 traía además un marco dibujado. Más peso a la vejez ('old woman', 'elderly' 1,3; 'wrinkles' 1,2), Tobías como 'thin timid young man… wavy brown hair' y preocupado, sin la fortaleza; al negativo, mujer joven, adolescente, rubia, enojado, hombre musculoso y marco.",
    prompt=nuevo_p13,
    negativo_mas="young woman, teenage girl, blonde, angry, muscular man, border, frame",
)

# p14.1 — en la tanda a (2501-2502) salieron paisajes: una roca flotante con figuritas encima y un sol
# enorme con una figura sola. Va con mapa (gen/mapas/mapa_p14.1.py): el anillo con su muro bajo al
# fondo, cielo arriba para el amanecer y el grupo sentado y de pie, de cerca a lejos. Sin la frase de la
# fortaleza (otra vez empujó al paisaje), «6+others, crowd» al principio y el sombrero con menos peso.
o = ORIG["c02_p14.1"]["prompt"]
nuevo_p14 = (
    o.replace(
        "multiple boys, multiple girls, safe, ancient ring-shaped stone fortress at dawn, ",
        "multiple boys, multiple girls, 6+others, crowd, safe, flat stone floor, low stone wall in the background, dawn, ",
    )
    .replace("scattered across the ring:1.2)", "sitting on the ground together:1.2)")
    .replace(
        "a slender figure in wide-brimmed hat and dark doublet, ",
        "(a slender figure in wide-brimmed hat and dark doublet:0.8), ",
    )
)
assert "fortress" not in nuevo_p14 and "6+others" in nuevo_p14 and ":0.8)" in nuevo_p14
reintento(
    "p14.1",
    [2504, 2505, 2506],
    "Reintento de p14.1 (splash final). Tanda a (2501-2503): paisajes (una roca flotante con figuritas, un sol enorme con una figura sola), sin el grupo. Va con mapa de composición (gen/mapas/mapa_p14.1.py): el anillo con su muro bajo al fondo, cielo arriba para el sol bajo y el grupo sentado y de pie, de cerca a lejos, Catalina con su sombrero. Sin la frase de la fortaleza (empujaba al paisaje); '6+others, crowd'; el sombrero con menos peso (0,8); isla flotante, acantilado, montañas, sol gigante y figura sola al negativo. Control 0,5 hasta el 60 %.",
    prompt=nuevo_p14,
    negativo_mas="floating island, cliff, mountains, giant sun, solo, lone figure, silhouette, mummy, bandages, stripes, mannequin, faceless",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p14.1_depth.png"),
    control_scale=0.4,
    control_end=0.45,
)

# p7.1 — en la tanda b (2291-2293) la cara de referencia de Catalina se pegó a todas las caras del fondo:
# sale rodeada de copias de sí misma (los Cambiantes no la copian a ella; en p7.3 golpea a las copias de
# los demás). El fondo va con siluetas borrosas y sin rasgos, que no tienen cara donde pegarle la suya.
o = ORIG["c02_p7.1"]["prompt"]
nuevo_p71 = o.replace(
    "(surrounded by a crowd of identical smiling faces:1.2), bald pale figures, ",
    "(blurry crowd of bald figures around her:1.1), (faceless background figures:1.2), out of focus background, depth of field, ",
)
assert nuevo_p71 != o and "identical smiling faces" not in nuevo_p71
reintento(
    "p7.1",
    [2294, 2295, 2296],
    "Reintento de p7.1. Tanda b (2291-2293): la cara de referencia de Catalina se pegó a todas las caras del fondo; sale rodeada de copias de sí misma (los Cambiantes no la copian a ella, y en p7.3 golpea a las copias de los demás). El fondo va con siluetas calvas borrosas y sin rasgos ('faceless background figures', 'out of focus background', 'depth of field'), que no tienen cara donde pegarle la suya; clones, varias chicas, sombreros repetidos y cabezas flotando al negativo.",
    prompt=nuevo_p71,
    negativo_mas="clones, multiple girls, multiple hats, floating head",
)

# 09-10-2026, 11:15 — LAS MOMIAS. En c02_p3.1r (2174-2175) el mapa se impuso: maniquíes sin cara con el cuerpo a
# rayas, como vendas. Causas: los bordes escalonados de las rodajas con que los mapas arman cada cuerpo (de cerca se
# ven), un control fuerte (0,5 hasta el 60 %) y 'wrapped in grey cloth', que la IA lee como vendaje. Antes de que se
# dibujaran, a los reintentos con figuras en el mapa (5.1, 9.1, 11.1, 12.3, 14.1) se les cambió: mapas con desenfoque
# 2,5 (era 1,0), control 0,4 hasta el 45 % (11.1 queda igual: va de espaldas) y al negativo momia, vendas, rayas,
# maniquí y sin cara. Cada versión guarda el sha256 del mapa que usó.

# p3.1 — segundo reintento. Primero (p3.1r, 2174-2176): maniquíes sin cara a rayas (ver arriba). Va con el mapa
# suavizado y la primera fila más lejos (mapa_multitud.py --suave -> mapa_p3.1b), control 0,35 hasta el 35 % (el mapa
# solo pone las filas; las caras las dibuja el texto), sin 'wrapped in grey cloth' y con más peso a las caras iguales.
o = ORIG["c02_p3.1"]["prompt"]
nuevo_p3b = (
    o.replace("multiple others, safe, ", "6+others, crowd, safe, ")
    .replace(
        "wrapped in grey cloth, grey robes, (identical generic pretty face:1.2), ",
        "plain grey robes, (detailed identical faces:1.3), (identical generic pretty face:1.3), ",
    )
    .replace("horror \\(theme\\), ", "")
    .replace(
        "ancient ring-shaped stone fortress in the background, ",
        "(rows of identical bald people:1.2), (the same smiling face repeated on every head:1.2), eyes, nose, mouth, uncanny, eerie, ",
    )
)
assert (
    "wrapped" not in nuevo_p3b
    and "detailed identical faces" in nuevo_p3b
    and "fortress" not in nuevo_p3b
    and "horror" not in nuevo_p3b
)
reintento(
    "p3.1",
    [2177, 2178, 2179],
    "Segundo reintento de p3.1. Tanda a (2171-2173): sin multitud. Primer reintento (p3.1r, 2174-2176): la multitud en filas sí, pero maniquíes sin cara con el cuerpo a rayas, como vendas (el mapa se impuso). Va con el mapa suavizado y la primera fila más lejos (gen/mapas/mapa_multitud.py --suave -> mapa_p3.1b_depth.png), control 0,35 hasta el 35 % (el mapa solo pone las filas; las caras las dibuja el texto), sin 'wrapped in grey cloth' ni la fortaleza, con 'detailed identical faces' y 'identical generic pretty face' en 1,3; momia, vendas, rayas, maniquí y sin cara al negativo.",
    prompt=nuevo_p3b,
    negativo_mas="floating head, giant face, single figure, mummy, bandages, stripes, mannequin, faceless",
    sufijo="r2",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p3.1b_depth.png"),
    control_scale=0.35,
    control_end=0.35,
)

# p11.1 — segundo reintento, con otro enfoque. Tanda a (2411-2413): rocas desde arriba. Primer reintento (p11.1r,
# con el mapa del grupo de espaldas, 2414-2416): cilindros blancos como pilares con el sombrero de Catalina pegado
# encima, o una ceremonia de figuras con halo. Cinco personajes distintos en una viñeta son demasiados para la IA.
# Se cuenta lo mismo con uno: el líder solo, visto desde arriba, acorralado, con las armas de todos apuntándole
# desde los bordes del cuadro (katana, ropera, un puño) y las copias quietas, sin nadie que las coordine, al fondo.
reintento(
    "p11.1",
    [2417, 2418, 2419],
    "Segundo reintento de p11.1, con otro enfoque. Tanda a (2411-2413): rocas vistas desde arriba. Primer reintento (p11.1r, con mapa del grupo de espaldas): cilindros como pilares con el sombrero de Catalina pegado encima, o una ceremonia de figuras con halo; cinco personajes distintos en una viñeta son demasiados para la IA. Se cuenta lo mismo con uno: el líder solo, visto desde arriba, acorralado, con las armas de todos apuntándole desde los bordes del cuadro (katana, ropera, un puño) y las copias quietas al fondo, sin nadie que las coordine. Sin mapa. Sombreros, cascos, multitud en primer plano, halos y pilares al negativo.",
    prompt="1other, solo focus, safe, bald, pale skin, smooth skin, grey robes, (identical generic pretty face:1.1), (surprised:1.1), wide-eyed, cornered, (surrounded:1.2), (many blades pointing at him from all sides:1.3), (katana tip at the edge of the frame:1.1), (rapier tip at the edge of the frame:1.1), (a clenched fist at the edge of the frame:1.1), (identical bald figures standing still in the background:1.0), from above, flat stone floor, torchlight, night, black sky, horizontal composition, cowboy shot, "
    + SUF,
    negativo_mas="hat, wide-brimmed hat, helmet, crowd in foreground, halo, pillar, column, mummy, bandages, stripes",
    sufijo="r2",
)

json.dump(
    R,
    open(os.path.join(AQUI, "gen", "trabajos_cap2_c.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)
print(f"{len(R)} reintento(s): {[t['id'] for t in R]}")
