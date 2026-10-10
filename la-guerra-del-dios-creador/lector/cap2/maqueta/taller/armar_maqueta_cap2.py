"""Borrador de la maqueta del capítulo 2: escribe ../maqueta.json a partir del guion, la dirección y las fichas.

Es el mismo armador que el del capítulo 1 (cap1-piloto/maqueta/taller/armar_maqueta.py), con las
páginas del capítulo 2. maqueta.json es la FUENTE DE VERDAD de la maquetación: los ajustes finos
(globos que tapan caras, caras a no tapar medidas en la imagen escogida) se hacen ahí, a mano.

  python3 taller/armar_maqueta_cap2.py                 -> escribe ../maqueta.nueva.json
  python3 taller/armar_maqueta_cap2.py --sobrescribir  -> escribe ../maqueta.json

Qué sale de dónde:
  textos         guion del capítulo 2, leído con el lector de componer.py; si un texto partido en
                 dos globos no suma exactamente el del guion, este programa se detiene.
  resolución, título, qué muestra   ../../vinetas_cap2.json (lo arma gen_cap2.py)
  plano, onomatopeyas, intensidad   lector/datos/direccion.json, capítulo «2»
  marcos, posiciones de globos, caras a no tapar   decisiones de maquetación (lista DECISIONES)
"""

import json
import os
import re
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
PAGINAS = os.path.dirname(AQUI)
CAP2 = os.path.dirname(PAGINAS)
S = os.path.dirname(CAP2)
sys.path.insert(0, os.path.join(S, "cap1", "paginas"))
import componer as C  # noqa: E402

REPO = "/home/user/motor-glosas-hus/la-guerra-del-dios-creador"
GUION = (
    REPO + "/capitulos/arco-01-el-alzamiento-de-los-ecos/capitulo-02-mil-rostros-ninguna-verdad.md"
)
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
    "TOBÍAS": "tobias",
    "ALEJANDRO": "alejandro_magno",
    "JUANA": "juana_de_arco",
    "BOUDICA": "boudica",
    "MUSASHI": "miyamoto_musashi",
    "CATALINA": "catalina_de_erauso",
    "FALSO TOBÍAS": "cambiantes",
    "FALSA JUANA": "cambiantes",
    "CAMBIANTE LÍDER": "cambiantes",
}


def area_viva(n):
    if n % 2:
        return [MARGEN["lomo"], MARGEN["arriba"], W - MARGEN["exterior"], H - MARGEN["abajo"]]
    return [MARGEN["exterior"], MARGEN["arriba"], W - MARGEN["lomo"], H - MARGEN["abajo"]]


def R(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def fichas():
    out = {}
    for v in json.load(open(os.path.join(CAP2, "vinetas_cap2.json"), encoding="utf-8")):
        w, h = (int(x) for x in v["resolucion"].split("x"))
        out[v["id"]] = dict(
            titulo=v["titulo_es"],
            que_muestra=v["que_muestra_es"],
            nota=v.get("nota_es", ""),
            res=[w, h],
            fuente_res="cap2/vinetas_cap2.json",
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
    # PÁGINA 1 — los Cambiantes avanzan; Tobías y Nerea; el círculo 6
    x0, xm, xm2, x1 = cols(1)
    P[1] = dict(
        nota="Arriba, a sangre por arriba y por fuera, la marcha de los Cambiantes (enlaza con la splash final del capítulo 1) con el título del capítulo; abajo, la pregunta de Tobías y el círculo 6 que apenas se enciende.",
        vinetas=[
            dict(
                id="p1.1",
                marco=R(x0, 0, W, 1010),
                sangra=["arriba", "derecha"],
                globos=[],
                no_tapar=[medida("la multitud (filas de abajo)", 0.5, 0.75, 0.48, 0.22)],
            ),
            dict(
                id="p1.2",
                marco=R(x0, 1058, xm, 2169),
                globos=[
                    g("dialogo", 0, [0.3, 0.085], cola=[0.45, 0.2], ancho=220),
                    g(
                        "dialogo",
                        1,
                        [0.62, 0.74],
                        "No importa cuántas parezcan ser.",
                        cola=[1.0, 0.62],
                        fuera=True,
                        ancho=260,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.55, 0.88],
                        "Importa cuántas son de verdad.",
                        ancho=260,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Nerea queda fuera del cuadro (a la derecha): su cola sale por el borde. Imagen 2123: la cara de Tobías arriba a la izquierda; el primer globo va sobre su pelo y los de Nerea abajo, sobre la chaqueta.",
                no_tapar=[medida("cara de Tobías", 0.3, 0.28, 0.14, 0.12)],
            ),
            dict(
                id="p1.3",
                marco=R(xm2, 1058, x1, 2169),
                globos=[
                    g(
                        "cartela",
                        0,
                        [0.06, 0.05],
                        ancho=430,
                        lineas=["Círculo 6.", "El último en encenderse."],
                    )
                ],
                nota="Imagen r s2134 (acabado de noche, resplandor bajo): el aro en el centro con la luz débil adentro; la cartela va arriba a la izquierda, sobre el suelo oscuro.",
                no_tapar=[medida("el aro y la luz", 0.5, 0.46, 0.42, 0.22)],
            ),
        ],
        rotulos=[
            dict(
                id="p1_titulo",
                tipo="titulo",
                vineta="p1.1",
                pos=[0.5, 0.27],
                ancla="centro",
                origen="decision_maqueta",
                nota="Título del capítulo sobre la primera viñeta, como en el capítulo 1 (allá iba en la splash). No es texto de página del guion: sale de su encabezado. Se puede quitar. Va sobre el cielo (imagen r s2115): ahí tapa una figura sola con un resplandor que la IA dibujó en el horizonte y que el guion no tiene.",
                lineas_titulo=[
                    {
                        "texto": "LA GUERRA DEL DIOS CREADOR",
                        "fuente": "fuentes/eb-garamond.woff2",
                        "cuerpo": 28,
                        "filete": 4,
                        "interlinea": 1.6,
                    },
                    {
                        "texto": "Capítulo 2",
                        "fuente": "fuentes/eb-garamond-italic.woff2",
                        "cuerpo": 38,
                        "filete": 5,
                        "interlinea": 1.3,
                    },
                    {
                        "texto": "Mil rostros, ninguna verdad",
                        "fuente": "fuentes/eb-garamond-italic.woff2",
                        "cuerpo": 78,
                        "filete": 6,
                        "interlinea": 1.1,
                    },
                ],
            )
        ],
    )
    # PÁGINA 2 — Catalina se levanta, evalúa, pide un arma
    x0, xm, xm2, x1 = cols(2)
    P[2] = dict(
        nota="Arriba, lado a lado, Catalina que se levanta (a sangre arriba y por fuera) y su mirada que evalúa; abajo, a lo ancho, su paso hacia el frente.",
        vinetas=[
            dict(
                id="p2.1",
                marco=R(0, 0, xm, 1450),
                sangra=["arriba", "izquierda"],
                globos=[g("cartela", 0, [0.08, 0.9], ancho=360)],
                nota="Imagen 2143: Catalina desde abajo, la cara y el sombrero arriba a la izquierda, las botas abajo al centro; la cartela con su nombre va abajo a la izquierda, sobre el humo.",
                no_tapar=[
                    medida("cara de Catalina (desde abajo)", 0.4, 0.165, 0.08, 0.06),
                    medida("las botas", 0.5, 0.82, 0.12, 0.1),
                ],
            ),
            dict(
                id="p2.2",
                marco=R(xm2, 150, x1, 1450),
                globos=[
                    g(
                        "pensamiento",
                        0,
                        [0.27, 0.09],
                        "Bien. No sé dónde estoy, no sé en qué año estoy,",
                        ancho=300,
                        parte=1,
                    ),
                    g(
                        "pensamiento",
                        0,
                        [0.835, 0.21],
                        "pero sé reconocer una emboscada cuando la veo venir.",
                        cola=[0.62, 0.36],
                        ancho=205,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2152: Catalina de pie en el centro, el sombrero y la cara arriba; el pensamiento va arriba, por encima del sombrero y a su derecha, sobre el humo, y las burbujitas bajan a la cara desde el segundo.",
                no_tapar=[
                    medida("cara de Catalina", 0.47, 0.375, 0.09, 0.07),
                    medida("el sombrero", 0.4, 0.26, 0.2, 0.07),
                ],
            ),
            dict(
                id="p2.3",
                marco=R(0, 1498, x1, 2169),
                sangra=["izquierda"],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.665, 0.12],
                        "Alguien deme un arma.",
                        cola=[0.47, 0.3],
                        ancho=230,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.865, 0.34],
                        "Las preguntas las hago después de que esas cosas dejen de acercarse.",
                        ancho=320,
                        parte=2,
                        enlace=True,
                    ),
                ],
                foco=[0.5, 0.39],
                nota="Imagen 2161: Catalina avanza con la mano extendida, la cara y el sombrero arriba a la izquierda del centro; figuras pequeñas detrás. El foco sube (0,39) para que el recorte no le corte el sombrero (corta las piernas a la rodilla). Los dos globos van a su derecha, sobre el humo, por encima de las figuras del fondo.",
                no_tapar=[
                    medida("cara de Catalina", 0.375, 0.22, 0.07, 0.1),
                    medida("el sombrero", 0.39, 0.09, 0.18, 0.08),
                    medida("la mano extendida", 0.17, 0.35, 0.06, 0.05),
                ],
            ),
        ],
    )
    # PÁGINA 3 — el mismo rostro; Musashi; el falso Tobías
    x0, xm, xm2, x1 = cols(3)
    P[3] = dict(
        nota="Arriba, a sangre, las caras iguales ya de cerca; abajo, Musashi que las mide y el falso Tobías, lo último antes de pasar la hoja.",
        vinetas=[
            dict(
                id="p3.1",
                marco=R(x0, 0, W, 1010),
                sangra=["arriba", "derecha"],
                globos=[],
                no_tapar=[
                    medida("las tres caras iguales de la primera fila", 0.5, 0.6, 0.36, 0.1),
                    medida("las caras de la segunda fila", 0.55, 0.39, 0.38, 0.07),
                ],
            ),
            dict(
                id="p3.2",
                marco=R(x0, 1058, xm, 2169),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.27, 0.08],
                        "Ese rostro no pertenece a nadie.",
                        cola=[0.43, 0.19],
                        ancho=240,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.76, 0.1],
                        "Está hecho para no ser recordado.",
                        ancho=220,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2182: los dos globos arriba, uno a cada lado del moño; abajo están las manos y la espada.",
                no_tapar=[medida("cara de Musashi", 0.52, 0.33, 0.11, 0.13)],
            ),
            dict(
                id="p3.3",
                marco=R(xm2, 1058, x1, 2169),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.28, 0.08],
                        "Nerea, diles que bajen las armas.",
                        cola=[0.42, 0.24],
                        ancho=240,
                        parte=1,
                    ),
                    g("dialogo", 0, [0.74, 0.12], "Son aliados.", ancho=170, parte=2, enlace=True),
                ],
                nota="Imagen 2191: los dos globos arriba, sobre el halo claro; la cara va en el centro.",
                no_tapar=[medida("cara del falso Tobías", 0.56, 0.47, 0.18, 0.15)],
            ),
        ],
    )
    # PÁGINA 4 — el Tobías real; Boudica no duda; el puño atraviesa humo
    x0, xm, xm2, x1 = cols(4)
    P[4] = dict(
        nota="Arriba, lado a lado, el grito de Tobías y Boudica que ya pega; abajo, a lo ancho y a sangre por fuera, el puño que atraviesa humo: el golpe de la página.",
        vinetas=[
            dict(
                id="p4.1",
                marco=R(x0, 150, xm, 1261),
                globos=[g("grito", 0, [0.5, 0.1], cola=[0.42, 0.2], ancho=300)],
                no_tapar=[medida("cara de Tobías", 0.53, 0.33, 0.17, 0.16)],
            ),
            dict(
                id="p4.2",
                marco=R(xm2, 150, x1, 1261),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.27, 0.085],
                        "A mí me da igual cuál de los dos es real.",
                        cola=[0.5, 0.2],
                        ancho=240,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.32, 0.25],
                        "Ninguno de los dos me ha dado una razón para confiar.",
                        ancho=270,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2211: los dos globos arriba a la izquierda, uno debajo del otro, entre la cara (a la derecha) y el puño (abajo).",
                no_tapar=[
                    medida("cara de Boudica", 0.67, 0.37, 0.12, 0.11),
                    medida("el puño", 0.22, 0.48, 0.13, 0.09),
                ],
            ),
            dict(
                id="p4.3",
                marco=R(0, 1309, x1, 2169),
                sangra=["izquierda"],
                globos=[g("dialogo", 0, [0.89, 0.12], cola=[0.8, 0.24], ancho=320)],
                onomatopeyas=[
                    onom(
                        "fsshh",
                        "FSSHH",
                        [0.52, 0.72],
                        560,
                        -4,
                        "blanco",
                        "direccion",
                        ["FSSHH", 3],
                        None,
                    )
                ],
                nota="Imagen 2222: Boudica a la derecha, el puño metido en el humo a la izquierda; FSSHH sobre el humo, debajo del puño.",
                no_tapar=[
                    medida("cara de Boudica", 0.755, 0.3, 0.04, 0.07),
                    medida("el puño dentro del humo", 0.43, 0.48, 0.05, 0.07),
                ],
            ),
        ],
    )
    # PÁGINA 5 — las copias; Alejandro entre copias; la falsa Juana
    x0, xm, xm2, x1 = cols(5)
    P[5] = dict(
        nota="Tres franjas a lo ancho: el caos de las copias, Alejandro rodeado de sí mismo y la falsa Juana frente a la verdadera (el gancho al pasar la hoja).",
        vinetas=[
            dict(
                id="p5.1",
                marco=R(x0, 150, x1, 791),
                globos=[g("cartela", 0, [0.03, 0.06], ancho=640)],
                onomatopeyas=[
                    onom(
                        "zawa1",
                        "ZAWA",
                        [0.3, 0.82],
                        340,
                        -5,
                        "negro",
                        "direccion",
                        ["ZAWA ZAWA", 2],
                        None,
                    ),
                    onom(
                        "zawa2",
                        "ZAWA",
                        [0.76, 0.76],
                        290,
                        6,
                        "negro",
                        "direccion",
                        ["ZAWA ZAWA", 2],
                        None,
                        "La dirección da «ZAWA ZAWA»: va como dos piezas.",
                    ),
                ],
                foco=[0.5, 0.36],
                nota="Imagen r s2235: las caras copiadas en una franja a media altura, sobre los cuerpos envueltos; el foco sube (0,36) para que quede a la vista la bruma de arriba, donde va la cartela; los dos ZAWA van abajo, sobre los cuerpos.",
                no_tapar=[medida("las caras copiadas", 0.5, 0.37, 0.49, 0.17)],
            ),
            dict(
                id="p5.2",
                marco=R(x0, 839, x1, 1480),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.15, 0.7],
                        "Qué manera más patética de hacer la guerra.",
                        cola=[0.42, 0.56],
                        ancho=300,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.33, 0.86],
                        "Ni siquiera se atreven a mostrar su propia cara.",
                        ancho=300,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2242: cinco caras en fila arriba (Alejandro al centro); los globos van abajo, sobre las armaduras, y la cola sube a su cuello.",
                no_tapar=[
                    medida("cara de Alejandro (al centro)", 0.5, 0.36, 0.11, 0.15),
                    medida("cara de la copia de la izquierda", 0.27, 0.36, 0.07, 0.12),
                    medida("cara de la copia de la derecha", 0.72, 0.36, 0.07, 0.12),
                ],
            ),
            dict(
                id="p5.3",
                marco=R(x0, 1528, x1, 2169),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.86, 0.13],
                        "Las voces han vuelto.",
                        cola=[0.72, 0.2],
                        ancho=220,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.86, 0.36],
                        "Me están diciendo que la verdadera enemiga eres tú.",
                        ancho=330,
                        parte=2,
                        enlace=True,
                    ),
                ],
                foco=[0.5, 0.58],
                nota="Imagen 2252: la falsa Juana es la de la DERECHA (la que reza) y la verdadera, la de la izquierda; los globos van a la derecha, sobre el disco oscuro. El foco baja (0,58) para que el recorte deje fuera el disco claro de arriba a la izquierda, que parece una luna (el cielo de la fortaleza no tiene luna).",
                no_tapar=[
                    medida("cara de la falsa Juana (derecha)", 0.62, 0.38, 0.08, 0.13),
                    medida("cara de la verdadera Juana (izquierda)", 0.37, 0.38, 0.08, 0.13),
                    medida("las manos que rezan", 0.56, 0.78, 0.05, 0.08),
                ],
            ),
        ],
    )
    # PÁGINA 6 — Juana; la luz; la falsa Juana grita
    x0, xm, xm2, x1 = cols(6)
    P[6] = dict(
        nota="Arriba, lado a lado, la mirada de Juana y la luz en su mano; abajo, a lo ancho y a sangre por fuera, el grito de la falsa Juana.",
        vinetas=[
            dict(
                id="p6.1",
                marco=R(x0, 150, xm, 1261),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.3, 0.68],
                        "Mis voces se callaron hace un rato.",
                        cola=[0.45, 0.5],
                        ancho=240,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.62, 0.84],
                        "Si las tuyas siguen hablando, entonces tú no eres yo.",
                        ancho=270,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2261: la cara y el pelo llenan el ancho de arriba; los globos van abajo, sobre el peto, y la cola sube al mentón.",
                no_tapar=[medida("cara de Juana", 0.48, 0.28, 0.16, 0.14)],
            ),
            dict(
                id="p6.2",
                marco=R(xm2, 150, x1, 1261),
                globos=[],
                onomatopeyas=[
                    onom(
                        "shiiing",
                        "SHIIING",
                        [0.5, 0.86],
                        540,
                        -6,
                        "luz",
                        "direccion",
                        ["SHIIING", 4],
                        "luz",
                    )
                ],
                no_tapar=[medida("la mano con la luz", 0.52, 0.43, 0.28, 0.27)],
            ),
            dict(
                id="p6.3",
                marco=R(0, 1309, x1, 2169),
                sangra=["izquierda"],
                globos=[g("cartela", 0, [0.04, 0.07], ancho=560)],
                onomatopeyas=[
                    onom(
                        "aaaagh",
                        "¡AAAAGH!",
                        [0.62, 0.78],
                        720,
                        -5,
                        "negro",
                        "direccion",
                        ["AAAAGH", 4],
                        "latido",
                    )
                ],
                nota="Imagen 2281: la cara arriba a la derecha, atravesada por el haz; ¡AAAAGH! va abajo, sobre la armadura.",
                no_tapar=[medida("cara de la falsa Juana que grita", 0.65, 0.3, 0.13, 0.2)],
            ),
        ],
    )
    # PÁGINA 7 — Catalina calcula; la mirada; el Hábito Descosido (splash de acción)
    x0, xm, xm2, x1 = cols(7)
    P[7] = dict(
        nota="Arriba, lado a lado y más bajas, la pausa de Catalina y su mirada nueva; abajo, grande y a sangre por abajo y por fuera, el golpe del Hábito Descosido.",
        vinetas=[
            dict(
                id="p7.1",
                marco=R(x0, 150, xm, 1050),
                globos=[
                    g(
                        "pensamiento",
                        0,
                        [0.28, 0.6],
                        "Pasé años de mi vida haciéndome pasar por otra persona.",
                        cola=[0.47, 0.36],
                        ancho=290,
                        parte=1,
                    ),
                    g(
                        "pensamiento",
                        0,
                        [0.64, 0.83],
                        "Sé exactamente qué se siente fingir bien... y sé exactamente qué se siente fingir mal.",
                        ancho=320,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen r s2296: la cara y el sombrero llenan el tercio de arriba; los dos pensamientos van abajo, sobre la capa, uno tras otro, con las burbujitas hacia el mentón.",
                no_tapar=[
                    medida("cara de Catalina", 0.53, 0.3, 0.1, 0.08),
                    medida("el sombrero", 0.55, 0.22, 0.34, 0.1),
                ],
            ),
            dict(
                id="p7.2",
                marco=R(xm2, 150, x1, 1050),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.3, 0.66],
                        "Ninguno de ustedes sabe lo que se siente tener que decidir, todos los días, quién vas a fingir ser.",
                        cola=[0.44, 0.5],
                        ancho=300,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.7, 0.86],
                        "Eso no se puede copiar con magia.",
                        ancho=240,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2302: la cara y el sombrero llenan la mitad de arriba; los dos globos van abajo, sobre el jubón y las líneas de foco, y la cola sube al mentón.",
                no_tapar=[medida("cara de Catalina (primer plano)", 0.5, 0.31, 0.24, 0.17)],
            ),
            dict(
                id="p7.3",
                marco=R(x0, 1098, W, H),
                sangra=["abajo", "derecha"],
                globos=[g("cartela", 0, [0.04, 0.76], ancho=600)],
                onomatopeyas=[
                    onom(
                        "tak1",
                        "¡TAK!",
                        [0.1, 0.22],
                        250,
                        -8,
                        "negro",
                        "direccion",
                        ["TAK", 3],
                        "filo",
                    ),
                    onom(
                        "tak2",
                        "¡TAK!",
                        [0.84, 0.5],
                        240,
                        6,
                        "negro",
                        "direccion",
                        ["TAK", 3],
                        "filo",
                        "La dirección da «¡TAK! ¡TAK!»: va como dos golpes.",
                    ),
                ],
                nota="Imagen 2311: Catalina en el centro-izquierda, con el sombrero arriba y la ropera hacia la derecha; siluetas de Cambiantes a los dos lados. La cartela del Hábito Descosido va abajo a la izquierda, sobre las cabezas de los Cambiantes (arriba el sombrero llena el ancho); un ¡TAK! a cada lado, sobre las siluetas que golpea.",
                no_tapar=[
                    medida("cara de Catalina", 0.45, 0.22, 0.05, 0.08),
                    medida("el sombrero", 0.46, 0.17, 0.2, 0.12),
                    medida("la mano con la ropera", 0.31, 0.47, 0.1, 0.08),
                ],
            ),
        ],
    )
    # PÁGINA 8 — el líder retrocede; todo el que finge, duda; la primera inseguridad
    x0, xm, xm2, x1 = cols(8)
    P[8] = dict(
        nota="Arriba, a lo ancho y a sangre, el líder que retrocede ante Catalina; abajo, lado a lado, lo que ella le dice y la primera duda en la cara de él.",
        vinetas=[
            dict(
                id="p8.1",
                marco=R(0, 0, x1, 1010),
                sangra=["arriba", "izquierda"],
                globos=[g("dialogo", 0, [0.62, 0.17], cola=[0.36, 0.27], ancho=280)],
                nota="Imagen r s2325: el líder a la izquierda, la cabeza arriba, echándose hacia atrás; su globo va arriba a la derecha, sobre el humo, y la cola llega a la cabeza.",
                no_tapar=[
                    medida("cabeza del líder", 0.27, 0.31, 0.07, 0.1),
                    medida("la mano", 0.73, 0.79, 0.05, 0.05),
                ],
            ),
            dict(
                id="p8.2",
                marco=R(x0, 1058, xm, 2169),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.72, 0.5],
                        "Sus rostros son perfectos. Pero ustedes no dudan nunca, y todo el que finge de verdad, duda.",
                        cola=[0.56, 0.3],
                        ancho=290,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.66, 0.82],
                        "Aunque sea un instante. Aunque sea solo por dentro.",
                        ancho=260,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2333: la cara y el sombrero arriba, la ropera en alto a la izquierda; los dos globos van a la derecha, sobre la capa y el humo, uno debajo del otro, y la cola sube al mentón.",
                no_tapar=[
                    medida("cara de Catalina", 0.48, 0.2, 0.1, 0.09),
                    medida("la ropera y la mano", 0.17, 0.5, 0.1, 0.28),
                ],
            ),
            dict(
                id="p8.3",
                marco=R(xm2, 1058, x1, 2169),
                globos=[],
                no_tapar=[medida("la cara insegura del líder", 0.5, 0.5, 0.32, 0.3)],
            ),
        ],
    )
    # PÁGINA 9 — Musashi contra tres
    x0, xm, xm2, x1 = cols(9)
    P[9] = dict(
        nota="Arriba, lado a lado, Musashi rodeado y su pensamiento; abajo, a lo ancho y a sangre por fuera, los tres cortes.",
        vinetas=[
            dict(
                id="p9.1",
                marco=R(x0, 150, xm, 1261),
                globos=[],
                nota="Imagen r s2354 retocada (acabado/tapar_luna.py): la luna de arriba se tapó, porque el cielo de la fortaleza no tiene luna. Con zoom para sacarla del recorte se cortaban los Cambiantes de los lados.",
                no_tapar=[medida("cara de Musashi", 0.48, 0.33, 0.05, 0.05)],
            ),
            dict(
                id="p9.2",
                marco=R(xm2, 150, x1, 1261),
                globos=[
                    g(
                        "pensamiento",
                        0,
                        [0.21, 0.085],
                        "No necesito saber cuál es real.",
                        cola=[0.4, 0.17],
                        ancho=250,
                        parte=1,
                    ),
                    g(
                        "pensamiento",
                        0,
                        [0.81, 0.135],
                        "Solo necesito que ninguno de los tres termine su ataque.",
                        cola=[0.62, 0.22],
                        ancho=205,
                        parte=2,
                    ),
                ],
                nota="Imagen 2361: los dos pensamientos arriba, uno a cada lado del moño (el segundo debajo del otro tapaba la cara, porque la nube de pensamiento es grande). Van sin cuello entre los dos, cada uno con sus burbujitas hacia la cabeza: el cuello cruzaba el moño.",
                no_tapar=[
                    medida("cara de Musashi", 0.52, 0.37, 0.1, 0.13),
                    medida(
                        "el moño (el nudo; las puntas sueltas de arriba a la derecha pueden quedar bajo la nube)",
                        0.5,
                        0.1,
                        0.05,
                        0.05,
                    ),
                ],
            ),
            dict(
                id="p9.3",
                marco=R(x0, 1309, W, 2169),
                sangra=["derecha"],
                globos=[g("cartela", 0, [0.03, 0.06], ancho=620)],
                onomatopeyas=[
                    onom(
                        "zas1",
                        "ZAS",
                        [0.17, 0.78],
                        220,
                        -12,
                        "negro",
                        "direccion",
                        ["ZAS", 3],
                        "filo",
                    ),
                    onom(
                        "zas2",
                        "ZAS",
                        [0.33, 0.55],
                        260,
                        -8,
                        "negro",
                        "direccion",
                        ["ZAS", 3],
                        "filo",
                    ),
                    onom(
                        "zas3",
                        "ZAS",
                        [0.47, 0.31],
                        300,
                        -14,
                        "negro",
                        "direccion",
                        ["ZAS", 3],
                        "filo",
                        "La dirección da «ZAS ZAS ZAS»: tres cortes, cada uno más grande.",
                    ),
                ],
                nota="Imagen 2371: Musashi a la derecha y los arcos del corte a la izquierda; los tres ZAS suben por los arcos, de abajo a la izquierda hacia él, cada uno más grande.",
                no_tapar=[
                    medida("cara de Musashi", 0.66, 0.36, 0.05, 0.08),
                    medida("cuerpo y espada de Musashi", 0.8, 0.5, 0.18, 0.32),
                ],
            ),
        ],
    )
    # PÁGINA 10 — Alejandro siente el mapa; grita; Boudica gira
    x0, xm, xm2, x1 = cols(10)
    P[10] = dict(
        nota="Tres franjas a lo ancho: los ojos cerrados de Alejandro, el grito con el campo de batalla detrás y el giro de Boudica.",
        vinetas=[
            dict(
                id="p10.1",
                marco=R(x0, 150, x1, 791),
                globos=[g("pensamiento", 0, [0.84, 0.22], cola=[0.73, 0.32], ancho=220)],
                nota="Imagen 2381: la cara un poco a la derecha del centro; el pensamiento a la derecha, sobre el fondo arremolinado.",
                no_tapar=[medida("cara de Alejandro (ojos cerrados)", 0.58, 0.34, 0.13, 0.2)],
            ),
            dict(
                id="p10.2",
                marco=R(x0, 839, x1, 1480),
                globos=[
                    g("grito", 0, [0.14, 0.13], "¡Boudica, a tu izquierda!", ancho=260, parte=1),
                    g(
                        "grito",
                        0,
                        [0.36, 0.19],
                        "¡Musashi, el del centro es el líder, el resto son copias!",
                        cola=[0.53, 0.42],
                        ancho=360,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2391: la cara a la derecha y la mano que señala a la izquierda; los dos gritos van arriba a la izquierda, entre la mano y la cara, sobre los escombros. La cola la lleva el segundo, para que no cruce por encima de él.",
                no_tapar=[
                    medida("cara de Alejandro gritando", 0.67, 0.5, 0.15, 0.24),
                    medida("la mano que señala", 0.12, 0.62, 0.12, 0.3),
                ],
            ),
            dict(
                id="p10.3",
                marco=R(x0, 1528, x1, 2169),
                globos=[
                    g("dialogo", 0, [0.4, 0.1], cola=[0.45, 0.28], ancho=230),
                    g("dialogo", 1, [0.86, 0.2], cola=[1.0, 0.4], fuera=True, ancho=230),
                ],
                onomatopeyas=[
                    onom(
                        "pam",
                        "¡PAM!",
                        [0.22, 0.76],
                        330,
                        -7,
                        "negro",
                        "direccion",
                        ["PAM", 4],
                        "latido",
                    )
                ],
                nota="Imagen 2401: el Cambiante a la izquierda (le llega el golpe a la cara) y Boudica en el centro, girando. Su pregunta va arriba, sobre el pelo; ¡PAM! va abajo a la izquierda, junto al golpe; Alejandro responde desde fuera del cuadro, a la derecha.",
                no_tapar=[
                    medida("cara de Boudica", 0.48, 0.48, 0.09, 0.13),
                    medida("cara del Cambiante golpeado", 0.21, 0.36, 0.09, 0.17),
                ],
            ),
        ],
    )
    # PÁGINA 11 — todos sobre el líder; era una prueba; dile a Loki
    x0, xm, xm2, x1 = cols(11)
    P[11] = dict(
        nota="Arriba, a lo ancho y a sangre, el grupo que cierra el círculo; abajo, lado a lado, el líder acorralado y la respuesta helada de Catalina.",
        vinetas=[
            dict(
                id="p11.1",
                marco=R(x0, 0, W, 1010),
                sangra=["arriba", "derecha"],
                globos=[],
                no_tapar=[medida("cara del líder", 0.49, 0.29, 0.07, 0.1)],
            ),
            dict(
                id="p11.2",
                marco=R(x0, 1058, xm, 2169),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.26, 0.6],
                        "Esto no era una invasión. Era una prueba.",
                        cola=[0.42, 0.33],
                        ancho=250,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.62, 0.82],
                        "Loki quería saber si ya sabían mentirse entre ustedes mismos, antes de que él tuviera que hacerlo por ustedes.",
                        ancho=300,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen r s2424: la cabeza y la cara en sombra arriba, con las figuras detrás; los dos globos van abajo, sobre la túnica y el pretil, y la cola sube hasta la boca.",
                no_tapar=[medida("cara del líder", 0.5, 0.25, 0.1, 0.09)],
            ),
            dict(
                id="p11.3",
                marco=R(xm2, 1058, x1, 2169),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.6, 0.66],
                        "Dile a Loki que la próxima vez que quiera robarnos la cara,",
                        cola=[0.5, 0.52],
                        ancho=280,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.66, 0.87],
                        "tendrá que venir él mismo a intentarlo.",
                        ancho=250,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2431: el sombrero y la cara arriba, la ropera a la izquierda; los dos globos van abajo, sobre las pinceladas, uno tras otro, y la cola sube al mentón.",
                no_tapar=[
                    medida("cara de Catalina", 0.45, 0.33, 0.13, 0.12),
                    medida("la ropera", 0.1, 0.35, 0.07, 0.3),
                ],
            ),
        ],
    )
    # PÁGINA 12 — la última sonrisa; el anillo vacío; se miran
    x0, xm, xm2, x1 = cols(12)
    P[12] = dict(
        nota="Arriba, lado a lado, la última sonrisa del líder y el humo que sube; abajo, a lo ancho y a sangre por fuera, los veinte que se miran en silencio.",
        vinetas=[
            dict(
                id="p12.1",
                marco=R(x0, 150, xm, 1261),
                globos=[g("dialogo", 0, [0.53, 0.13], cola=[0.54, 0.33], ancho=260)],
                nota="Imagen 2443: los ojos y la sonrisa ocupan la mitad de abajo; el globo va arriba, sobre la cabeza calva, y su cola tapa la marca negra de la frente.",
                no_tapar=[medida("los ojos en blanco y la sonrisa", 0.5, 0.63, 0.36, 0.27)],
            ),
            dict(
                id="p12.2",
                marco=R(xm2, 150, x1, 1261),
                globos=[],
                onomatopeyas=[
                    onom(
                        "fshhh",
                        "FSHHH",
                        [0.5, 0.56],
                        420,
                        -78,
                        "blanco",
                        "direccion",
                        ["FSHHH", 2],
                        None,
                    )
                ],
                nota="Imagen r s2454: la cabeza arriba y el cuerpo deshecho en un remolino de humo que baja hasta el suelo; FSHHH va a lo largo del remolino, casi vertical, como el humo que se lleva.",
                no_tapar=[medida("la cabeza del líder", 0.47, 0.2, 0.07, 0.07)],
            ),
            dict(
                id="p12.3",
                marco=R(0, 1309, x1, 2169),
                sangra=["izquierda"],
                globos=[],
                no_tapar=[
                    medida(
                        "las caras de los que se miran (franja de las cabezas, de punta a punta)",
                        0.5,
                        0.34,
                        0.47,
                        0.09,
                    )
                ],
            ),
        ],
    )
    # PÁGINA 13 — alivio y preocupación; Alejandro; ¿le pasa seguido?
    x0, xm, xm2, x1 = cols(13)
    P[13] = dict(
        nota="Arriba, a lo ancho y a sangre, Nerea y Tobías que miran el anillo; abajo, lado a lado, Alejandro pensativo y la pregunta de Catalina (su respuesta entra desde fuera del cuadro).",
        vinetas=[
            dict(
                id="p13.1",
                marco=R(x0, 0, W, 1010),
                sangra=["arriba", "derecha"],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.42, 0.2],
                        "Sobrevivieron a una prueba.",
                        cola=[0.3, 0.3],
                        ancho=230,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.46, 0.45],
                        "Loki no suele enviar pruebas que espera que alguien pase.",
                        ancho=300,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen r s2474: Nerea a la izquierda y Tobías a la derecha, con el resplandor blanco entre los dos; los dos globos van en ese claro, uno bajo el otro (así el cuello que los une es corto), con la cola hacia Nerea.",
                no_tapar=[
                    medida("cara de Nerea y su mano", 0.2, 0.33, 0.12, 0.13),
                    medida("cara de Tobías", 0.73, 0.34, 0.09, 0.12),
                ],
            ),
            dict(
                id="p13.2",
                marco=R(x0, 1058, xm, 2169),
                globos=[
                    g(
                        "pensamiento",
                        0,
                        [0.3, 0.72],
                        "Esto que sentí. Esto no es normal, ni siquiera para mí.",
                        cola=[0.42, 0.6],
                        ancho=280,
                        parte=1,
                    ),
                    g(
                        "pensamiento",
                        0,
                        [0.66, 0.88],
                        "Tengo que entender qué es antes de que vuelva a pasar en medio de una batalla real.",
                        ancho=290,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2482: la cara y el pelo llenan la mitad de arriba; los dos pensamientos van abajo, sobre la armadura, uno tras otro, con las burbujitas hacia el mentón.",
                no_tapar=[medida("cara de Alejandro", 0.5, 0.39, 0.26, 0.2)],
            ),
            dict(
                id="p13.3",
                marco=R(xm2, 1058, x1, 2169),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.22, 0.12],
                        "Usted gritó nombres y direcciones que no debería haber podido saber.",
                        cola=[0.47, 0.27],
                        ancho=260,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.84, 0.16],
                        "¿Le pasa seguido eso?",
                        cola=[0.66, 0.24],
                        ancho=170,
                        parte=2,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.2, 0.345],
                        "Hasta hace cinco minutos, nunca me había pasado en toda mi vida.",
                        cola=[0.0, 0.33],
                        fuera=True,
                        ancho=250,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.22, 0.49],
                        "O en toda mi muerte. Ya no sé cómo se dice.",
                        ancho=250,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 2492: el sombrero llena el ancho de arriba, la cara en el centro, la mano sobre la hoja abajo; la viñeta es angosta y lleva cuatro globos. Catalina habla primero: su primer globo va arriba a la izquierda, sobre el ala, y el segundo arriba a la derecha, también sobre el ala y más arriba que la respuesta de Alejandro (para que se lea antes); van sin cuello entre los dos, cada uno con su cola, porque el cuello cruzaba la cara. Lo de Alejandro va a la izquierda, desde fuera del cuadro (hacia donde ella mira de reojo), uno debajo del otro, por encima de la empuñadura.",
                no_tapar=[
                    medida("cara de Catalina", 0.55, 0.22, 0.1, 0.07),
                    medida("la mano sobre la hoja", 0.5, 0.63, 0.08, 0.06),
                    medida("la empuñadura", 0.33, 0.63, 0.09, 0.06),
                ],
            ),
        ],
    )
    # PÁGINA 14 — el primer amanecer (splash final)
    P[14] = dict(
        nota="Splash final a sangre. La cartela grande va arriba, en el cielo del amanecer; la pequeña (Zeus) y el texto de fin de capítulo, al pie.",
        vinetas=[
            dict(
                id="p14.1",
                marco=R(0, 0, W, H),
                sangra=["arriba", "abajo", "izquierda", "derecha"],
                globos=[
                    g("cartela", 0, [0.075, 0.07], ancla="arriba-izquierda", ancho=590, cuerpo=38),
                    g(
                        "cartela",
                        1,
                        [0.5, 0.885],
                        ancla="abajo-centro",
                        alinear="centro",
                        ancho=780,
                        cuerpo=27,
                    ),
                    g(
                        "cartela",
                        "_final",
                        [0.5, 0.96],
                        ancla="abajo-centro",
                        alinear="centro",
                        ancho=900,
                        cuerpo=26,
                    ),
                ],
                nota="Imagen r s2506: el sol sale arriba al centro, sobre el muro del anillo, y los sobrevivientes lo miran de espaldas. La cartela grande va arriba a la izquierda, en el cielo, donde empieza la lectura y sin tapar el sol; la pequeña (Zeus) y el texto final, al pie, entre los dos sentados de primer plano.",
                no_tapar=[
                    medida(
                        "el sol: el núcleo y los rayos fuertes (las puntas tenues de la izquierda quedan bajo la cartela)",
                        0.535,
                        0.06,
                        0.115,
                        0.07,
                    ),
                    medida("el sol sobre el muro", 0.55, 0.21, 0.08, 0.04),
                    medida("cabeza del sentado de la izquierda", 0.25, 0.71, 0.07, 0.05),
                    medida("cabeza del sentado de la derecha", 0.73, 0.66, 0.06, 0.05),
                    medida("el sentado del medio", 0.53, 0.56, 0.08, 0.08),
                    medida("los de pie junto al muro", 0.55, 0.4, 0.17, 0.06),
                ],
            ),
        ],
    )
    return P


DECISIONES = [
    {
        "donde": "todo",
        "que": "El mismo formato, márgenes, calles y rotulación que el capítulo 1 (B5, impares a la derecha; Kalam en mayúsculas para el diálogo y EB Garamond itálica para las cartelas).",
    },
    {
        "donde": "todo",
        "que": "Los parlamentos largos se partieron en dos globos. El texto es el del guion, letra por letra: solo se decidió dónde partir.",
    },
    {
        "donde": "p1.1",
        "que": "Título del capítulo («La Guerra del Dios Creador · Capítulo 2 · Mil rostros, ninguna verdad») sobre la primera viñeta, como en el capítulo 1. No es texto de página del guion. Se puede quitar.",
    },
    {
        "donde": "p1.2, p10.3, p13.3",
        "que": "Nerea (p1.2) y Alejandro (p10.3 y p13.3) hablan desde fuera del cuadro: su cola sale por el borde. El lado es decisión de maqueta.",
    },
    {
        "donde": "p3.3",
        "que": "El falso Tobías («imitando la voz real») va en globo normal, como si fuera Tobías: el engaño es justo que suena igual.",
    },
    {
        "donde": "p4.1, p10.2",
        "que": "El «¡Ese no soy yo!» de Tobías y lo que Alejandro grita («en voz alta, gritando») van en globo de grito.",
    },
    {
        "donde": "p5.1, p7.3, p9.3",
        "que": "Las onomatopeyas que la dirección repite (ZAWA ZAWA, ¡TAK! ¡TAK!, ZAS ZAS ZAS) van como piezas sueltas, como los ZSH del capítulo 1.",
    },
    {
        "donde": "p12.2",
        "que": "La dirección la pone ancha; va vertical, al lado de p12.1, porque p12.3 (los veinte que se miran) necesita el ancho.",
    },
    {
        "donde": "todo",
        "que": "Las «caras a no tapar» (no_tapar) se midieron a ojo sobre cada imagen escogida, con taller/cuadricula.py (medida(...), «estimada»: false). Los globos se movieron hasta que la revisión de componer.py no dio ningún aviso.",
    },
    {
        "donde": "p13.1",
        "que": "Los dos globos de Nerea van juntos en el claro de luz entre ella y Tobías, uno bajo el otro, para que el cuello que los une sea corto y no cruce la viñeta.",
    },
    {
        "donde": "p14.1",
        "que": "La cartela grande va arriba a la izquierda y no al centro, para no tapar el sol que sale; la pequeña (Zeus) y el texto final, al pie.",
    },
]

OBSERVACIONES = [
    "El guion del capítulo 1 (p11.1) nombra a Catalina entre los veinte que ya están de pie, pero en el capítulo 2 su círculo es el último en encenderse y se levanta en p2.1. Ya estaba anotado en la ficha de p2.1 (vinetas-clave.json): decidir cuál se corrige es del autor.",
    "La página 7 cae a la derecha y su golpe (p7.3) queda abajo, a sangre: se descubre al pasar la hoja de la 6, junto con la página 6.",
]


def armar():
    guion = C.leer_guion(GUION)
    fi = fichas()
    dire = json.load(open(DIRECCION, encoding="utf-8"))["2"]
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
                etiqueta = (
                    (quien or ("final" if b == "_final" else "cartela"))
                    .lower()
                    .replace("í", "i")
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
                        [x for x in globos if x["bloque"] == b], key=lambda x: x.get("parte", 1)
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
    assert ids == list(dire.keys()), (
        "las viñetas de la maqueta no son las de la dirección, en orden"
    )
    return {
        "obra": "La Guerra del Dios Creador",
        "capitulo": 2,
        "titulo": "Mil rostros, ninguna verdad",
        "version": "borrador 1 (07-10-2026)",
        "lectura": "izquierda_a_derecha",
        "unidades": "marcos y tamaños en px de página (1654 de ancho); pos y cola de globos y onomatopeyas en fracciones (0..1) de la caja de su viñeta; no_tapar en fracciones de la IMAGEN; foco en fracciones de la imagen",
        "fuentes": {
            "guion": GUION,
            "direccion": DIRECCION,
            "vinetas": ["../vinetas_cap2.json"],
            "arte": "../arte",
            "trazos_sfx": "sfx_cap2.json",
            "estilo_rotulacion": "el del capítulo 1 (cap1-piloto/maqueta): mismas fuentes y formas de globo",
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
        PAGINAS, "maqueta.json" if "--sobrescribir" in sys.argv else "maqueta.nueva.json"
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
