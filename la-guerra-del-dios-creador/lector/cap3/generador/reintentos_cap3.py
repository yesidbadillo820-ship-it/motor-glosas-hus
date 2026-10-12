"""Reintentos del capítulo 3: las viñetas cuya primera tanda (a o b) no sirvió.

Escribe gen/trabajos_cap3_c.json. Cada reintento parte del trabajo original (gen/trabajos_cap3_a.json
o _b.json), con el id terminado en «r» y una nota que dice qué falló y qué se cambia. Las razones
quedan además en decisiones_vinetas.json del capítulo. Es el mismo esquema del capítulo 2
(cap2/generador/reintentos.py).

Uso:  python3 reintentos_cap3.py
"""

import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
ORIG = {}
for f in ("trabajos_cap3_a.json", "trabajos_cap3_b.json"):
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
    t = dict(ORIG["c03_" + vid])
    t["id"] = "c03_" + vid + sufijo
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


# p10.1 — presentación de Ricardo I. Tanda a (3371-3373): 3371 tiene su figura (altísimo, rubio, cota de
# malla, sobreveste con la cruz, la sonrisa) pero los ojos tapados por una franja negra, como un antifaz;
# 3372 es un calvo con hábito de monje y una cruz; 3373 se pierde entre el pelo y las líneas de
# movimiento. Su cara tiene que verse, porque es la referencia de p10.3: sin el plano desde abajo (que
# deja la cara en sombra), las líneas de velocidad sin peso y la cara pedida a la vista; calvo, monje,
# hábito, antifaz y venda al negativo.
reintento(
    "p10.1",
    [3374, 3375, 3376],
    "Reintento de p10.1 (presentación de Ricardo I). Tanda a (3371-3373): 3371 con los ojos tapados por una franja negra, como un antifaz; 3372, un calvo con hábito de monje; 3373 se pierde entre el pelo y las líneas de movimiento. Su cara es la referencia de p10.3, así que tiene que verse: sin 'from below' (dejaba la cara en sombra), las líneas de velocidad sin peso, la cara y los ojos azules pedidos; calvo, monje, hábito, antifaz, venda y pelo sobre los ojos al negativo.",
    cambiar=[
        ("(speed lines:1.2), motion lines", "speed lines"),
        (
            "from below, cowboy shot",
            "(detailed face:1.1), (blue eyes:1.1), looking at another, cowboy shot",
        ),
    ],
    negativo_mas="bald, monk, robe, habit, mask, blindfold, hair over eyes, shadow over eyes",
)

# p7.1 — presentación de Simo Häyhä. Tanda a (3281-3283): nunca detrás de la gente. 3281, encapuchado
# con la cara en sombra y los ojos brillando, como un asesino; 3282, solo y en primer plano, con la cara
# clara (corriente, sin expresión, capucha puesta: su ficha); 3283, casi invisible detrás de un poste,
# pero tan chico que la cara no se distingue. La cara de 3282 pasa a ser su referencia
# (refs_cap3.json) y se reintenta la composición con un mapa: dos espaldas grandes adelante y él,
# chico, al fondo entre ellas (gen/mapas/mapa_p7.1.py), con fuerza 0,4 hasta el 45 %.
_simo = json.load(open(os.path.join(AQUI, "refs_cap3.json"), encoding="utf-8"))["simo_hayha"]
reintento(
    "p7.1",
    [3284, 3285, 3286],
    "Reintento de p7.1 (presentación de Simo Häyhä). Tanda a (3281-3283): nunca detrás de la gente; 3281 con la cara en sombra y los ojos brillando; 3282 solo y en primer plano (su cara, clara, pasa a ser la referencia); 3283 detrás de un poste, demasiado chico. Ahora con la cara de 3282 (IP-Adapter 0,4) y mapa de composición: dos espaldas grandes adelante y él, chico, al fondo entre ellas (gen/mapas/mapa_p7.1.py), fuerza 0,4 hasta el 45 %. Ojos brillantes, sombra en la cara, poste y árbol al negativo.",
    cambiar=[
        (
            "(half hidden behind other seated warriors:1.2)",
            "(small figure in the background:1.1), (half hidden behind other seated warriors:1.3)",
        )
    ],
    negativo_mas="glowing eyes, shadow over face, hood over eyes, pillar, tree",
    ref_image=_simo["ruta"],
    ref_crop=_simo["recorte"],
    ref_gray=True,
    ref_scale=0.4,
    ref_weights="plus-face",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p7.1_depth.png"),
    control_scale=0.4,
    control_end=0.45,
)

# p4.1 — presentación de Leónidas. Tanda a (3191-3193): las tres con casco de cuernos y barba blanca
# larga, como un vikingo. «bronze corinthian helmet» no lo conoce la IA y lo cambió por cuernos. Se
# describe el casco griego (bronce, cresta de crin) echado hacia atrás con la cara a la vista, y
# «spartan, hoplite»; cuernos, vikingo, alas y tridente al negativo.
reintento(
    "p4.1",
    [3194, 3195, 3196],
    "Reintento de p4.1 (presentación de Leónidas). Tanda a (3191-3193): las tres con casco de cuernos y barba blanca larga, como un vikingo ('bronze corinthian helmet' no lo conoce la IA). Ahora el casco descrito: griego, de bronce, con cresta de crin, echado hacia atrás y la cara a la vista; 'spartan, hoplite'; cuernos, vikingo, alas en el casco y tridente al negativo.",
    cambiar=[
        (
            "bronze corinthian helmet pushed back on head",
            "(spartan hoplite:1.2), (ancient greek bronze helmet with horsehair crest pushed up on top of his head:1.2), face uncovered",
        )
    ],
    negativo_mas="horns, horned helmet, viking, winged helmet, trident, fur",
)

# p6.1 — Khalid, Yi Sun-sin y Ricardo I intercambian miradas. Tanda a (3251-3253): siempre dos, no tres
# (dos ancianos de turbante casi iguales; una muchacha con cruz y un anciano; dos encapuchados). Tres
# personajes con ficha se mezclan (lo avisaba la nota de la clave). Se pone a cada uno en su lugar con un
# mapa (gen/mapas/mapa_p6.1.py: tres sentados alrededor de una fogata baja) y se describe cada uno con
# pocos rasgos bien distintos y su lugar en el cuadro; muchacha, mujer y capucha al negativo.
reintento(
    "p6.1",
    [3254, 3255, 3256],
    "Reintento de p6.1. Tanda a (3251-3253): siempre dos personas, no tres (dos ancianos de turbante casi iguales; una muchacha con cruz y un anciano; dos encapuchados). Ahora con mapa (tres sentados alrededor de una fogata baja: izquierda, fondo al medio y derecha) y cada uno descrito con pocos rasgos distintos y su lugar: Khalid (anciano de barba canosa y turbante) a la izquierda, Ricardo (rubio, sobreveste blanca con cruz roja) al fondo en el medio, Yi Sun-sin (moño negro, bigote largo, armadura lacada) a la derecha. Muchacha, mujer y capucha al negativo.",
    prompt="3boys, safe, (three men sitting around a low campfire:1.2), (tense silence:1.2), uncomfortable, exchanging glances, side glance, "
    + "(on the left, an old general with a long greying beard and a white turban:1.2), "
    + "(in the middle, a very tall burly man with strawberry blonde hair and a short beard in chainmail and a white surcoat with a red cross:1.2), "
    + "(on the right, a man with a black topknot and a long thin mustache in dark lacquered armor:1.2), "
    + "stone walls in the background, day, campfire smoke, wide shot, horizontal composition, "
    + SUF,
    negativo_mas="1girl, female, woman, hood, hooded, looking at viewer",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p6.1_depth.png"),
    control_scale=0.4,
    control_end=0.45,
)

# p7.3 — Nakano Takeko con su escuadrón. Tanda a (3301-3303): sale sola (3302 es buena Nakano: cinta
# blanca, coleta alta, kimono blanco, hakama), pero el escuadrón no aparece; el guion lo nombra, porque
# son las mujeres resucitadas junto a ella. Se pone con un mapa (gen/mapas/mapa_p7.3.py: ella adelante y
# tres sentadas a su lado y detrás) y «multiple girls»; hombres al negativo.
reintento(
    "p7.3",
    [3304, 3305, 3306],
    "Reintento de p7.3. Tanda a (3301-3303): Nakano sale sola (3302 es la mejor: cinta blanca, coleta alta, kimono blanco y hakama), sin el escuadrón que nombra el guion. Ahora con mapa (ella adelante, tres sentadas a su lado y detrás; gen/mapas/mapa_p7.3.py, fuerza 0,4 hasta el 45 %), 'multiple girls' y las tres del escuadrón con su mismo uniforme; hombres al negativo. Si no sale, queda 3302.",
    cambiar=[
        ("1girl, safe, solo focus,", "multiple girls, safe, solo focus,"),
        (
            "(several women of her squad sitting beside her:1.1)",
            "(three women of her squad in the same white kimono and hakama sitting beside and behind her:1.3), group of women",
        ),
    ],
    negativo_mas="1boy, male, men",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p7.3_depth.png"),
    control_scale=0.4,
    control_end=0.45,
)

# p8.1 — presentación de Aníbal. Tanda a (3311-3313): el ojo que falta salió como un ojo blanco que
# brilla (sobrenatural) en las tres; 3311 además canoso y de piel clara; 3312, partida en dos. 3313 tiene
# su piel oscura, el pelo rizado y la barba corta. Se pide el ojo cerrado y cicatrizado (párpado sellado),
# la cara a la luz de la fogata y la armadura de escamas a la vista; ojos que brillan, ojos blancos,
# pelo blanco y raya partida al negativo.
reintento(
    "p8.1",
    [3314, 3315, 3316],
    "Reintento de p8.1 (presentación de Aníbal). Tanda a (3311-3313): el ojo que le falta salió como un ojo blanco que brilla, como de fantasma, en las tres; 3311 además canoso y de piel clara; 3312 partida en dos; 3313 tiene la piel oscura, el pelo rizado y la barba corta. Ahora: el ojo izquierdo cerrado con el párpado cicatrizado, la cicatriz que le cruza media cara, la cara iluminada por la fogata y la armadura de escamas de bronce a la vista; ojos que brillan, ojos blancos, pelo blanco y canas al negativo.",
    cambiar=[
        (
            "one-eyed, missing eye, sealed eyelid, sharp eye, narrowed eye",
            "(left eye closed with a scarred sealed eyelid:1.3), (one open sharp narrowed eye:1.1)",
        ),
        ("dark background, upper body", "face lit by the campfire, upper body"),
    ],
    negativo_mas="glowing eyes, glowing eye, white eyes, blank eyes, white hair, grey hair, split screen",
)

# p11.2 — Alejandro se gira hacia Nerea. Tanda a (3411-3413): la cara de referencia de Alejandro se le
# pegó a Nerea en las tres (sale como un Alejandro rubio o como su gemelo al fondo); 3411 además partida
# en dos. Es la lección de p7.1 del capítulo 2: con cara de referencia, la otra persona copia la cara.
# Se deja a Alejandro solo, girado y mirando hacia abajo a un lado, hablándole a alguien que queda fuera
# de cuadro (Nerea, sentada); la viñeta siguiente (p11.3) muestra sus manos con el mapa.
reintento(
    "p11.2",
    [3414, 3415, 3416],
    "Reintento de p11.2. Tanda a (3411-3413): la cara de referencia de Alejandro se le pegó a Nerea en las tres (sale como un Alejandro rubio o como su gemelo al fondo); 3411 además partida en dos. Lección de p7.1 del capítulo 2. Ahora Alejandro solo, girado y mirando hacia abajo, a un lado, hablándole a alguien fuera de cuadro (Nerea, sentada); la viñeta siguiente muestra sus manos con el mapa. Otras personas, gemelos y raya partida al negativo.",
    cambiar=[
        ("1boy, safe, solo focus,", "1boy, safe, solo,"),
        (
            "(turning to an old woman:1.1), talking, serious, determined, (an old woman with grey hair in a bun and patched robes, sitting, listening:1.1)",
            "(turned to the side:1.1), (looking down at someone sitting out of frame:1.2), talking, serious, determined",
        ),
    ],
    negativo_mas="2boys, multiple boys, other people, twins, split screen",
)

# p11.3 — el mapa de tela. Tanda a (3421-3423): con «mountains, rivers» la IA dibujó un paisaje de
# verdad (montañas, nubes), no un mapa dibujado en una tela; 3421 y 3423 además partidas. Se pide el
# objeto: una tela vieja vista desde arriba, plana, con dibujos simples de tinta (triangulitos por
# montañas, rayas onduladas por ríos), y las dos manos de la anciana sosteniendo los bordes; paisaje,
# cielo, nubes, montañas de verdad y raya partida al negativo.
reintento(
    "p11.3",
    [3424, 3425, 3426],
    "Reintento de p11.3. Tanda a (3421-3423): con 'mountains, rivers' la IA dibujó un paisaje de verdad (montañas y nubes), no un mapa en una tela; 3421 y 3423 además partidas. Ahora el objeto: una tela vieja vista desde arriba, plana, con dibujos simples de tinta (triangulitos por montañas, rayas onduladas por ríos, bordes sin terminar), y las dos manos arrugadas sosteniendo los bordes; paisaje, cielo, nubes y raya partida al negativo.",
    prompt="safe, hands, solo focus, close-up, (from above:1.2), (old worn cloth map lying flat:1.3), (simple hand-drawn ink symbols on the cloth:1.2), tiny triangles, wavy lines, dotted paths, (blank unfinished edges:1.2), frayed cloth, (two old wrinkled hands holding the edges of the cloth:1.3), knuckles, veins, age spots, patched sleeves, heavily patched civilian robes, ink stains on the cloth, folds and creases in the cloth, sandy ground, small pebbles, day, daylight, soft shadows, vertical composition, "
    + SUF,
    negativo_mas="landscape, scenery, sky, clouds, mountain, realistic terrain, split screen, multiple views",
)

# p12.2 — la mano de Espartaco. Tanda a (3441-3443): las tres le ponen un grillete puesto, con la cadena
# colgando; el guion habla de cicatrices de grilletes VIEJOS (ya es libre). 3442 tiene el mejor mapa (con
# fronteras) y el dedo señalando. Se pide la muñeca desnuda con una cicatriz clara en forma de anillo;
# grilletes, cadenas, esposas y brazaletes al negativo.
reintento(
    "p12.2",
    [3444, 3445, 3446],
    "Reintento de p12.2. Tanda a (3441-3443): las tres le ponen un grillete puesto con la cadena colgando, pero el guion habla de cicatrices de grilletes viejos (ya es libre). 3442 tiene el mejor mapa (con fronteras) y el dedo señalando el borde. Ahora la muñeca desnuda con una cicatriz clara en forma de anillo; grilletes, cadenas, esposas y brazaletes al negativo.",
    cambiar=[
        (
            "(muscular male hand with old shackle scars on the wrist:1.3)",
            "(muscular male hand:1.2), (bare wrist with a pale ring-shaped scar around it:1.3), old scar tissue, rough calloused fingers, prominent veins, dirt under the nails",
        ),
        (
            "rough ink lines, frayed edge, ragged sleeve",
            "rough ink lines, borders and coastlines drawn in ink, frayed edge, ragged torn sleeve, sandy ground around the cloth",
        ),
    ],
    negativo_mas="shackles, chain, chains, cuffs, manacles, handcuffs, bracelet, wristband",
)

# p13.1 — Catalina, apartada. Tanda a (3461-3463): las tres salieron como un montaje (su cara enorme y,
# encima, ella entera en chico), sin el grupo; en 3463 las figuritas del fondo llevan su sombrero. Se pone
# con un mapa (gen/mapas/mapa_p13.1.py: ella apoyada en el muro a la izquierda, el corro lejos a la
# derecha); el grupo, de siluetas sin sombrero; primer plano de cara, montaje y sombreros al negativo.
reintento(
    "p13.1",
    [3464, 3465, 3466],
    "Reintento de p13.1. Tanda a (3461-3463): las tres como un montaje (su cara enorme y ella entera en chico encima), sin el grupo; en 3463, figuritas del fondo con su sombrero. Ahora con mapa (ella apoyada en el muro a la izquierda y el corro lejos a la derecha; gen/mapas/mapa_p13.1.py, fuerza 0,4 hasta el 45 %) y el grupo como siluetas chicas sin sombrero; primer plano de la cara, montaje, vistas múltiples y sombreros en el fondo al negativo.",
    cambiar=[
        (
            "(a group of tiny figures around a map in the distance:1.1)",
            "(a small circle of tiny faceless silhouettes sitting around a map far away on the right:1.2), full body, standing on the left",
        )
    ],
    negativo_mas="close-up, face focus, portrait, double exposure, multiple views, multiple hats",
    control_image=os.path.join(AQUI, "gen", "mapas", "mapa_p13.1_depth.png"),
    control_scale=0.4,
    control_end=0.45,
)

# p14.1 — splash final. Tanda a (3491-3493, con mapa): 3493 tiene los grupos separados alrededor del
# centro, pero en el centro, donde va el mapa, una gran pincelada negra en forma de luna creciente; 3492,
# el anillo al atardecer con sombras largas, pero la gente suelta, sin grupos; 3491, cinco figuras. Se
# intentó borrar la pincelada de 3493 por código y no sirvió (deja manchones y aclara a las figuras que
# están encima). Se pide el mapa como objeto chico y claro en el centro; pincelada, círculo negro, luna
# creciente y «ensō» al negativo. Mismo mapa de composición y fuerza.
reintento(
    "p14.1",
    [3494, 3495, 3496],
    "Reintento de p14.1. Tanda a (3491-3493): 3493 tiene los grupos separados alrededor del centro, pero en el centro, donde va el mapa, una gran pincelada negra en forma de luna creciente (se intentó borrar por código y no sirvió: deja manchones y aclara a las figuras que están encima); 3492, el anillo al atardecer con sombras largas, pero la gente suelta; 3491, cinco figuras. Ahora el mapa pedido como objeto chico y claro en el centro; pincelada, círculo negro, luna creciente y ensō al negativo. Mismo mapa de composición.",
    cambiar=[
        (
            "(twenty tiny figures around a map spread on the ground:1.2)",
            "(twenty tiny figures around a small pale cloth map spread flat on the ground in the center:1.2)",
        ),
        (
            "dusk, sunset, long shadows,",
            "dusk, sunset, low sun, (long shadows stretching across the stone floor:1.1), cracked stone floor, the top of the round stone wall, sand blowing over the wall,",
        ),
    ],
    negativo_mas="ink brush stroke, black circle, crescent, enso, moon, black shape",
)

# p4.1 — segundo reintento. El primero (3194-3196): «spartan hoplite» lo volvió un soldado de ciencia
# ficción con armadura de placas pesada y el casco cerrado, sin cara (el «Spartan» de los videojuegos).
# Ahora sin la palabra «spartan»: rey griego antiguo, con la cabeza descubierta y el casco de bronce bajo
# el brazo, para que se le vea la cara de anciano con barba gris; armadura de ciencia ficción, casco
# cerrado, visor, máscara y cuernos al negativo.
reintento(
    "p4.1",
    [3197, 3198, 3199],
    "Segundo reintento de p4.1 (presentación de Leónidas). Primer reintento (3194-3196): 'spartan hoplite' lo volvió un soldado de ciencia ficción con armadura pesada y casco cerrado, sin cara (el 'Spartan' de los videojuegos). Ahora sin esa palabra: rey griego antiguo con la cabeza descubierta y el casco de bronce bajo el brazo, para que se vea la cara de anciano con barba gris; armadura de ciencia ficción, casco cerrado, visor, máscara y cuernos al negativo.",
    cambiar=[
        (
            "bronze corinthian helmet pushed back on head",
            "(ancient greek king:1.2), (bareheaded:1.3), (holding an ancient bronze helmet under his arm:1.2)",
        )
    ],
    negativo_mas="horns, horned helmet, viking, power armor, sci-fi, mecha, full face helmet, visor, mask, helmet on head",
    sufijo="r2",
)

# p12.2 — segundo reintento. El primero (3444-3446): sin grillete, pero 3445 (el mejor mapa: cuadrícula,
# fronteras, borde de rayas) trae DOS manos señalando; 3444, una mano como garra; 3446, una mano fina
# sobre algo que parece roca. Se parte del texto del primer reintento, con «solo» (no «solo focus»),
# una sola mano entrando desde abajo a la derecha, el antebrazo musculoso y el mapa descrito como en
# 3445; dos manos, manos de más, garras y roca al negativo.
_r1 = next(t for t in R if t["id"] == "c03_p12.2r")
ORIG["c03_p12.2_r1"] = dict(_r1)
reintento(
    "p12.2_r1",
    [3447, 3448, 3449],
    "Segundo reintento de p12.2. Primer reintento (3444-3446): sin grillete, pero 3445, la del mejor mapa (cuadrícula, fronteras, borde de rayas), trae dos manos señalando; 3444, una mano como garra; 3446, una mano fina sobre algo que parece roca. Ahora: una sola mano, entrando desde abajo a la derecha, con el antebrazo musculoso, y el mapa descrito como el de 3445; dos manos, manos de más, garras y roca al negativo.",
    cambiar=[
        (
            "1boy, safe, hands, solo focus,",
            "1boy, safe, solo, (single hand:1.3), (one arm reaching in from the bottom right corner:1.2),",
        ),
        ("(muscular male hand:1.2)", "(muscular male hand and thick forearm:1.2)"),
        (
            "map on the ground, rough ink lines, borders and coastlines drawn in ink",
            "(old cloth map with an ink grid, borders and a dotted edge:1.3), map on the ground",
        ),
    ],
    negativo_mas="multiple hands, two hands, extra hands, claws, rock, stone texture",
    sufijo="",
)
R[-1]["id"] = "c03_p12.2r2"

# p13.1 — segundo reintento (12-10-2026). El primero (3464-3466, con su cara y el mapa) salió en bf16 —con
# cara de referencia y mapa juntos no cabe en fp32— y con un dibujo más plano y aniñado que el resto del
# capítulo. 3465 sirve (sentada sola en una piedra, el grupo lejos como siluetas) y queda escogida de
# respaldo, pero el sombrero sale con la copa en punta, como de bruja, y en 3464 y 3466 es un sombrero
# cónico de paja. Como ella va chica y lejos, su cara casi no se ve: se quita la cara de referencia para
# que vaya en fp32, con el mismo mapa; se describe el sombrero de fieltro de ala ancha y copa baja, y
# sombrero de bruja, cónico, de paja, «chibi» y color plano van al negativo.
_r1 = next(t for t in R if t["id"] == "c03_p13.1r")
ORIG["c03_p13.1_r1"] = dict(_r1)
reintento(
    "p13.1_r1",
    [3467, 3468, 3469],
    "Segundo reintento de p13.1. El primero (3464-3466, con su cara de referencia y el mapa) salió en bf16 y con un dibujo más plano y aniñado que el resto del capítulo; 3465 sirve y queda de respaldo, pero el sombrero sale con la copa en punta, como de bruja (y cónico de paja en 3464 y 3466). Ella va chica y lejos, así que se quita la cara de referencia para que vaya en fp32, con el mismo mapa; se describe el sombrero de fieltro de ala ancha y copa baja, y sombrero de bruja, cónico, de paja, chibi y color plano al negativo.",
    cambiar=[
        (
            "(wide-brimmed hat:1.2)",
            "(wide-brimmed spanish felt hat with a low round crown:1.3)",
        )
    ],
    negativo_mas="witch hat, pointed hat, conical hat, asian conical hat, straw hat, chibi, flat color",
    sufijo="",
    sin_ref=True,
)
R[-1]["id"] = "c03_p13.1r2"

# p2.2 — Gengis se encoge de hombros (tanda b, con su cara de p1.2). Las tres (3141-3143) salieron como un
# montaje de varias viñetas dentro de una, aunque «multiple views» ya está en el negativo; y la gente del
# fondo, pedida sin rasgos, salió con cara y con su gorro (en 3141 y 3142, una mujer con el gorro en un
# recuadro aparte). 3142 recortada queda de respaldo. Se le quita la gente del fondo (con cara de
# referencia, los demás copian la cara: la lección de siempre), va «solo» y no «solo focus», y recuadros,
# viñetas dentro de la viñeta y otras personas al negativo.
reintento(
    "p2.2",
    [3144, 3145, 3146],
    "Reintento de p2.2 (Gengis se encoge de hombros). Tanda b (3141-3143): las tres como un montaje de varias viñetas dentro de una, y la gente del fondo con cara y con su gorro (una mujer con el gorro en un recuadro aparte). 3142, recortada, queda de respaldo. Ahora él solo, sin gente al fondo ('solo' en vez de 'solo focus'), el gesto de encogerse de hombros con las palmas arriba, y recuadros, viñetas dentro de la viñeta y otras personas al negativo.",
    cambiar=[
        ("1boy, safe, solo focus,", "1boy, safe, solo,"),
        (
            "(faceless background figures:1.2), (blurry background:1.1), depth of field,",
            "(blurry background:1.1),",
        ),
    ],
    negativo_mas="inset, comic panels, panel border, split screen, border, 2boys, multiple boys, other people",
)

# p10.2 — Vlad, la sonrisa que no llega a los ojos (tanda b, con su cara de p3.2). Las tres (3381-3383) tienen
# el pelo largo negro, la piel y la mirada fría, pero NINGUNA el bigote caído de su presentación, ni la
# sonrisa. Causa probable, SIN comprobar: su ficha pone «beard» en el negativo (Vlad no lleva barba), y eso
# empuja contra el bigote. Ojo: p3.2 tenía el mismo negativo y sí salió con bigote, así que pudo ser solo
# la semilla. 3382 (la diadema con joyas, como en p3.2) queda de respaldo. Se cambia «beard» por «full
# beard, chin beard» en el negativo, se le da más peso al bigote y a la sonrisa fina, y la corona de
# plumas y el casco al negativo.
_neg = ORIG["c03_p10.2"]["negative"]
assert _neg.count(", beard,") == 1
reintento(
    "p10.2",
    [3384, 3385, 3386],
    "Reintento de p10.2 (Vlad, la sonrisa que no llega a los ojos). Tanda b (3381-3383): ninguna con el bigote caído de su presentación (p3.2) ni la sonrisa. Causa probable, sin comprobar: su ficha pone 'beard' en el negativo, que empuja contra el bigote (p3.2 tenía el mismo negativo y sí salió con bigote, así que pudo ser la semilla). 3382 queda de respaldo. Ahora 'full beard, chin beard' en vez de 'beard' en el negativo, el bigote y la sonrisa fina con más peso, y corona de plumas y casco al negativo.",
    cambiar=[
        ("long drooping mustache", "(long drooping black mustache:1.4)"),
        ("(thin smile:1.2)", "(thin smile:1.3)"),
    ],
    negative=_neg.replace(", beard,", ", full beard, chin beard,")
    + ", feather crown, helmet, tiara",
)

# p13.1 — tercer reintento (12-10-2026). El segundo (3467-3469, sin cara de referencia, en fp32) salió
# peor: en 3467 y 3468 una corona de rey encima del sombrero, y en 3467 además una sombra gigante con
# sombrero; en 3469 el sombrero sobre un pilar y un bosque detrás. La corona la pidió el propio texto:
# «low round crown» quería decir la copa baja del sombrero, y la IA leyó «corona». Se describe el
# sombrero sin esa palabra (ala ancha, copa baja y plana) y corona, tiara, sombra gigante,
# árboles y bosque van al negativo. Mismo mapa. Sigue escogida de respaldo la r s3465.
_r2 = next(t for t in R if t["id"] == "c03_p13.1r2")
ORIG["c03_p13.1_r2"] = dict(_r2)
reintento(
    "p13.1_r2",
    [3474, 3475, 3476],
    "Tercer reintento de p13.1. El segundo (3467-3469) salió con una corona de rey encima del sombrero (3467, 3468), una sombra gigante con sombrero (3467) y el sombrero sobre un pilar con un bosque detrás (3469). La corona la pidió el propio texto: 'low round crown' quería decir la copa baja del sombrero. Ahora el sombrero sin esa palabra (ala ancha, copa baja y plana), y corona, tiara, sombra gigante, árboles y bosque al negativo. Sigue de respaldo la r s3465.",
    cambiar=[
        (
            "(wide-brimmed spanish felt hat with a low round crown:1.3)",
            "(wide-brimmed black felt hat, low flat top:1.3)",
        )
    ],
    negativo_mas="crown, tiara, royal crown, giant shadow, trees, forest",
    sufijo="",
)
R[-1]["id"] = "c03_p13.1r3"

json.dump(
    R,
    open(os.path.join(AQUI, "gen", "trabajos_cap3_c.json"), "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=1,
)
print(f"{len(R)} reintento(s): {[t['id'] for t in R]}")
