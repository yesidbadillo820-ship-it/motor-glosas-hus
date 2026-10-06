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
- **101 etiquetas quedaron enlazadas a su campo.**
  - 94 tenían su campo justo al lado.
  - 7 tenían su único campo unas líneas más abajo, después de una ayuda o de
    una barra de botones. Entre ellas, la del campo principal: «Texto de la
    glosa».
  - Quedan 7 sin enlazar, y todas son el título de un grupo de campos:
    - «Etapa» y «Tono», que ahora nombran a su grupo de botones;
    - «Días para vencer» y «Vence entre», rangos de dos campos;
    - «Material de osteosíntesis», un buscador con dos campos;
    - «Tipo», las cinco opciones de la ventana de sugerencias;
    - «Anexos integrales del contrato», una lista que se llena sola.
  - Cuentas medidas en la pantalla de prueba, con el gestor adentro: 126
    etiquetas; antes 108 sueltas, ahora 7.
  - El plan decía «130 de las 153». Esa cuenta se hizo en el código de esa
    mañana, e incluía las etiquetas que la página arma después con JavaScript.
    Desde entonces, otros cambios del día quitaron 16. Hoy el código tiene 137:
    126 fijas, que son las que se ven al entrar, y 11 que arma JavaScript.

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

**El «tú» que se había quedado (lo que la etapa 2 no alcanzó a ver).**
- En 49 lugares la pantalla todavía tuteaba al auditor. Por ejemplo:
  - «Abre una glosa primero» (en cinco avisos distintos);
  - «Escribe al menos unas palabras» y «Marca al menos una glosa con el
    checkbox»;
  - en la ventana de sugerencias, «Reporta un fallo…» y «Cuéntanos los
    pasos…»;
  - «Tú» en la barra de «Mi desempeño».
- La prueba de la etapa 2 solo reconocía el «vos» («Pegá», «cerrás»), no el
  «tú». Ahora reconoce los dos.
- Ahora dicen «Abra», «Escriba», «Marque… en su casilla», «Cuéntenos» y
  «Usted».
- De paso salieron cuatro palabras en inglés o de programador: «click»,
  «checkbox», «Modo Focus» y «persistir».
- Se dejaron como estaban los ejemplos de lo que el auditor le escribe a la IA
  para refinar un dictamen («acorta la conclusión»). Son palabras del auditor,
  no de la pantalla.
- En las opciones avanzadas del formulario, que arrancan cerradas, «Lectura PDF
  avanzada» decía: «manda los PDFs binarios directos a Claude (~3-5x tokens,
  pero lee tablas/escaneos/fonts raros)».
  - Ahora dice: «le manda a la IA los PDF completos, no solo el texto. Lee
    mejor las tablas, los escaneos y las letras raras, pero cuesta de 3 a 5
    veces más».
  - El «de 3 a 5 veces» es la cifra que ya traía la pantalla; no se volvió a
    medir.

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
- **Las otras pantallas del gestor a 390 px.** Esta etapa arregló «Analizar»,
  que es la del trabajo diario. Las demás quedaron medidas en la pantalla de
  prueba, con la base vacía:
  - ninguna corre la página entera de lado;
  - las tablas de Mis glosas, Vencimientos e Historial se corren de lado con el
    dedo, dentro de su recuadro. La de Historial mide 1.966 px, cinco pantallas
    de celular;
  - lo que falta arreglar son los controles chicos, de menos de 32 px:
    - Mis glosas, 20 de 20;
    - Vencimientos, 10 de 10;
    - Consulta normativa, 12 de 16;
    - Mesa de conciliación, 7 de 13;
    - Historial, 3 de 7;
    - Mi día, ninguno.
  - La mesa de conciliación la trabaja otra sesión: lo de ella se le avisa, no
    se toca desde aquí.

#### LO QUE SIGUE

- La segunda parte de la etapa 8: las tarjetas, los avisos y los botones con
  los colores del sistema de diseño, pieza por pieza.
  - Arranca con la cuenta de hoy, medida igual que en el plan:
    - 2.353 colores escritos sueltos (207 distintos);
    - 2.748 estilos escritos a mano;
    - 46 usos del sistema de diseño.
  - En la mañana eran 2.321 colores (205 distintos), 2.803 estilos y 44 usos.
    Los colores sueltos subieron 32 en el día, también con cambios de este
    mismo frente.
  - Propuesta para Yesid: primero una prueba que no deje subir la cuenta, y
    después bajarla pieza por pieza.
- Dos preguntas que siguen abiertas para Yesid:
  - ¿se esconde «Marcar factura como RESPONDIDA» mientras haya conceptos «no
    listos»?
  - ¿se oscurece un poco el naranja del motor?

#### CHANGELOG

- `static/index.html`:
  - 101 etiquetas con `for`: las 94 que tienen su campo con `id` justo
    después, y 7 con su único campo más abajo (`f-glosa`, `f-pdf`,
    `obj-file-entidad`, `obj-file-dgh`, `cm-modalidad-input`,
    `ga-file-facturas`, `ga-file-reparto`);
  - 49 textos de «tú» a «usted» (y uno en `static/sinac-ux.js`);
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
  - `medirDeteccionDespues`: la detección automática después de un resultado;
  - `medirEtiquetas`: ninguna etiqueta con un solo campo queda suelta, y
    ninguna apunta a un campo que no existe.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`:
  - lo de arriba, en el navegador;
  - en el código, 13 comprobaciones nuevas, y todas fallan con la página de
    antes: los botones de verdad, el «Tono» al abrir una glosa, las
    etiquetas (una general y una por cada una de las 7), el celular, la
    detección automática y que el formulario no nombre al proveedor de la IA;
  - `test_la_pantalla_trata_de_usted` reconoce también el «tú»: con la página
    de antes señala 48 de los 49 textos cambiados en `index.html`. El que no
    señala, «Haga click», ya trataba de usted: ahí solo cambió la palabra en
    inglés.
