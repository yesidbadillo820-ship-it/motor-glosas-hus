### D.A.N.Y de Navidad con los dos brazos, blanco y más grande (02-12)

**Lo que se vio.** Con el muñeco 3D ya en el PC de cartera, Yesid escribió: «no me
convence como podriamos mejorarlo ese robot?» y «es que solo salio con un solo brazo».
Se revisó y eran cuatro cosas:

- **Le faltaba un brazo.** En la imagen que Yesid pasó a 3D, la rama izquierda pasa por
  encima del menú del visor («Rotar 360°», «Malla») y es café oscura sobre fondo gris
  oscuro. TRELLIS, al quitar el fondo, la borró casi toda.
- **La nieve se veía gris.** El archivo 3D no dice qué tan metálico es el muñeco, y en ese
  caso el formato lo toma como de metal. El metal se ve oscuro: la nieve salía en 156 de
  255, cuando en su imagen va de 191 a 202.
- **Se veía borroso.** En una pantalla normal, como la del PC de cartera, se dibujaba con
  un punto por pixel.
- **Se veía pequeño.** Sobre la caja de «Analizar» medía 80 puntos, lo mismo que el plano.

Se le mostró la propuesta en una foto, con el de hoy al lado, y Yesid dijo: «me gusta la
propuesta».

**Lo que cambió.**

- **Los dos brazos.** Se le copió en espejo la rama derecha al lado izquierdo, un poco
  metida en el cuerpo para que no se vea el corte. Ojo: es la copia de la otra rama, no la
  de su imagen.
- **La nieve blanca.** El material quedó mate: la nieve sale en 200 de 255, como en su
  imagen.
- **Nítido.** Se dibuja con el doble de puntos, aunque la pantalla sea normal.
- **Más grande en «Analizar».** Sobre la caja mide 130 puntos (antes 80). En la barra de
  arriba sigue del tamaño del plano (31 × 40).
- D.A.N.Y sigue buscando su sitio solo: encima de la caja si cabe; si no, al lado; y si
  tampoco, la caja baja lo justo. Ahora lo calcula con lo que mide él: 80 el plano, 130 el
  muñeco.

**Cómo se comprobó.** En el motor de prueba completo, con el disfraz de Navidad:

- en «Analizar», el muñeco queda encima de la caja, entero, sin tapar el saludo ni la franja;
- con una glosa abierta también queda entero;
- al tocarlo, saluda con su globo;
- en la barra mide 31 × 40.

Fuera de Navidad, o en un equipo sin tarjeta de video, se sigue viendo el D.A.N.Y plano,
del mismo tamaño y en el mismo sitio de siempre.

Yesid fusionó el PR #1390 el mismo 02-12 (3:16 p. m.). El autodespliegue lo lleva al PC de
cartera.

#### PENDIENTE

- Que Yesid lo vea en el PC de cartera cuando el autodespliegue baje el cambio.
- *Lo propuso Claude (falta que lo confirme):* para tener el brazo exacto de su imagen, y no
  la copia, repetir TRELLIS con la imagen limpia, sin el menú del visor y con fondo claro.
  Si manda el archivo nuevo, se cambia con los pasos de `static/dany/LEEME.md`.

#### LO QUE SIGUE

- Nada más de este frente, salvo lo que diga Yesid al verlo.

#### CHANGELOG

- `static/dany/dany-navidad-dos-ramas-20261202.glb` (nuevo, 502.676 bytes, huella
  `6306dc91…8f64`): el muñeco de Yesid con la rama copiada (574 vértices y 685 triángulos
  más). Se borró `dany-navidad-20261202.glb`, el de un solo brazo.
- `tools/preparar_modelo_dany.py`: `--espejar-rama` (`espejar_rama()`, en Python puro, sin
  librerías). Toma los triángulos de la rama derecha (x mayor que 0,155 y alto entre −0,04 y
  0,28, medidas de ese archivo), los copia en espejo respecto del centro del cuerpo, con el
  orden de los vértices invertido, y los mete 0,02 en el cuerpo.
- `static/dany3d.js`: el modelo nuevo; material mate (`metalness: 0`, `roughness: 0.9`);
  se dibuja siempre al doble de puntos (`dpr = 2`); `VISTA_ANCHO` 3,2 (con los dos brazos
  mide 3,07 de ancho); `LADO_EN_LA_CAJA` 130, que pone `--gl-lado` en la caja.
- `static/glosin.js`: `--gl-lado` (80 si nadie lo cambia) manda la posición de la caja, la de
  «al lado» y la del globo; `acomodar()` saca el sitio que necesita de `--gl-lado`
  (`ladoEnLaCaja()`); el observador de tamaño también mira el botón. Con 80 todo queda como
  antes.
- `static/dany/LEEME.md`: de dónde salió el brazo, la huella nueva y los pasos si llega otro
  muñeco.
- `tests/test_frontend/test_dany_en_3d.py`: la huella y los conteos nuevos, y pruebas de que
  tiene los dos brazos, de que la nieve es mate y nítida, de que el plano se acomoda con lo
  que mide el muñeco, de la herramienta de espejo (con un modelo armado a propósito), de que
  la nieve se ve blanca en el navegador (mediana de 185 o más) y de que, sin sitio encima,
  la caja baja o D.A.N.Y se sienta al lado y queda entero.
- `tests/test_frontend/test_glosin_el_robotcito.py`: la regla de «al lado» con `--gl-lado`.
