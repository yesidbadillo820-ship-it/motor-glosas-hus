### «Importar recepción»: ahora se puede subir sin mandar correo (11-11)

**Lo que pidió Yesid el 11-11-2026,** con el Excel del día ya escogido en la pantalla
(«GLOSAS Y DEVOLUCIONES 11 NOVIEMBRE.xlsx»): «quiero subir un archivo pero no quiero
que se envie a los gestores el correo».

**Cómo estaba.** No había cómo. El botón «Subir y procesar» mandaba siempre dos
correos:
- el resumen («N glosas importadas desde recepción»), a los gestores que nombra el
  Excel, a las médicas auditoras si venían glosas médicas y a la lista general de
  avisos;
- y, cuando la IA terminaba, el Excel-respuesta a cada gestor.

**Lo que se hizo.** Debajo del archivo hay una casilla: **«No enviar correos de esta
importación»**. Sale sin marcar: si no se toca, todo sigue como antes.
- **Con la casilla marcada no sale ningún correo de esa importación, a nadie.** Ni
  el resumen ni el Excel-respuesta.
- **Lo demás se hace igual:** las glosas se registran, se reparten por gestor y la
  IA las contesta. Gasta lo mismo que una importación con correo.
- **La pantalla lo dice tres veces,** para que no haya duda:
  - el botón pasa a «Subir y procesar (sin correo)» antes de pulsarlo;
  - el resultado dice «No se envió ningún correo: así se pidió al subir el archivo»;
  - en «Importaciones recientes» la importación queda marcada «sin correo (así se
    pidió)». De ahí mismo se baja el Excel-respuesta.
- **«Retomar la IA» de una importación así tampoco manda correo.** Antes, si el
  motor se reiniciaba a mitad de la IA, ese botón mandaba el correo al terminar.
  Por eso la importación sin correo queda con un estado propio.
- Queda anotado en el registro de actividad quién subió sin correo.
- De paso, tres frases de esa pantalla pasaron de «vos» a «usted» («Podés esperar
  acá…», «También podés cerrarla…», «Volvé a "Mis glosas"…»).

**Cómo se probó.**
- **Con datos armados:** seis pruebas del motor y cinco de la pantalla. Se comprobó
  que cada parte del arreglo tiene una prueba que la vigila: quitando una por una
  (que el resumen saliera siempre, que quedara en el estado de antes, que el lote
  mandara el Excel, que la ruta no pasara la casilla), las cuatro veces alguna
  prueba se puso en rojo.
- **En el navegador, en la copia de prueba,** con Exceles inventados (facturas
  HUS0000990xxx, un gestor y una entidad ficticios):
  - con la casilla: el motor anotó «SIN correo» y no intentó ningún envío;
  - sin la casilla (el mismo día, otro archivo): intentó los dos correos, como
    siempre. La copia no tiene correo configurado, así que tampoco salió nada: lo
    que se vio es el intento.
- **Batería completa del proyecto: VERDE** (26.977 pruebas pasaron, 55 se saltaron y
  ninguna falló; 13 minutos).
- **Lo que no se pudo probar aquí** (mandamiento 12): con el correo de verdad del
  hospital. La primera subida de Yesid con la casilla es la prueba real. Si a algún
  gestor le llega un correo de esa importación, es un defecto: se avisa en el chat.

**Lo que no cuadra, dicho de una vez.**
- **«Sin correo» es a nadie.** Yesid dijo «a los gestores». Con la casilla tampoco
  les llega a las médicas auditoras ni a la lista general. Se hizo igual que el
  «Rehacer la IA (sin correo)» del 03-11. Si quiere que a alguien sí le llegue, se
  cambia (P-191).
- **No hay botón para mandar ese correo más tarde.** Si después de revisar quiere
  avisar, hoy toca bajar el Excel-respuesta y mandarlo a mano (P-191).
- **«Libro de Cartera» sigue avisando siempre.** El botón «Autorizar» de esa pestaña
  importa por el mismo camino y no tiene la casilla (P-191).

#### PENDIENTE

- **P-191** (registro de decisiones): si «sin correo» es a nadie o solo a los
  gestores, si quiere un botón para mandarlo después y si la casilla va también en
  «Libro de Cartera».
- **La prueba real en el PC:** que Yesid suba su archivo con la casilla marcada y
  confirme que a nadie le llegó correo.
- **Los arreglos de «7 · Informes»** quedaron a medio hacer cuando llegó este pedido.
  Están guardados aparte en la sesión, sin subir, y se retoman enseguida. La
  evaluación está en `2026-11-11_1309_prueba-y-error-de-informes.md`.

#### LO QUE SIGUE

- Seguir con los arreglos de Informes: Gestión y el informe ejecutivo ya están
  hechos; faltan el Mando, el Tablero, las pruebas y la batería.

#### CHANGELOG

- `app/api/routers/glosas.py`: `POST /glosas/importar-recepcion` recibe `sin_correo`
  (campo del formulario, falso si no viene). `_procesar_recepcion_bg` no llama a
  `enviar_resumen_importacion_recepcion` ni a `procesar_lote_y_enviar_excel` cuando
  viene: corre solo `procesar_lote`. El resumen guardado lleva `sin_correo`, y el
  registro de actividad, `correo=no`.
- `app/services/lotes_recepcion.py`: estado nuevo de la importación,
  `SIN_CORREO = "SIN_CORREO_A_PEDIDO"`. No es `LISTO`, así que `retomar_ia` no
  manda correo, y `_actualizar_estado_recepcion` no lo pisa.
- `static/importar-recepcion.html`: la casilla, el texto del botón, el aviso del
  resultado, la insignia del historial y el texto de «Retomar la IA».
- Pruebas nuevas: `tests/test_api/test_importar_recepcion_sin_correo.py` (6) y
  `tests/test_frontend/test_recepcion_sin_correo.py` (5).
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (capítulo 3.10) y
  `docs/DECISIONES_DEL_AUDITOR.md` (PN-30 y P-191).
- La guía en Word no se rehízo: el paso nuevo está en el `.md`.
