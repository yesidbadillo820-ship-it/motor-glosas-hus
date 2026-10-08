# Capítulo 1 «El ritual prohibido» — piloto con arte de verdad

**Qué es.** Las 14 páginas del capítulo 1 de *La Guerra del Dios Creador*, armadas como un
manga impreso. Las 35 viñetas se dibujaron con IA: Animagine XL 4.0, en tinta, blanco y negro.
De cada viñeta se escogió la mejor entre varias versiones, y cada página lleva sus globos con
el texto exacto del guion, cartelas y onomatopeyas.

Se hizo entre el 06 y el 07-10-2026, en la máquina de la sesión de Claude, sin tarjeta gráfica.

**Para verlo:** abra `paginas/hoja_miniaturas.webp`, con las 14 en miniatura, o cada
`paginas/pagina_NN.webp`. Se leen de izquierda a derecha, como un libro occidental.

## Estado

- **Las 35 viñetas tienen imagen escogida y las 14 páginas están armadas.** La revisión
  automática da 0 avisos: texto contra el guion, globos montados, caras tapadas y orden de
  lectura.
- **Quién escogió:**
  - El autor escogió la cara de Nerea (semilla 4103) y la de Tobías (4204).
  - El 06-10 delegó el resto: «confío en ti y que escogerás las mejores». Desde ahí Claude
    escogió la cara de Boudica (1404) y la versión de cada viñeta.
  - Cada escogencia está anotada con su razón en `decisiones_vinetas.json`, para que el autor
    cambie la que no le guste.
- **La versión viva** (07-10-2026) está en `viva/`: las mismas 14 páginas como libro, con
  movimiento sutil y sonido, sin voces, como la página que aprobó el autor
  (`../demo/pagina-viva-cap1.html`). Está publicada para abrirla desde el celular en
  <https://claude.ai/artifact/VKERQeiYecNiuWAszJaauN> (privada, solo la cuenta del autor). El
  detalle está en `viva/README.md`.
- **Falta:** que el autor lo revise.

## Qué hay

| Carpeta / archivo | Qué es |
|---|---|
| `paginas/` | Las 14 páginas armadas y la hoja de miniaturas (webp, calidad 82). |
| `vinetas/` | La versión escogida de cada viñeta, en gris (webp, calidad 88). El nombre es el id del guion: `c01_p6.2.webp` es la página 6, viñeta 2. |
| `decisiones_vinetas.json` | Por cada viñeta: qué versiones se vieron, cuál se escogió y **por qué**. |
| `maqueta/` | La puesta en página. Lleva `maqueta.json` (marcos, globos, onomatopeyas), `escogidas.json` (qué imagen va en cada viñeta), `componer.py` (arma las páginas, solo necesita Pillow), las fuentes y su propio README con las decisiones de puesta en escena. |
| `generador/` | Con qué se dibujó. Ver «Cómo se rehace». |
| `viva/` | La versión viva: el lector de las 14 páginas con movimiento y sonido, cómo se arma y sus pruebas. |

## Cómo se hizo

1. **Caras fijas.** Cada personaje tiene una cara de referencia que se le pasa a la IA con
   IP-Adapter (escala 0,4), para que sea la misma persona en todas las viñetas.
   - Alejandro, Juana y Musashi usan las ilustraciones del autor (`../assets/art/`).
   - Nerea, Tobías y Boudica usan sus retratos aprobados
     (`../../biblia-visual/animagine/referencias/`).
2. **Varias versiones por viñeta.** Se dibujaron 3 versiones de cada una, o 4 en las
   difíciles. Las que no servían se repitieron con la indicación corregida. En total salieron
   158 versiones y 12 retratos.
3. **Composición forzada donde el texto no alcanza.** La IA no sabe dibujar «veinte círculos
   separados» ni «veinte personas dispersas en un anillo» solo con palabras. Para esas escenas
   se armó por código un mapa de profundidad (ControlNet), en `generador/mapas/`:
   - p1.1, p3.1 y p10.3: los 20 círculos;
   - p3.2: las siluetas de pie dentro de los círculos;
   - p11.1: los veinte en la fortaleza.
4. **Acabado de noche.** p3.1 y p10.3 salían bien dibujadas pero grises, como de día.
   `generador/noche_brillo.py` las oscurece y deja brillar solo lo más claro. No cambia el
   dibujo.
5. **Armado.** `maqueta/componer.py` recorta cada imagen a su marco y pone globos, cartelas y
   onomatopeyas. Al escoger cada imagen se movieron los globos que tapaban caras
   (páginas 6, 7, 9 y 12).

Lo aprendido en el camino —qué falla, por qué y cómo se arregló— está en la bitácora del
frente: `bitacora/2026-10-05_1816_manga-arte-real-con-animagine.md`, en la raíz del
repositorio.

## Cómo se rehace

- **Volver a armar una página** después de cambiar un globo o una imagen:
  `cd maqueta && python componer.py --pagina N`. Con `--guias` se ven las caras a no tapar y la
  zona segura. Las páginas salen en `maqueta/salida/`.
- **Cambiar la imagen de una viñeta:** se pone otra ruta en `maqueta/escogidas.json` y se
  vuelve a armar la página.
- **Volver a dibujar.** `generador/generador.py` necesita PyTorch, diffusers y el modelo
  `cagliostrolab/animagine-xl-4.0` (unos 7 GB), y su README explica cómo se usa.
  - Los `trabajos_*.json` guardan la indicación exacta, el negativo, las semillas y la
    referencia de cada viñeta.
  - Las rutas de esos archivos apuntan a la carpeta temporal de la sesión donde se hicieron,
    así que hay que cambiarlas para usarlos en otra máquina.
  - Con la misma semilla y los mismos ajustes, sale la misma imagen.
- **Velocidad:** con un procesador con AMX, unos 4 a 5 minutos por versión; sin AMX, de 20 a
  30. Sin tarjeta gráfica, y con el modelo y el generador de esta carpeta.

## Para que el autor decida

- **Decisiones de guion tomadas por defecto**, que se pueden cambiar:
  - Tobías sale más sereno en p6.2.
  - La espada de Musashi va envainada en p13.2.
  - Catalina está de pie en p11.1.
- **Decisiones de puesta en escena que no están en el guion:** el título sobre la página 1,
  los parlamentos largos partidos en dos globos, los insertos y KACHIK en vez de KLIK, entre
  otras. Están en la lista de `maqueta/README.md`.
- **Las cinco viñetas que cumplían a medias se corrigieron** el 07-10-2026, a pedido del autor. Se
  volvieron a dibujar con un mapa de composición hecho por código para cada una:
  - **p4.3:** Alejandro de espaldas en primer plano y Nerea al fondo con las manos abiertas.
  - **p8.2:** Nerea diminuta ante el cielo negro y el humo blanco.
  - **p10.2:** una sola hoja flotando frente a ella. Las otras que dibujó la IA quedan bajo el
    inserto p10.1.
  - **p11.1:** Alejandro distinto en el centro de los veinte.
  - **p12.2:** Nerea de espaldas en primer plano y Alejandro de frente.

  Esa misma noche, una tanda más (la k) arregló las tres pegas que quedaban:
  - **p12.2:** el fondo era una pared de ladrillo, como de cuarto. Ahora es la muralla del patio
    con almenas, bajo el cielo de noche.
  - **p10.2:** el fondo eran bloques y vigas. Ahora es la noche con gradas de piedra.
  - **p11.1:** casi todos miraban a la cámara. Ahora se miran entre ellos y son unos veinte.

  A p12.2 y p11.1 se les oscureció el tono a noche con `generador/noche_brillo.py`, como a p3.1.
  Ese retoque no cambia el dibujo. Cada razón, lo que se descartó y la versión anterior de cada
  viñeta están en `decisiones_vinetas.json` y en `generador/correccion/notas_de_revision.md`.
- **Peso.** Esta carpeta pesa unos 17 MB, más 11 MB de `viva/`. En el repositorio `viva/` suma
  poco más de 1 MB, porque sus viñetas y fuentes son copias idénticas de las del piloto y git
  guarda una sola vez cada archivo repetido. El manga completo serían unas 800 viñetas, y antes
  de subirlas conviene decidir si el manga sigue en este repositorio o pasa a uno propio.
