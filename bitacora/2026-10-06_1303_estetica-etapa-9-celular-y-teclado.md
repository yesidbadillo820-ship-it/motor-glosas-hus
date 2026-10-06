### Estética, etapa 9: el motor en el celular y con el teclado (06-10)

Es la etapa 9 del plan de estética, aprobado completo por Yesid el 06-10.

**Lo que había.** Se midió en la pantalla de prueba, con un celular de 390 px
de ancho:
- **El formulario y el resultado quedaban lado a lado.** El formulario medía 279
  px y el resultado 110 px: el dictamen no se podía leer.
- **La barra de arriba se salía por la derecha** hasta los 812 px, y esos
  botones quedaban cortados, sin forma de llegar a ellos.
- **13 controles medían menos de 32 px de alto**, chicos para el dedo. Entre
  ellos, «Etapa» y «Tono», de 20 px.
- **«Etapa» y «Tono» no respondían al teclado.** Eran recuadros que solo
  respondían al clic: el tabulador no llegaba y el lector de pantalla no sabía
  cuál estaba elegido.
- **108 de las 126 etiquetas no estaban enlazadas a su campo.** Tocar la
  etiqueta no llevaba al campo, y el lector de pantalla no las asociaba.

**Cómo queda:**
- **En el celular (hasta 760 px), el formulario va arriba y el resultado
  debajo, a lo ancho.**
  - Los botones del formulario y del resultado miden 40 px, el tamaño de un
    dedo.
  - La barra de arriba esconde lo que no hace falta en el celular: el indicador
    de estado, la pista de Ctrl K, el nombre del usuario y el anillo de
    progreso. Lo demás se corre de lado con el dedo.
- **«Etapa» y «Tono» son botones de verdad.**
  - Se llega con el tabulador, se eligen con Enter y el lector de pantalla dice
    cuál está elegido.
  - Cada uno va en su fila, con la palabra entera («Ratificación», «Respuesta»,
    «Conciliador»). Antes, a dos columnas, cada botón medía 46 px y se cortaban
    «Neutral», «Ratific.» y «Concil.», también en el computador.
- **94 etiquetas quedaron enlazadas a su campo.** Son todas las que tenían su
  campo justo al lado. Quedan 14 sin enlazar:
  - «Etapa» y «Tono», que ahora nombran a su grupo de botones;
  - rangos con dos campos, como «Vence entre»;
  - cajas con varios campos.

**Dos defectos que salieron en el camino:**
- **Al abrir una glosa guardada, el «Tono» se quedaba sin ninguno marcado.** El
  código que marca la «Etapa» recorría también los botones del «Tono» y les
  quitaba la marca. El valor elegido seguía guardado, pero no se veía cuál era.
- **La «detección automática» solo salía en la primera glosa de la sesión.**
  - Era lo pendiente de la etapa 4. El recuadro vive arriba en la zona del
    resultado, y el primer resultado lo borraba.
  - Ahora el motor lo guarda al cargar la página y lo vuelve a poner cuando hace
    falta.
  - Así sale en cada glosa, y también en la espera mientras se analiza.

**Medido después, en la pantalla de prueba:**
- **A 390 px:**
  - la página no se corre de lado;
  - el formulario y el resultado miden 390 px cada uno, uno debajo del otro;
  - ningún control del formulario mide menos de 40 px.
- **Con el teclado:** del botón «Inicial», el tabulador pasa a «Ratificación» y
  Enter lo elige.
- **Después de analizar una glosa,** al escribir otra, la detección automática
  vuelve a salir.
- **En el computador, «Etapa» y «Tono» siguen con la misma letra.** Ahora caben
  las palabras enteras (96 px cada botón).

**De paso, una cuenta de la etapa 8:** fueron 67 avisos de la página, no 66.
Uno, «No se guardaron las firmas», llegó con el #886 mientras corría la
revisión.

#### PENDIENTE

- **Ver con Yesid el motor en un celular de verdad.** La prueba usa un navegador
  con la medida de un celular, pero no es un teléfono real.
- **Las otras pantallas** (Mis glosas, Vencimientos, la mesa de conciliación) no
  se revisaron a 390 px. Esta etapa fue la de «Analizar», que es la del trabajo
  diario.

#### LO QUE SIGUE

- La segunda parte de la etapa 8: las tarjetas, los avisos y los botones con
  los colores del sistema de diseño, pieza por pieza.
- Dos preguntas que siguen abiertas para Yesid:
  - ¿se esconde «Marcar factura como RESPONDIDA» mientras haya conceptos «no
    listos»?
  - ¿se oscurece un poco el naranja del motor?

#### CHANGELOG

- `static/index.html`:
  - 94 etiquetas con `for` (solo las que tienen su campo con `id` justo
    después);
  - «Etapa» y «Tono»:
    - pasan a `<button type="button">` con `aria-pressed`, en un grupo
      (`role="group"`, `aria-labelledby`);
    - cada uno en su fila (`.pa-row-etapa`), con las palabras enteras;
    - `_marcarElegido` (nueva) marca el elegido;
  - al abrir una glosa, solo se tocan los botones de la «Etapa»;
  - `_paPreviewPanel` (nueva) guarda y repone el recuadro de la detección
    automática; la usan `paPreviewLive` y la tarjeta de soportes sugeridos;
  - `@media (max-width:760px)`: el formulario arriba y el resultado debajo,
    controles de 40 px, y la barra de arriba sin desbordarse;
  - el foco visible de los botones de «Etapa» y «Tono».
- `tests/test_frontend/navegador/pantalla.js`:
  - `medirCelular`: 390 px y el teclado;
  - `medirDeteccionDespues`: la detección automática después de un resultado.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`: lo de
  arriba en el navegador, y en el código cinco comprobaciones que fallan con la
  página de antes.
