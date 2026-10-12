# Capítulo 3 «El Rey que No Pidió Corona» — con arte de verdad (en curso)

**Qué es.** El capítulo 3 de *La Guerra del Dios Creador*, armado como un manga impreso de 14
páginas y 39 viñetas, igual que el capítulo 2 (`../cap2/`). Las viñetas se dibujan con IA
(Animagine XL 4.0, en tinta, blanco y negro), en la máquina de la sesión de Claude y sin tarjeta
gráfica. De cada viñeta se escoge la mejor entre varias versiones. Cada página lleva sus globos
con el texto exacto del guion.

Es un capítulo de conversación: los quince que faltaban de los veinte se presentan alrededor de
la fogata, y el grupo empieza a partirse en cuatro. No tiene onomatopeyas, porque ni el guion ni
la dirección las piden.

## Estado (12-10-2026)

- **Viñetas: 32 de 39 escogidas.** La razón de cada una está en `decisiones_vinetas.json`.
  - Las 7 que faltan se están dibujando: Catalina aparte (13.1) y la tanda b (2.2, 5.2, 6.2,
    10.2, 10.3 y 13.2). La tanda b reusa como referencia la cara de la presentación de cada
    personaje (Gengis, Espartaco, Vlad, Ricardo y Simo), según `generador/refs_cap3.json`.
  - Las viñetas escogidas y las páginas se guardan aquí al cerrar el capítulo, como en el
    capítulo 2. Mientras tanto viven en el taller de la sesión.
- **Maqueta de las 14 páginas: armada** (`maqueta/maqueta.json`).
  - Los textos van letra por letra del guion. El armador se detiene si un texto partido en dos
    globos no suma el original.
  - Las caras a no tapar están medidas sobre cada imagen escogida.
  - La revisión automática de `componer.py` da 0 avisos en las 33 viñetas con imagen. Solo quedan
    los avisos de las viñetas que todavía no tienen dibujo.
- **Falta:**
  - escoger las 7 viñetas que quedan y acomodar sus globos;
  - componer las páginas, la versión viva y sus pruebas;
  - que el autor lo revise.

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
- `maqueta/`:
  - `maqueta.json` es la fuente de verdad de la maquetación;
  - `escogidas.json` dice qué imagen va en cada viñeta;
  - `taller/armar_maqueta_cap3.py` escribe `maqueta.json`. Corre desde aquí o desde el taller:
    `python3 taller/armar_maqueta_cap3.py --sobrescribir`.

Los programas del generador apuntan a las carpetas del taller de la sesión: están aquí para que se
vea cómo se hizo cada viñeta, igual que en el capítulo 2.
