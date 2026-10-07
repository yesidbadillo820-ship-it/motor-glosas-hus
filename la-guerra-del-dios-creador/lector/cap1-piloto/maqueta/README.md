# Capítulo 1 «El ritual prohibido» — maqueta de las 14 páginas (libro impreso)

**Qué es.** La puesta en página del capítulo 1 de *La Guerra del Dios Creador* en formato de libro
(no tira vertical): 14 páginas, 35 viñetas, con sus marcos, globos, cartelas y onomatopeyas, y un
programa que arma cada página con las imágenes que se vayan escogiendo. Mientras una viñeta no
tenga imagen, sale un **recuadro gris con su id**, lo que debe mostrar y las caras que no hay que tapar.

**Estado (07-10-2026).** Las 35 viñetas tienen imagen escogida (`../vinetas/`) y las 14 páginas
están armadas (`../paginas/`). Los globos de las páginas 6, 7, 9 y 12 se movieron a mano al
escoger las imágenes, para no tapar caras. Las rutas `../arte/...` de este README son las de la
carpeta de trabajo donde se armó; en el repositorio las imágenes están en `../vinetas/`.
(Borrador 1, 06-10-2026: las 14 páginas con marcadores grises y solo p1.1 con imagen.)

Se lee de **izquierda a derecha**, como un libro occidental: las páginas impares van a la derecha
(la 1 sola, luego 2-3, 4-5 … 12-13, y la 14 sola a la izquierda).

## Qué hay en esta carpeta

| Archivo | Qué es |
|---|---|
| `maqueta.json` | **La maqueta.** Fuente de verdad de la maquetación: aquí se ajusta todo a mano. |
| `escogidas.json` | Qué imagen va en cada viñeta. Hoy solo p1.1. |
| `componer.py` | El programa que arma las páginas (Python + Pillow, nada más). |
| `sfx_cap1.json` | Los trazados de las onomatopeyas dibujadas a pincel. |
| `fuentes/` | Las cuatro fuentes de rotulación (las de la página viva; licencia SIL OFL, ver `fuentes/LEEME.txt`). |
| `salida/pagina_01.png … pagina_14.png` | Las páginas armadas. |
| `salida/hoja_miniaturas.png` | Las 14 en miniatura, de a pares, como se ven con el libro abierto. |
| `salida/revision.txt` | El informe de la última corrida: avisos, cuánto se ve de cada imagen, viñetas sin imagen. |
| `para_pagina_viva/` | La maqueta exportada al formato de la página viva (ver más abajo). |
| `taller/armar_maqueta.py` | Con esto se armó el primer borrador de `maqueta.json`. **No hace falta volver a correrlo.** |
| `taller/sfx_cap1.py` | Con esto se dibujaron las onomatopeyas nuevas. |

## De dónde sale cada dato

| Dato | Fuente |
|---|---|
| Texto de globos y cartelas | El guion: `la-guerra-del-dios-creador/capitulos/arco-01-el-alzamiento-de-los-ecos/capitulo-01-el-ritual-prohibido.md`. Copiado letra por letra (solo se quitan los asteriscos de cursiva y las comillas rectas se imprimen como “ ”). `componer.py --revisar` lo vuelve a comparar contra el guion en cada corrida. Se cotejó además con `lector/datos/guerra-data.json`: los 33 bloques coinciden. |
| Quién habla y si es pensamiento, murmullo o cartela | El guion (`ALEJANDRO (pensamiento)`, `JUANA (murmurando)`, `CAPTION`, `NEREA (CAPTION, leyendo)`). |
| Resolución y proporción de cada imagen | `../vinetas_resto.json` (campo `resolucion`) y `../gen/lote_clave.json` (`width`/`height`). |
| Título, «qué muestra» y notas de cada viñeta | `../vinetas_resto.json` y, para las 10 viñetas clave, `vinetas-clave/vinetas_final.json`. |
| Plano, intensidad, clima, ánimo y onomatopeyas FWOOOM, ¡GRAAAAH!, VMMMMM, KACHIK, ZSH | `lector/datos/direccion.json` (capítulo 1). Van copiados en el campo `vida` de cada viñeta. |
| Forma de los globos, fuentes, cartelas y onomatopeyas a pincel | La página viva aprobada (`pagina-viva/src/app.js`, `src/style.css`, `fuentes/`, `scripts/sfx_pincel.py`, `sfx_paths.json`). Las formas de globo son una traducción directa de las funciones de `app.js`. |
| Marcos, posición de globos, caras a no tapar | **Decisiones de maquetación** (ver la lista al final). |

## Cómo se usa

Todo con la sesión normal, sin permisos especiales, desde esta carpeta. Cada corrida usa menos de
~250 MB de memoria y tarda unos segundos por página; no abre navegadores ni carga modelos.

```
python3 componer.py                 # arma las 14 páginas, la hoja de miniaturas y revision.txt
python3 componer.py --pagina 5      # arma solo la página 5 (y rehace la hoja)
python3 componer.py --pagina 5 --guias   # con guías: zona segura (azul), caras a no tapar (rojo), foco (+)
python3 componer.py --revisar       # solo revisa: textos contra el guion, choques, recortes
python3 componer.py --disponibles   # qué versiones generadas hay de cada viñeta y cuál está escogida
python3 componer.py --pagina-viva para_pagina_viva   # exporta al formato de la página viva
```

**Para poner una imagen**, se agrega su ruta en `escogidas.json` (relativa a esta carpeta):

```json
"p4.1": "../arte/c01_p4.1/c01_p4.1_s1301_gris.png"
```

Si la imagen es a color, el programa la pasa a gris (el libro es en blanco y negro). Lo que no
esté en `escogidas.json`, o cuya ruta no exista, sale con el marcador gris.

## Cómo se ajusta (en `maqueta.json`)

Unidades: los **marcos** van en píxeles de página (la hoja mide 1654 × 2339). Las posiciones de
**globos, colas y onomatopeyas** van en fracciones (0 a 1) de la caja de su viñeta: `[0, 0]` es la
esquina de arriba a la izquierda y `[1, 1]` la de abajo a la derecha; se pueden pasar de 0 o de 1
para que el globo rompa el marco. El **foco** y las **caras a no tapar** van en fracciones de la
**imagen**, así no cambian si se mueve el marco.

Después de cada ajuste: `python3 componer.py --pagina N --guias` y mirar la página.

- **Mover un globo:** cambiar `pos` (centro del globo). En las cartelas, `pos` es la esquina que diga
  `ancla` (por defecto, arriba a la izquierda).
- **Mover la cola:** `cola` es el punto adonde apunta (la boca). Con `"cola_fuera": true` la cola
  apunta a alguien que está fuera del cuadro y se corta en el borde.
- **Cambiar los renglones:** editar `lineas`. Tienen que sumar exactamente `texto` (la revisión
  avisa si no). El texto en sí **no se toca**: sale del guion.
- **Ajustar el recorte de una imagen:** `foco` es el punto de la imagen que queda en el centro del
  marco (`[0.5, 0.5]` = el centro; `[0.5, 0.3]` = más arriba). `zoom` mayor que 1 acerca. También se
  puede poner en `escogidas.json`, junto a la ruta: `{"ruta": "...", "foco": [0.45, 0.4], "zoom": 1.1}`;
  si está ahí, manda ese.
- **Corregir las caras:** al escoger la imagen, poner en `no_tapar` dónde quedó de verdad cada cara
  (centro y radios, en fracciones de la imagen) y cambiar `"estimada"` a `false`. La revisión avisa
  si un globo, una cartela o una onomatopeya tapa alguna (la punta de la cola sí puede llegar).
- **Cambiar un marco:** editar `marco` (las esquinas del polígono, en orden). Los lados que tocan el
  borde de la hoja no llevan borde de tinta: son los que sangran. `"capa": "sobre"` es un inserto
  (lleva calle blanca alrededor y se dibuja encima). La revisión dice cuánto se ve de la imagen y
  avisa si baja del 70 % (o del `recorte_minimo` que tenga la viñeta).
- **Una onomatopeya:** `pos`, `ancho` (px), `rotacion` (grados) y `estilo`: `negro` (letra negra con
  filete blanco), `blanco` (letra clara con contorno negro), `luz` (luz fría) o `tinta`.

Qué revisa `--revisar` (y cada corrida, en `salida/revision.txt`): que cada texto sea el del guion
y que no falte ninguno; que no se monten globos, cartelas y onomatopeyas entre sí; que no tapen las
caras marcadas; que el texto quede lejos del corte de la hoja (zona segura de 60 px); que la imagen
no se recorte de más; y que el orden de lectura dentro de cada viñeta vaya de izquierda a derecha y
de arriba abajo.

`taller/armar_maqueta.py` solo sirvió para el primer borrador. Si se vuelve a correr, escribe
`maqueta.nueva.json` y **no pisa** `maqueta.json` (salvo con `--sobrescribir`, que borraría los
ajustes hechos a mano).

## Cómo se pasa después a la página viva

> **Hecho el 07-10-2026 por otro camino:** la versión viva está en `../viva/`. Su `construir.py`
> llama directamente a las funciones de `componer.py`, sin pasar por este formato. Lo que sigue
> queda como referencia, por si se quiere llevar la maqueta a la página viva vieja.

`python3 componer.py --pagina-viva para_pagina_viva` escribe tres archivos con el formato que ya lee
`pagina-viva/src/app.js`:

- `layout.json`: las 14 páginas en unidades de ancho 1000 (alto 1414 cada una), con los marcos
  (`poly`), los globos (`kind` habla / pensamiento / grito / murmullo / cartela, centro, cola,
  renglones, `link` para los globos partidos), las onomatopeyas (`path`, centro, ancho, giro,
  `estilo`, `impacto` y `sonido`) y, en cada viñeta, el campo `vida` con el plano, el clima, el
  efecto y la intensidad de la dirección (para elegir partículas, luz y sacudidas).
- `tex_info.json`: por viñeta, la ventana de la imagen que se ve (`win`, el mismo dato que ya usa
  app.js) y la ruta de la imagen escogida (`src`).
- `sfx_paths.json`: los trazados de las onomatopeyas, en el mismo formato que el de la página viva.

Lo que falta del lado de la página viva (no se tocó, porque es otro entregable ya aprobado):

1. `scripts/build_html.py` tiene que embeber la imagen de `src` (hoy embebe las capas `tex/<id>_bg.webp`).
2. `app.js` fija el cuerpo de letra en 34 unidades (pensado para leer en el teléfono); en el libro
   es 19,3. Si se quiere el mismo aspecto que en papel, que use `layout.letra`; si se quiere leer
   cómodo en el teléfono, se deja en 34 y los globos crecen (centros y colas se conservan, pero hay
   que revisar que no se monten).
3. El orden de entrada de globos y golpes ya sale en orden de lectura, como pide su cola de lectura.
   Sonido: cada onomatopeya trae `sonido: [texto, intensidad]`, que es lo que espera `sfx.js`.
   **Sin voces**, como decidió el autor: no se exporta nada de voz.

## Decisiones de puesta en escena que NO están en el guion (para que el autor las revise)

También están en `maqueta.json`, en `decisiones_de_puesta_en_escena` y en el `nota` de cada página.

1. **Formato:** B5 (1654 × 2339 px, proporción 1:√2), impares a la derecha; márgenes 150 arriba,
   170 abajo, 150 en el lomo y 120 por fuera; 48 px entre filas y 24 px entre viñetas de una fila.
   Diálogo en Kalam Bold de 32 px (~9,6 pt impreso), en mayúsculas; cartelas en EB Garamond itálica.
2. **Parlamentos partidos en dos globos** (p2.1, p4.3, p5.1, p6.2, p6.3, p7.3, p8.2, p12.1, p12.3) y
   la lectura de Nerea en dos cartelas (p10.2). El texto es el del guion: solo se decidió dónde partir.
3. **Página 1:** título del capítulo sobre la splash. No es texto de página del guion (sale de su
   encabezado). Se puede quitar borrando `rotulos` en la página 1.
4. **Página 3:** el ojo (p3.3) va en una franja ancha cortada en diagonal: se ve la mitad central de la
   imagen cuadrada. Las tres viñetas sangran por el borde de fuera.
5. **TUM** (p3.3, el latido del ojo) y **HAH** (p4.1, el jadeo; el guion dice «jadeando») no están en
   la dirección: vienen de la página viva aprobada.
6. **Página 4:** la viñeta más grande es p4.3, la frase de Nerea («Igual que usted.» en globo
   aparte), no el despertar de p4.1.
7. **Página 5:** el primer plano de Alejandro casi a toda página y Juana (p5.2) en un inserto abajo a
   la derecha. Nerea habla desde fuera del cuadro por la **izquierda** (el lado lo decidí yo).
8. **Páginas 4, 7 y 10:** las fichas sugerían apilar dos horizontales al lado de una vertical (p4.2/p4.3,
   p7.2/p7.3, p10.2/p10.3). Con esas proporciones no caben sin recortar más de la mitad de cada imagen,
   así que: en la 4, p4.2 va al lado de p4.1 y p4.3 debajo a lo ancho; en la 7, la pregunta de Boudica
   (p7.2) es un inserto dentro del grito y la respuesta de Nerea (p7.3) va a lo ancho; en la 10,
   p10.1 es un inserto dentro de p10.2.
9. **p7.2:** la pregunta de Boudica en globo normal, no de grito. **p9.3:** la de Tobías sí, de grito.
10. **p9.1:** la cartela «Círculo 3. Nadie lo vio despertar.» va abajo, para no tapar la cara de Musashi.
11. **p10.2:** lo que Nerea lee va en cartelas con aspecto de página (doble filete, pergamino).
12. **p13.2:** KACHIK, de la dirección (la página viva usaba KLIK), junto a la mano sin taparla; la
    espada va envainada (decisión del autor). Entre p13.2 y p13.3, calle en diagonal (tensión).
13. **p14.1:** «ZSH ZSH ZSH» como tres onomatopeyas de tamaño creciente; el «Continúa en el
    Capítulo 2…» en una cartela pequeña al pie.
14. **Planos de dos personajes:** se supuso quién queda a cada lado (p4.3: Alejandro de espaldas a
    la izquierda; p9.3: Tobías a la izquierda y Musashi al fondo a la derecha; p12.2: Nerea de
    espaldas abajo a la izquierda). Si la imagen sale al revés, se mueven los globos.
15. **Las caras a no tapar son estimaciones** por tipo de plano, no medidas.

Decisiones del autor que la maqueta respeta: sin voces; páginas de libro; el cuenco de Tobías en
p6.2 (va, con su zona marcada para no taparlo); Tobías más sereno en p6.2; espada envainada en p13.2;
Catalina de pie en p11.1 (su nombre va en la cartela de los veinte); Alejandro de espaldas en p4.3 y
Nerea de espaldas en p12.2. Varias de estas tocan el dibujo, no la maqueta: se anotan en cada viñeta
para que se revisen al escoger la imagen.

## Lo que no cuadra o queda abierto

- **La página 11 cae a la derecha, junto a la 10.** Al pasar la hoja de la 9 se ven las dos a la vez
  y el ojo puede saltar a la splash antes de leer la 10. Con 14 páginas fijas no se puede mover sin
  cambiar el capítulo; queda dicho por si el autor prefiere otra cosa (por ejemplo, una página más).
  La 14, en cambio, sí se descubre al pasar la hoja.
- **p12.2** queda en un marco casi cuadrado con una imagen horizontal: se ve el 68 % del ancho. Al
  escoger la imagen hay que mover el foco para que entren los dos personajes.
- **La imagen de prueba de p1.1** muestra ocho torres y una sola columna de humo; el guion pide veinte
  círculos y veinte columnas. Es asunto de escoger la imagen, no de la maqueta.
- Los globos están donde **probablemente** habrá aire según lo que muestra cada viñeta. Cuando
  llegue cada imagen hay que mirarla con `--guias` y moverlos.
- Para imprenta hay que pedir ~3 mm de sangrado extra en las viñetas que llegan al borde; la maqueta
  las lleva hasta el borde de la hoja, no más allá.
