### La página más liviana, la espera con aviso y la landing arreglada (03-12)

**03-12-2026.** Yesid pasó una lista de problemas de la página nueva (v2.html) y de la
landing comercial (glosas-a-tiempo.html): «sigue con todo lo que tenemos pendiente y
aparte encontre estos problemas». La lista venía de leer el código, sin abrir la página.
Aquí se arregló, y cada cosa se probó en un Chromium de verdad.

**Lo que se hizo:**
- **El disfraz de la temporada, solo.** Las páginas bajaban siempre las dos hojas de
  disfraz: Halloween (46 KB) y Navidad (96 KB), hubiera tema o no. Ahora van en un
  molde que el navegador no baja, y se pide solo la del tema que va. Con el tema
  apagado o en enero, ninguna. Vale para la página nueva, la de siempre y la
  Pre-auditoría. Si alguien escoge otro tema a mano, su hoja llega en ese momento.
- **Las letras las sirve el motor.** Ocho páginas, y la hoja del sistema de diseño, las
  pedían a Google Fonts. Era esperar a un servidor de afuera, y además Google recibía la
  IP de cada visita. La landing promete tratar los datos según la Ley 1581 de 2012.
  Ahora están en `static/fuentes/`: son las mismas letras, con su licencia libre.
- **La espera tiene fin.** Si el motor no contestaba, la pantalla se quedaba en
  «Cargando…» para siempre. Ahora:
  - una consulta de lectura se corta a los 30 segundos y dice por qué;
  - si la pantalla no lo muestra, sale un aviso con «Reintentar»;
  - los envíos y las descargas no se cortan: un análisis o un Excel grande pueden
    tardar más.
- **El esqueleto.** Mientras llega el JavaScript (642 KB la primera vez), la página
  quedaba en blanco. Ahora, con la sesión abierta, sale la forma de la bandeja: la
  barra, el menú y cinco barras grises.
- **La landing:**
  - se ve dónde está el foco del teclado;
  - el botón «Diagnóstico» sigue en la cabecera del celular;
  - la calculadora tiene tres veredictos: no alcanza, justo y con holgura;
  - el rótulo dice lo que calcula: «Valor a responder por día hábil»;
  - el menú del celular se cierra con Escape y al tocar fuera, y su icono pasa a una X;
  - ya no se recarga sola mientras alguien la lee;
  - el WhatsApp y el correo se escriben en un solo sitio: antes el número estaba cinco
    veces y el correo tres.
- **El censo de botones** (`tools/radiografia_botones.py`) tenía tres puntos ciegos:
  - no veía los 89 botones con dibujo;
  - no miraba las páginas que no estaban en su lista;
  - no veía los botones que el código crea.

  Contaba 787, y ahora cuenta 888: todos con quién los atienda, ninguno roto.
- **Lo que no se hizo, y por qué** (P-302): el `defer` en los tres scripts de la
  cabecera. Los tres tienen que correr antes de pintar:
  - `version-nueva.js`: la recarga sola (MP-14) tiene que contar desde el principio lo
    que se le manda al motor;
  - `temas-festivos.js`: decide el disfraz;
  - `temas-color.js`: evita que la página parpadee en azul.

  En la página nueva no se ve nada hasta que corre todo el JavaScript. Lo que sí se
  notaba era el blanco, y eso lo arregla el esqueleto.

**Lo que había más pendiente.** Se revisó el tablero. Todo lo abierto necesita el PC o
una decisión de Yesid:
- F2 y F3: ver la ficha con una glosa real;
- F5: el lote de la próxima recepción;
- F6: el 09-12;
- F7: una copia real de la base;
- F8: 30 días;
- F11 a F14: la semana 4;
- P-261 a P-274 y PN-90 a PN-92: decisiones de Yesid.

**Cómo se probó:**
- 51 pruebas nuevas:
  - el disfraz, en Chromium, con cada tema y tres fechas;
  - la espera, con una consulta que nunca contesta;
  - el esqueleto, con el JavaScript demorado;
  - la landing, en 1.280, 768, 390 y 360 px de ancho;
  - las letras;
  - el censo y sus tres puntos ciegos.
- Se ajustaron 7 pruebas, y el guion que comparten las de Halloween y Navidad. Daban por
  hecho las dos hojas enlazadas siempre, la recarga sola en la landing o Google Fonts
  para la letra manuscrita.
- La batería completa, al cierre del paquete.

#### PENDIENTE
- **En el PC, después de fusionar:**
  - abrir el motor y la landing y mirarlos;
  - en Navidad, que el disfraz se vea como siempre;
  - que las letras sean las de siempre;
  - en el celular, el botón «Diagnóstico» de la landing.
- El chat de COOSALUD (`claude/bot-multifunctional-improvements-zhj4nw`) tiene dos P-299
  desde que trajo `motor-glosas`: el suyo y el del aging. Le toca renumerar el suyo.

#### LO QUE SIGUE
- Con la próxima glosa CO0801 real: el escrito fijo de procedimientos, y si el freno de
  la fila (tarea 55) debe pedir también el código o la categoría de los anexos 2 y 3.
- El 09-12, cerrar la semana del quality gate (P-295).

#### CHANGELOG
- `static/temas-festivos.js`:
  - `_temaParaLaHoja`, `_moldeDeLaHoja` y `_asegurarHojaDelDisfraz`;
  - la hoja de la temporada se pone al cargar;
  - `_ponerAdornosDelDisfraz` asegura la hoja.
- `static/v2.html`, `static/index.html` y `static/preauditoria.html`: el molde
  `<template id="hojas-de-disfraz">`.
- `static/fuentes/` (nuevo): seis letras en woff2, `fuentes.css` y `LICENCIA.txt`. Las
  ocho páginas la enlazan, y `sinac-ds.css` ya no importa nada de afuera.
- `static/v2/v2-base.js`:
  - `V2.TIEMPO_DE_ESPERA` y el tope de `api()`;
  - `V2.aviso` con su acción;
  - la red de los errores sin atender;
  - `V2.quitarEsqueleto`.
- `static/v2.html`: el esqueleto y el botón de los avisos.
- `static/glosas-a-tiempo.html`: lo de la landing, sin `version-nueva.js`.
- `tools/radiografia_botones.py`: sin lista fija de páginas; lee los botones con dibujo,
  `role="button"` y `createElement('button')`.
- `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`, `docs/DECISIONES_DEL_AUDITOR.md` (P-302) y
  `PROYECTO.md`.
- Pruebas nuevas:
  - `tests/test_frontend/test_las_letras_son_del_motor.py` (13);
  - `test_solo_el_disfraz_de_la_temporada.py` (5);
  - `test_la_pagina_no_espera_para_siempre.py` (9);
  - `test_la_landing_glosas_a_tiempo.py` (20);
  - 3 más en `test_cada_boton_tiene_manejador.py` y 1 en
    `test_la_pagina_se_recarga_sola.py`.
