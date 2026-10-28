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
- **Si hay algo a medias, espera.** Sale un aviso fijo abajo a la derecha: «↻ El motor se actualizó. La página se recargará sola apenas termine lo que está haciendo», con el motivo y el botón «Recargar ahora». **Ya no hay «Después».** Cuenta como «a medias»:
  - lo que está **corriendo**: un análisis, «Analizar todos», la pregunta a los PDF, un trabajo «por detrás», un archivo que se está subiendo o una respuesta del motor que todavía no llega;
  - lo que está **sin enviar**: texto escrito en un campo (por ejemplo, la glosa pegada en la caja de Analizar) o un archivo escogido que todavía no se mandó;
  - en el motor, **el dictamen que está en pantalla** o una glosa abierta;
  - en la Pre-auditoría, **una ventana abierta** (auditar factura, oficio, generar devolución).
- **Cuándo recarga, si hay algo a medias.** Lo hace apenas eso termina. Si nadie toca la pantalla en **10 minutos** y no hay nada corriendo, recarga igual. Lo que está corriendo nunca se corta solo.
- **La glosa pegada no se pierde.** Antes de recargar, la página guarda lo escrito en la caja de «Analizar glosa». Al volver lo pone otra vez en su sitio y avisa: «El motor se actualizó. Se recuperó lo que había escrito». Lo guardado sirve solo para esa pestaña y por media hora.
- **«Recargar ahora»** recarga en el momento. Si hay algo corriendo, primero pregunta: «Todavía está corriendo: … Si recarga ahora, eso se corta. ¿Recargar de todos modos?».
- **No recarga en bucle.** Si ya recargó por una versión y el motor sigue diciendo la anterior, por esa versión no vuelve a recargar en esa pestaña.
- **La recarga trae los estilos nuevos a la primera.** Las hojas de estilo y el JavaScript ya no salen primero de la copia del navegador: se le pregunta siempre al motor. Si no cambiaron, el motor contesta «sigue igual» y no se bajan otra vez. La copia queda solo para cuando no hay red. Las imágenes y las letras siguen como estaban.
  - Antes de recargar, la página le pide al service worker que se ponga al día.
  - La copia del navegador cambió de nombre (v14), así que cada navegador borra solo la vieja.

**LO QUE TIENE QUE HACER CADA PC LA PRIMERA VEZ (una sola vez).**
Los navegadores todavía tienen el service worker viejo, y ese da los estilos de su copia. Por eso, cuando esta versión llegue al PC de cartera, hay que hacer esto **una sola vez** en cada computador y en cada pestaña abierta del motor o de la Pre-auditoría:
- **Ctrl+Shift+R** (en el teclado en español, **Ctrl+Mayús+R**), o **Ctrl+F5**. Es una recarga «dura»: se salta la copia del navegador y trae todo nuevo.
- Las pantallas que estaban abiertas desde antes van a mostrar todavía el aviso viejo «Nueva versión disponible». Ese botón «↻ Recargar» es una recarga normal: ya deja puesta la recarga sola para las siguientes actualizaciones, pero esa vez pueden salir colores viejos. Por eso conviene la recarga dura.
- Si una pantalla se queda rara: abrir `/reset-sw.html` en el motor, que borra la copia del navegador y vuelve sola a la página.
- Desde ahí, ninguna actualización necesita que nadie haga nada.

Se comprobó en Chromium con el motor de prueba, poniéndole el service worker viejo:
- con el viejo, una recarga normal trajo la hoja de estilos vieja: es la cabecera azul;
- la recarga dura trajo la nueva;
- con el nuevo, la recarga que hace la página sola trajo la nueva a la primera.

**Cómo se comprobó.**
- **La prueba nueva** es `tests/test_frontend/test_la_pagina_se_recarga_sola.py`, con 44 casos. Están en tres partes.
  - **La regla, en node**, con una página y un motor de mentiras: la prueba decide qué versión contesta el motor. Comprueba esto:
    - sin nada a medias, recarga sola con el aviso corto, y primero pone al día el service worker;
    - una sola lectura no basta;
    - con un análisis corriendo espera, y recarga al terminar;
    - con texto sin enviar espera, y «Recargar ahora» guarda la glosa;
    - a los 10 minutos sin tocar nada recarga, pero lo que corre no se corta nunca;
    - lo que ya se envió no cuenta, pero la vista previa que sale sola al escribir tampoco cuenta como enviar;
    - la búsqueda rápida y la clave no cuentan;
    - espera las consultas y las subidas;
    - espera que la persona deje de tocar la pantalla;
    - no recarga si hay código nuevo pero el motor todavía es el viejo;
    - no recarga en bucle;
    - el texto vuelve, y solo a su página;
    - el número de versión solo lo ve el administrador.
  - **El service worker de verdad, en node:** el CSS y el JS salen de la red; sin red, de la copia; las imágenes y las letras, de la copia.
  - **El motor de prueba de verdad, en Chromium**, cambiándole la versión que contesta. Se pegó una glosa y la página esperó, con el aviso fijo y sin «Después». «Recargar ahora» recargó y la glosa volvió a la caja, sin bucle. La glosa recuperada también hizo esperar a la versión siguiente. Con «Nueva glosa», la página recargó sola y trajo la hoja de estilos nueva a la primera. La Pre-auditoría también se recargó sola. En el celular (390 px) el aviso cabe en la pantalla.
- **Cada arreglo se probó también al revés.** Se dañó a propósito y su prueba falló:
  - el CSS otra vez «de la copia primero»: también falla en Chromium, que trae la hoja vieja;
  - el texto sin enviar sin contar;
  - sin la regla del bucle;
  - sin devolver el texto;
  - sin esperar el reinicio del motor;
  - el envío contado a la hora de la consulta y no a la del clic;
  - sin poner al día el service worker.
- **Toda la carpeta `tests/test_frontend/` y las pruebas de la PWA:** 1.947 verdes. Las de otras carpetas que leen estas páginas: 1.930 verdes.
- **Fotos** (carpeta de la sesión): el aviso fijo con la glosa pegada, la glosa recuperada, el «recargando…» y el aviso en el celular.
- **No se corrió** el gate completo (`bash scripts/verificar.sh`), que trae las más de 13.800 pruebas.

**Lo que propuso Claude (Yesid no lo ha visto).** Está en DECISIONES, MP-14:
- el dictamen en pantalla y la glosa abierta cuentan como «a medias»;
- la ventana abierta de la Pre-auditoría también;
- se espera una pausa de 20 segundos sin tocar la pantalla;
- 10 minutos sin tocar nada;
- solo se guarda la caja de la glosa;
- la versión nueva cuenta solo con el motor ya reiniciado;
- «Recargar ahora» pregunta si hay algo corriendo.

**Lo que no ve (para no prometer de más).**
- Lo marcado a mano sin escribir (casillas, listas desplegables) no cuenta como «a medias», salvo la ventana abierta de la Pre-auditoría. Si se contara, cualquier filtro escogido dejaría la página esperando todo el día.
- Una descarga que ya empezó a bajar no se cuenta como corriendo. La protege la pausa de 20 segundos después del clic.
- Si alguien deja una página sin tocar 10 minutos con texto escrito en un campo que no es la caja de la glosa, ese texto se pierde.

#### PENDIENTE
- Que Yesid vea lo que propuso Claude (MP-14) y diga si algo cambia: sobre todo, si el dictamen en pantalla debe hacer esperar la recarga, y los 10 minutos.
- Cada PC: **una recarga dura (Ctrl+Shift+R o Ctrl+F5) la primera vez** que llegue esta versión.
- Correr el gate completo (`tools\VERIFICAR.cmd` o `bash scripts/verificar.sh`) antes de fusionar.

#### LO QUE SIGUE
- Fusionar y, en la actualización siguiente, mirar en el PC de cartera que las pantallas se recarguen solas. Es la prueba con un caso real: hasta hoy solo se probó con el motor de prueba.

#### CHANGELOG
- `static/version-nueva.js` (nuevo): `window.SDS_VERSION` con `corriendo(fn)`, `aMedias(fn)`, `conservar(ids, nombre)`, `revisar()`, `recargarAhora()` y `estado()`.
  - Envuelve `fetch` y `XMLHttpRequest` para contar las consultas en vuelo. Las que escriben y las subidas cuentan siempre; un GET, si pasa de 3 s; una colgada más de 20 min deja de contar.
  - Sigue los campos escritos con eventos de verdad (`isTrusted`). «Enviado» es una consulta que escribe hasta 2 s después de un clic o un Enter, y vale para lo escrito antes de ese clic.
  - La versión nueva es `commit_full` distinto y `proceso_arrancado_en` distinto, visto dos veces seguidas. No cuentan «dev» ni una respuesta vacía.
  - Antes de recargar: `registration.update()` y espera a que el service worker quede activo (tope de 6 s).
  - En `sessionStorage`: `sds_version_campos` (lo escrito) y `sds_version_recargo` (de/a, contra el bucle).
  - Los tiempos se pueden cambiar con `window.SDS_VERSION_TIEMPOS`; solo lo usan las pruebas.
- `static/index.html`: carga el archivo en `<head>`. Se quitaron `_chequearVersionDeploy`, `_mostrarBannerNuevoDeploy` y su llamada desde `checkHealth`. Ahora registra:
  - corriendo: el lote, `PA_CONSULTA`, `btn-analizar` deshabilitado, `POR_DETRAS_OCUPADO` y `#loading`;
  - a medias: `_glosa_id_actual` y `lastResult`;
  - conservar: `f-glosa`.
- `static/preauditoria.html`: carga el archivo y registra `.modal-fondo.on`, al final del script. En medio de las funciones chocaba con `test_atencion_y_prescripcion_en_pantalla.py`, que saca `fDia` del texto.
- `static/importar-masiva.html`, `importar-recepcion.html`, `presentacion-ia.html` y `terapia-fisica-paciente-encamado.html`: cargan el archivo.
- `static/sinac-ux.js`: la búsqueda rápida lleva `data-version-ignora`.
- `static/sw.js`: el caché pasa a `hus-glosas-v14`. Lo `.css`, `.js` y `.mjs` de `/static/` va red-primero con `cache: 'no-cache'`; si la red falla o el motor contesta con error, sale la copia. Imágenes y letras siguen del caché primero.
- `tests/test_frontend/test_la_pagina_se_recarga_sola.py` (nuevo, 44 casos). La prueba de Chromium corre con `PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS=1`; sin eso, Playwright no ve lo que pide el service worker.
