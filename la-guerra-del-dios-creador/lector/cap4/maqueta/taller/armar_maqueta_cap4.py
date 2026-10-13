"""Maqueta del capítulo 4: escribe ../maqueta.json a partir del guion, la dirección y las fichas.

Es el mismo armador de los capítulos 1 a 3 (cap1-piloto/maqueta/taller/armar_maqueta.py,
cap2/maqueta/taller/armar_maqueta_cap2.py y cap3/maqueta/taller/armar_maqueta_cap3.py), con las
páginas del capítulo 4. maqueta.json es la FUENTE DE VERDAD de la maquetación: los ajustes finos
(globos que tapan caras, caras a no tapar medidas en la imagen escogida) se hacen aquí y se vuelve
a escribir.

  python3 taller/armar_maqueta_cap4.py                 -> escribe ../maqueta.nueva.json
  python3 taller/armar_maqueta_cap4.py --sobrescribir  -> escribe ../maqueta.json
  python3 taller/armar_maqueta_cap4.py --parcial ...   -> deja pasar páginas que faltan (mientras se
                                                          dibuja el capítulo)

Qué sale de dónde:
  textos         guion del capítulo 4, leído con el lector de componer.py; si un texto partido en
                 dos globos no suma exactamente el del guion, este programa se detiene.
  resolución, título, qué muestra   ../../vinetas_cap4.json (lo arma gen_cap4.py)
  plano, intensidad, ánimo, onomatopeya   lector/datos/direccion.json, capítulo «4» (el guion no
                                    trae onomatopeyas: las ocho son de la dirección)
  trazos de las onomatopeyas       ../sfx_cap4.json (lo escribe taller/sfx_cap4.py, a pincel)
  marcos, posiciones de globos, caras a no tapar   decisiones de maquetación (lista DECISIONES)
"""

import json
import os
import re
import sys
import unicodedata

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
PAGINAS = os.path.dirname(AQUI)
CAP4 = os.path.dirname(PAGINAS)
S = os.path.dirname(CAP4)
# componer.py: en el taller está en ../cap1/paginas; en el repositorio, en ../cap1-piloto/maqueta
for _d in (
    os.path.join(S, "cap1", "paginas"),
    os.path.join(S, "cap1-piloto", "maqueta"),
):
    if os.path.exists(os.path.join(_d, "componer.py")):
        sys.path.insert(0, _d)
        break
import componer as C  # noqa: E402

REPO = "/home/user/motor-glosas-hus/la-guerra-del-dios-creador"
GUION = REPO + "/capitulos/arco-01-el-alzamiento-de-los-ecos/capitulo-04-el-primer-frente.md"
DIRECCION = REPO + "/lector/datos/direccion.json"

W, H = 1654, 2339
MARGEN = {"arriba": 150, "abajo": 170, "lomo": 150, "exterior": 120}
CF, CC = 48, 24
ROT = {
    "dialogo": {"fuente": "fuentes/kalam-700.woff2", "cuerpo": 32, "mayusculas": True},
    "murmullo": {"fuente": "fuentes/kalam-400.woff2", "cuerpo": 32, "mayusculas": True},
    "cartela": {"fuente": "fuentes/eb-garamond-italic.woff2", "cuerpo": 31},
    "trazo_globo": 3.6,
}
PERSONAJE = {
    "NEREA": "archivista_nerea",
    "ALEJANDRO": "alejandro_magno",
    "ESPARTACO": "espartaco",
    "JUANA": "juana_de_arco",
    "LEÓNIDAS": "leonidas_i",
    "CATALINA": "catalina_de_erauso",
    "OFICIAL OLÍMPICO": None,  # no tiene ficha: un soldado del ejército de bronce
    "ZEUS": "zeus",
}


def area_viva(n):
    if n % 2:
        return [
            MARGEN["lomo"],
            MARGEN["arriba"],
            W - MARGEN["exterior"],
            H - MARGEN["abajo"],
        ]
    return [
        MARGEN["exterior"],
        MARGEN["arriba"],
        W - MARGEN["lomo"],
        H - MARGEN["abajo"],
    ]


def R(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def fichas():
    out = {}
    for v in json.load(open(os.path.join(CAP4, "vinetas_cap4.json"), encoding="utf-8")):
        w, h = (int(x) for x in v["resolucion"].split("x"))
        out[v["id"]] = dict(
            titulo=v["titulo_es"],
            que_muestra=v["que_muestra_es"],
            nota=v.get("nota_es", ""),
            res=[w, h],
            fuente_res="cap4/vinetas_cap4.json",
        )
    return out


def formato(res):
    r = res[0] / res[1]
    return "cuadrada" if abs(r - 1) < 0.05 else "horizontal" if r > 1 else "vertical"


def g(
    tipo,
    bloque,
    pos,
    texto=None,
    cola=None,
    fuera=False,
    ancho=None,
    parte=None,
    enlace=False,
    **extra,
):
    d = dict(
        tipo=tipo,
        bloque=bloque,
        pos=pos,
        texto=texto,
        cola=cola,
        cola_fuera=fuera,
        ancho=ancho,
        parte=parte,
        _enlace=enlace,
    )
    d.update(extra)
    return d


def onom(trazo, texto, pos, ancho, rot, estilo, origen, sonido=None, impacto=None, nota=None):
    d = dict(
        trazo=trazo,
        texto=texto,
        pos=pos,
        ancho=ancho,
        rotacion=rot,
        estilo=estilo,
        origen=origen,
        sonido=sonido,
        impacto=impacto,
    )
    if nota:
        d["nota"] = nota
    return d


def cara(que, cx, cy, rx, ry):
    return {"que": que, "elipse": [cx, cy, rx, ry], "estimada": True}


def cara_americano(que, x=0.5):
    return cara(que, x, 0.17, 0.08, 0.05)


def cara_medio(que, x=0.5):
    return cara(que, x, 0.3, 0.1, 0.075)


def cara_medio_h(que, x=0.5):
    return cara(que, x, 0.34, 0.07, 0.1)


def medida(que, cx, cy, rx, ry):
    """Zona a no tapar medida a ojo sobre la imagen escogida, con taller/cuadricula.py."""
    return {"que": que, "elipse": [cx, cy, rx, ry], "estimada": False}


# Columnas y filas del área viva. Impares (derecha): x 150-1534. Pares (izquierda): x 120-1504.
def cols(n):
    x0 = 150 if n % 2 else 120
    return x0, x0 + 680, x0 + 704, x0 + 1384  # izq: x0..x0+680 · der: x0+704..x0+1384


def paginas():
    P = {}
    # PÁGINA 1 — la fortaleza habitada; el mapa en la piel; Nerea levanta la vista
    x0, xm, xm2, x1 = cols(1)
    P[1] = dict(
        nota="Arriba, a lo ancho y a sangre por arriba y por fuera, la fortaleza con los cuatro racimos; abajo a la izquierda, el mapa en la piel, y debajo el título del capítulo como portadilla; a la derecha, a sangre por fuera y por abajo, Nerea en una columna alta.",
        vinetas=[
            dict(
                id="p1.1",
                marco=R(x0, 0, W, 800),
                sangra=["arriba", "derecha"],
                globos=[g("cartela", 0, [0.035, 0.94], ancla="abajo-izquierda", ancho=560)],
                nota="Provisional: falta escoger la imagen (reintento p1.1r).",
            ),
            dict(
                id="p1.2",
                marco=R(x0, 848, x0 + 780, 1382),
                globos=[g("dialogo", 0, [0.24, 0.24], cola=[0.4, 0.42], ancho=330)],
                nota="Provisional: falta escoger la imagen (reintento p1.2r, con el mapa retocado encima). Nerea habla desde fuera del cuadro o al lado de la piel.",
            ),
            dict(
                id="p1.3",
                marco=R(x0 + 804, 848, W, H),
                sangra=["derecha", "abajo"],
                recorte_minimo=0.65,
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.33, 0.19],
                        "Si esto va a ser una guerra de verdad, alguien tiene que plantarse más allá del anillo y no retroceder.",
                        cola=[0.32, 0.42],
                        ancho=330,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.6, 0.36],
                        "En algún punto del Velo del Edén.",
                        ancho=230,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 5133: Nerea abajo a la izquierda, la cara entre 0,6 y 0,82 de alto; arriba, el blanco con remolinos de tinta. Los dos globos van arriba, en el blanco y los remolinos, y la cola baja hacia ella.",
                no_tapar=[medida("cara de Nerea", 0.4, 0.71, 0.16, 0.12)],
            ),
        ],
        rotulos=[
            dict(
                id="p1_titulo",
                tipo="titulo",
                vineta="p1.2",
                pos=[0.5, 1.75],
                ancla="centro",
                origen="decision_maqueta",
                nota="Título del capítulo, como portadilla en el blanco de abajo a la izquierda, debajo del mapa. No es texto de página del guion: sale de su encabezado. Se puede quitar.",
                lineas_titulo=[
                    {
                        "texto": "LA GUERRA DEL DIOS CREADOR",
                        "fuente": "fuentes/eb-garamond.woff2",
                        "cuerpo": 28,
                        "filete": 3,
                        "interlinea": 1.6,
                    },
                    {
                        "texto": "Capítulo 4",
                        "fuente": "fuentes/eb-garamond-italic.woff2",
                        "cuerpo": 40,
                        "filete": 5,
                        "interlinea": 1.5,
                    },
                    {
                        "texto": "El primer",
                        "fuente": "fuentes/eb-garamond-italic.woff2",
                        "cuerpo": 92,
                        "filete": 6,
                        "interlinea": 1.05,
                    },
                    {
                        "texto": "frente",
                        "fuente": "fuentes/eb-garamond-italic.woff2",
                        "cuerpo": 92,
                        "filete": 6,
                        "interlinea": 1.1,
                    },
                ],
            )
        ],
    )
    # PÁGINA 2 — Alejandro da un paso al frente; Espartaco sospecha; Alejandro no se ofende
    x0, xm, xm2, x1 = cols(2)
    P[2] = dict(
        nota="Arriba, lado a lado y cara a cara, Alejandro (a sangre arriba y por fuera) y Espartaco; abajo, a lo ancho y a sangre por fuera, Alejandro de cerca con su respuesta larga.",
        vinetas=[
            dict(
                id="p2.1",
                marco=R(0, 0, xm, 1150),
                sangra=["arriba", "izquierda"],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.81, 0.2],
                        "Las Llanuras del Horizonte son el punto más cercano a Fortaleza Cero en todo el mapa.",
                        cola=[0.66, 0.32],
                        ancho=260,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.77, 0.79],
                        "Y ya sé exactamente contra quién dan la cara al otro lado del Velo.",
                        ancho=280,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 5142: Alejandro de medio cuerpo, la cara al centro y arriba, el muro de piedra detrás. Los dos globos van a la derecha, del lado del lomo: el primero arriba, sobre el muro, y el segundo abajo, sobre la hombrera y la capa (así el enlace no cruza la cara).",
                no_tapar=[medida("cara de Alejandro", 0.47, 0.42, 0.16, 0.13)],
            ),
            dict(
                id="p2.2",
                marco=R(xm2, 150, x1, 1150),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.2, 0.13],
                        "Qué casualidad. El terreno más cercano resulta ser el suyo.",
                        cola=[0.38, 0.26],
                        ancho=230,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.5, 0.86],
                        "¿Va a plantar una bandera para la coalición, Alejandro, o va a plantar una bandera para usted?",
                        ancho=400,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 5153: Espartaco con los brazos cruzados, la cara arriba y un poco a la derecha. El primer globo va arriba a la izquierda, sobre las rayas de tinta; el segundo, abajo, sobre los brazos.",
                no_tapar=[medida("cara de Espartaco", 0.55, 0.36, 0.18, 0.14)],
            ),
            dict(
                id="p2.3",
                marco=R(0, 1198, x1, 2169),
                sangra=["izquierda"],
                foco=[0.5, 0.3],
                recorte_minimo=0.4,
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.23, 0.2],
                        "Las dos cosas pueden ser ciertas a la vez, Espartaco.",
                        cola=[0.32, 0.36],
                        ancho=290,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.23, 0.66],
                        "Pero solo una de ellas importa si fallamos: que la coalición necesita demostrar que puede sostener tierra fuera de un círculo mágico.",
                        ancho=320,
                        parte=2,
                        enlace=True,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.86, 0.8],
                        "Eso lo pienso hacer, me acompañe alguien o no.",
                        cola=[0.74, 0.66],
                        ancho=280,
                        parte=3,
                    ),
                ],
                nota="Imagen 5162 en una franja ancha: Alejandro de cerca, de la frente al pecho. Dos globos enlazados a su derecha (a la izquierda de la viñeta), sobre el fondo oscuro; el último va suelto abajo a la derecha, con su propia cola, para que el enlace no cruce la barbilla.",
                no_tapar=[medida("cara de Alejandro", 0.55, 0.33, 0.17, 0.13)],
            ),
        ],
    )
    # PÁGINA 3 — Juana lo acompaña; Leónidas, apoyado en su lanza; Catalina se apunta
    x0, xm, xm2, x1 = cols(3)
    P[3] = dict(
        nota="Arriba, lado a lado, Juana y Leónidas; abajo, a lo ancho y a sangre por fuera y por abajo, Catalina de la cabeza a la cintura.",
        vinetas=[
            dict(
                id="p3.1",
                marco=R(x0, 150, xm, 1150),
                globos=[g("dialogo", 0, [0.5, 0.13], cola=[0.5, 0.3], ancho=330)],
                nota="Provisional: falta escoger la imagen (reintento p3.1r).",
            ),
            dict(
                id="p3.2",
                marco=R(xm2, 150, x1, 1150),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.71, 0.14],
                        "Y no estaría de más alguien que sepa sostener una línea sin moverse de ella.",
                        cola=[0.56, 0.3],
                        ancho=240,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.77, 0.5],
                        "Aunque reconozco la ironía de que me pidan precisamente a mí para eso.",
                        ancho=240,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 5181: Leónidas de perfil, mirando a la izquierda, la cara arriba a la izquierda del centro y la lanza junto al borde izquierdo. Los dos globos van a la derecha, uno sobre otro: el primero en el blanco de arriba, el segundo sobre el pelo.",
                no_tapar=[medida("cara de Leónidas", 0.4, 0.33, 0.11, 0.1)],
            ),
            dict(
                id="p3.3",
                marco=R(x0, 1198, W, H),
                sangra=["derecha", "abajo"],
                foco=[0.5, 0.25],
                recorte_minimo=0.5,
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.17, 0.42],
                        "Los Lobos Solitarios vamos donde se nos da la gana, y a mí se me ha dado la gana de ver cómo es el borde del mundo.",
                        cola=[0.36, 0.42],
                        ancho=330,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.17, 0.84],
                        "Cuéntenme dentro.",
                        ancho=200,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 5193 en una franja ancha: Catalina del sombrero a la cintura, la cara un poco a la derecha del centro y las ruinas de piedra borrosas a los lados. Los dos globos van a su derecha (a la izquierda de la viñeta), uno sobre otro, sobre las piedras.",
                no_tapar=[medida("cara de Catalina", 0.56, 0.18, 0.1, 0.1)],
            ),
        ],
    )
    # PÁGINA 4 — los cuatro parten (splash); la tierra cansada; Catalina, al frente
    x0, xm, xm2, x1 = cols(4)
    P[4] = dict(
        nota="Arriba, en dos tercios de la página y a sangre por arriba y por fuera, los cuatro parten (la viñeta grande del capítulo); abajo, a sangre por fuera y por abajo, la tierra cansada y, a su lado, Catalina al frente.",
        vinetas=[
            dict(
                id="p4.1",
                marco=R(0, 0, x1, 1500),
                sangra=["arriba", "izquierda"],
                foco=[0.5, 0.42],
                recorte_minimo=0.65,
                globos=[g("cartela", 0, [0.07, 0.12], ancla="arriba-izquierda", ancho=600)],
                nota="Imagen 5203 (provisional: hay reintento, p4.1r): los cuatro de espaldas en una loma, más allá del muro, entre 0,35 y 0,45 de alto; arriba, el cielo con un rayo de luz. Se ve la franja del medio: el cielo de abajo, los cuatro y la parte de arriba del muro. La cartela va arriba a la izquierda, en el cielo.",
                no_tapar=[medida("los cuatro", 0.52, 0.41, 0.3, 0.06)],
            ),
            dict(
                id="p4.2",
                marco=R(0, 1548, 900, H),
                sangra=["izquierda", "abajo"],
                foco=[0.33, 0.6],
                globos=[g("dialogo", 0, [0.68, 0.48], cola=[0.46, 0.64], ancho=260)],
                nota="Imagen 5211 (provisional: hay reintento, p4.2r): un sendero pálido entre dunas y árboles muertos, con dos figuras de espaldas abajo a la izquierda del centro. El globo va a su derecha, sobre las dunas.",
                no_tapar=[medida("las figuras en el sendero", 0.33, 0.71, 0.06, 0.08)],
            ),
            dict(
                id="p4.3",
                marco=R(924, 1548, x1, H),
                sangra=["abajo"],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.75, 0.5],
                        "Yo he visto tierras cansadas.",
                        cola=[0.56, 0.3],
                        ancho=190,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.68, 0.76],
                        "Ninguna se rendía tan completamente como esta.",
                        ancho=270,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 5222: Catalina caminando de perfil hacia la derecha, la cara arriba un poco a la izquierda del centro; detrás, rayas de tinta como viento. Los dos globos van abajo a la derecha, uno sobre otro, sobre la capa y las rayas, y la cola sube hasta su boca.",
                no_tapar=[medida("cara de Catalina", 0.43, 0.24, 0.09, 0.08)],
            ),
        ],
    )
    # PÁGINA 5 — Alejandro rompe el silencio; Juana pregunta por la otra parte; el Velo del Edén
    x0, xm, xm2, x1 = cols(5)
    P[5] = dict(
        nota="Tres franjas a lo ancho, a sangre por fuera: Alejandro caminando (arriba, también a sangre por arriba), Juana de cerca con la respuesta larga de Alejandro, y el Velo del Edén (abajo, también a sangre por abajo).",
        vinetas=[
            dict(
                id="p5.1",
                marco=R(x0, 0, W, 700),
                sangra=["arriba", "derecha"],
                foco=[0.5, 0.38],
                recorte_minimo=0.65,
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.66, 0.36],
                        "Espartaco no se equivoca del todo, ¿sabe? Esas llanuras las reclamé en vida, en un imperio que ya no existe.",
                        cola=[0.47, 0.5],
                        ancho=400,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.79, 0.72],
                        "Una parte de mí quiere volver a pisarlas como algo suyo.",
                        ancho=300,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 5233: Alejandro a la izquierda, la cara entre 0,22 y 0,48 de alto; a la derecha, el fondo claro y una figura borrosa que camina a su lado. Los dos globos van a la derecha, sobre el fondo.",
                no_tapar=[medida("cara de Alejandro", 0.33, 0.36, 0.13, 0.15)],
            ),
            dict(
                id="p5.2",
                marco=R(x0, 748, W, 1500),
                sangra=["derecha"],
                foco=[0.5, 0.4],
                recorte_minimo=0.33,
                globos=[
                    g("dialogo", 0, [0.86, 0.17], cola=[0.66, 0.5], ancho=200),
                    g(
                        "dialogo",
                        1,
                        [0.2, 0.36],
                        "La otra parte sabe que si no las sostenemos, los diecinueve que se quedaron atrás no tienen ni un solo palmo de tierra fuera de un círculo de tiza.",
                        cola=[0.0, 0.3],
                        fuera=True,
                        ancho=380,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.2, 0.8],
                        "Con eso me basta para caminar hacia allá aunque las dos partes de mí nunca se pongan de acuerdo.",
                        ancho=380,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 5241 en una franja ancha: Juana de cerca, la cara a la derecha del centro; a la izquierda, el blanco con rayas de tinta. Su pregunta va arriba a la derecha; la respuesta de Alejandro, que está fuera del cuadro, va a la izquierda en dos globos, con la cola hacia el borde.",
                no_tapar=[medida("cara de Juana", 0.57, 0.41, 0.15, 0.1)],
            ),
            dict(
                id="p5.3",
                marco=R(x0, 1548, W, H),
                sangra=["derecha", "abajo"],
                foco=[0.5, 0.55],
                globos=[g("cartela", 0, [0.05, 0.1], ancla="arriba-izquierda", ancho=400)],
                nota="Imagen 5251 (provisional: hay reintento, p5.3r): la llanura enorme bajo un cielo que se curva, un rayo de luz en el centro y dos figuras de espaldas abajo a la izquierda. La cartela va arriba a la izquierda, en el cielo.",
                no_tapar=[medida("las figuras", 0.3, 0.8, 0.12, 0.12)],
            ),
        ],
    )
    # PÁGINA 6 — el Olimpo Suspendido; Leónidas, en voz baja; un trono en el cielo
    x0, xm, xm2, x1 = cols(6)
    P[6] = dict(
        nota="A la izquierda, en una columna alta a sangre por arriba, por fuera y por abajo, el Olimpo Suspendido visto desde abajo; a la derecha, uno sobre otro, Leónidas y Alejandro mirándolo.",
        vinetas=[
            dict(
                id="p6.1",
                marco=R(0, 0, 920, H),
                sangra=["arriba", "izquierda", "abajo"],
                foco=[0.66, 0.5],
                recorte_minimo=0.65,
                globos=[g("cartela", 0, [0.2, 0.08], ancla="arriba-izquierda", ancho=420)],
                nota="Imagen 5263 en una columna alta: se ve la parte derecha, con la roca flotante y las columnas griegas; quedan fuera las figuras chicas del saliente de abajo a la izquierda (Leónidas y Alejandro mirando hacia arriba están en las dos viñetas de al lado). La cartela va arriba, en el cielo entre las columnas.",
                no_tapar=[medida("la roca flotante", 0.7, 0.41, 0.2, 0.19)],
            ),
            dict(
                id="p6.2",
                marco=R(944, 150, x1, 1130),
                foco=[0.42, 0.5],
                globos=[g("murmullo", 0, [0.33, 0.67], cola=[0.42, 0.4], ancho=230)],
                nota="Imagen 5272: Leónidas de perfil mirando hacia arriba, la mano en la lanza a la izquierda. Habla en voz baja: globo de murmullo (línea cortada), abajo a la izquierda, en el blanco entre la lanza y el cuerpo.",
                no_tapar=[medida("cara de Leónidas", 0.42, 0.25, 0.1, 0.11)],
            ),
            dict(
                id="p6.3",
                marco=R(944, 1178, x1, 2169),
                foco=[0.55, 0.5],
                globos=[
                    g(
                        "pensamiento",
                        0,
                        [0.3, 0.1],
                        "Un trono en el cielo.",
                        ancho=200,
                        parte=1,
                    ),
                    g(
                        "pensamiento",
                        0,
                        [0.5, 0.82],
                        "Nunca me molesté en construir uno tan alto. Debería haberlo hecho.",
                        ancho=300,
                        parte=2,
                    ),
                ],
                nota="Imagen 5283: Alejandro de cerca, visto desde abajo, mirando hacia arriba con la luz en la cara. Lo que piensa va en dos nubes de pensamiento: una arriba a la izquierda, sobre el borde oscuro, y otra abajo, sobre la armadura.",
                no_tapar=[medida("cara de Alejandro", 0.62, 0.38, 0.2, 0.17)],
            ),
        ],
    )
    return P


DECISIONES = [
    {
        "donde": "todo",
        "que": "El mismo formato, márgenes, calles y rotulación que los capítulos 1 a 3 (B5, impares a la derecha; Kalam en mayúsculas para el diálogo y EB Garamond itálica para las cartelas).",
    },
    {
        "donde": "todo",
        "que": "Los parlamentos largos se partieron en dos o tres globos. El texto es el del guion, letra por letra: solo se decidió dónde partir.",
    },
    {
        "donde": "todo",
        "que": "Las ocho onomatopeyas son las de la dirección (el guion no trae ninguna), dibujadas a pincel como las de los capítulos 1 y 2 (taller/sfx_cap4.py).",
    },
    {
        "donde": "p1",
        "que": "El título del capítulo («La Guerra del Dios Creador · Capítulo 4 · El primer frente») va como portadilla en el blanco de abajo a la izquierda, debajo del mapa. No es texto de página del guion. Se puede quitar.",
    },
    {
        "donde": "p2.3, p3.3, p5.2",
        "que": "Para que la página cierre, Alejandro de cerca (p2.3), Catalina (p3.3) y Juana de cerca (p5.2) van en una franja ancha: se ve de la frente al pecho, del sombrero a la cintura y de la frente al hombro.",
    },
]

OBSERVACIONES = []


def armar():
    guion = C.leer_guion(GUION)
    fi = fichas()
    dire = json.load(open(DIRECCION, encoding="utf-8"))["4"]
    pags = []
    for n, Pg in sorted(paginas().items()):
        pag = {
            "numero": n,
            "lado": "derecha" if n % 2 else "izquierda",
            "area_viva": area_viva(n),
            "nota": Pg["nota"],
            "vinetas": [],
            "rotulos": Pg.get("rotulos", []),
        }
        pag["folio"] = not any(v.get("marco") == R(0, 0, W, H) for v in Pg["vinetas"])
        orden = 0
        for spec in Pg["vinetas"]:
            vid = spec["id"]
            f = fi[vid]
            d = dire.get(vid, {})
            v = {
                "id": vid,
                "titulo": f["titulo"],
                "que_muestra": f["que_muestra"],
                "resolucion": f["res"],
                "formato": formato(f["res"]),
                "fuente_resolucion": f["fuente_res"],
                "marco": spec["marco"],
                "sangra": spec.get("sangra", []),
                "capa": spec.get("capa", "normal"),
                "foco": spec.get("foco", [0.5, 0.5]),
                "zoom": spec.get("zoom", 1.0),
                "vida": {
                    "plano": d.get("shot"),
                    "efecto": d.get("effect"),
                    "clima": d.get("weather"),
                    "intensidad": d.get("intensity"),
                    "animo": d.get("mood"),
                    "personajes": d.get("characters", []),
                    "onomatopeya_direccion": d.get("sfx") or None,
                },
            }
            if spec.get("recorte_minimo"):
                v["recorte_minimo"] = spec["recorte_minimo"]
            for k in ("nota", "decision"):
                if spec.get(k):
                    v["nota_maqueta" if k == "nota" else "decision"] = spec[k]
            v["no_tapar"] = spec.get("no_tapar", [])
            bloques = guion.get(vid, [])
            globos, previo = [], {}
            for gs in spec.get("globos", []):
                b = gs["bloque"]
                blq = (
                    {"quien": None, "paren": None, "texto": guion["_final"]}
                    if b == "_final"
                    else bloques[b]
                )
                texto = gs["texto"] or blq["texto"]
                quien = blq["quien"] if blq["quien"] not in ("CAPTION",) else None
                orden += 1
                parte = gs["parte"] or 1
                etiqueta = (  # sin tildes ni diéresis: «SIMO HÄYHÄ» -> simo_hayha
                    unicodedata.normalize(
                        "NFKD",
                        (quien or ("final" if b == "_final" else "cartela")).lower(),
                    )
                    .encode("ascii", "ignore")
                    .decode()
                    .replace(" ", "_")
                )
                gid = f"{vid}_{etiqueta}_{b if b != '_final' else 0}_{parte}"
                out = {
                    "id": gid,
                    "tipo": gs["tipo"],
                    "quien": quien,
                    "personaje": PERSONAJE.get(quien),
                    "acotacion": blq["paren"],
                    "bloque": b,
                    "fuente_guion": (
                        f"pág. {vid[1:].split('.')[0]}, viñeta {vid.split('.')[1]}"
                        if b != "_final"
                        else "texto final de capítulo"
                    ),
                    "texto": texto,
                    "orden": orden,
                    "pos": gs["pos"],
                }
                if gs["parte"]:
                    out["parte"] = parte
                if gs["_enlace"]:
                    out["enlace"] = previo[b]
                if gs.get("cola"):
                    out["cola"] = gs["cola"]
                    if gs.get("cola_fuera"):
                        out["cola_fuera"] = True
                for k in ("ancla", "alinear", "cuerpo", "estilo", "romper"):
                    if gs.get(k):
                        out[k] = gs[k]
                frases = gs.get("romper") == "frases"
                if gs.get("lineas"):
                    out["lineas"] = gs["lineas"]
                elif gs["tipo"] == "cartela":
                    est = ROT["cartela"]
                    out["lineas"] = C.partir_lineas(
                        texto,
                        est["fuente"],
                        gs.get("cuerpo") or est["cuerpo"],
                        gs["ancho"] or 620,
                        forma="parejo",
                        mayusculas=False,
                        solo_tras_punto=frases,
                    )
                else:
                    est = ROT["murmullo" if gs["tipo"] == "murmullo" else "dialogo"]
                    out["lineas"] = C.partir_lineas(
                        texto,
                        est["fuente"],
                        est["cuerpo"] * (36 / 34 if gs["tipo"] == "grito" else 1),
                        gs["ancho"] or 400,
                        solo_tras_punto=frases,
                    )
                assert " ".join(out["lineas"]) == texto, (vid, out["lineas"], texto)
                previo[b] = gid
                globos.append(out)
            for b in {x["bloque"] for x in globos}:
                junto = " ".join(
                    x["texto"]
                    for x in sorted(
                        [x for x in globos if x["bloque"] == b],
                        key=lambda x: x.get("parte", 1),
                    )
                )
                esperado = guion["_final"] if b == "_final" else bloques[b]["texto"]
                if junto != esperado:
                    raise SystemExit(
                        f"{vid}: el texto partido no suma el del guion:\n  {junto}\n  {esperado}"
                    )
            usados = {x["bloque"] for x in globos}
            faltan = [i for i in range(len(bloques)) if i not in usados]
            if faltan:
                raise SystemExit(f"{vid}: faltan en la maqueta los bloques del guion {faltan}")
            v["globos"] = globos
            v["onomatopeyas"] = [
                dict(
                    {"id": f"{vid}_sfx_{s['trazo']}"},
                    **{kk: vv for kk, vv in s.items() if vv is not None},
                )
                for s in spec.get("onomatopeyas", [])
            ]
            pag["vinetas"].append(v)
        pags.append(pag)
    ids = [v["id"] for p in pags for v in p["vinetas"]]
    if "--parcial" in sys.argv:
        esperadas = [x for x in dire if x in ids]
        if len(ids) < len(dire):
            print(f"(parcial: {len(ids)} de {len(dire)} viñetas)")
    else:
        esperadas = list(dire.keys())
    assert ids == esperadas, "las viñetas de la maqueta no son las de la dirección, en orden"
    return {
        "obra": "La Guerra del Dios Creador",
        "capitulo": 4,
        "titulo": "El primer frente",
        "version": "borrador 1 (13-10-2026)",
        "lectura": "izquierda_a_derecha",
        "unidades": "marcos y tamaños en px de página (1654 de ancho); pos y cola de globos y onomatopeyas en fracciones (0..1) de la caja de su viñeta; no_tapar en fracciones de la IMAGEN; foco en fracciones de la imagen",
        "fuentes": {
            "guion": GUION,
            "direccion": DIRECCION,
            "vinetas": ["../vinetas_cap4.json"],
            "arte": "../arte",
            "trazos_sfx": "sfx_cap4.json",
            "estilo_rotulacion": "el de los capítulos 1 a 3 (cap1-piloto/maqueta): mismas fuentes y formas de globo",
        },
        "pagina": {
            "ancho": W,
            "alto": H,
            "formato": "B5 (ISO, 176 × 250 mm) a ~239 ppp; proporción 1:√2",
            "margen": MARGEN,
            "calle": {"entre_filas": CF, "entre_columnas": CC},
            "borde_tinta": 6,
            "zona_segura": 60,
            "nota": "Impares a la derecha (lomo a la izquierda) y pares a la izquierda. Lo que sangra llega al borde de la hoja.",
        },
        "rotulacion": ROT,
        "decisiones_de_puesta_en_escena": DECISIONES,
        "observaciones": OBSERVACIONES,
        "paginas": pags,
    }


if __name__ == "__main__":
    m = armar()
    destino = os.path.join(
        PAGINAS,
        "maqueta.json" if "--sobrescribir" in sys.argv else "maqueta.nueva.json",
    )
    texto = json.dumps(m, ensure_ascii=False, indent=1)
    texto = re.sub(
        r"\[\s+([-\d., \n]+?)\s+\]",
        lambda x: "[" + re.sub(r"\s+", " ", x.group(1)).strip() + "]",
        texto,
    )
    with open(destino, "w", encoding="utf-8") as f:
        f.write(texto + "\n")
    print(destino, sum(len(p["vinetas"]) for p in m["paginas"]), "viñetas")
