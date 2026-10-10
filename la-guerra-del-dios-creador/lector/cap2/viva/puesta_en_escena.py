"""Puesta en escena de la versión viva del capítulo 2 «Mil rostros, ninguna verdad».

Lo que es propio de este capítulo y no está en la maqueta: los efectos de ambiente de cada viñeta,
cómo entra cada onomatopeya, cuáles sacuden fuerte, qué familia de sonido o qué grabación suena en
cada una y el sonido de fondo. Lo lee ../../cap1-piloto/viva/construir.py --capitulo ../../cap2,
el mismo armador del capítulo 1 (ver su puesta_en_escena.py, que tiene la misma forma).

Coordenadas en fracciones de la IMAGEN de la viñeta (no del marco), medidas a ojo sobre cada imagen
con maqueta/taller/cuadricula.py. Son decisiones de puesta en escena de la versión viva, tomadas por
Claude con la delegación del autor; el autor puede cambiar cualquiera.

Cómo se enlazan con las onomatopeyas (lo hace el lector, src/lector.js): la que tiene impacto «luz»
enciende la luz de su viñeta; «filo» dispara el destello; «latido» sacude la viñeta y la hace latir.
"""

# Fecha de esta versión viva (va en el comentario de la página).
FECHA = "08-10-2026"

EFECTOS = {
    # p1.1 (imagen r s2115, con acabado de noche): «retomamos donde termina el capítulo 1»; la marcha
    # sigue igual que en la splash final de aquel (c01_p14.1): las figuras avanzan (acercamiento muy
    # lento hacia el centro de la multitud) y cruza arena entre las filas.
    "p1.1": [
        {"tipo": "avance", "origen": [0.5, 0.55], "escala": 1.04, "dur": 30},
        {"tipo": "arena", "zona": [0.0, 0.5, 1.0, 0.45], "n": 16},
    ],
    # p1.3 (imagen r s2134, de noche): el círculo 6, «el último en encenderse», respira con una luz débil
    # y lenta: periodo largo (7,5 s; los del capítulo 1 van entre 4,4 y 5,2) y tope bajo.
    "p1.3": [
        {
            "tipo": "luz",
            "zona": [0.36, 0.36, 0.28, 0.2],
            "t0": 190,
            "t1": 250,
            "min": 0.05,
            "max": 0.3,
            "periodo": 7.5,
        }
    ],
    # p3.1 (imagen r2 s2178): «ya están lo bastante cerca para distinguirse»; la multitud de caras
    # iguales se acerca muy despacio (acercamiento lento hacia la primera fila). Nada más se mueve.
    "p3.1": [{"tipo": "avance", "origen": [0.5, 0.6], "escala": 1.035, "dur": 30}],
    # p6.2: la luz blanca que estalla en la mano de Juana respira; con SHIIING (impacto «luz») se
    # enciende de golpe. Solo brilla lo más claro de la imagen: el estallido y sus rayos.
    "p6.2": [{"tipo": "luz", "t0": 175, "t1": 245, "min": 0.15, "max": 0.5, "periodo": 4.6}],
    # p6.3: el haz que atraviesa a la falsa Juana respira, más rápido (es un rayo, no una llama).
    "p6.3": [{"tipo": "luz", "t0": 205, "t1": 250, "min": 0.1, "max": 0.4, "periodo": 3.2}],
    # p9.3: los tres ZAS (impacto «filo») hacen pasar un destello por la hoja de la katana.
    "p9.3": [{"tipo": "destello", "zona": [0.45, 0.42, 0.42, 0.14]}],
    # p10.1: Alejandro siente el mapa en la cabeza: el fondo arremolinado de la derecha tiembla
    # apenas, como aire caliente.
    "p10.1": [{"tipo": "calima", "banda": [0.72, 0.0, 0.28, 1.0], "amp": 0.003}],
    # p14.1 (imagen r s2506), el primer amanecer: el sol que sale sobre el muro respira muy lento
    # (solo lo más claro: el núcleo, los rayos y el brillo del horizonte) y cruza un poco de arena
    # baja por el suelo, entre los que están sentados. Calma: nada sacude.
    "p14.1": [
        {
            "tipo": "luz",
            "zona": [0.36, 0.0, 0.36, 0.26],
            "t0": 215,
            "t1": 255,
            "min": 0.08,
            "max": 0.32,
            "periodo": 8.0,
        },
        {"tipo": "arena", "zona": [0.0, 0.58, 1.0, 0.3], "n": 10},
    ],
}

# Cómo entra cada onomatopeya que la maqueta no marca con «impacto» (decisión de la versión viva).
# Las que no están aquí entran «suave».
ENTRADA_SIN_IMPACTO = {}

# Golpes que además sacuden fuerte su viñeta.
FUERTES = set()

# Familia de sonido escogida a mano cuando la que sfx.js deduce de las letras no sirve.
FAMILIA_SONIDO = {}

# Grabaciones reales (CC0) por onomatopeya. Vacío: suenan con el motor (sfx.js) hasta que se escojan.
GRABACIONES = {}

# El viento de fondo: la misma grabación del capítulo 1 (el anillo de Fortaleza Cero está en el
# mismo desierto), con la misma ganancia. Créditos en sonidos/CREDITOS.md.
AMBIENTE = {"archivo": "sonidos/viento_1.mp3", "ganancia": 0.76}
