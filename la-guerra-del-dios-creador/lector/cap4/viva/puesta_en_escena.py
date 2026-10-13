"""Puesta en escena de la versión viva del capítulo 4 «El Primer Frente».

Lo que es propio de este capítulo y no está en la maqueta: los efectos de ambiente de cada viñeta,
cuáles golpes sacuden fuerte, qué familia de sonido o qué grabación suena en cada onomatopeya y el
sonido de fondo. Lo lee ../../cap1-piloto/viva/construir.py --capitulo ../../cap4, el mismo armador
de los capítulos 1 a 3 (ver sus puesta_en_escena.py, que tienen la misma forma).

Es el primer capítulo de acción fuera de Fortaleza Cero: la calma del amanecer (páginas 1 a 4), el
camino y el Velo, el choque en el desfiladero (páginas 7 a 11) y la declaración de guerra de Zeus.
Las ocho onomatopeyas son las de la dirección; cómo entra cada una (impacto) lo dice la maqueta.

Coordenadas en fracciones de la IMAGEN de la viñeta (no del marco), medidas sobre cada imagen con una
cuadrícula (maqueta/taller/cuadricula.py). Son decisiones de puesta en escena de la versión viva,
tomadas por Claude con la delegación del autor; el autor puede cambiar cualquiera.
"""

# Fecha de esta versión viva (va en el comentario de la página).
FECHA = "13-10-2026"

# Se llenan a medida que se escogen las viñetas (las zonas se miden sobre la imagen escogida).
EFECTOS = {}

# Las onomatopeyas llevan su entrada en la maqueta (impacto): aquí no queda ninguna sin ella.
ENTRADA_SIN_IMPACTO = {}

# Golpes que además sacuden fuerte su viñeta: el Paso Caliente que comprime el suelo, el Grito de
# Esparta que hace vacilar a la formación y el trueno de la declaración de guerra.
FUERTES = {"p9.1_sfx_bruuum", "p9.3_sfx_haaaaah", "p14.3_sfx_dooooom"}

# La familia de sonido que sfx.js deduce de las letras sirve en las ocho: TRAM, marcha; ¡TAC!,
# golpe; BRUUUM, retumbo; ¡HAAAAAH!, grito (sintetizado, no es una voz grabada; como el ¡AAAAGH! del
# capítulo 2); ZASS, tajo; FSHHH, siseo; ¡SHIIING!, brillo; DOOOOOM, estruendo.
FAMILIA_SONIDO = {}

# Grabaciones reales (CC0) por onomatopeya. Vacío: suenan con el motor (sfx.js) hasta que el autor
# escoja de oído, como en el capítulo 1.
GRABACIONES = {}

# El viento de fondo: la misma grabación de los capítulos 1 a 3 (el camino y el Velo están en el
# mismo desierto), con la misma ganancia. Créditos en sonidos/CREDITOS.md.
AMBIENTE = {"archivo": "sonidos/viento_1.mp3", "ganancia": 0.76}
