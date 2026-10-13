"""Maqueta del capítulo 3: escribe ../maqueta.json a partir del guion, la dirección y las fichas.

Es el mismo armador de los capítulos 1 y 2 (cap1-piloto/maqueta/taller/armar_maqueta.py y
cap2/maqueta/taller/armar_maqueta_cap2.py), con las páginas del capítulo 3. maqueta.json es la
FUENTE DE VERDAD de la maquetación: los ajustes finos (globos que tapan caras, caras a no tapar
medidas en la imagen escogida) se hacen aquí y se vuelve a escribir.

  python3 taller/armar_maqueta_cap3.py                 -> escribe ../maqueta.nueva.json
  python3 taller/armar_maqueta_cap3.py --sobrescribir  -> escribe ../maqueta.json

Qué sale de dónde:
  textos         guion del capítulo 3, leído con el lector de componer.py; si un texto partido en
                 dos globos no suma exactamente el del guion, este programa se detiene.
  resolución, título, qué muestra   ../../vinetas_cap3.json (lo arma gen_cap3.py)
  plano, intensidad, ánimo          lector/datos/direccion.json, capítulo «3» (este capítulo no
                                    tiene onomatopeyas: ni el guion ni la dirección las piden)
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
CAP3 = os.path.dirname(PAGINAS)
S = os.path.dirname(CAP3)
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
GUION = (
    REPO + "/capitulos/arco-01-el-alzamiento-de-los-ecos/capitulo-03-el-rey-que-no-pidio-corona.md"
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
    "GENGIS KAN": "gengis_kan",
    "ESPARTACO": "espartaco",
    "VLAD III": "vlad_iii",
    "LEÓNIDAS": "leonidas_i",
    "SARGÓN": "sargon_de_acad",
    "ARTEMISIA": "artemisia_i",
    "ALEJANDRO": "alejandro_magno",
    "SIMO HÄYHÄ": "simo_hayha",
    "NAKANO": "nakano_takeko",
    "ANÍBAL": "anibal_barca",
    "SHAKA ZULU": "shaka_zulu",
    "SUBOTAI": "subotai",
    "KHALID": "khalid_ibn_al_walid",
    "PACHACÚTEC": "pachacutec",
    "RICARDO I": "ricardo_i",
    "MUSASHI": "miyamoto_musashi",
    "CATALINA": "catalina_de_erauso",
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
    for v in json.load(open(os.path.join(CAP3, "vinetas_cap3.json"), encoding="utf-8")):
        w, h = (int(x) for x in v["resolucion"].split("x"))
        out[v["id"]] = dict(
            titulo=v["titulo_es"],
            que_muestra=v["que_muestra_es"],
            nota=v.get("nota_es", ""),
            res=[w, h],
            fuente_res="cap3/vinetas_cap3.json",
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
    # PÁGINA 1 — los veinte alrededor de la fogata; Gengis Kan de pie
    x0, xm, xm2, x1 = cols(1)
    P[1] = dict(
        nota="Arriba, a sangre por arriba y por fuera, los veinte alrededor de la fogata; abajo a la derecha, a sangre por fuera y por abajo, Gengis Kan de pie y de cuerpo entero. El título del capítulo va en el blanco de abajo a la izquierda, como portadilla.",
        vinetas=[
            dict(
                id="p1.1",
                marco=R(x0, 0, W, 1010),
                sangra=["arriba", "derecha"],
                globos=[g("cartela", 0, [0.035, 0.955], ancla="abajo-izquierda", ancho=520)],
                nota="Imagen 3113: el corro de los veinte en el anillo de piedra, la fogata y Tobías de pie abajo a la derecha. La cartela va abajo a la izquierda, sobre la arena vacía.",
                no_tapar=[
                    medida("el corro de los sentados", 0.5, 0.36, 0.47, 0.2),
                    medida("la fogata y las piedras", 0.42, 0.72, 0.15, 0.11),
                    medida("Tobías de pie", 0.645, 0.8, 0.05, 0.15),
                ],
            ),
            dict(
                id="p1.2",
                marco=R(xm2, 1058, W, H),
                sangra=["derecha", "abajo"],
                globos=[
                    g("cartela", 0, [0.9, 0.04], ancla="arriba-derecha", ancho=300),
                    g(
                        "dialogo",
                        1,
                        [0.25, 0.2],
                        "Veinte guerreros de veinte épocas distintas, sin un solo ejército propio todavía.",
                        cola=[0.48, 0.34],
                        ancho=220,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.26, 0.44],
                        "Interesante manera de empezar una guerra.",
                        ancho=220,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3121: Gengis de pie, visto desde abajo, entre dos pilares; la cara arriba al centro. Los globos van a su izquierda (a la derecha de la viñeta), sobre el pilar claro y el hombro.",
                no_tapar=[medida("cara de Gengis", 0.52, 0.33, 0.07, 0.08)],
            ),
        ],
        rotulos=[
            dict(
                id="p1_titulo",
                tipo="titulo",
                vineta="p1.2",
                pos=[-0.455, 0.4],
                ancla="centro",
                origen="decision_maqueta",
                nota="Título del capítulo, como portadilla en el blanco de abajo a la izquierda, al lado de Gengis. No es texto de página del guion: sale de su encabezado. Se puede quitar.",
                lineas_titulo=[
                    {
                        "texto": "LA GUERRA DEL DIOS CREADOR",
                        "fuente": "fuentes/eb-garamond.woff2",
                        "cuerpo": 28,
                        "filete": 3,
                        "interlinea": 1.6,
                    },
                    {
                        "texto": "Capítulo 3",
                        "fuente": "fuentes/eb-garamond-italic.woff2",
                        "cuerpo": 40,
                        "filete": 5,
                        "interlinea": 1.5,
                    },
                    {
                        "texto": "El rey que",
                        "fuente": "fuentes/eb-garamond-italic.woff2",
                        "cuerpo": 92,
                        "filete": 6,
                        "interlinea": 1.05,
                    },
                    {
                        "texto": "no pidió corona",
                        "fuente": "fuentes/eb-garamond-italic.woff2",
                        "cuerpo": 92,
                        "filete": 6,
                        "interlinea": 1.1,
                    },
                ],
            )
        ],
    )
    # PÁGINA 2 — Espartaco desconfía; Gengis se encoge de hombros; Nerea interviene
    x0, xm, xm2, x1 = cols(2)
    P[2] = dict(
        nota="Arriba, lado a lado, Espartaco (a sangre arriba y por fuera) y Gengis; abajo, a lo ancho, Nerea apartada del círculo.",
        vinetas=[
            dict(
                id="p2.1",
                marco=R(0, 0, xm, 1300),
                sangra=["arriba", "izquierda"],
                globos=[
                    g("cartela", 0, [0.93, 0.05], ancla="arriba-derecha", ancho=300),
                    g(
                        "dialogo",
                        1,
                        [0.33, 0.14],
                        'Interesante manera de decir "sin nadie al mando todavía".',
                        cola=[0.47, 0.3],
                        ancho=280,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.78, 0.22],
                        "No me gusta cómo sonó eso.",
                        ancho=200,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3133: Espartaco con los brazos cruzados, la cara al centro y arriba. El primer globo va arriba a la derecha, sobre el fondo; el segundo, abajo, sobre los brazos.",
                no_tapar=[medida("cara de Espartaco", 0.52, 0.38, 0.16, 0.12)],
            ),
            dict(
                id="p2.2",
                marco=R(xm2, 150, x1, 1300),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.17, 0.42],
                        "No dije que quisiera mandar yo.",
                        cola=[0.36, 0.3],
                        ancho=170,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.6, 0.8],
                        "Dije que alguien lo hará, quiéranlo o no, en cuanto empiece el caos de verdad.",
                        ancho=300,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen s3142 recortada (el reintento con el gesto perdió la cara de Gengis; ver decisiones_vinetas.json): Gengis de medio cuerpo, el gorro de piel y la cara arriba al centro, la bata con piel abajo. Un globo arriba a la izquierda, junto al gorro, y el otro abajo, sobre la bata.",
                no_tapar=[medida("cara y gorro de Gengis", 0.5, 0.2, 0.2, 0.18)],
            ),
            dict(
                id="p2.3",
                marco=R(0, 1348, x1, 2169),
                sangra=["izquierda"],
                globos=[g("dialogo", 0, [0.36, 0.3], cola=[0.62, 0.26], ancho=360)],
                foco=[0.5, 0.42],
                nota="Imagen 3153: Nerea a la derecha, agachada, con la mano extendida; a la izquierda el humo claro. El globo va en el humo, a su derecha.",
                no_tapar=[
                    medida("cara de Nerea", 0.75, 0.3, 0.1, 0.15),
                    medida("la mano de Nerea", 0.58, 0.71, 0.08, 0.11),
                ],
            ),
        ],
    )
    # PÁGINA 3 — Nerea dibuja a Apeiron en la arena; Vlad; Nerea no lo sabe
    x0, xm, xm2, x1 = cols(3)
    P[3] = dict(
        nota="Arriba, a lo ancho y a sangre, Nerea agachada dibuja en la arena; abajo, Vlad (izquierda) y Nerea de cerca (derecha, a sangre por fuera y por abajo).",
        vinetas=[
            dict(
                id="p3.1",
                marco=R(x0, 0, W, 1010),
                sangra=["arriba", "derecha"],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.82, 0.3],
                        "Apeiron. El que hizo todo esto —el mundo, el tiempo, ustedes mismos, en algún sentido.",
                        cola=[0.6, 0.45],
                        ancho=250,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.82, 0.63],
                        "Encerrado hace mil millones de años por doce seres que él mismo creó.",
                        ancho=250,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3163 retocada (el diagrama de puntos y rayas en la arena): Nerea al centro, agachada; el diagrama abajo a la izquierda. Los globos van a los lados, en la arena vacía.",
                no_tapar=[
                    medida("Nerea", 0.53, 0.42, 0.15, 0.3),
                    medida("el diagrama en la arena", 0.33, 0.78, 0.22, 0.2),
                ],
            ),
            dict(
                id="p3.2",
                marco=R(x0, 1058, xm, 2169),
                globos=[
                    g("cartela", 0, [0.06, 0.04], ancho=260),
                    g(
                        "dialogo",
                        1,
                        [0.27, 0.62],
                        "¿Y por qué lo encerraron?",
                        cola=[0.42, 0.42],
                        ancho=220,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.6, 0.85],
                        "Nadie encierra a su propio creador sin una razón que valga la pena esconder.",
                        ancho=300,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3171: Vlad de frente, la diadema y la cara arriba al centro, el cuello de piel abajo. Los globos van abajo, sobre la piel.",
                no_tapar=[medida("cara de Vlad", 0.6, 0.38, 0.13, 0.13)],
            ),
            dict(
                id="p3.3",
                marco=R(xm2, 1058, W, H),
                sangra=["derecha", "abajo"],
                globos=[g("dialogo", 0, [0.62, 0.14], cola=[0.52, 0.36], ancho=300)],
                nota="Imagen 3183: Nerea de cerca, la cara al centro. El globo va arriba a la derecha, sobre el fondo.",
                no_tapar=[medida("cara de Nerea", 0.65, 0.44, 0.11, 0.11)],
            ),
        ],
    )
    # PÁGINA 4 — Leónidas; Sargón; Artemisia
    x0, xm, xm2, x1 = cols(4)
    P[4] = dict(
        nota="Leónidas, visto desde abajo, ocupa la columna alta de la izquierda (a sangre arriba y por fuera); a la derecha, uno sobre otro, Sargón y Artemisia.",
        vinetas=[
            dict(
                id="p4.1",
                marco=R(0, 0, 880, 2169),
                sangra=["arriba", "izquierda"],
                globos=[
                    g("cartela", 0, [0.16, 0.03], ancho=300),
                    g(
                        "dialogo",
                        1,
                        [0.27, 0.1],
                        "No necesito saber por qué lo encerraron.",
                        cola=[0.55, 0.23],
                        ancho=280,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.28, 0.2],
                        "Necesito saber si liberarlo es lo correcto",
                        ancho=240,
                        parte=2,
                        enlace=True,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.29, 0.335],
                        "o si estamos a punto de cometer el mismo error que esos doce, solo que del lado contrario.",
                        ancho=220,
                        parte=3,
                        enlace=True,
                    ),
                ],
                nota="Imagen r2 s3198: Leónidas, visto desde abajo, la cara arriba, la lanza y el casco contra la cadera. Los globos van a la derecha, sobre el humo de tinta.",
                no_tapar=[
                    medida("cara de Leónidas", 0.58, 0.2, 0.08, 0.06),
                    medida("el casco en la mano", 0.67, 0.6, 0.13, 0.11),
                ],
            ),
            dict(
                id="p4.2",
                marco=R(904, 150, x1, 1135),
                globos=[
                    g("cartela", 0, [0.06, 0.04], ancho=300),
                    g(
                        "dialogo",
                        1,
                        [0.33, 0.37],
                        "Esa pregunta se puede responder después.",
                        cola=[0.5, 0.24],
                        ancho=200,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.38, 0.63],
                        "Primero hay que sobrevivir el tiempo suficiente para que importe.",
                        ancho=220,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3202: Sargón, la cara arriba al centro, la barba trenzada. Los globos van a la izquierda, sobre el humo claro.",
                no_tapar=[medida("cara de Sargón", 0.57, 0.16, 0.1, 0.1)],
            ),
            dict(
                id="p4.3",
                marco=R(904, 1183, x1, 2169),
                globos=[
                    g("cartela", 0, [0.94, 0.04], ancla="arriba-derecha", ancho=320),
                    g("dialogo", 1, [0.38, 0.76], cola=[0.42, 0.5], ancho=240),
                ],
                nota="Imagen 3211: Artemisia, la cara arriba al centro, el arco sobre el hombro. La cartela va arriba a la derecha; el globo, abajo a la izquierda, sobre el hombro.",
                no_tapar=[medida("cara de Artemisia", 0.43, 0.4, 0.11, 0.12)],
            ),
        ],
    )
    # PÁGINA 5 — Alejandro: sobrevivir; Espartaco; Alejandro responde
    x0, xm, xm2, x1 = cols(5)
    P[5] = dict(
        nota="Arriba, lado a lado y a sangre, Alejandro de pie y Espartaco de cerca; abajo, a lo ancho y a sangre, Alejandro responde.",
        vinetas=[
            dict(
                id="p5.1",
                marco=R(x0, 0, xm, 1300),
                sangra=["arriba"],
                globos=[g("dialogo", 0, [0.68, 0.4], cola=[0.6, 0.27], ancho=200)],
                nota="Imagen 3221: Alejandro de pie, la cara arriba, la capa. El globo va a la derecha, a la altura del pecho.",
                no_tapar=[medida("cara de Alejandro", 0.59, 0.2, 0.1, 0.09)],
            ),
            dict(
                id="p5.2",
                marco=R(xm2, 0, W, 1300),
                sangra=["arriba", "derecha"],
                globos=[g("dialogo", 0, [0.42, 0.14], cola=[0.47, 0.32], ancho=320)],
                nota="Imagen 3231: Espartaco de medio cuerpo, la cara entre el pelo, al centro y algo arriba; los brazos cruzados abajo. El globo va arriba, en el blanco del fondo, sobre el pelo.",
                no_tapar=[medida("cara de Espartaco", 0.48, 0.45, 0.15, 0.13)],
            ),
            dict(
                id="p5.3",
                marco=R(x0, 1348, W, H),
                sangra=["derecha", "abajo"],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.19, 0.17],
                        "No doy nada por hecho. Solo digo lo que cualquiera con sentido común diría en este momento.",
                        cola=[0.42, 0.38],
                        ancho=330,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.19, 0.43],
                        "Si tienes una idea mejor, la escucho con gusto.",
                        ancho=280,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3242: Alejandro sentado, de frente, con el muro de piedra detrás. Los globos van a los lados de la cabeza, sobre el muro.",
                no_tapar=[medida("cara de Alejandro", 0.5, 0.3, 0.12, 0.18)],
            ),
        ],
    )
    # PÁGINA 6 — los que miran; Espartaco no sirve a otro rey; Alejandro no busca corona
    x0, xm, xm2, x1 = cols(6)
    P[6] = dict(
        nota="Arriba, a lo ancho y a sangre, Khalid, Yi Sun-sin y Ricardo miran en silencio; abajo, el cruce: Espartaco (izquierda, a sangre) y Alejandro (derecha).",
        vinetas=[
            dict(
                id="p6.1",
                marco=R(0, 0, x1, 1010),
                sangra=["arriba", "izquierda"],
                globos=[],
                nota="Imagen r s3256: los tres sentados en un hueco del muro, alrededor de un fuego chico. Viñeta muda.",
                no_tapar=[],
            ),
            dict(
                id="p6.2",
                marco=R(0, 1058, xm, H),
                sangra=["izquierda", "abajo"],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.5, 0.12],
                        "No tengo una idea mejor todavía. Pero quiero que quede claro desde ahora:",
                        cola=[0.5, 0.29],
                        ancho=420,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.7, 0.86],
                        "no vine de vuelta de la muerte para servir a otro rey. Ni a ti, ni a nadie.",
                        ancho=320,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3262: Espartaco de frente, la cara al centro, el puño cerrado delante del pecho. El primer globo va arriba, sobre el pelo; el segundo, abajo a la derecha, sobre el brazo.",
                no_tapar=[
                    medida("cara de Espartaco", 0.5, 0.39, 0.15, 0.11),
                    medida("el puño cerrado", 0.36, 0.63, 0.13, 0.08),
                ],
            ),
            dict(
                id="p6.3",
                marco=R(xm2, 1058, x1, 2169),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.42, 0.68],
                        "No busco corona, Espartaco. Ya tuve una. No me interesa una segunda.",
                        cola=[0.55, 0.5],
                        ancho=300,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.6, 0.88],
                        "Busco, nada más, no volver a morir sin haber elegido cómo.",
                        ancho=300,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3273: Alejandro de cerca, la cara al centro, mirando de reojo. Un globo arriba a la derecha y otro abajo, sobre la armadura.",
                no_tapar=[medida("cara de Alejandro", 0.55, 0.39, 0.17, 0.15)],
            ),
        ],
    )
    # PÁGINA 7 — Simo habla por primera vez; Yi asiente; Nakano
    x0, xm, xm2, x1 = cols(7)
    P[7] = dict(
        nota="Arriba, lado a lado y a sangre, Simo medio escondido entre dos figuras y Yi Sun-sin que asiente; abajo, a lo ancho y a sangre, Nakano con las mujeres de su escuadrón.",
        vinetas=[
            dict(
                id="p7.1",
                marco=R(x0, 0, xm, 1300),
                sangra=["arriba"],
                globos=[
                    g("cartela", 0, [0.06, 0.05], ancho=280),
                    g("murmullo", 1, [0.5, 0.4], cola=[0.5, 0.76], ancho=340),
                ],
                nota="Imagen r s3284: Simo chico, encapuchado, asoma la cara abajo entre dos figuras grandes. Su globo (en voz baja, de línea cortada) va en el medio, sobre el horizonte, y la cola baja hasta él.",
                no_tapar=[medida("cara de Simo", 0.53, 0.84, 0.07, 0.05)],
            ),
            dict(
                id="p7.2",
                marco=R(xm2, 0, W, 1300),
                sangra=["arriba", "derecha"],
                globos=[],
                nota="Imagen 3292: Yi Sun-sin de perfil, la barba larga. Viñeta muda: asiente en silencio.",
                no_tapar=[],
            ),
            dict(
                id="p7.3",
                marco=R(x0, 1348, W, H),
                sangra=["derecha", "abajo"],
                globos=[
                    g("cartela", 0, [0.03, 0.05], ancho=320),
                    g(
                        "dialogo",
                        1,
                        [0.42, 0.15],
                        "A mí me importa menos quién habla más fuerte y más quién pelea mejor cuando de verdad importa.",
                        cola=[0.6, 0.36],
                        ancho=520,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.8, 0.14],
                        "Eso lo decidiremos en el campo, no alrededor de una fogata.",
                        ancho=380,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen r s3304: Nakano a la derecha, sentada con las mujeres de su escuadrón. El primer globo va arriba, en el cielo; el segundo, abajo a la derecha, sobre el suelo.",
                no_tapar=[
                    medida("cara de Nakano", 0.615, 0.43, 0.03, 0.06),
                    medida("las mujeres sentadas", 0.6, 0.62, 0.3, 0.3),
                ],
            ),
        ],
    )
    # PÁGINA 8 — Aníbal; Shaka Zulu; Nerea: el mapa
    x0, xm, xm2, x1 = cols(8)
    P[8] = dict(
        nota="Arriba, lado a lado, Aníbal (a sangre arriba y por fuera) y Shaka; abajo, a lo ancho, Nerea señala el horizonte.",
        vinetas=[
            dict(
                id="p8.1",
                marco=R(0, 0, xm, 1300),
                sangra=["arriba", "izquierda"],
                globos=[
                    g("cartela", 0, [0.17, 0.05], ancho=300),
                    g(
                        "dialogo",
                        1,
                        [0.22, 0.72],
                        "Estoy de acuerdo.",
                        cola=[0.42, 0.56],
                        ancho=200,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.55, 0.86],
                        "He visto muchas alianzas romperse por discutir el mando antes de haber peleado ni una sola batalla juntos.",
                        ancho=360,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen r s3315: Aníbal de cerca, la cicatriz en la cara. Un globo arriba a la derecha y el largo abajo, sobre las líneas de tinta.",
                no_tapar=[medida("cara de Aníbal", 0.5, 0.37, 0.2, 0.19)],
            ),
            dict(
                id="p8.2",
                marco=R(xm2, 150, x1, 1300),
                globos=[
                    g("cartela", 0, [0.94, 0.04], ancla="arriba-derecha", ancho=260),
                    g(
                        "dialogo",
                        1,
                        [0.45, 0.4],
                        "Dejemos que el liderazgo se gane en el campo, no en la fogata.",
                        cola=[0.55, 0.24],
                        ancho=260,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.5, 0.64],
                        "Lo que sí quiero saber es esto: ¿cuántos frentes tenemos que sostener, y con qué?",
                        ancho=280,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3321: Shaka de pie, los brazos cruzados, la cara arriba a la izquierda. Los globos van a la derecha, sobre el fondo.",
                no_tapar=[medida("cara de Shaka", 0.54, 0.18, 0.09, 0.08)],
            ),
            dict(
                id="p8.3",
                marco=R(0, 1348, x1, 2169),
                sangra=["izquierda"],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.565, 0.22],
                        "Eso es lo que todavía no saben. Hay un mapa entero de guerra esperándolos ahí afuera.",
                        cola=[0.76, 0.5],
                        ancho=300,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.57, 0.5],
                        "Y una decisión que tendrán que tomar pronto: cómo dividirse para cubrirlo.",
                        ancho=300,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3333: Nerea a la derecha, señalando el horizonte; el sol a la izquierda. Los globos van entre los dos, sin tapar el sol.",
                no_tapar=[
                    medida("cara de Nerea", 0.83, 0.47, 0.11, 0.22),
                    medida("el sol", 0.29, 0.43, 0.12, 0.16),
                    medida("la mano que señala", 0.45, 0.63, 0.04, 0.04),
                ],
            ),
        ],
    )
    # PÁGINA 9 — Subotai; Khalid; Pachacútec
    x0, xm, xm2, x1 = cols(9)
    P[9] = dict(
        nota="Arriba, lado a lado y a sangre, Subotai (la más ancha, porque su cara llena la imagen) y Khalid; abajo, a lo ancho y a sangre, Pachacútec de medio cuerpo.",
        vinetas=[
            dict(
                id="p9.1",
                marco=R(x0, 0, 950, 1050),
                sangra=["arriba"],
                globos=[
                    g("cartela", 0, [0.06, 0.08], ancho=240),
                    g(
                        "dialogo",
                        1,
                        [0.27, 0.62],
                        "No hace falta dividirnos en un solo bloque.",
                        cola=[0.42, 0.45],
                        ancho=300,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.55, 0.84],
                        "Hace falta dividirnos en varios, cada uno haciendo lo que mejor sabe hacer, sin pretender que todos peleamos igual.",
                        ancho=480,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3343 retocada (sin el recuadro que traía): Subotai viejo, la media sonrisa. Un globo a la izquierda de la cara y el largo abajo, sobre la manga.",
                no_tapar=[medida("cara de Subotai", 0.56, 0.33, 0.22, 0.2)],
            ),
            dict(
                id="p9.2",
                marco=R(974, 0, W, 1050),
                sangra=["arriba", "derecha"],
                globos=[
                    g("cartela", 0, [0.9, 0.08], ancla="arriba-derecha", ancho=320),
                    g(
                        "dialogo",
                        1,
                        [0.26, 0.59],
                        "Es la única forma sensata de pelear una guerra de este tamaño.",
                        cola=[0.45, 0.45],
                        ancho=200,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.71, 0.6],
                        "Ningún ejército gana dividiendo mal sus fuerzas,",
                        ancho=200,
                        parte=2,
                        enlace=True,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.5, 0.85],
                        "pero tampoco gana fingiendo que todos deben marchar en la misma formación.",
                        ancho=300,
                        parte=3,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3351: Khalid con turbante, la barba larga al centro. Un globo a la izquierda y el largo abajo a la derecha.",
                no_tapar=[medida("cara de Khalid", 0.53, 0.34, 0.14, 0.12)],
            ),
            dict(
                id="p9.3",
                marco=R(x0, 1098, W, H),
                sangra=["derecha", "abajo"],
                foco=[0.5, 0.3],
                recorte_minimo=0.55,
                globos=[
                    g("cartela", 0, [0.03, 0.05], ancho=280),
                    g(
                        "dialogo",
                        1,
                        [0.8, 0.2],
                        "Si van a dividirse, primero hay que asegurar este lugar.",
                        cola=[0.52, 0.22],
                        ancho=300,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.8, 0.55],
                        "Fortaleza Cero es el único punto que todos compartimos. Si cae, no hay a dónde volver.",
                        ancho=320,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3362: Pachacútec de pie; la viñeta ancha lo muestra de la cabeza a la cintura (se ve el 60 % del alto). Los globos van a la derecha, sobre el humo claro.",
                no_tapar=[medida("cara de Pachacútec", 0.51, 0.15, 0.07, 0.07)],
            ),
        ],
    )
    # PÁGINA 10 — Ricardo se ofrece; Vlad y el miedo; Ricardo pregunta a cambio de qué
    x0, xm, xm2, x1 = cols(10)
    P[10] = dict(
        nota="Ricardo, poniéndose de pie, ocupa la columna alta de la izquierda (a sangre arriba y por fuera); a la derecha, uno sobre otro, el cruce de Vlad y Ricardo.",
        vinetas=[
            dict(
                id="p10.1",
                marco=R(0, 0, 880, 2169),
                sangra=["arriba", "izquierda"],
                globos=[
                    g("cartela", 0, [0.16, 0.05], ancho=360),
                    g(
                        "dialogo",
                        1,
                        [0.32, 0.27],
                        "Bien dicho.",
                        cola=[0.52, 0.14],
                        ancho=200,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        1,
                        [0.34, 0.45],
                        "Yo me ofrezco para lo que sea que necesite pelearse de frente, sin rodeos.",
                        ancho=320,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen r s3374: Ricardo de pie, alto, la cara arriba a la derecha, la cruz en el pecho. Los globos van a la izquierda.",
                no_tapar=[medida("cara de Ricardo", 0.58, 0.18, 0.08, 0.08)],
            ),
            dict(
                id="p10.2",
                marco=R(904, 150, x1, 1135),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.27, 0.72],
                        "Algunos preferimos que el enemigo tenga miedo antes de que llegue el combate de frente.",
                        cola=[0.48, 0.55],
                        ancho=230,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.7, 0.88],
                        "Ahorra vidas propias.",
                        ancho=220,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen r s3385 (del reintento, con el bigote caído de su presentación): Vlad de cerca, el gorro con joyas arriba y la cara al centro, algo a la derecha; el pelo largo cae a los lados. Un globo abajo a la izquierda, sobre la piel, y el corto abajo a la derecha.",
                no_tapar=[medida("cara de Vlad y el gorro", 0.62, 0.36, 0.18, 0.25)],
            ),
            dict(
                id="p10.3",
                marco=R(904, 1183, x1, 2169),
                globos=[g("dialogo", 0, [0.33, 0.74], cola=[0.52, 0.47], ancho=230)],
                nota="Imagen 3392: Ricardo de medio cuerpo, la cara al centro y algo a la derecha, la cruz en el pecho. El globo va abajo a la izquierda, sobre la cota de malla.",
                no_tapar=[medida("cara de Ricardo", 0.55, 0.37, 0.2, 0.15)],
            ),
        ],
    )
    # PÁGINA 11 — Alejandro: hoy no; lo que necesitamos hoy; el mapa de Nerea
    x0, xm, xm2, x1 = cols(11)
    P[11] = dict(
        nota="Tres franjas a lo ancho, a sangre por fuera: la cara de Alejandro que interviene, Alejandro que se gira hacia Nerea y, abajo, la mano de Nerea que extiende el mapa. Van en franjas porque las dos caras de Alejandro son tan de cerca que, lado a lado, no dejaban dónde poner sus globos sin taparlas.",
        vinetas=[
            dict(
                id="p11.1",
                marco=R(x0, 0, W, 820),
                sangra=["arriba", "derecha"],
                recorte_minimo=0.35,
                foco=[0.5, 0.42],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.17, 0.42],
                        "Esa pregunta la vamos a tener que responder todos, tarde o temprano, cada uno a su manera.",
                        cola=[0.36, 0.62],
                        ancho=300,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.84, 0.6],
                        "Hoy no.",
                        cola=[0.68, 0.72],
                        ancho=160,
                        parte=2,
                    ),
                ],
                nota="Imagen 3402: Alejandro de cerca, la mirada de lado. Un globo arriba a la derecha y el «Hoy no.» abajo.",
                no_tapar=[medida("cara de Alejandro", 0.55, 0.41, 0.18, 0.16)],
            ),
            dict(
                id="p11.2",
                marco=R(x0, 868, W, 1600),
                sangra=["derecha"],
                recorte_minimo=0.7,
                foco=[0.5, 0.45],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.18, 0.25],
                        "Hoy necesitamos un mapa, una lista de quién está dispuesto a pelear codo a codo con quién,",
                        cola=[0.36, 0.6],
                        ancho=280,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.18, 0.67],
                        "y una razón para no matarnos entre nosotros antes de que lo intente cualquier dios.",
                        ancho=280,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen r s3414: Alejandro de tres cuartos; la viñeta, más angosta que la imagen, lo encuadra de cerca (se ve el 60 % del ancho). Un globo arriba y otro abajo, sobre la ropa.",
                no_tapar=[medida("cara de Alejandro", 0.5, 0.45, 0.17, 0.2)],
            ),
            dict(
                id="p11.3",
                marco=R(x0, 1648, W, H),
                sangra=["derecha", "abajo"],
                recorte_minimo=0.3,
                foco=[0.5, 0.35],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.78, 0.22],
                        "Eso puedo dárselos.",
                        cola=[0.98, 0.45],
                        fuera=True,
                        ancho=220,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.8, 0.6],
                        "El resto, me temo, va a tener que decidirlo cada uno de ustedes solo.",
                        ancho=320,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen r s3426 retocada (con montañas, río, caminos y poblados en tinta): la mano de Nerea tira de la esquina del mapa. Nerea queda fuera del cuadro: su cola sale por el borde derecho.",
                no_tapar=[
                    medida("la mano y la esquina del mapa", 0.5, 0.35, 0.13, 0.1),
                ],
            ),
        ],
    )
    # PÁGINA 12 — el consejo alrededor del mapa; Espartaco señala; Musashi
    x0, xm, xm2, x1 = cols(12)
    P[12] = dict(
        nota="Arriba, a lo ancho y a sangre, los veinte alrededor del mapa al atardecer; abajo, la mano de Espartaco sobre el mapa (izquierda, a sangre) y Musashi (derecha).",
        vinetas=[
            dict(
                id="p12.1",
                marco=R(0, 0, x1, 1010),
                sangra=["arriba", "izquierda"],
                globos=[g("cartela", 0, [0.98, 0.975], ancla="abajo-derecha", ancho=480)],
                nota="Imagen 3432: el corro alrededor del mapa extendido en el suelo. La cartela va abajo a la izquierda, sobre la arena vacía.",
                no_tapar=[
                    medida("el corro y el mapa", 0.48, 0.42, 0.38, 0.38),
                ],
            ),
            dict(
                id="p12.2",
                marco=R(0, 1058, xm, H),
                sangra=["izquierda", "abajo"],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.62, 0.12],
                        cola=[0.92, 0.99],
                        fuera=True,
                        ancho=280,
                    )
                ],
                nota="Imagen r2 s3449 retocada (sin el marco que traía): la mano de Espartaco señala sobre el mapa. Él queda fuera del cuadro; su cola sale por el borde derecho.",
                no_tapar=[medida("la mano que señala", 0.47, 0.45, 0.25, 0.2)],
            ),
            dict(
                id="p12.3",
                marco=R(xm2, 1058, x1, 2169),
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.78, 0.7],
                        "Ya empezó.",
                        cola=[0.6, 0.6],
                        ancho=180,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.55, 0.85],
                        "Y ni siquiera hemos visto todavía a un solo dios de cerca.",
                        ancho=280,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3451: Musashi entre el pelo revuelto, la mirada baja. Un globo arriba a la izquierda y otro abajo a la derecha.",
                no_tapar=[medida("cara de Musashi", 0.53, 0.5, 0.15, 0.12)],
            ),
        ],
    )
    # PÁGINA 13 — Catalina aparte; Simo pregunta; Catalina contesta
    x0, xm, xm2, x1 = cols(13)
    P[13] = dict(
        nota="Tres franjas a lo ancho, a sangre por fuera: Catalina aparte mirando al grupo, Simo que le pregunta y, abajo, la cara de Catalina que contesta.",
        vinetas=[
            dict(
                id="p13.1",
                marco=R(x0, 0, W, 820),
                sangra=["arriba", "derecha"],
                globos=[
                    g(
                        "pensamiento",
                        0,
                        [0.34, 0.235],
                        "Veinte personas que murieron creyendo que ya habían terminado su historia. Ninguna de ellas pidió esto.",
                        cola=[0.47, 0.5],
                        ancho=600,
                        parte=1,
                    ),
                    g(
                        "pensamiento",
                        0,
                        [0.77, 0.21],
                        "Y aun así, ya empiezan a pelearse por cómo va a terminar esta vez.",
                        ancho=420,
                        parte=2,
                        enlace=True,
                    ),
                ],
                foco=[0.5, 0.6],
                nota="Imagen r s3465 (los dos reintentos siguientes no la mejoraron; ver decisiones_vinetas.json): Catalina sentada sola en una piedra junto al muro, abajo al centro; el grupo, lejos a la derecha, como siluetas. El foco baja (0,6) para que se vea entera; los dos globos de pensamiento van en el cielo, encima de ella y del grupo.",
                no_tapar=[
                    medida("Catalina", 0.48, 0.77, 0.1, 0.19),
                    medida("el grupo a lo lejos", 0.68, 0.565, 0.17, 0.07),
                ],
            ),
            dict(
                id="p13.2",
                marco=R(x0, 868, W, 1530),
                sangra=["derecha"],
                globos=[g("dialogo", 0, [0.8, 0.42], cola=[0.6, 0.55], ancho=260)],
                recorte_minimo=0.6,
                foco=[0.5, 0.33],
                nota="Imagen 3472: Simo con la capucha puesta, la cara al centro, mirando de lado hacia Catalina (arriba, en p13.1). La franja ancha lo encuadra de la capucha al pecho (se ve el 64 % del alto); el globo va a la derecha, sobre las manchas del fondo.",
                no_tapar=[medida("cara de Simo", 0.5, 0.36, 0.11, 0.16)],
            ),
            dict(
                id="p13.3",
                marco=R(x0, 1578, W, H),
                sangra=["derecha", "abajo"],
                recorte_minimo=0.33,
                foco=[0.5, 0.36],
                globos=[
                    g(
                        "dialogo",
                        0,
                        [0.78, 0.3],
                        "No.",
                        cola=[0.69, 0.48],
                        ancho=120,
                        parte=1,
                    ),
                    g(
                        "dialogo",
                        0,
                        [0.82, 0.62],
                        "Pero eso no significa que no valga la pena intentarlo.",
                        ancho=300,
                        parte=2,
                        enlace=True,
                    ),
                ],
                nota="Imagen 3481: Catalina de cerca bajo el sombrero; la franja ancha la encuadra de los ojos a la barbilla (se ve un tercio del alto). El «No.» corto a la izquierda y el resto a la derecha.",
                no_tapar=[medida("cara de Catalina", 0.53, 0.38, 0.14, 0.13)],
            ),
        ],
    )
    # PÁGINA 14 — cuatro grupos al atardecer (splash final)
    P[14] = dict(
        nota="Splash final a sangre: el anillo desde arriba al atardecer y los cuatro grupos que se separan. La cartela va en la arena vacía de abajo, bajo los grupos; el texto de fin de capítulo, al pie, sobre el muro.",
        vinetas=[
            dict(
                id="p14.1",
                marco=R(0, 0, W, H),
                sangra=["arriba", "abajo", "izquierda", "derecha"],
                globos=[
                    g(
                        "cartela",
                        0,
                        [0.5, 0.685],
                        ancla="arriba-centro",
                        alinear="centro",
                        ancho=760,
                        cuerpo=34,
                    ),
                    g(
                        "cartela",
                        "_final",
                        [0.5, 0.965],
                        ancla="abajo-centro",
                        alinear="centro",
                        ancho=900,
                        cuerpo=26,
                    ),
                ],
                nota="Imagen r s3496: el anillo de piedra desde arriba, el sol bajo sobre el muro, los cuatro grupos y las grietas que salen del centro. La cartela va abajo, en la arena, bajo los dos grupos de abajo; el texto final, sobre el muro.",
                no_tapar=[
                    medida("el sol", 0.45, 0.075, 0.08, 0.04),
                    medida("los grupos de arriba", 0.5, 0.42, 0.33, 0.07),
                    medida("los grupos de abajo y el centro", 0.48, 0.58, 0.26, 0.08),
                ],
            ),
        ],
    )
    return P


DECISIONES = [
    {
        "donde": "todo",
        "que": "El mismo formato, márgenes, calles y rotulación que los capítulos 1 y 2 (B5, impares a la derecha; Kalam en mayúsculas para el diálogo y EB Garamond itálica para las cartelas).",
    },
    {
        "donde": "todo",
        "que": "Los parlamentos largos se partieron en dos globos. El texto es el del guion, letra por letra: solo se decidió dónde partir.",
    },
    {
        "donde": "todo",
        "que": "Cada uno de los quince que se presentan lleva su cartela con el nombre (CAPTION del guion), en la viñeta donde habla por primera vez.",
    },
    {
        "donde": "p1",
        "que": "El título del capítulo («La Guerra del Dios Creador · Capítulo 3 · El rey que no pidió corona») va como portadilla en el blanco de abajo a la izquierda, al lado de Gengis: la primera viñeta no tiene cielo donde ponerlo. No es texto de página del guion. Se puede quitar.",
    },
    {
        "donde": "p4, p10",
        "que": "Leónidas (p4.1) y Ricardo (p10.1), las dos viñetas verticales de cuerpo entero, ocupan la columna alta de la izquierda; las dos siguientes van una sobre otra a la derecha.",
    },
    {
        "donde": "p7.1",
        "que": "Simo habla «en voz baja, casi sin que nadie lo escuche del todo»: va en globo de murmullo (línea cortada).",
    },
    {
        "donde": "p13.1",
        "que": "Lo que piensa Catalina va en globo de pensamiento (nube), partido en dos.",
    },
    {
        "donde": "p11.3, p12.2",
        "que": "Nerea (p11.3) y Espartaco (p12.2) hablan desde fuera del cuadro: en la viñeta solo se ve la mano sobre el mapa, y la cola sale por el borde.",
    },
    {
        "donde": "p9.3, p11.2, p11.3, p13.3",
        "que": "Para que la página cierre, estas viñetas van en un marco de otra forma que la imagen y se ve solo una parte: Pachacútec de la cabeza a la cintura, Alejandro de cerca, el mapa en una franja y la cara de Catalina en una franja ancha. Cada una lleva su recorte_minimo y su nota.",
    },
    {
        "donde": "p13",
        "que": "La página 13 son tres franjas a lo ancho (Catalina aparte, Simo, la cara de Catalina): las dos primeras imágenes son horizontales y la tercera se lee como un primer plano.",
    },
]

OBSERVACIONES = [
    "El lector del guion (componer.py) no reconocía nombres con diéresis: las dos frases de «SIMO HÄYHÄ» (p7.1 y p13.2) se perdían enteras. Se arregló el 12-10-2026 (RX_HABLA con Ä, Ë, Ï, Ö, Ü) y se comprobó que los capítulos 1, 2 y 4 se siguen leyendo igual.",
]


def armar():
    guion = C.leer_guion(GUION)
    fi = fichas()
    dire = json.load(open(DIRECCION, encoding="utf-8"))["3"]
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
    assert ids == list(dire.keys()), (
        "las viñetas de la maqueta no son las de la dirección, en orden"
    )
    return {
        "obra": "La Guerra del Dios Creador",
        "capitulo": 3,
        "titulo": "El rey que no pidió corona",
        "version": "borrador 1 (12-10-2026)",
        "lectura": "izquierda_a_derecha",
        "unidades": "marcos y tamaños en px de página (1654 de ancho); pos y cola de globos y onomatopeyas en fracciones (0..1) de la caja de su viñeta; no_tapar en fracciones de la IMAGEN; foco en fracciones de la imagen",
        "fuentes": {
            "guion": GUION,
            "direccion": DIRECCION,
            "vinetas": ["../vinetas_cap3.json"],
            "arte": "../arte",
            "estilo_rotulacion": "el de los capítulos 1 y 2 (cap1-piloto/maqueta): mismas fuentes y formas de globo",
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
