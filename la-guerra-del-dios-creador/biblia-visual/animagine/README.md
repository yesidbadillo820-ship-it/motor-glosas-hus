# Arte con Animagine XL 4.0 — indicaciones listas para copiar

Esta carpeta guarda las **indicaciones de dibujo** (prompts) para generar gratis
el arte de *La Guerra del Dios Creador* con el modelo de imagen **Animagine XL
4.0**, más la página de trabajo («Taller de viñetas») que las presenta con
botones de copiar.

Nació el 05-10-2026, cuando el autor decidió dejar el arte dibujado por código
del lector y pasar a ilustraciones de manga de verdad generadas con IA.

## Qué hay

| Archivo | Qué es |
|---|---|
| `personajes.json` | Los 56 personajes: 20 comandantes, 3 secundarios, 20 generales divinos, los Doce Hermanos (uno por uno) y Apeiron. Cada uno trae indicación de retrato y de cuerpo entero, negativo propio, resolución, semilla y notas. Arriba van los sufijos comunes (tinta en blanco y negro, o a color), el negativo común y, en `ajustes`, las reglas del modelo y lo aprendido en las pruebas. |
| `vinetas-clave.json` | Las 130 viñetas más importantes del manga: las 19 aperturas de capítulo, las 24 páginas completas (*splash*), los 55 golpes de intensidad máxima y la primera aparición de cada personaje. Cada una trae la indicación completa, el negativo, la resolución, la semilla, qué debe verse y qué revisar antes de aceptarla. |
| `taller/plantilla.html` y `taller/build.js` | La página de trabajo. `node la-guerra-del-dios-creador/biblia-visual/animagine/taller/build.js` arma `taller/taller-vinetas.html` con los dos JSON. |
| `taller/taller-vinetas.html` | La página ya armada. Abierta como archivo funciona sin internet para copiar indicaciones. Publicada en claude.ai además guarda el avance y las imágenes subidas en la cuenta del autor. |
| `referencias/` | Las caras que el autor aprobó, una por personaje, en gris. Se usan como cara de referencia (IP-Adapter) en todas las viñetas de ese personaje. Cada una está anotada en `personajes.json`, en el campo `referencia_aprobada`: qué semilla fue, cómo se hizo y qué recorte de la cara se usa. Alejandro, Juana y Musashi usan las ilustraciones del autor (`../../lector/assets/art/`). |

## Dónde se genera, gratis

- **En internet, sin instalar nada:** el Space público
  <https://huggingface.co/spaces/Asahina2K/animagine-xl-4.0> (el oficial que
  enlaza la ficha del modelo). Usa la tarjeta gráfica gratuita de Hugging
  Face con un cupo diario; con una cuenta gratuita el cupo es mayor.
- **En un PC con tarjeta NVIDIA de 8 GB o más:** el mismo modelo
  (`cagliostrolab/animagine-xl-4.0`) en ComfyUI o Forge, con los mismos
  ajustes (Euler a, 28 pasos, CFG 5). Ver `../00-guia-comfyui.md`.
- **Licencia del modelo:** CreativeML Open RAIL++-M (leída en su ficha el
  05-10-2026).

Los pasos casilla por casilla están arriba en la página del taller.

## Cómo se hicieron y cómo se comprobaron

- Las indicaciones salen de la biblia visual (`../01-comandantes-humanos.md`,
  `../02-generales-divinos.md`), del guion (`../../capitulos/`) y de la
  dirección visual de cada viñeta (`../../lector/datos/direccion.json`).
- Las escribieron agentes en paralelo, y otro agente revisó cada una contra el
  guion y la ficha del personaje.
- **Probadas con imagen real:** Alejandro (retrato, en el Space y en local),
  Juana (retrato, en el Space; además el autor la generó él mismo dos veces),
  Takeko y Catalina (con un último ajuste sin probar) y Zeus (cuerpo entero, en
  local). **Sin imagen de comprobación:** el resto. Antes de producir con un
  personaje nuevo, conviene hacer primero un retrato suyo.

## Lecciones de las pruebas reales (no repetir)

1. **No se nombra a ningún personaje** («joan of arc», «ishtar»…): el modelo
   aprendió esos nombres de videojuegos y animes y arrastra esos diseños.
2. **El género y la edad se blindan:** con la indicación vieja de la biblia,
   Alejandro salió una muchacha de anime. Los hombres llevan `1boy, male
   focus`, edad explícita y rasgos masculinos, y en el negativo, lo femenino.
3. **El negativo va siempre completo:** sin él, la IA sexualizó a Juana y le
   puso lazos de anime. Con él salió cubierta, pero con cara de niña, y por eso
   el negativo común lleva `child, aged down`.
4. **La versión en tinta se pasa a escala de grises** al final: con colores en
   la ficha, el modelo deja color aunque se le pida monocromo.
5. **Los dioses de piel o ropa blanca** pueden salir negros con la luz
   dramática. A Zeus se le arregló con `(white skin:1.2), colored skin` y ropa
   blanca explícita.
6. **El modelo entiende etiquetas, no frases.** La escala exacta entre
   personajes y los objetos raros se arreglan en la viñeta o con retoque.
7. **Con las entidades abstractas** (los Doce Hermanos), «standing» y
   «silhouette» hacen que la IA dibuje una persona. Aun sin ellas, las formas
   muy geométricas (anillos, sólidos apilados) necesitan un esquema de
   composición: con solo texto salen como paisaje o como remolino.

## Decisiones del autor (05-10-2026)

- **Catalina de Erauso va como mujer** (`1girl`), con su ropa de soldado.
- **A Khalid ibn al-Walid se le ve la cara.**
- **Los Doce Hermanos se inventan todos**, cada uno con su diseño propio.
  Hecho el 05-10: la regla de familia y las 12 fichas están en
  `../02-generales-divinos.md`, y sus indicaciones en `personajes.json`
  (grupo `hermanos`). Probados con imagen: Kenoma (funciona), Morphos y
  Kyklos (todavía no salen bien solo con texto: necesitan un esquema de
  composición).

## Decisiones del autor (06-10-2026)

- **La cara de Nerea es la de la semilla 4103** (`referencias/nerea_s4103.webp`),
  escogida entre cuatro retratos: mira de frente, con el libro en la mano y
  los ojos filosos.
- **La cara de Tobías es la de la semilla 4204** (`referencias/tobias_s4204.webp`),
  escogida entre cuatro: asustado pero firme, con los dos ojos a la vista.
- **La cara de Boudica es la de la semilla 1404** (`referencias/boudica_s1404.webp`).
  La escogió Claude, porque el autor le delegó la escogencia («confío en
  ti»). Es la que más se ajusta a la ficha: cicatriz, pecas, torque y edad
  madura. El autor puede cambiarla.
- **La cara de Catalina es la de la semilla 2810** (`referencias/catalina_s2810.webp`),
  escogida por Claude el 07-10-2026 para el capítulo 2, con la misma
  delegación. Hubo dos rondas de retratos: en la primera la cicatriz salía en
  la mejilla y casi todas parecían un muchacho. En la segunda se reforzó que es
  una mujer adulta, como decidió el autor. La 2810 se lee como mujer, con el
  pelo corto y la cicatriz justo sobre la ceja. Va sin sombrero para que la cara
  quede despejada; el sombrero se pide en cada viñeta. El autor puede cambiarla.
