# Capítulo 2 «Mil rostros, ninguna verdad» — con arte de verdad

**Qué es.** Las 14 páginas del capítulo 2 de *La Guerra del Dios Creador*, armadas como un
manga impreso. Las 40 viñetas se dibujaron con IA: Animagine XL 4.0, en tinta, blanco y negro.
De cada viñeta se escogió la mejor entre varias versiones, y cada página lleva sus globos con
el texto exacto del guion, cartelas y onomatopeyas.

Se hizo entre el 07 y el 10-10-2026, en la máquina de la sesión de Claude, sin tarjeta
gráfica, con el mismo generador y el mismo armador de páginas del capítulo 1
(`../cap1-piloto/`).

**Para verlo:**
- Abra `paginas/hoja_miniaturas.webp`, con las 14 en miniatura, o cada
  `paginas/pagina_NN.webp`. Se leen de izquierda a derecha, como un libro occidental.
- La versión viva tiene las mismas páginas con movimiento y sonido, sin voces.
  - **Publicada** el 10-10-2026 para abrirla desde el celular:
    <https://claude.ai/artifact/7KejAV1ZWE3LiTARaDH2Ya>. Es privada: solo la abre la cuenta del
    autor, hasta que él la comparta desde el menú «Compartir» de la página.
  - `viva/index.html` necesita un servidor: dentro de `viva/`, `python3 -m http.server`.
  - El archivo de un solo clic es `viva/capitulo2-vivo.html`: lleva todo adentro y abre sin
    internet. No se guarda en el repositorio porque pesa 16 MB. Se arma con
    `python construir.py --capitulo ../../cap2`, desde `../cap1-piloto/viva/`.

## Estado

- **Las 40 viñetas tienen imagen escogida y las 14 páginas están armadas.** La revisión
  automática da 0 avisos: texto contra el guion, globos montados, caras tapadas y orden de
  lectura. Las caras a no tapar están medidas sobre cada imagen, ninguna estimada.
- **De las 40, 13 salieron en un reintento**, porque la primera tanda no servía. Dos de ellas
  (p3.1 y p11.1) necesitaron un segundo reintento.
- **La versión viva** (10-10-2026) está en `viva/`. Usa el mismo lector del capítulo 1 y los
  efectos propios de este capítulo, que están en `viva/puesta_en_escena.py`:
  - la marcha que avanza (p1.1);
  - la luz débil del último círculo (p1.3);
  - la multitud que se acerca (p3.1);
  - la luz de Juana (p6.2, p6.3);
  - el destello de la katana (p9.3);
  - el aire caliente (p10.1);
  - el sol que sale (p14.1).
  De fondo suena el viento del capítulo 1. Las onomatopeyas suenan con el motor de sonido del
  lector, porque para este capítulo todavía no se escogieron grabaciones.

- **Quién escogió.** Claude escogió la cara de Catalina (semilla 2810) y la versión de cada
  viñeta, con la delegación del autor del 06-10-2026 («confío en ti y que escogerás las
  mejores»). Cada escogencia está anotada con su razón en `decisiones_vinetas.json`, para que
  el autor cambie la que no le guste.
- **Falta:** que el autor lo revise.

## Pruebas de la versión viva (10-10-2026)

Se corrieron las mismas pruebas del capítulo 1 (`../cap1-piloto/viva/pruebas/`; su README dice
cómo), en Chromium sin pantalla, copiándolas a `viva/pruebas/` (esa copia no se guarda):

- **`humo.js`, en PC y en celular:** recorre las 14 páginas. Hubo 0 errores.
- **`fidelidad.js` y `comparar.py`:** comparan cada página viva quieta con la página impresa
  (`paginas/`). Ninguna pieza se aparta más de 2 px de 1654. La que llega a 2 es la
  onomatopeya FSHHH de p12.2, que va girada 78 grados; las demás quedan en 0 o 1 px.
- **`movil.js`:** simula un celular de 390×844.
  - Pasa las 14 páginas, también hacia atrás, sin desborde horizontal.
  - Da 60 cuadros por segundo, también con el procesador frenado 4 veces.
  - Con movimiento reducido, el texto queda a la vista de una vez (15 de 15 en la página 7).
  - Se corrió también sobre `capitulo2-vivo.html` abierto desde el disco, con el mismo
    resultado.
- En `viva/capturas/` hay dos capturas: la página 14 en PC y la 1 en celular.
- **Lo que no se probó:** un teléfono real, Safari, Firefox y la salida de audio real.

## Qué hay

| Carpeta / archivo | Qué es |
|---|---|
| `paginas/` | Las 14 páginas armadas y la hoja de miniaturas (webp, calidad 82). |
| `vinetas/` | La versión escogida de cada viñeta, en gris (webp, calidad 88). El nombre es el id del guion: `c02_p6.2.webp` es la página 6, viñeta 2. |
| `decisiones_vinetas.json` | Por cada viñeta: qué versiones se vieron, cuál se escogió y **por qué**. Si lleva `"acabado"`, la imagen tiene un retoque (ver «Cómo se hizo», paso 5). |
| `vinetas_cap2.json` | La indicación de cada viñeta: qué muestra, el texto para la IA, qué revisar y la nota de por qué se escribió así. |
| `maqueta/` | La puesta en página. Lleva `maqueta.json` (marcos, globos, onomatopeyas, caras a no tapar), `escogidas.json` (qué imagen va en cada viñeta), `sfx_cap2.json` (el trazo de cada onomatopeya) y `taller/`, con los programas que las escriben. |
| `generador/` | Con qué se dibujó: los trabajos, de dónde salen, los mapas de composición y los retoques. Ver «Cómo se rehace». |
| `viva/` | La versión viva: `index.html` y `datos.json`, sus imágenes, fuentes y sonidos, y `puesta_en_escena.py`, con los efectos que son de este capítulo. |

## Cómo se hizo

1. **Indicaciones.** `generador/gen_cap2.py` escribe la indicación de cada viñeta a partir del
   guion, la dirección (`../datos/direccion.json`) y las fichas de personaje
   (`../../biblia-visual/animagine/personajes.json`). En su encabezado están las lecciones del
   capítulo 1 que se aplicaron desde el principio.
2. **Caras fijas.** Catalina, que aparece por primera vez, tiene su cara de referencia
   (`generador/catalina_ref.json`). Los demás usan las del capítulo 1. La cara se le pasa a la
   IA con IP-Adapter (escala 0,4), una por viñeta: la del personaje foco.
3. **Varias versiones por viñeta.** Se dibujaron 3 versiones de cada una, en tres tandas:
   - **a:** las 31 viñetas sin Catalina;
   - **b:** las 9 de Catalina;
   - **c:** los reintentos de las que no salieron, con la indicación corregida.
   En total salieron 165 versiones de viñetas (93 en la tanda a, 27 en la b y 45 en los reintentos), más 10 retratos para escoger la cara de Catalina versiones. Cada reintento está en `generador/reintentos.py`,
   con lo que se cambió y por qué.
4. **Composición forzada donde el texto no alcanza.** Para las multitudes y los grupos se armó
   por código un mapa de profundidad (ControlNet), en `generador/mapas/`: la multitud que
   avanza (p1.1, p3.1), el aro de tiza (p1.3), las copias (p5.1), Musashi rodeado (p9.1), el
   líder acorralado (p11.1), el corro de los veinte (p12.3) y el amanecer (p14.1).
   - **Lección de este capítulo, «las momias»:** con el mapa de cerca y seguido con mucha
     fuerza, la IA dibujaba maniquíes sin cara con el cuerpo a rayas, como vendas. Se arregló
     suavizando el mapa, bajando la fuerza (0,4 hasta el 45 % del dibujo) y poniendo «mummy,
     bandages, stripes, mannequin, faceless» en el negativo.
5. **Retoques**, que no cambian el dibujo:
   - **De noche:** p1.1 y p1.3 salían bien dibujadas pero de día. Se oscurecieron con el acabado
     de noche del capítulo 1 (`../cap1-piloto/generador/noche_brillo.py`), con los valores
     anotados en `decisiones_vinetas.json`. A p1.3 se le dejó el resplandor bajo, porque el
     guion pide que ese círculo brille «más débil, más lento».
   - **La luna de p9.1:** la mejor versión traía una luna que el guion no tiene. La tapa
     `generador/acabado/tapar_luna.py` con el tono del mismo cielo y su rayado.
6. **Armado.** `../cap1-piloto/maqueta/componer.py --maqueta maqueta/maqueta.json` recorta cada
   imagen a su marco y pone globos, cartelas y onomatopeyas. Las caras a no tapar se midieron
   sobre cada imagen escogida (`maqueta/taller/cuadricula.py`). La revisión automática
   comprueba el texto contra el guion, los globos montados, las caras tapadas y el orden de
   lectura.

Lo aprendido en el camino —qué falla, por qué y cómo se arregló— está en la bitácora del
frente: `bitacora/2026-10-05_1816_manga-arte-real-con-animagine.md`, en la raíz del
repositorio.

## Cómo se rehace

- **Volver a armar las páginas** después de cambiar un globo o una imagen:
  - Desde `maqueta/taller/`, `python armar_maqueta_cap2.py --sobrescribir` escribe
    `maqueta.json` (marcos, globos y caras a no tapar están en ese programa).
  - Después se arma con `python ../cap1-piloto/maqueta/componer.py --maqueta <ruta completa de
    maqueta/maqueta.json>`. Las páginas salen en `maqueta/salida/`.
- **Cambiar la imagen de una viñeta:** se cambia la escogida en `decisiones_vinetas.json` (o con
  `generador/decidir.py`). Después, `maqueta/taller/sincronizar_escogidas.py` la pasa a
  `escogidas.json` y se vuelve a armar.
- **La versión viva:** desde `../cap1-piloto/viva/`, `python construir.py --capitulo ../../cap2`.
  Los efectos de este capítulo se cambian en `viva/puesta_en_escena.py`.
- **Volver a dibujar.** Se usa el generador del capítulo 1
  (`../cap1-piloto/generador/generador.py`, con su README).
  - Los `generador/trabajos_cap2_*.json` guardan la indicación exacta, el negativo, las semillas,
    la cara y el mapa de cada viñeta.
  - Sus rutas apuntan a la carpeta temporal de la sesión donde se hicieron, así que hay que
    cambiarlas para usarlos en otra máquina.
  - Con la misma semilla y los mismos ajustes, sale la misma imagen.
- **Velocidad:** sin tarjeta gráfica y sin AMX, de 20 a 25 minutos por versión.

## Para que el autor decida

- **Decisiones de puesta en escena que no están en el guion:** el título sobre la página 1, los
  parlamentos largos partidos en dos globos, quién habla desde fuera del cuadro y cómo se ven
  los Cambiantes, entre otras. Están en `maqueta/maqueta.json` (lista `decisiones`) y en el
  encabezado de `generador/gen_cap2.py`.
- **Lo que no cuadra en el guion**, para que el autor decida cuál se corrige: está en la lista
  `observaciones` de `maqueta/maqueta.json`. Por ejemplo, el capítulo 1 pone a Catalina de pie
  entre los veinte, pero en el capítulo 2 su círculo es el último en encenderse.
- **Pegas que quedaron en las viñetas escogidas** (detalle en `decisiones_vinetas.json`):
  - **p1.1:** una figura sola en el horizonte, con un resplandor, que el guion no tiene. La tapa
    el título del capítulo.
  - **p11.1:** con los cinco guerreros en cuadro la IA no dio ninguna en dos tandas. Se contó
    desde el líder: solo, con las espadas de todos cerrándose sobre él. Los cinco no salen, y
    casi todas las hojas son katanas.
  - **p12.3:** se lee como el grupo, pero nadie se distingue como Alejandro, Juana o Musashi.
  - **p13.1:** a Tobías la bufanda y la sombra le tapan media cara.
  - **p14.1:** los veinte miran el amanecer de espaldas, así que la luz no les da en la cara
    como dice el guion. Además se ven unos siete.
  - **p7.1:** las caras iguales de alrededor van borrosas a propósito. Si van nítidas, la IA les
    pone la cara de Catalina.
- **Retoques que no cambian el dibujo:**
  - p1.1 y p1.3 van oscurecidas a noche;
  - a p9.1 se le tapó una luna.
  Las originales siguen en el taller, con los mismos nombres terminados en `_gris`.
- **Peso.** Esta carpeta pesa unos 32 MB sin contar `viva/capitulo2-vivo.html`, que no se
  guarda: se arma con `construir.py`. En el repositorio suma unos 21 MB, porque las viñetas de
  `viva/` son copias idénticas de las de `vinetas/` y git guarda una sola vez cada archivo
  repetido.
