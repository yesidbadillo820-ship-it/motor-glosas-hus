### pagina de venta en el celular y con las letras del motor (04-12)

La página de venta «Glosas a tiempo» (`static/glosas-a-tiempo.html`) quedó rehecha
para vender y para verse bien en el celular. Lo que cambió:

- **El diseño.** La página pasó de una hoja de texto a una página de venta: el
  tablero de vencimientos con el reloj del día en el inicio, la franja de cifras,
  la banda con foto, el problema en tres puntos, el simulador de plazos (con
  descarga del archivo de calendario), la calculadora de plata en riesgo, las tres
  pestañas del sistema (bandeja, escrito, tablero), los planes, el caso del 17 de
  noviembre con sus contadores, el encaje sí/no, la confianza y los límites, los
  entregables, nueve preguntas y el contacto.
- **Fotos propias.** `static/img/escritorio-cartera.jpg` y
  `static/img/calendario-plazos.jpg`, guardadas en el repositorio (no se traen de
  afuera).
- **Las letras del motor.** Ya no se piden a Google Fonts: se usan Source Serif
  Pro para los títulos, Inter para el texto y JetBrains Mono para las cifras, las
  mismas de `static/fuentes/`. Es la misma razón del 03-12: la página dice que
  trata los datos según la Ley 1581 de 2012, y Google recibía la IP de cada
  visitante.
- **El contacto, de un solo sitio.** El WhatsApp y el correo salen del `ld+json`
  (`id="datos-del-servicio"`); el número y el correo están escritos una sola vez
  en el archivo.
- **Foco visible.** Quien navega con el teclado ve dónde está: anillo azul en lo
  claro y blanco en lo oscuro, incluido el campo de fecha, que tiene sus tres
  casillas adentro.
- **La calculadora, con tres veredictos.** «Alcanza con holgura» (5 días hábiles
  o más de margen), «Alcanza, pero justo» y «No alcanza», con el margen dicho en
  días. El rótulo pasó a «Valor a responder por día hábil», que es lo que calcula.
  La plata sale con el formato único del portal (`window.SDS_FMT`, de
  `static/sinac-ux.js`).
- **El celular.** Se midió a 320, 360, 390 y 768 px de ancho: nada se sale de la
  pantalla. Se arreglaron el tablero del inicio, las tres pestañas (ahora en una
  sola fila), la tabla de la bandeja, la calculadora (que se cortaba 60 px), las
  fechas del simulador y la barra fija de WhatsApp.
- **Limpieza.** Se quitaron las clases de CSS que ya no se usaban (`.wrap-narrow`,
  `.small`, `.center`, `.hero h1 .tenue`, `.prob-dato`, `.reloj-caso`) y la clase
  `barra-titulo`, que estaba en el HTML sin ninguna regla.

La prueba `tests/test_frontend/test_la_landing_glosas_a_tiempo.py` se reescribió
para la página nueva: nada de afuera, las letras del motor, el contacto, la
calculadora, el simulador de plazos, las pestañas, el teclado y el celular.

#### PENDIENTE

- **P-204, sin decidir:** de quién es el programa, con qué nombre se vende y qué
  pasa con los datos de pacientes. La página no se publica hasta resolverlo.
- Decidir si esta página reemplaza a la anterior o si se queda como la página de
  venta y la otra se retira.
- Las dos fotos son generadas. Si Yesid consigue fotos reales de la oficina o del
  equipo, se cambian por esas.

#### LO QUE SIGUE

- Probar en un celular de verdad: el tacto, el teclado y la descarga del archivo
  de calendario. Aquí solo se midió con el ancho simulado en el navegador.
- Correr el gate completo en el PC (`tools\VERIFICAR.cmd`).

#### LA PRUEBA CORRIÓ DE VERDAD (04-12, tarde)

La prueba de la landing ya no se salta: se instaló Playwright con su Chromium en
el espacio de trabajo y corre en Chromium de verdad. Las 24 comprobaciones pasan
(nada de afuera, letras del motor, contacto, calculadora, simulador, pestañas,
teclado y celular a 360, 390 y 768 px).

Lo único que falló al principio fue la prueba misma: recorría 30 tabulaciones y
esperaba llegar a las preguntas del final, que quedan más abajo. Ahora recorre
60 y sí las alcanza.

Para que Chromium abriera en este espacio (sin permisos de administrador) hubo
que bajar aparte las bibliotecas del sistema y las letras de fontconfig, y
apuntarle `LD_LIBRARY_PATH`, `FONTCONFIG_FILE` y `XDG_DATA_DIRS`. Sin las letras
del sistema, el campo de fecha tumbaba la página en el navegador. Eso es de este
espacio, no del repositorio: en el PC de cartera no hace falta.

#### EL CI YA INSTALA EL NAVEGADOR (04-12, tarde)

Yesid: «En GitHub la prueba de la landing se va a seguir saltando porque el flujo
de CI no instala Playwright ni Chromium. Revisa el workflow y haz que se instale».
Tiene razón: el flujo no lo instalaba, así que allá la prueba se saltaba siempre y
el verde del CI no decía nada de la página.

Qué se hizo:

- `.github/workflows/ci.yml`: un paso `actions/setup-node` (node 22) antes de
  preparar las herramientas. Va en el flujo y no se deja a la imagen del runner,
  porque esa cambia sola.
- `scripts/preparar_entorno_pruebas.sh`: sección nueva «Playwright con su
  Chromium». Si falta el paquete lo instala (`npm install -g`) y luego deja el
  navegador con sus bibliotecas del sistema (`install --with-deps chromium`). Es
  el mismo script del CI y del gate local, así que también sirve en el PC.
- La «Comprobación» del final: en el CI (donde va
  `EXIGIR_HERRAMIENTAS_DE_PRUEBA=1`) que falte el navegador es un FALLO; en un PC
  sin node es apenas un aviso y el gate no se pone rojo por eso.
- `tests/test_frontend/test_la_landing_glosas_a_tiempo.py`: si no hay navegador,
  la prueba se salta en un PC y FALLA en el CI, con la misma regla que ya usan
  LibreOffice y extract-msg. Un `skip` pelado era justo lo que dejaba pasar el
  verde sin haber mirado la página.

Comprobado aquí: el script es sintaxis válida, la sección nueva corre y avisa sin
romper cuando no puede instalar, `ci.yml` sigue siendo YAML válido y la prueba de
la landing pasa 24 de 24.

#### UNA SOLA VEZ SE PRUEBA EL NAVEGADOR (04-12, tarde)

Yesid: «Simplifica la preparación del navegador en
`scripts/preparar_entorno_pruebas.sh`: hoy Chromium se prueba dos veces, una para
decidir qué instalar y otra al final. Deja una sola comprobación y vuelve a
correr la prueba de la landing».

Así estaba: `navegador_abre()` en la sección de instalación (para decidir si
bajaba el navegador o las bibliotecas) y otra vez en la «Comprobación» del final,
con el mismo guion escrito dos veces en dos lenguajes; si una de las dos veía algo
distinto, el script se contradecía.

Ahora: abre el navegador UNA sola vez, al final de la sección, y su resultado
queda en `MOTIVO_NAVEGADOR`. La «Comprobación» lee ese motivo y no vuelve a abrir
nada: en el CI sigue siendo FALLO y en un PC aviso, igual que antes.

Las bibliotecas del sistema se piden SOLO cuando falta el navegador. Se le
pregunta a Playwright por la ruta de su ejecutable y, si ya está en el disco, no
se toca apt-get; si falta, se baja con todo y bibliotecas (`install --with-deps
chromium`), y donde no hay permiso de administrador se baja solo el navegador.

Esto último se corrigió el mismo día, a pedido de Yesid: la primera versión
corría `install --with-deps chromium` en CADA corrida, así que apt-get trabajaba
aunque el navegador ya estuviera — justo lo que el comentario del script decía
que no pasaba. La comprobación única no se tocó.

Comprobado: sintaxis válida; con el navegador bajado la sección dice «El
navegador ya está bajado: no se toca apt-get» y luego «el navegador abre», sin
usar apt; con un Playwright de mentira sin navegador sí llama a `install
chromium`; con las bibliotecas del sistema el navegador abre de verdad y sin
ellas dice el motivo y no rompe; la «Comprobación» sale en rojo con
`EXIGIR_HERRAMIENTAS_DE_PRUEBA=1` y en aviso sin él; y la prueba de la landing
pasa 24 de 24.

OJO: los chequeos del PR #1418 salieron en ROJO porque GitHub no arrancó ningún
trabajo —«recent account payments have failed or your spending limit needs to be
increased»—. Eso es facturación de la cuenta, no el código: hay que revisar
Settings → Billing & plans. Hasta que se arregle, ningún PR de este repositorio
corre sus pruebas.

#### LA PRUEBA LE PIDE LA PÁGINA AL MOTOR, NO A SÍ MISMA (04-12, noche)

Yesid: «Haz que la prueba de la landing pida la página a la aplicación de
verdad, no solo desde los archivos que ella misma sirve, para que no pueda estar
en verde con la página rota por una ruta, una letra o un tipo de contenido mal
puestos».

Así estaba: la prueba levantaba Chromium y contestaba ELLA MISMA cada pedido,
leyendo los archivos de `static/` y devolviéndolos desde un dominio inventado
(`motor.prueba`). Nunca pasaba por el motor. Podía estar en verde con el motor
devolviendo 404 en la página, sin servir una letra, o sirviendo un `.js` con otro
tipo de contenido — y con `X-Content-Type-Options: nosniff`, que el motor manda en
toda respuesta, un `.js` con el tipo equivocado ni siquiera se ejecuta.

Ahora: la prueba levanta el motor de verdad (`app.main:app`) en un puerto libre
de la máquina, con uvicorn y sus capas, y le pide todo por HTTP. El guion del
navegador ya no sirve archivos: solo cierra la puerta a lo de afuera (lo que la
prueba vigila desde el principio) y deja pasar lo del motor. La prueba nueva
(`TestLoQueSirveLaAplicacion`) exige tres cosas: la página sale 200 y como
`text/html`; cada archivo que pide sale 200 y sin pedidos fallidos; y el CSS y el
JavaScript salen con su tipo.

Comprobado aquí: la prueba pasa 27 de 27 (eran 24); arrancando el mismo motor a
mano, la página sale `200 text/html`, `sinac-ux.js` sale `200 text/javascript` con
`no-cache`, `fuentes.css` sale `200 text/css` y una ruta inventada sale 404 — o
sea que si un archivo deja de servirse, la aserción de 200 lo ve. `ruff` de lint
y de formato, en verde.

#### EL PUERTO SE LEE DEL MOTOR, NO SE APARTA ANTES (04-12, noche)

Yesid: «En la prueba de la landing, levanta el motor con el puerto 0 y lee el
puerto real cuando ya está arrancado, en vez de reservar uno y soltarlo antes,
para que no quede una carrera que la pueda poner en rojo de vez en cuando en el
CI».

Así estaba: la prueba le pedía al sistema un puerto libre, lo soltaba y se lo
entregaba a uvicorn. Entre soltarlo y que el motor lo tomara pasaban unos
milisegundos; si otro programa se quedaba con ese puerto en ese hueco, uvicorn
no arrancaba y la prueba caía sin que hubiera nada roto.

Ahora: se le pide al motor el puerto 0, que quiere decir «escoge tú uno libre»;
el sistema se lo da en el mismo instante en que lo abre, sin hueco. Cuando el
motor avisa que ya arrancó, la prueba lee de él el puerto que le tocó
(`servidor.servers[0].sockets[0].getsockname()`) y arma con ese la dirección.

Comprobado: la prueba pasa 27 de 27 y `ruff` de lint y de formato, en verde. El
CI sigue sin arrancar por la facturación de GitHub, así que allá no se ha
corrido todavía.

#### LOS DEMÁS MOTORES DE PRUEBA TAMBIÉN DEJAN SU PUERTO ESCRITO (04-12, noche)

Yesid: «En las otras pruebas del navegador también se aparta un puerto y se
suelta antes de arrancar el motor, con la misma carrera que acabo de quitar en
la landing. Revísalas y aplícales la misma idea donde se pueda, y vuelve a
correr la prueba de la landing».

Así estaban cinco pruebas del navegador:
`test_todo_se_lee_y_se_entra_sin_estorbos.py`, `test_la_pagina_se_recarga_sola.py`,
`test_preparar_paquete_en_la_pantalla.py`,
`test_radicacion_y_plazos_como_asistente.py` y
`test_la_bandeja_recuerda_donde_estaba.py`. Todas pedían un puerto libre, lo
soltaban y se lo pasaban al motor de prueba (`navegador/motor_*.py`), que es otro
proceso; en ese hueco otro programa podía quedarse con el puerto y el motor no
arrancaba.

Ahora: la prueba le pasa «0» al motor y espera a que él escriba el puerto que le
tocó en `<carpeta>/puerto.txt`. El motor lo hace desde un solo lugar nuevo,
`navegador/arranque.py` (su función `servir`), que usan los cuatro motores de
prueba; ahí el puerto lo escoge el sistema al abrir y se escribe el que fue.
También se fue `_puerto_libre()` de las pruebas, que ya no hace falta.

Quedan como estaban, porque ya escogen el puerto sin hueco:
`tests/correo_falso.py` (el servidor de correo y el Google de mentira, con el
puerto leído del propio servidor) y `puerto_cerrado()`, que a propósito aparta y
suelta uno para probar «sin conexión».

Comprobado aquí: la landing pasa 27 de 27; `test_preparar_paquete_en_la_pantalla.py`
pasa 18 de 18 y `test_la_bandeja_recuerda_donde_estaba.py` 34 de 34 (los dos
arrancan su motor por el camino nuevo); un `motor_de_prueba.py` arrancado a mano
con puerto 0 dejó `puerto.txt` con 45943 y la página salió 200 `text/html`; y
`ruff` de lint y formato, en verde. El CI sigue sin arrancar por la facturación
de GitHub, así que allá no se ha corrido todavía.

Después se corrieron completas las tres que habían quedado sin correr, para
confirmar que también arrancan con el puerto 0 y `puerto.txt`:
`test_la_pagina_se_recarga_sola.py` pasa 74 de 74 (3 minutos),
`test_todo_se_lee_y_se_entra_sin_estorbos.py` 33 de 33 (2 minutos y medio) y
`test_radicacion_y_plazos_como_asistente.py` 25 de 25 (17 segundos). Ninguna se
saltó por falta de navegador: corrieron con node y el Chromium de Playwright.

#### CHANGELOG

- `static/glosas-a-tiempo.html`: página reescrita, letras del motor, contacto
  desde el `ld+json`, foco visible, tres veredictos y los arreglos del celular.
- `static/img/escritorio-cartera.jpg`, `static/img/calendario-plazos.jpg`: fotos
  nuevas.
- `tests/test_frontend/test_la_landing_glosas_a_tiempo.py`: prueba reescrita para
  la página nueva; el recorrido del teclado pasa de 30 a 60 tabulaciones; sin
  navegador se salta en un PC y falla en el CI.
- `.github/workflows/ci.yml` y `scripts/preparar_entorno_pruebas.sh`: el CI
  instala Playwright con su Chromium.
- `tests/test_frontend/test_la_landing_glosas_a_tiempo.py`: la prueba levanta el
  motor de verdad y le pide la página y sus archivos; tres casos nuevos que
  exigen 200, tipo de contenido correcto y ningún pedido fallido.
- `tests/test_frontend/test_la_landing_glosas_a_tiempo.py`: el motor arranca con
  el puerto 0 y la prueba lee el puerto real cuando ya está arriba, sin apartar
  uno antes y dejar la carrera.
- `tests/test_frontend/navegador/arranque.py` (nuevo): los motores de prueba
  reciben el puerto 0 y dejan el que les tocó en `puerto.txt`.
- `tests/test_frontend/navegador/motor_de_prueba.py`,
  `motor_de_la_bandeja.py`, `motor_del_asistente.py` y
  `motor_de_los_paquetes.py`: arrancan con `arranque.servir`.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`,
  `test_la_pagina_se_recarga_sola.py`, `test_preparar_paquete_en_la_pantalla.py`,
  `test_radicacion_y_plazos_como_asistente.py` y
  `test_la_bandeja_recuerda_donde_estaba.py`: leen el puerto de `puerto.txt` y se
  fue `_puerto_libre()`.
