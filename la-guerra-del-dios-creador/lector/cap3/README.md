# Capítulo 3 «El Rey que No Pidió Corona» — con arte de verdad (en curso)

**Qué es.** El capítulo 3 de *La Guerra del Dios Creador*, armado como un manga impreso de 14
páginas y 39 viñetas, igual que el capítulo 2 (`../cap2/`). Las viñetas se dibujan con IA
(Animagine XL 4.0, en tinta, blanco y negro), en la máquina de la sesión de Claude y sin tarjeta
gráfica. De cada viñeta se escoge la mejor entre varias versiones. Cada página lleva sus globos
con el texto exacto del guion.

Es un capítulo de conversación: los quince que faltaban de los veinte se presentan alrededor de
la fogata, y el grupo empieza a partirse en cuatro. No tiene onomatopeyas, porque ni el guion ni
la dirección las piden.

## Estado (12-10-2026, 11:45)

**Para verlo:** abra `paginas/hoja_miniaturas.webp`, con las 14 en miniatura, o cada
`paginas/pagina_NN.webp`. Se leen de izquierda a derecha, como un libro occidental. La versión viva
(las mismas páginas con movimiento y el viento de fondo, sin voces) está en `viva/`: `viva/index.html`
necesita un servidor (dentro de `viva/`, `python3 -m http.server`). El archivo de un solo clic,
`viva/capitulo3-vivo.html`, no se guarda en el repositorio porque pesa 14 MB; se arma con
`python construir.py --capitulo ../../cap3`, desde `../cap1-piloto/viva/`.

- **Las 39 viñetas tienen imagen y las 14 páginas están armadas.** La revisión automática de
  `componer.py` da **0 avisos**: texto contra el guion, globos montados, caras tapadas, zona segura
  y orden de lectura. Las caras a no tapar están medidas sobre cada imagen, ninguna estimada.
- **Tres van de respaldo** mientras se dibuja su reintento (unas 3 horas en total); si el reintento
  sale mejor, lo reemplaza:
  - **Gengis encogiéndose de hombros (2.2):** las tres versiones salieron como varias viñetas
    pegadas dentro de una; va la mejor, recortada, pero sin el gesto. El reintento: él solo, con
    las palmas arriba.
  - **Vlad (10.2):** ninguna tiene el bigote caído de su presentación ni la sonrisa del guion. El
    reintento les da más peso.
  - **Catalina aparte (13.1):** salió con un dibujo más plano y el sombrero en punta. El reintento
    va sin la cara de referencia, para que salga con el estilo de las demás.
- **De las 39, 11 salieron de un reintento** porque la primera tanda no servía (4.1, 6.1, 7.1,
  7.3, 8.1, 10.1, 11.2, 11.3, 12.2, 13.1 y 14.1; se cuentan en `decisiones_vinetas.json`, las que
  tienen la escogida con «r»). Leónidas (4.1) y la mano de Espartaco (12.2) necesitaron un segundo
  reintento.
- **La versión viva**, armada con el mismo lector de los capítulos 1 y 2. Los efectos propios de
  este capítulo, en `viva/puesta_en_escena.py`, son pocos y lentos porque es un capítulo de
  conversación:
  - la fogata que respira y su humo (1.1) y el fuego chico de los tres que miran (6.1);
  - el sol bajo que respira (8.3 y 14.1);
  - arena baja que corre por el suelo (3.1, 12.1, 13.1 y 14.1).
  De fondo suena el viento de los capítulos 1 y 2. No hay onomatopeyas.
- **Falta:** las pruebas de la versión viva en el navegador (se corren cuando el generador termine:
  juntos no caben en la memoria de la máquina) y que el autor lo revise.

## Pegas para que el autor decida

Cada una está anotada en su viñeta, en `decisiones_vinetas.json`.

- **Aníbal (8.1):** el guion le da una cicatriz en medio rostro y la ficha lo hace tuerto; van
  las dos. Salió de piel clara y su ficha lo hace de piel oscura.
- **Artemisia (4.3):** lleva el arco del guion, que su ficha no tiene; se lee más como un bastón.
- **Sargón (4.2):** va mesopotámico, según su ficha, aunque el guion dice «asiático».
- **Simo (7.1):** se le dejó la escarcha de su ficha, aunque esté en el desierto. Además, el cielo
  salió como una explosión de tinta y el horizonte parece mar.
- **Yi Sun-sin (7.2):** los rasgos se leen más europeos que coreanos.
- **Leónidas (4.1):** después de tres tandas, no lleva coraza ni capa roja, sino el pecho
  descubierto con una hombrera. La IA no conoce el «casco corintio» (le ponía cuernos) y
  «espartano» lo volvía un soldado de videojuego.
- **Espartaco (5.2 y 6.2):** en la 5.2 el pelo le tapa un ojo; en la 6.2 lleva en la muñeca una
  banda de metal ancha, que se lee como la manica de gladiador de su ficha (no tiene cadena).
- **Ricardo (10.1 y 10.3):** en las dos va sin la capa roja ni la sobreveste blanca entera (un
  jubón oscuro con la cruz).
- **Simo (13.2):** se ve más alto y más apuesto que el «hombre pequeño, de rasgos comunes» de su
  ficha, y sin la escarcha.
- **La vista final (14.1):** se ven unas diez figuras, no veinte, y el mapa no se ve. Del centro
  salen grietas hacia los cuatro grupos.

## Retoques hechos encima del dibujo

La imagen original queda en el taller (`..._gris.png`); la retocada es `..._retoque.png`. Cada
retoque está anotado en `decisiones_vinetas.json` («acabado» y «retoque»), con el comando exacto.

- **3.1:** el diagrama que Nerea traza en la arena (`generador/acabado/diagrama_arena.py`). La IA
  no sabe dibujar esquemas.
- **9.1 y 12.2:** se quitó el marco que la IA dibujó dentro de la imagen
  (`generador/acabado/quitar_recuadro.py`).
- **11.3:** montañas, río, caminos y poblados en tinta sobre la tela, para que se lea como mapa
  (`generador/acabado/simbolos_mapa.py`).

## Qué hay en esta carpeta

- `vinetas_cap3.json`: las 39 viñetas, con la indicación para la IA, la resolución y lo que
  muestra cada una.
- `decisiones_vinetas.json`: por viñeta, qué versiones se vieron, cuál se escogió y por qué.
  Las escogió Claude con la delegación del autor (06-10-2026: «confío en ti y que escogerás las
  mejores»). El autor puede cambiar cualquiera.
- `generador/`:
  - `gen_cap3.py` escribe `vinetas_cap3.json` y las tandas a y b;
  - `reintentos_cap3.py` escribe la tanda c, con los reintentos;
  - `decidir.py` anota cada escogencia;
  - `refs_cap3.json` dice qué cara de presentación usa cada personaje que se repite;
  - `mapas/` tiene los mapas de composición (ControlNet): `prim.py` es el módulo común, cada
    `mapa_*.py` arma uno y el webp es el resultado;
  - `acabado/` tiene los tres retoques.
- `vinetas/`: la versión escogida de cada viñeta (webp, en gris; la retocada donde hubo retoque).
- `paginas/`: las 14 páginas armadas y la hoja de miniaturas.
- `viva/`: la versión viva (la arma `../cap1-piloto/viva/construir.py --capitulo ../../cap3`);
  `puesta_en_escena.py` y `sonidos/` son lo propio de este capítulo.
- `maqueta/`:
  - `maqueta.json` es la fuente de verdad de la maquetación;
  - `escogidas.json` dice qué imagen va en cada viñeta;
  - `taller/armar_maqueta_cap3.py` escribe `maqueta.json`. Corre desde aquí o desde el taller:
    `python3 taller/armar_maqueta_cap3.py --sobrescribir`.

Los programas del generador apuntan a las carpetas del taller de la sesión: están aquí para que se
vea cómo se hizo cada viñeta, igual que en el capítulo 2.

Cómo llegan aquí: `exportar_repo_cap3.py`, en el taller, copia las viñetas escogidas (a webp),
las páginas, la maqueta, los programas y la puesta en escena. Las rutas de `maqueta/escogidas.json`
apuntan a `../vinetas/`; la imagen original del taller de cada una queda anotada en `_origen`.
