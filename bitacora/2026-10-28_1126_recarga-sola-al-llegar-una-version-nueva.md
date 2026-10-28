### MP-14 · Las pantallas abiertas se recargan solas al llegar una versión nueva (28-10)

**El pedido.** Yesid, 28-10-2026: «como hacemos para que en todos los pc donde esten trabajando se les reinicie a la fuerza la pagina para que puedan ver las actualizaciones?». Está anotado en DECISIONES, MP-14.

**Lo que pasaba.**
- El PC de cartera se actualiza solo cada 5 minutos, pero las pantallas que ya estaban abiertas seguían con la versión vieja.
- El motor avisaba «Nueva versión disponible» con dos botones, «Después» y «↻ Recargar». La gente le daba «Después».
- La Pre-auditoría y las demás páginas ni siquiera avisaban.
- **Y aun al recargar salían los estilos viejos.** El service worker es la parte del navegador que guarda copias de la página para que abra rápido. Daba las hojas de estilo y el JavaScript de su copia, y solo después las ponía al día. Por eso la primera recarga traía la página nueva con los colores viejos. Fue lo de hoy: después de fusionar el tema de Halloween, la Pre-auditoría le salió a Yesid con la cabecera azul.

**Lo que se hizo.**
- **Todas las páginas se recargan solas.** Son el motor, la Pre-auditoría, Importar recepción, la presentación y la de terapia. Todas usan la misma regla, que vive en un solo archivo: `static/version-nueva.js`.
  - Cada 30 segundos, y cada vez que se vuelve a la pestaña, la página pregunta qué versión tiene el motor.
  - Solo cuenta como versión nueva cuando cambió el código **y además el motor ya se reinició con él**. Así la página no se recarga en el medio minuto en que el motor está apagado por la actualización. Si lo único que cambió fue documentación, el motor no se reinicia y la página no se recarga.
- **Si no hay nada a medias, recarga sola.** Sale un aviso corto: «El motor se actualizó: recargando…». Antes espera a que la persona deje de tocar la pantalla unos 20 segundos, para que la página no cambie justo cuando va a hacer clic.
- **Si hay algo a medias, espera.** Sale un aviso fijo abajo a la derecha: «↻ El motor se actualizó. La página se recargará sola apenas termine lo que está haciendo», con el motivo, lo que se guarda y lo que no, y el botón «Recargar ahora». **Ya no hay «Después».** El aviso se puede **minimizar** (queda como una pastilla pequeña; la recarga sigue en pie), y mientras está puesto la página deja espacio abajo para que no tape ningún botón. Cuenta como «a medias»:
  - lo que está **corriendo**: un análisis, «Analizar todos», la pregunta a los PDF, un trabajo «por detrás», un archivo que se está subiendo, una respuesta del motor que todavía no llega, el lote de **Importación masiva** que la pantalla está siguiendo (mientras avance) y la **importación de recepción** que se está procesando;
  - lo que está **sin enviar**: texto escrito en un campo (por ejemplo, la glosa pegada en la caja de Analizar), o un archivo escogido o **soltado** que todavía no se mandó. También **lo que el motor rechazó** (un error al analizar, «ya existe un usuario con ese correo», un oficio repetido): eso sigue «sin enviar», porque la persona está leyendo el error y va a corregir. La vista previa que la página manda sola al escribir no cuenta como enviar;
  - en el motor, **el dictamen que está en pantalla**, una glosa abierta, y la **vista previa de Importación masiva** que espera «Confirmar y procesar»;
  - en la Pre-auditoría, **una ventana abierta** (auditar factura, oficio, generar devolución).
- **Cuándo recarga, si hay algo a medias.** Lo hace apenas eso termina. Si nadie toca la pantalla en **10 minutos** y no hay nada corriendo, recarga igual. Lo que está corriendo nunca se corta solo.
- **Lo escrito no se pierde.** Antes de recargar, la página guarda **todo** lo escrito que sigue sin enviar: la glosa pegada, la factura, las fechas, un formulario a medio llenar (Usuarios, el oficio de la Pre-auditoría…). Al volver lo pone otra vez en su sitio, aunque la página haya puesto algo sola al abrir (la hora de ahora en «Registrar oficio»), y avisa: «Se recuperó lo que había escrito en: …». Lo guardado sirve solo para esa pestaña y por media hora.
  - Lo que **no se puede guardar** lo dice antes y después: un archivo escogido («Al recargar habrá que volver a escoger el archivo «historia_clinica.pdf»») y lo escrito en un campo de claves. Al volver, un aviso se queda en pantalla hasta «Entendido»: la persona pudo haber estado fuera los 10 minutos.
  - **Lo ya enviado no vuelve a la caja.** Una glosa ya analizada volvía como «lo que había escrito», sin dictamen, y se prestaba para analizarla otra vez. Ahora la caja queda vacía y el aviso dice: «La glosa #N que estaba en pantalla quedó guardada: ábrala en «Mis glosas»».
  - Si un campo no aparece al volver, el texto se muestra en el aviso para copiarlo.
- **«Recargar ahora»** recarga en el momento. Si hay algo corriendo, o algo que no se puede guardar, primero pregunta: «Todavía está corriendo: … Si recarga ahora, eso se corta» / «Si recarga ahora, habrá que volver a escoger el archivo …».
- **No recarga en bucle.** Si ya recargó por una versión y el motor sigue diciendo la anterior, por esa versión no vuelve a recargar en esa pestaña.
- **La recarga trae los estilos nuevos a la primera.** Las hojas de estilo y el JavaScript ya no salen primero de la copia del navegador: se le pregunta siempre al motor. Si no cambiaron, el motor contesta «sigue igual» y no se bajan otra vez. La copia queda solo para cuando no hay red. Las imágenes y las letras siguen como estaban.
  - Antes de recargar, la página le pide al service worker que se ponga al día.
  - La copia del navegador cambió de nombre (v14), así que cada navegador borra solo la vieja.
  - **Por el túnel, el motor ahora dice «no-cache»** en las hojas de estilo y el JavaScript. Cloudflare guardaba su propia copia hasta 2 horas y no le hacía caso al navegador (ver la revisión, abajo).
  - **Cuando el navegador cambia de service worker por su cuenta** (la primera vez que llega el nuevo), la página también se recarga sola, una vez, con las mismas esperas.

**Revisión de la tarde del 28-10 (dos revisores, nueve hallazgos).** Todos se comprobaron con el motor de prueba en Chromium o con curl, y todos eran reales. Se arreglaron los nueve:
1. **Lo que el motor rechazaba se daba por enviado** (alta). Si la persona se quedaba leyendo el error (un 422 al analizar, un 400 al crear un usuario, un 409 al registrar un oficio), la página se recargaba y borraba la factura, las fechas y los PDF. Ahora solo cuenta como enviado lo que el motor aceptó. Como el análisis se manda en dos tiempos (el motor acepta y falla después), la tarjeta de error del análisis también devuelve lo escrito a «sin enviar».
2. **La vista previa de Importación masiva sin confirmar no contaba** (media): se perdían las filas pegadas. Ahora cuenta, y el archivo escogido o soltado sin previsualizar también.
3. **Los lotes que siguen corriendo en el servidor no contaban** (media): el lote de Importación masiva y la importación de recepción. Ahora se esperan. El lote masivo, mientras avance: si pasa 20 minutos sin avanzar (el motor se reinició en pleno lote y quedó en «PROCESANDO» para siempre), ya no se espera.
4. **Una glosa ya analizada volvía a la caja como «sin enviar»** (media). Arreglado: ver «Lo ya enviado no vuelve a la caja».
5. **Solo se guardaba la caja de la glosa, y el aviso decía que se conservaba aunque lo pendiente fuera otro formulario** (media). Ahora se guarda todo lo escrito sin enviar, y el aviso dice qué se guarda y qué no.
6. **Un archivo soltado (arrastrar y soltar) no contaba** (baja). Ahora cuenta, y soltar cuenta como tocar la pantalla.
7. **El aviso tapaba el último botón del dictamen** («Ver detalle» del piloto automático), en el escritorio y en el celular (baja). Ahora el panel deja espacio abajo y el aviso se puede minimizar.
8. **Por el túnel, Cloudflare servía los estilos y el JavaScript viejos hasta unas 2 horas** (alta). Medido con curl contra iaglosassinac.help: `/static/sinac-ds.css` y `/static/sinac-ux.js` salían `cf-cache-status: HIT` con `age` de hasta 6.128 s, y seguían así pidiéndolos con «no-cache» (lo que manda el service worker y lo que manda Ctrl+Shift+R). `/sw.js`, que el motor marca, salía `BYPASS`: Cloudflare respeta lo que dice el motor. Ahora el motor dice `Cache-Control: no-cache` en los .css, .js y .mjs de `/static/` (si no cambiaron, contesta «304, sigue igual»). **Contra Cloudflare todavía no se comprobó**: se mira después de desplegar (ver PENDIENTE).
9. **La primera vez, la página sabía que entró el service worker nuevo y no hacía nada** (media): se quedaba con los estilos viejos hasta la versión siguiente. Ahora ese cambio cuenta como versión nueva. Se probó en Chromium con el service worker viejo (v13) y los archivos de antes de este cambio: una recarga normal, y la página se recargó sola otra vez y quedó con la hoja de estilos y el JavaScript nuevos («nueva2»), sin Ctrl+Shift+R.

Además, al revisar se encontró otro caso del mismo tipo que el 1: **la vista previa de «Analizar glosa» se daba por envío.** Sale 450 ms después de escribir o de cambiar la entidad; pegar la glosa y escoger la EPS con un clic la marcaba como enviada, y la recarga la borraba. Ahora lo que la página manda a una dirección de vista previa (`…/preview`, `…/dedupe-check`) no cuenta como enviar. Y otro: un texto viejo en un panel que ya no está en pantalla (un filtro de otra sección, el correo del ingreso) dejaba la página esperando todo el día. Ahora el texto escondido no detiene la recarga, pero igual se guarda y vuelve.

**LO QUE TIENE QUE HACER CADA PC LA PRIMERA VEZ (una sola vez).** *(Corregido en la revisión de la tarde: antes decía Ctrl+Shift+R.)*
- Las pantallas que se abrieron **antes** de esta versión no tienen la recarga sola: siguen con el aviso viejo «Nueva versión disponible». En cada una basta **una recarga normal**: **F5**, o el botón «↻ Recargar» de ese aviso. No hace falta Ctrl+Shift+R, y por el túnel tampoco servía.
- Esa primera recarga puede salir todavía con colores viejos (la da el service worker viejo). Unos segundos después entra el nuevo y **la página se recarga sola otra vez**, con los estilos nuevos. Si la persona estaba escribiendo, espera a que termine, como siempre.
- Por el túnel, durante las primeras **2 horas** después de que llegue esta versión, Cloudflare puede seguir teniendo copias viejas guardadas de antes (el «no-cache» nuevo vale para lo que guarde de ahí en adelante). Si en ese rato algo sale raro por el túnel, se espera, o quien administre el dominio en Cloudflare lo limpia una vez (Caching → Configuration → Purge Everything). Lo propuso Claude; no es obligatorio.
- Si una pantalla se queda rara: abrir `/reset-sw.html` en el motor, que borra la copia del navegador y vuelve sola a la página.
- Desde ahí, ninguna actualización necesita que nadie haga nada.

**Cómo se comprobó.**
- **La prueba** es `tests/test_frontend/test_la_pagina_se_recarga_sola.py`: 44 casos en la mañana, **72** después de la revisión. Están en cuatro partes.
  - **La regla, en node**, con una página y un motor de mentiras: la prueba decide qué versión contesta el motor. Comprueba esto:
    - sin nada a medias, recarga sola con el aviso corto, y primero pone al día el service worker;
    - una sola lectura no basta;
    - con un análisis corriendo espera, y recarga al terminar;
    - con texto sin enviar espera, y «Recargar ahora» guarda lo escrito;
    - a los 10 minutos sin tocar nada recarga, pero lo que corre no se corta nunca;
    - lo que ya se envió no cuenta; la vista previa (la que sale sola al escribir, y la de una dirección `…/preview`) no cuenta como enviar;
    - **lo que el motor rechazó (422, 409 o sin red) sigue sin enviar**, por fetch y por XHR; lo aceptado sí cuenta;
    - **se guarda todo lo escrito sin enviar**, y no la clave; lo que no se puede guardar (el archivo, el campo sin nombre) se dice en el aviso, y «Recargar ahora» pregunta antes;
    - **lo ya enviado no vuelve a la caja**, y al volver se dice dónde quedó la glosa, en un aviso que espera «Entendido»;
    - al volver, lo escrito reemplaza lo que la página puso sola (la hora de ahora), espera unos segundos un campo que se pinta tarde, y si no aparece lo muestra para copiarlo;
    - el texto escondido se guarda pero no detiene; un archivo escogido, aunque no se vea, sí;
    - **un archivo soltado cuenta**;
    - **el aviso se minimiza** y sigue en pie;
    - **el service worker nuevo recarga la página una vez**, y no en bucle (no si ya recargó por eso, no si la página no venía de un service worker, no con algo a medias, y una sola vez si llega junto con la versión nueva);
    - la búsqueda rápida y la clave no cuentan; espera las consultas y las subidas; espera que la persona deje de tocar la pantalla; no recarga si hay código nuevo pero el motor todavía es el viejo; no recarga en bucle; el texto vuelve, y solo a su página; el número de versión solo lo ve el administrador.
  - **El service worker de verdad, en node:** el CSS y el JS salen de la red; sin red, de la copia; las imágenes y las letras, de la copia.
  - **El motor de prueba de verdad, en Chromium** (lo de la mañana): se pegó una glosa y la página esperó, con el aviso fijo y sin «Después». «Recargar ahora» recargó y la glosa volvió a la caja, sin bucle. La glosa recuperada también hizo esperar a la versión siguiente. Con «Nueva glosa», la página recargó sola y trajo la hoja de estilos nueva a la primera. La Pre-auditoría también se recargó sola. En el celular (390 px) el aviso cabe en la pantalla.
  - **Lo de la revisión, en Chromium**, con eventos de verdad (las fechas con el teclado y el archivo arrastrado de verdad: los eventos «de mentiras» no cuentan, igual que en la página), y la inactividad acortada a unos segundos:
    - Analizar glosa con factura, fechas y un PDF; el motor contesta 422: la página espera; pasado el tope recarga, y vuelven la glosa, la factura y las dos fechas, con el aviso «Hay que volver a escoger el archivo «historia_clinica.pdf»»;
    - Pre-auditoría, «Registrar oficio» con 409: vuelven el radicado y la fecha **09:15** que se escribió, no la hora de ahora;
    - Importación masiva: la vista previa sin confirmar espera; el lote que corre espera; cuando el lote termina, recarga;
    - Importar recepción: espera mientras se procesa, y recarga cuando termina;
    - la hoja de trabajo soltada en «Armar el acta» hace esperar;
    - con un dictamen en pantalla, a 390 y a 1366 px: ningún botón queda debajo del aviso, abierto ni minimizado (antes, «Ver detalle»); pasado el tope recarga, la caja queda vacía y se dice «La glosa #1 que estaba en pantalla quedó guardada: ábrala en «Mis glosas»».
  - **El encabezado del motor:** `tests/test_api/test_pwa_endpoints.py` comprueba que el CSS y el JS de `/static/` salen con `Cache-Control: no-cache`, que el 304 también lo lleva, y que las imágenes siguen igual.
- **La primera vez, a mano en Chromium** (no quedó como prueba fija: hace falta cambiar los archivos del motor a mitad de la prueba): el service worker viejo (v13) con los archivos de antes; llegan los nuevos; una recarga normal. La primera recarga salió con la hoja de estilos y el JavaScript viejos («vieja2»), como dijo el revisor; entró el v14 y la página se recargó sola otra vez, y quedó con los nuevos («nueva2»).
- **Cada arreglo se probó también al revés.** Se dañó a propósito y su prueba falló: el CSS «de la copia primero»; el texto sin enviar sin contar; sin la regla del bucle; sin devolver el texto; sin esperar el reinicio del motor; el envío contado a la hora de la consulta; sin poner al día el service worker (los de la mañana). Y los de la revisión: el rechazo contado como envío (fetch y XHR), guardar lo ya enviado, sin oír el «soltar», sin el cambio de service worker, la vista previa como envío, el texto escondido deteniendo, no reemplazar lo que puso la página, sin minimizar, sin el «no-cache» del motor, y en Chromium, sin esperar la vista previa ni los lotes de la importación masiva y de recepción.
- **Toda la carpeta `tests/test_frontend/` y las pruebas de la PWA:** 1.977 verdes (en la mañana, 1.947). Las de otras carpetas que leen estas páginas o `/static/`: 79 archivos, 1.955 verdes. Las que leen la bitácora y DECISIONES: 95 verdes.
- **Fotos** (carpeta de la sesión, `recarga/fotos2`): el aviso con el dictamen y minimizado (390 y 1366 px), y el aviso «al volver» después del análisis rechazado y de la glosa ya analizada.
- **No se corrió** el gate completo (`bash scripts/verificar.sh`), que trae las más de 13.800 pruebas.

**Lo que propuso Claude (Yesid no lo ha visto).** Está en DECISIONES, MP-14:
- el dictamen en pantalla y la glosa abierta cuentan como «a medias»;
- la ventana abierta de la Pre-auditoría también;
- se espera una pausa de 20 segundos sin tocar la pantalla;
- 10 minutos sin tocar nada;
- la versión nueva cuenta solo con el motor ya reiniciado;
- «Recargar ahora» pregunta si hay algo corriendo o algo que se perdería;
- de la revisión: se guarda todo lo escrito sin enviar (menos los campos de claves); al volver, lo escrito reemplaza lo que la página puso sola; el texto escondido no detiene; el lote de Importación masiva se espera mientras avance y deja de esperarse a los 20 minutos sin avanzar; el aviso se minimiza y deja espacio abajo; el cambio de service worker recarga una vez por pestaña (y otra vez, como mucho, a los 10 minutos); el motor manda «no-cache» en el CSS y el JS; limpiar Cloudflare una vez es opcional.

**Lo que no ve (para no prometer de más).**
- Lo marcado a mano sin escribir (casillas, listas desplegables) no cuenta como «a medias», salvo la ventana abierta de la Pre-auditoría, **ni se guarda**: después de una recarga, la entidad escogida en «Analizar glosa» hay que escogerla otra vez (la factura y las fechas sí vuelven). Si se contara, cualquier filtro escogido dejaría la página esperando todo el día.
- Una descarga que ya empezó a bajar no se cuenta como corriendo. La protege la pausa de 20 segundos después del clic.
- **Un archivo no se puede guardar**: si la página se recarga (a los 10 minutos sin tocar nada, o con «Recargar ahora»), hay que escogerlo otra vez. Ahora se dice antes y después.
- Lo escrito vuelve al campo con el mismo nombre. **Si un panel limpia su formulario al abrirse**, lo devuelto se borra al entrar ahí. No se vio en el motor ni en la Pre-auditoría, pero no se revisaron todas las pantallas.
- «Enviado» sigue siendo lo que el motor acepta hasta 2 s después de un clic o un Enter. Si en esos 2 s la persona hace clic en un botón que guarda **otra** cosa, lo escrito antes cuenta como enviado.
- Lo que una pantalla guarda solo en su memoria, sin campo (los archivos de Herramientas PDF, las mallas de la casilla 3), no se ve; la importación masiva sí lo dice.
- La página vieja `static/importar-masiva.html` también sigue su lote, pero ya no tiene enlace (`/importar-masiva` lleva a la del motor): no se le puso la espera.
- **Las pestañas abiertas antes de esta versión no se pueden recargar desde la página**: no tienen este código. El service worker nuevo podría recargarlas a la fuerza al entrar, pero sin proteger lo escrito; eso no se hizo y queda para que Yesid decida.

#### PENDIENTE
- Que Yesid vea lo que propuso Claude (MP-14) y diga si algo cambia: sobre todo, si el dictamen en pantalla debe hacer esperar la recarga, y los 10 minutos.
- Cada PC, en las pestañas abiertas antes de esta versión: **una recarga normal (F5) la primera vez**. Ya no hace falta Ctrl+Shift+R.
- **Cloudflare, comprobado después de desplegar (28-10, 1:37 a 1:42 p. m.).** El PR #1024 se fusionó y Yesid desplegó con `autodeploy_motor_local.cmd YA`. `/sistema/version` dio `8e578cc`.
  - **Lo que quedó bien: el borde de Cloudflare ya le pregunta al motor.** El mismo `sinac-ds.css?v=…`, pedido cinco veces seguidas, salió `MISS` o `REVALIDATED`, nunca `HIT`. Antes del cambio salía `HIT` con `age` de hasta 6.845 s, y la respuesta de Yesid de la 1:35 traía el mismo `x-request-id` que la de la 1:19: era la copia guardada. Esa copia de la dirección sin `?v=` vence sola a las 2 horas de guardada.
  - **Lo que falta: al navegador, Cloudflare le sigue diciendo `Cache-Control: max-age=14400`.** Es el ajuste «Browser Cache TTL» del panel (4 horas), que cambia el `no-cache` del motor. `/sw.js` sí sale con su `no-store`, porque Cloudflare no cambia ese.
    - Con el service worker v14 casi no pesa: la página pide el CSS y el JS con `no-cache`, y el borde le pregunta al motor.
    - El hueco es la primera vez que un PC abre el motor, sin el service worker nuevo.
  - **Arreglo propuesto a Yesid, que él decide en su cuenta de Cloudflare:** dash.cloudflare.com → iaglosassinac.help → Caching → Configuration → Browser Cache TTL → «Respect Existing Headers». Después, en PowerShell con la sesión normal:
    ```
    cd C:\motor-glosas\repo
    curl.exe -sI "https://iaglosassinac.help/static/sinac-ds.css?v=prueba2"
    ```
    Debe salir `Cache-Control: no-cache`.
- El gate completo dio VERDE antes de fusionar: 23.885 passed, 55 skipped, 0 failed.

#### LO QUE SIGUE
- Fusionar y, en la actualización siguiente, mirar en el PC de cartera que las pantallas se recarguen solas, también por el túnel. Es la prueba con un caso real: hasta hoy solo se probó con el motor de prueba.

#### CHANGELOG
- `static/version-nueva.js` (nuevo): `window.SDS_VERSION` con `corriendo(fn)`, `aMedias(fn)`, `alRecargar(fn)`, `sinEnviar(raiz)`, `revisar()`, `recargarAhora()` y `estado()`. (`conservar(ids, nombre)`, de la mañana, se quitó: ahora se guarda todo lo escrito sin enviar.)
  - Envuelve `fetch` y `XMLHttpRequest` para contar las consultas en vuelo. Las que escriben y las subidas cuentan siempre; un GET, si pasa de 3 s; una colgada más de 20 min deja de contar.
  - Sigue los campos escritos con eventos de verdad (`isTrusted`), y el `drop` de un archivo en una casilla con `ondrop`. «Enviado» es una consulta que escribe, hasta 2 s después de un clic o un Enter, **que el motor aceptó** (fetch `r.ok`; XHR 200-399), y vale para lo escrito antes de ese clic. Las direcciones `…/preview` y `…/dedupe-check` no son envío. `sinEnviar(raiz)` devuelve lo escrito a «sin enviar» (el análisis que falla después, por detrás).
  - Detiene la recarga: lo que corre; lo que la página dice con `aMedias`; lo escrito sin enviar que se ve o que no se puede guardar (archivo, campo sin id, campo de claves por id o name: `clave|contrase|passw|token|secret|api.?key`).
  - La versión nueva es `commit_full` distinto y `proceso_arrancado_en` distinto, visto dos veces seguidas. No cuentan «dev» ni una respuesta vacía. También `controllerchange` si la página ya venía de un service worker (una vez por pestaña; marca `sds_version_sw`, 10 min).
  - Antes de recargar: `registration.update()` y espera a que el service worker quede activo (tope de 6 s).
  - En `sessionStorage`: `sds_version_campos` (`campos`, `nombres`, `pierde`, `notas`), `sds_version_recargo` (de/a, contra el bucle) y `sds_version_sw`.
  - Al volver: reemplaza lo que la página puso sola si la persona no ha escrito ahí; espera hasta 4 s un campo que se pinta tarde; lo que no vuelve se muestra para copiarlo; el aviso «al volver» (`#sds-version-al-volver`) espera «Entendido».
  - El aviso fijo: botón `#sds-version-minimizar`, línea de lo que se guarda y lo que no (`#sds-version-guarda`), y espacio abajo (`padding-bottom`) en el panel que se desplaza debajo de él.
  - Los tiempos se pueden cambiar con `window.SDS_VERSION_TIEMPOS`; solo lo usan las pruebas.
- `static/index.html`: carga el archivo en `<head>`. Se quitaron `_chequearVersionDeploy`, `_mostrarBannerNuevoDeploy` y su llamada desde `checkHealth`. Ahora registra:
  - corriendo: el lote, `PA_CONSULTA`, `btn-analizar` deshabilitado, `POR_DETRAS_OCUPADO`, `#loading` y `_imPollTimer` mientras avance (`_imPollCambio`, 20 min);
  - a medias: `_glosa_id_actual`, `lastResult` y `IM_STATE` (`preview_data` o `archivo` sin `enviado`);
  - al recargar: «La glosa #N … quedó guardada» y el archivo de la importación masiva.
  - `IM_STATE.enviado` (se pone al confirmar el lote y se quita al escoger archivo o previsualizar); `mostrarErrorAnalisis` llama a `SDS_VERSION.sinEnviar(#p-analizar)`.
- `static/importar-recepcion.html`: registra `_pollTimer` como corriendo, y lo deja en `null` también cuando la sesión vence.
- `static/preauditoria.html`: carga el archivo y registra `.modal-fondo.on`, al final del script. En medio de las funciones chocaba con `test_atencion_y_prescripcion_en_pantalla.py`, que saca `fDia` del texto.
- `static/importar-masiva.html`, `presentacion-ia.html` y `terapia-fisica-paciente-encamado.html`: cargan el archivo.
- `static/sinac-ux.js`: la búsqueda rápida lleva `data-version-ignora`.
- `static/sw.js`: el caché pasa a `hus-glosas-v14`. Lo `.css`, `.js` y `.mjs` de `/static/` va red-primero con `cache: 'no-cache'`; si la red falla o el motor contesta con error, sale la copia. Imágenes y letras siguen del caché primero. Un comentario explica que por el túnel eso depende del encabezado del motor.
- `app/core/estaticos.py` (nuevo) y `app/main.py`: `/static/` se monta con `EstaticosQueSePreguntan`, una `StaticFiles` que pone `Cache-Control: no-cache` en `.css`, `.js` y `.mjs` (también en el 304).
- `tests/test_frontend/test_la_pagina_se_recarga_sola.py` (72 casos): un solo motor de prueba para los dos guiones de Chromium (`motor_de_prueba`), que corren con `PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS=1`; el segundo usa `locale: 'en-US'` para escribir las fechas con el teclado y `Input.dispatchDragEvent` para soltar el archivo. `tests/test_api/test_pwa_endpoints.py`: dos casos del encabezado.
