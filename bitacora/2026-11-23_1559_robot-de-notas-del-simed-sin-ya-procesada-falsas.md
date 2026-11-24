### Robot de notas del SIMED: sin YA_PROCESADA falsas después de una falla (23-11)

**El defecto.** Salió en el cargue de las 17 notas del acta 918 (ver la nota
`2026-11-23_1427_dispensario-acta-918-notas-para-el-simed.md`):
- la 338297 terminó en SIN_CONFIRMACION: se pulsó el botón verde y el portal
  no mostró ningún mensaje;
- la 338298 terminó en TIMEOUT: «No encontré el input de búsqueda del
  filtro»;
- de la 338299 a la 338303, las cinco salieron YA_PROCESADA: «no aparece en
  la grilla».

Esas cinco eran falsas. Una segunda corrida, con el navegador nuevo, las
encontró y las envió con «Registro completado». El reporte las contaba como
bien, y el robot seguía con la misma sesión trabada.

**El arreglo, en `tools/cargar_soportes_simed.py`.** La tarea la propuso
Claude («Stop false YA_PROCESADA after a failure in SIMED notes robot») y
Yesid dijo: «Haz esta tarea aquí».
- **Vuelve a entrar al portal después de una falla.** Si una factura no
  termina en OK, YA_PROCESADA o FALTAN_ARCHIVOS, cierra la sesión y vuelve a
  entrar antes de la siguiente. Es lo mismo que hizo la segunda corrida, que
  es lo único probado. Una página nueva en la misma sesión no se probó: si el
  portal guarda en la sesión el estado de la grilla, que es lo normal en
  GeneXus, seguiría trabada. Eso no se ha comprobado en el SIMED.
- **Confirma antes de dar una factura por YA_PROCESADA.** Si la grilla dice
  «No se encontraron registros», la recarga y filtra otra vez, una sola vez.
- **Avisa en el reporte.** Las YA_PROCESADA que salen después de una falla,
  sin ninguna OK en medio, llevan en el detalle: «Salió después de una
  falla, sin ninguna factura OK en medio: confírmela en el SIMED antes de
  darla por enviada». El RESUMEN FINAL las lista con un «OJO». El aviso
  sigue hasta un OK porque el 23-11 fueron cinco seguidas: con el aviso solo
  en la primera, cuatro habrían quedado calladas.
- **Si no logra volver a entrar, para ahí.** Las que faltan quedan en el
  reporte como SIN_INTENTAR, y se corren otra vez con `--lista`. Ninguna se
  pierde del reporte.

**Lo que se encontró de paso.** Las dos tablas que explican los estados del
reporte estaban viejas. Son la de `docs/CONTEXTO_DISPENSARIO_NOTAS.md` y la
de `tools/README_cargar_soportes_simed.md`:
- no traían ocho estados que el robot sí escribe, entre ellos el
  SIN_CONFIRMACION de la 338297;
- traían dos que nunca escribe, NO_EN_GRILLA y AMBIGUO.

Se pusieron al día con el código. Ahora una prueba revisa que las dos tablas
tengan todos los estados del código, y solo esos.

**Pruebas.**
- `tests/test_tools/test_simed_sin_ya_procesada_falsa.py`: 13 pruebas, sin
  navegador. Una reproduce el lote del 23-11 con una página que se traba: con
  el robot nuevo, las cinco salen OK. Otra comprueba que, si la sesión nueva
  no bastara, las cinco igual llevan el aviso. Las 13 fallan con el robot de
  antes.
- `tests/test_tools/test_simed_estados_documentados.py`: 5 pruebas. Con las
  tablas viejas, fallan 4.
- Las pruebas de siempre del robot y de las notas siguen pasando: 131, con
  6 omitidas.

**Falta la prueba con un caso real (mandamiento 12).** Esto se probó con una
página de mentira. La prueba de verdad es el próximo lote real de notas en
el SIMED, sobre todo si una factura falla en medio del lote.

**PR #1254: fusionado el 23-11 a las 21:02.** Yesid lo fusionó apenas se
abrió, antes de que terminara la batería. **La batería salió VERDE** sobre
`f7e7ccc5`:
- formato y errores, bien;
- juego dorado, 297 de 297;
- 32.027 pruebas pasaron y 153 se omitieron, en 16 minutos.

**Las fotos de la 338297 y la 338298 (23-11, noche).** Yesid mandó los tres
pantallazos de diagnóstico del lote:
- **`153629_sin_iframe_mensajes_post_verde.png` (338297, HUS452537):** la
  grilla con la HUS 452537 (acta AC001778, aceptado $1.316.700,00) y la
  ventanita del portal con **«Registro completado»**. La nota sí quedó
  enviada. El portal se demoró en contestar el botón verde: el robot esperó
  15 segundos, tomó el pantallazo, y la ventanita llegó apenas después.
  Buscó un Confirmar fuera de ella y la dejó en SIN_CONFIRMACION, sin pulsar
  Confirmar. Esa foto sirve de pantallazo de cierre: se le dio el comando
  que la copia a `EVIDENCIA\HUS452537_20261123_153629.png`.
- **`153803_filtro_no_encontrado_455491.png` y
  `153811_timeout_NCDGH338298.png` (338298, HUS455491), iguales:** al
  recargar la página, la grilla volvió con el filtro de la 455491 ya puesto,
  y el buscador quedó cargando, con el círculo girando. El portal recuerda
  el filtro de una carga de página a otra. Eso confirma que no bastaba con
  abrir otra página: había que entrar de nuevo con el navegador limpio,
  como hace el #1254.

**El arreglo de la ventanita que llega tarde.** Es la causa de la primera
falla del lote, y la 338297 no fue una falla de verdad. En
`enviar_y_confirmar()`, después del pantallazo de diagnóstico, el robot
espera otros 15 segundos la ventanita. Si llega, la lee como siempre: si es
un rechazo, RECHAZADA; si no, pantallazo de cierre y Confirmar. Si no llega,
sigue el plan B de antes y, si tampoco, SIN_CONFIRMACION.
- Pruebas: 4 en `tests/test_tools/test_simed_ventanita_tarde.py`, con una
  página de mentira donde la ventanita aparece al tomar el pantallazo de
  diagnóstico, como en la foto. Las 2 de la ventanita tarde fallan con el
  robot de antes. Las 2 de control (a tiempo y nunca) pasan con los dos: en
  esos casos el robot hace lo mismo que antes.
- **PR #1255: fusionado el 23-11 a las 21:15**, también antes de que
  terminara la batería. **La batería salió VERDE** sobre `5b7fd9d4`:
  - formato y errores, bien;
  - juego dorado, 297 de 297;
  - 32.031 pruebas pasaron y 153 se omitieron, en 16 minutos. Son las
    32.027 del #1254 más las 4 nuevas.

#### PENDIENTE

- ~~La 338297 (HUS452537, $1.316.700) sigue sin pantallazo de cierre.~~ Su
  pantallazo de diagnóstico muestra «Registro completado»: quedó enviada.
  Falta que Yesid corra el comando que lo copia a EVIDENCIA.
- El README del robot dice «Reporte CSV con flush cada N», pero el robot
  escribe el reporte solo al final. Si la corrida se cae por un error, igual
  lo escribe. Si se cierra la ventana, no queda. No se tocó.

#### LO QUE SIGUE

- El próximo cargue de notas al SIMED corre ya con este robot. Si sale algún
  «OJO … llegaron después de una falla», esas facturas se confirman en el
  SIMED antes de darlas por enviadas.

#### CHANGELOG

- `tools/cargar_soportes_simed.py`:
  - `abrir_factura_confirmando()`: en la pasada 1, si la grilla dice «No se
    encontraron registros», la recarga y filtra otra vez antes de lanzar
    `FacturaYaProcesada`;
  - `procesar_lote()` es el ciclo que antes estaba dentro de `main()`.
    Después de un estado que no esté en `_ESTADOS_LIMPIOS`, llama a
    `limpiar`, y le pone `AVISO_TRAS_FALLA` a las YA_PROCESADA hasta el
    siguiente OK. Si `limpiar` falla, marca las que faltan como
    `SIN_INTENTAR`;
  - `sesion_nueva()`: cierra el contexto del navegador y entra otra vez
    (`login`);
  - `dudosas_tras_falla()`, y su línea «OJO» en el RESUMEN FINAL;
  - `main()` cierra con `browser.close()`, que cierra también la sesión
    nueva.
- `tests/test_tools/test_simed_sin_ya_procesada_falsa.py`: 13 pruebas nuevas.
- `tests/test_tools/test_simed_estados_documentados.py`: 5 pruebas nuevas.
- `tools/cargar_soportes_simed.py` (segundo cambio, después de las fotos):
  `ventanita_llego_tarde()`. Después del pantallazo
  `sin_iframe_mensajes_post_verde`, espera otros 15 s el `iframe` de
  mensajes antes del plan B.
- `tests/test_tools/test_simed_ventanita_tarde.py`: 4 pruebas nuevas.
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: la sección «Después de una falla» y
  la tabla de estados revisada contra el código.
- `tools/README_cargar_soportes_simed.md`: lo mismo, más la fila del porqué
  en «Soportes y evidencia de cada decisión».
