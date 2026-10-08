"""Puesta en escena de la versión viva del capítulo 1 «El ritual prohibido».

Lo que es propio de este capítulo y no está en la maqueta: los efectos de ambiente de cada viñeta,
cómo entra cada onomatopeya, cuáles sacuden fuerte, qué familia de sonido o qué grabación suena en
cada una y el sonido de fondo. Lo lee ../../cap1-piloto/viva/construir.py, que es el mismo armador
para todos los capítulos (antes del 08-10-2026 todo esto vivía dentro de construir.py).

Cada capítulo tiene el suyo en <carpeta del capítulo>/viva/puesta_en_escena.py, con estos mismos
nombres. Los que falten se toman vacíos (sin efectos, sin grabaciones, sin fondo grabado).
"""

# Fecha de esta versión viva (va en el comentario de la página).
FECHA = "07-10-2026"

# Coordenadas en fracciones de la IMAGEN de la viñeta (no del marco), medidas a ojo sobre cada
# imagen con una cuadrícula (ver README). Son decisiones de puesta en escena de la versión viva.
EFECTOS = {
    # p1.1: la luz del centro del anillo respira y sube un hilo de humo por la columna.
    "p1.1": [
        {
            "tipo": "luz",
            "zona": [0.3, 0.36, 0.4, 0.2],
            "t0": 175,
            "t1": 245,
            "min": 0.12,
            "max": 0.42,
            "periodo": 6.0,
        },
        {"tipo": "humo", "origen": [0.5, 0.47], "ancho": 0.08, "hasta": 0.24, "n": 14},
    ],
    # p3.1 y p3.2: los círculos encendidos respiran con luz fría; en p3.1 se encienden con FWOOOM.
    "p3.1": [
        {
            "tipo": "luz",
            "t0": 160,
            "t1": 232,
            "min": 0.18,
            "max": 0.55,
            "periodo": 4.4,
            "golpe": True,
        }
    ],
    "p3.2": [{"tipo": "luz", "t0": 178, "t1": 242, "min": 0.12, "max": 0.42, "periodo": 5.2}],
    # p10.2 (desde el 07-10 en la noche, la imagen c01_p10.2k_s4354; antes, c01_p10.2i_s4327): el polvo
    # del libro cae de sus manos abiertas y se desprende de la última página, que flota a la derecha. Las
    # dos zonas sirven igual para las dos imágenes: el mapa de composición pone las manos y la hoja en el
    # mismo sitio.
    "p10.2": [
        {"tipo": "polvo", "zona": [0.24, 0.62, 0.52, 0.12], "n": 28},
        {"tipo": "polvo", "zona": [0.58, 0.2, 0.16, 0.16], "n": 10},
    ],
    # p10.3: «los últimos círculos restantes empiezan, uno a uno, a apagarse» (guion, pág. 10, panel 3).
    # Decisión del autor (07-10-2026): se apagan uno a uno. Cada círculo se separa de la máscara de luz
    # (detectar_circulos) y el lector lo apaga en orden: primero titila, luego pierde la luz y se oscurece.
    # El primero empieza a los «inicio» s de entrar la página y cada «paso» s se apaga el siguiente; el del
    # centro va de último. zona_circulos: la parte de la imagen donde están los círculos (x, y, ancho, alto).
    "p10.3": [
        {
            "tipo": "apagado",
            "t0": 168,
            "t1": 238,
            "min": 0.18,
            "max": 0.55,
            "periodo": 4.9,
            "inicio": 1.6,
            "paso": 0.95,
            "dur": 1.5,
            "zona_circulos": [0.28, 0.17, 0.44, 0.66],
        }
    ],
    # p13.1: aire deformado sobre las dunas (calima). El VMMMMM la hace temblar más un momento.
    "p13.1": [{"tipo": "calima", "banda": [0.0, 0.58, 1.0, 0.36], "amp": 0.0045}],
    # p13.2: KACHIK, un destello que pasa por la empuñadura y la guarda.
    "p13.2": [{"tipo": "destello", "zona": [0.2, 0.58, 0.44, 0.3]}],
    # p14.1: las figuras avanzan (acercamiento muy lento hacia el horizonte), calima sobre la
    # llanura del fondo y arena que cruza entre las filas.
    "p14.1": [
        {"tipo": "avance", "origen": [0.5, 0.27], "escala": 1.04, "dur": 30},
        {"tipo": "calima", "banda": [0.0, 0.15, 1.0, 0.24], "amp": 0.003},
        {"tipo": "arena", "zona": [0.0, 0.3, 1.0, 0.5], "n": 16},
    ],
}

# Cómo entra cada onomatopeya que la maqueta no marca con «impacto» (decisión de la versión viva).
ENTRADA_SIN_IMPACTO = {
    "p4.1_sfx_hah1": "suave",  # jadeo: sin sonido (sería una voz)
    "p4.1_sfx_hah2": "suave",
    "p13.1_sfx_vmmmmm": "zumbido",
    "p14.1_sfx_zsh1": "paso",
    "p14.1_sfx_zsh2": "paso",
    "p14.1_sfx_zsh3": "paso",
}

# Golpes que además sacuden fuerte su viñeta (el grito de guerra de Boudica).
FUERTES = {"p7.1_sfx_graaaah"}

# Familia de sonido escogida a mano cuando la que sfx.js deduce de las letras no sirve.
# 07-10-2026, decisión del autor: el ¡GRAAAAH! suena como un golpe sordo, no como un grito
# (el grito sintetizado se parecía a una garganta).
FAMILIA_SONIDO = {"p7.1_sfx_graaaah": "golpe"}

# Grabaciones reales (CC0) que el autor escogió de oído el 07-10-2026 en el probador de sonidos
# (créditos en sonidos/CREDITOS.md). La onomatopeya que tiene grabación suena con ella y no con el
# motor; si la grabación no alcanzó a cargar, suena la del motor. TUM sigue con el motor: el autor
# prefirió el sonido actual. La ganancia deja cada grabación igual de fuerte que el sonido del motor
# al que reemplaza, medida pasando los dos por la misma cadena (pruebas/medir_volumen.py, 07-10-2026;
# resultado en pruebas/volumen_grabaciones.json).
GRABACIONES = {
    "p3.1_sfx_fwooom": {"archivo": "sonidos/fwooom_2.mp3", "ganancia": 1.332},
    "p7.1_sfx_graaaah": {"archivo": "sonidos/golpe_sordo_1.mp3", "ganancia": 1.299},
    "p13.1_sfx_vmmmmm": {"archivo": "sonidos/vmmmmm_2.mp3", "ganancia": 0.883},
    "p13.2_sfx_kachik": {"archivo": "sonidos/kachik_3.mp3", "ganancia": 1.497},
    "p14.1_sfx_zsh1": {"archivo": "sonidos/zsh_3_a.mp3", "ganancia": 0.552},
    "p14.1_sfx_zsh2": {"archivo": "sonidos/zsh_3_b.mp3", "ganancia": 0.552},
    "p14.1_sfx_zsh3": {"archivo": "sonidos/zsh_3_c.mp3", "ganancia": 0.552},
}
# El viento de fondo: grabación en bucle, en vez del ambiente «desierto» del motor.
AMBIENTE = {"archivo": "sonidos/viento_1.mp3", "ganancia": 0.76}
