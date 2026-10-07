# Capítulo 1 «El ritual prohibido»: versión viva (07-10-2026)

Las 14 páginas del capítulo 1 de *La Guerra del Dios Creador* para leer como un libro, con
movimiento sutil y sonido, **sin voces**. El lenguaje es el de la página viva que aprobó el autor
(`lector/demo/pagina-viva-cap1.html`), aplicado al arte definitivo del piloto
(`lector/cap1-piloto/`).

## Dónde verla

- **Publicada** el 07-10-2026 en claude.ai, para abrirla desde el celular:
  <https://claude.ai/artifact/VKERQeiYecNiuWAszJaauN>. Es privada: solo la abre la cuenta del
  autor, hasta que él la comparta desde el menú «Compartir» de la página.
- **Sin internet:** `python3 construir.py` arma `capitulo1-vivo.html`, un solo archivo de 12,7 MB
  que se abre con doble clic. No se guarda en el repositorio porque se rehace en un segundo.
- **Sin abrir nada:** en `capturas/` hay siete capturas de las pruebas, en webp:
  - `pc_pliego_04`: las páginas 6 y 7 a doble página.
  - `pc_golpe_fwooom` y `pc_golpe_graaaah`: el instante del golpe en las páginas 3 y 7.
  - `pc_oscuro_pag12-13`: las páginas 12 y 13 con el tema oscuro.
  - `movil_pag01` y `movil_pag14`: la primera y la última página en el celular.
  - `movil_lupa_movida`: la lupa en la página 5.

## Cómo se usa

- **En PC:** el libro abierto a doble página. La 1 va sola a la derecha, luego 2-3, 4-5 … 12-13, y
  la 14 va sola a la izquierda. Se pasa con las flechas del teclado, con un clic en la página
  derecha (adelante) o en la izquierda (atrás), o con los botones de la barra. Inicio y Fin llevan
  a la primera y a la última página.
- **En el celular:** una página a la vez, a lo ancho. Se pasa deslizando o tocando: el tercio
  izquierdo va atrás y el resto adelante. Como la página impresa queda pequeña en un teléfono, el
  botón de la lupa la amplía 2,2 veces. Con la página ampliada se mueve arrastrando y se acerca o
  aleja pellizcando con dos dedos.
- **Sonido:** viene apagado, porque el navegador no deja sonar nada antes de que el lector toque
  algo. El botón dice «Sonido: no» o «Sonido: sí». Suenan el viento del desierto y los golpes.
- **Movimiento:** se puede apagar con su botón. Si el sistema pide menos movimiento
  (`prefers-reduced-motion`), arranca apagado. Sin movimiento, la página queda quieta, igual que la
  impresa: no hay respiro, paralaje, partículas, calima ni sacudidas, y todo el texto aparece de
  una vez.
- **Enlace a una página:** `#p7` al final de la dirección abre en la página 7.

Hay dos archivos:

- **`index.html`** es el que se publica como página de claude.ai. Lleva al lado `datos.json`,
  `vinetas/`, `fuentes/` y `luces/`, en total 9,66 MB.
- **`capitulo1-vivo.html`** es una copia de un solo archivo, con todo adentro, para abrir sin
  internet con doble clic. Pesa 12,7 MB, así que no hizo falta bajar la calidad de las imágenes.
  No está en el repositorio: la arma `construir.py` (ver «Cómo se rehace»).

## Qué se mueve y qué suena en cada página

En todas las viñetas, la imagen respira muy despacio: su tamaño sube de 1,2 % a 2,4 % de más en
11 a 16 s. Además, con el ratón se desplaza menos de medio por ciento, y los insertos se mueven al
revés para separarse del fondo. Globos y cartelas entran en orden de lectura, con un fundido de
0,3 s y unos 0,4 s entre uno y otro. El texto nunca espera a un sonido.

| Pág. | Movimiento | Sonido |
|---|---|---|
| 1 | Respira la luz del centro del anillo y sube un hilo de humo. El título entra al final. | Viento |
| 3 | FWOOOM entra con golpe: los veinte círculos se encienden con luz fría y la viñeta tiembla. La luz de los círculos (p3.1 y p3.2) sigue respirando. TUM: el ojo late, con un oscurecimiento de bordes. | Llamarada (FWOOOM), tambor (TUM) |
| 4 | HAH entra suave. | Ninguno: es un jadeo, sería una voz |
| 7 | ¡GRAAAAH! entra con golpe, y la viñeta late y tiembla fuerte. | Golpe sordo (decisión del autor, 07-10) |
| 10 | Cae polvo del libro de Nerea (p10.2) y respiran los veinte círculos (p10.3). | Viento |
| 13 | Calima sobre las dunas (p13.1). VMMMMM la hace temblar más un momento y vibra la viñeta. KACHIK: un destello pasa por la empuñadura (p13.2). | Zumbido (VMMMMM), clic (KACHIK) |
| 14 | Las figuras avanzan: un acercamiento hacia el horizonte de 4 % en 30 s. Hay calima sobre la llanura del fondo y arena que cruza entre las filas. Los tres ZSH entran como pasos. | Pasos en la arena (ZSH ×3) |

**Sincronía.** El golpe sale primero en el motor de sonido, y la imagen espera lo que el navegador
dice que tarda el sonido en salir por el parlante, menos un cuadro de pantalla (lo que tarda el
navegador en pintar). Así la onomatopeya y su sonido coinciden.

**Al volver atrás** la página aparece completa, sin golpes ni sonido. Al ir adelante se repite la
entrada.

## De dónde sale cada dato

| Dato | Fuente |
|---|---|
| Marcos, recorte de cada imagen (foco y zoom), globos (forma, cola, renglones, posición), cartelas, título, folios y onomatopeyas (trazo, posición, giro, estilo, impacto, sonido) | `lector/cap1-piloto/maqueta/maqueta.json`, `escogidas.json` y `sfx_cap1.json`. `construir.py` llama a **las mismas funciones de `componer.py`** que dibujan las páginas planas, así que no recalcula nada por su cuenta. |
| Texto de globos y cartelas | `maqueta.json`, que lo copia letra por letra del guion. Aquí no se escribió ningún texto. |
| Imágenes | `lector/cap1-piloto/vinetas/*.webp`, copiadas tal cual. |
| Fuentes | Kalam y EB Garamond (SIL OFL 1.1), copiadas tal cual de `maqueta/fuentes/`. |
| Luz fría de los círculos | Se saca de las partes más claras de la misma imagen (`luces/*.png`, hechas por `construir.py`). No se pinta nada que no esté en el dibujo. |
| Sonido | `sfx.js`, el motor procedural de la página viva aprobada (Web Audio, sin archivos de audio). |
| Dónde caen el polvo, el humo, la calima y el destello | Lo medí a ojo sobre cada imagen con una cuadrícula. Está en `EFECTOS`, dentro de `construir.py`. |

## Decisiones que tomé (para que el autor las revise)

1. **¡GRAAAAH! suena como un golpe sordo** (familia «golpe» de `sfx.js`). Al principio sonaba
   con la familia «grito», un rugido sintetizado que se parecía a una garganta. El 07-10 el autor
   escogió el golpe sordo. Está en `FAMILIA_SONIDO`, dentro de `construir.py`, y el lector se lo
   pasa al motor como `mapa`.
2. **HAH no suena.** La maqueta no le da sonido, y un jadeo sería una voz.
3. **p10.3:** según el guion, los círculos «empiezan a apagarse uno a uno». El encargo pedía que
   respiren, y respiran. Que se apaguen uno por uno se puede hacer después.
4. **El orden de entrada** sigue el orden de la maqueta. Cada onomatopeya entra justo antes del
   primer texto que queda más abajo que ella. Por eso «Círculo 4.» va antes que ¡GRAAAAH!, y
   «Algo viene.» antes que KACHIK. El título de la página 1 entra al final.
5. **VMMMMM y ZSH** no traen impacto en la maqueta. A VMMMMM le puse vibración y a ZSH un paso.
   ¡GRAAAAH! sacude más fuerte que TUM.
6. **El movimiento corre la imagen un poco respecto de los globos:** hasta un 1,2 % en los bordes de
   la viñeta, y en la página 14 el acercamiento llega a 4 %. Los globos no se mueven. Sin
   movimiento, todo queda exactamente como en la página impresa.
7. **La lupa del celular** no estaba en el encargo. La agregué porque, a 358 px de ancho, la letra
   de los globos mide unos 7 px.

## Cómo se rehace

```
python3 construir.py
```

Solo necesita Pillow y tarda unos segundos. No toca la maqueta ni las viñetas del piloto: solo
escribe dentro de esta carpeta. Armado otra vez desde el repositorio el 07-10, `index.html`,
`datos.json`, las luces y la copia autónoma salieron idénticos, byte por byte, a los publicados. Las fuentes
del lector están en `src/`: `plantilla.html`, `estilo.css`, `lector.js`, `fuentes.css` y
`sfx.min.js`. `_prueba_index.html` es `index.html` dentro del mismo esqueleto que pone la
plataforma; sirve solo para las pruebas y no se publica.

## Pruebas

Se hicieron en Chromium, sin pantalla, con Playwright. Para correrlas hay que levantar antes un
servidor:

```
python3 -m http.server 8765
NODE_PATH=$(npm root -g) node pruebas/<prueba>.js
```

- `pruebas/humo.js pc|movil`: recorre todo el capítulo y junta los errores de consola.
  **Resultado: 0 errores.**
- `pruebas/fidelidad.js` y `pruebas/comparar.py`: capturan cada página viva quieta a 1654 px y la
  comparan con `paginas/pagina_NN.webp`. Mide, pieza por pieza, cuánto se aparta cada globo,
  cartela, onomatopeya y título. **Resultado: ninguna pieza se aparta más de 1 px de 1654.** La
  captura entera queda corrida 2 px por el recorte de la pantalla, y ese corrimiento común se
  descuenta.
- `pruebas/sincronia.js`: activa el sonido con un clic real y mide cada golpe con un analizador
  conectado a la salida del motor. **Resultado:** la imagen se agrega en el mismo cuadro en que el
  motor empieza a sonar (diferencia de 0 a 1 ms), y el sonido sale por el parlante entre 10 y
  19 ms después, que es más o menos lo que tarda el navegador en pintar ese cuadro.
- `pruebas/movil.js [url] [nombre]`: simula un celular de 390×844 con pantalla táctil.
  **Resultado:**
  - Pasa las 14 páginas tocando y deslizando, también hacia atrás.
  - Da 60 cuadros por segundo en las páginas 3, 10, 13 y 14, también con el procesador frenado 4
    veces, y la vida se dibuja a 30 cuadros por segundo.
  - La lupa amplía y vuelve a la página entera.
  - No hay desborde horizontal.
  - Con movimiento reducido: el texto queda a la vista de una vez (11 de 11 en la pág. 7), sin
    escala, sin desplazamiento y sin animaciones.

  Se corrió sobre `index.html` y sobre la copia autónoma abierta desde el disco.
- `pruebas/lupa_tema.js`: la lupa con arrastre y el tema oscuro en PC.

**Lo que no se pudo probar:**

- un teléfono real, Safari y Firefox;
- la salida de audio real: Chromium sin pantalla usa un parlante simulado, que informa 42 ms de
  retraso;
- la página ya publicada en claude.ai, abierta en un navegador. Lo que sí se comprobó: que
  están los 45 archivos publicados (`index.html`, `datos.json`, las 35 viñetas, las 4 fuentes y
  las 4 luces), cada uno con su tamaño exacto.

Que la letra se vea pintada un cuadro después del instante en que se agrega es una estimación:
no se midió.
