### D.A.N.Y de Navidad: los botones torcidos, ahora 3 en línea (02-12)

**Lo que se vio.** Yesid mandó un recorte del muñeco: «los botones salieron torcidos». En la
imagen que él escogió, el muñeco tiene 3 botones en línea, en el centro del pecho. El 3D tenía
4, en zigzag: uno arriba, dos lado a lado y uno abajo.

**De dónde venía.** Del 3D que Yesid sacó con TRELLIS: el archivo que mandó ya traía los 4
botones así. Se comprobó dibujando el muñeco de un solo brazo y el de dos: los dos tienen los
mismos 4. No lo causó la copia del brazo. Además:

- los botones tienen relieve, como carboncitos: pintura negra sobre un bulto de la malla;
- la foto del color del muñeco está partida en cientos de pedacitos, y cada botón cae en
  varios.

Por eso no bastaba con pintar encima: en las primeras pruebas quedaban marcas oscuras en los
bordes de los pedacitos y el bulto del botón borrado se veía como un circulito.

**El arreglo** (`tools/preparar_modelo_dany.py --enderezar-botones`):

- al cuarto botón (el de la derecha) y al de abajo se les aplanó el bulto y se les borró la
  pintura con la nieve de alrededor, con su misma luz; también en los bordes de los
  pedacitos, para que no se cuele el negro al achicar la foto;
- el de abajo volvió a la línea del de arriba y el del medio, a la misma distancia, con el
  bulto y la pintura del botón del medio copiados (sin el brillo de alrededor, que en el
  bulto nuevo se veía como un anillo blanco);
- el de arriba y el del medio quedaron como venían.

Al tamaño de «Analizar» (130 puntos) se ven los 3 botones en línea y no se nota ninguna marca.
Dentro del muñeco hay dos manchas grises que no se ven: TRELLIS las dejó hasta 1,5 cm detrás de
la superficie. No son botones y no se tocaron.

**Cómo se comprobó.**

- La herramienta cuenta los botones que se ven de frente:
  - en el archivo de Yesid, 4;
  - en el muñeco que tenía el motor, 4;
  - en el nuevo, 3, con medio milímetro de diferencia a lo ancho y a la misma distancia uno
    del otro (5,2 y 5,6 mm en las medidas del modelo).
- Con el archivo de Yesid, la herramienta da siempre el mismo muñeco, igual byte a byte.
- Se dibujó en grande (600 puntos) y al tamaño de «Analizar», antes y después.

Yesid fusionó el PR #1393 el mismo 02-12 (4:36 p. m.). El autodespliegue lo lleva al PC de
cartera.

#### PENDIENTE

- Que Yesid lo vea en el PC de cartera cuando el autodespliegue baje el cambio.

#### LO QUE SIGUE

- Nada más de este frente.

#### CHANGELOG

- `tools/preparar_modelo_dany.py`:
  - `--enderezar-botones` (`enderezar_botones()`), en Python puro, sobre la foto en su tamaño
    original (antes de achicarla). Usa las medidas del modelo del 02-12: `BOTON_ARRIBA`,
    `BOTON_MEDIO`, `BOTON_ABAJO`, `BOTON_DE_MAS`, `CENTRO_BOLA` y `RADIO_BOLA`. Si no encuentra
    esos 4 botones, no toca nada y lo dice;
  - `botones()`: los centros de los grupos de puntos casi negros que sobresalen de la bola
    del medio y se ven de frente (`_delante()`: lo más adelante del muñeco, en una rejilla de
    0,002);
  - las cuentas se hacen con los puntos medidos desde el centro de cada botón: con las
    medidas crudas, de centésimas, el relleno salía negro;
  - `_leer()` sale de `espejar_rama()` para que lo usen las dos.
- `static/dany/dany-navidad-botones-en-linea-20261202.glb` (nuevo, 502.948 bytes, huella
  `68c907f8…549f`), hecho con `--espejar-rama --enderezar-botones`. Se borró
  `dany-navidad-dos-ramas-20261202.glb`. Con el nombre nuevo, ningún navegador se queda con
  el viejo.
- `static/dany3d.js`: `MODELO` con el nombre nuevo, y una línea en el comentario de arriba.
- `static/dany/LEEME.md`: los botones, la huella nueva y los dos archivos borrados.
- `tests/test_frontend/test_dany_en_3d.py`:
  - la huella y el nombre nuevos;
  - `test_los_botones_van_en_linea`: 3 botones, a lo ancho con menos de 0,006 de diferencia
    y espaciados parejo;
  - `test_la_herramienta_no_toca_un_muneco_que_no_tenga_los_4_botones_torcidos`.
- `docs/DECISIONES_DEL_AUDITOR.md`: en PN-97, «los botones salieron torcidos» y lo que se hizo.
