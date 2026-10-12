"""Puesta en escena de la versión viva del capítulo 3 «El Rey que No Pidió Corona».

Lo que es propio de este capítulo y no está en la maqueta: los efectos de ambiente de cada viñeta y
el sonido de fondo. Lo lee ../../cap1-piloto/viva/construir.py --capitulo ../../cap3, el mismo
armador de los capítulos 1 y 2 (ver sus puesta_en_escena.py, que tienen la misma forma).

Es un capítulo de conversación alrededor de una fogata, sin onomatopeyas: el movimiento es poco y
lento a propósito (el fuego, el humo, la arena que corre al atardecer y un sol que respira). Nada
sacude.

Coordenadas en fracciones de la IMAGEN de la viñeta (no del marco), medidas sobre cada imagen con una
cuadrícula (maqueta/taller/cuadricula.py). Son decisiones de puesta en escena de la versión viva,
tomadas por Claude con la delegación del autor; el autor puede cambiar cualquiera.
"""

# Fecha de esta versión viva (va en el comentario de la página).
FECHA = "12-10-2026"

EFECTOS = {
    # p1.1 (imagen s3113): los veinte alrededor de la fogata que Tobías mantiene encendida. La fogata
    # respira rápido, como fuego (periodo corto; solo lo más claro: las llamas y las piedras
    # iluminadas), y sube un hilo de humo.
    "p1.1": [
        {
            "tipo": "luz",
            "zona": [0.34, 0.55, 0.18, 0.2],
            "t0": 200,
            "t1": 252,
            "min": 0.1,
            "max": 0.36,
            "periodo": 2.6,
        },
        {"tipo": "humo", "origen": [0.44, 0.63], "ancho": 0.06, "hasta": 0.28, "n": 12},
    ],
    # p3.1 (imagen s3163 retocada): Nerea dibuja el diagrama en la arena; corre un poco de arena baja
    # por el suelo, sin llegar a su figura.
    "p3.1": [{"tipo": "arena", "zona": [0.0, 0.78, 1.0, 0.2], "n": 8}],
    # p6.1 (imagen r s3256): los tres que miran en silencio, sentados alrededor de un fuego chico. El
    # fuego respira y sube humo, más tenue que el de p1.1.
    "p6.1": [
        {
            "tipo": "luz",
            "zona": [0.43, 0.6, 0.15, 0.25],
            "t0": 205,
            "t1": 252,
            "min": 0.08,
            "max": 0.3,
            "periodo": 2.4,
        },
        {"tipo": "humo", "origen": [0.5, 0.66], "ancho": 0.04, "hasta": 0.34, "n": 10},
    ],
    # p8.3 (imagen s3333): Nerea señala el horizonte, «un mapa entero de guerra esperándolos ahí
    # afuera». El sol bajo respira muy lento.
    "p8.3": [
        {
            "tipo": "luz",
            "zona": [0.17, 0.27, 0.24, 0.32],
            "t0": 215,
            "t1": 255,
            "min": 0.06,
            "max": 0.28,
            "periodo": 8.0,
        }
    ],
    # p12.1 (imagen s3432): el corro alrededor del mapa, esa misma tarde. Arena baja por el borde de
    # abajo, lejos del corro.
    "p12.1": [{"tipo": "arena", "zona": [0.0, 0.85, 1.0, 0.13], "n": 8}],
    # p13.1 (imagen r s3465): Catalina aparte, al atardecer; arena baja por el suelo a sus pies.
    "p13.1": [{"tipo": "arena", "zona": [0.0, 0.86, 1.0, 0.12], "n": 8}],
    # p14.1 (imagen r s3496), los cuatro grupos al atardecer: el sol bajo sobre el muro respira muy
    # lento y la arena cruza el piso agrietado, entre los grupos. Calma: nada sacude.
    "p14.1": [
        {
            "tipo": "luz",
            "zona": [0.36, 0.0, 0.28, 0.12],
            "t0": 215,
            "t1": 255,
            "min": 0.06,
            "max": 0.3,
            "periodo": 8.0,
        },
        {"tipo": "arena", "zona": [0.1, 0.35, 0.8, 0.35], "n": 10},
    ],
}

# Sin onomatopeyas en este capítulo: nada que entre, sacuda ni suene aparte del fondo.
ENTRADA_SIN_IMPACTO = {}
FUERTES = set()
FAMILIA_SONIDO = {}
GRABACIONES = {}

# El viento de fondo: la misma grabación de los capítulos 1 y 2 (el anillo de Fortaleza Cero está en
# el mismo desierto), con la misma ganancia. Créditos en sonidos/CREDITOS.md.
AMBIENTE = {"archivo": "sonidos/viento_1.mp3", "ganancia": 0.76}
