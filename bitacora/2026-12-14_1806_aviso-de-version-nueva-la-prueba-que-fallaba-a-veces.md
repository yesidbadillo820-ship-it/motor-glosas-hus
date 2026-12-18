### Aviso de versión nueva: la prueba que fallaba a veces (14-12)

**Qué es.** Cuando sale una versión nueva del motor, la página lo avisa y se recarga
sola. Si la persona tiene algo en pantalla, como una glosa ya analizada, la página
espera a que pase un rato sin que nadie la toque. Una prueba comprueba eso en un
navegador de verdad, con varios pasos:

- abre la página y analiza una glosa;
- hace que «llegue» una versión nueva;
- mira que el aviso no tape los botones y que se pueda minimizar;
- comprueba que la página se recargue sola cuando ya nadie la toca.

**Qué pasaba.** La prueba del dictamen en pantalla de escritorio
(`dictamen_escritorio`) falló en las dos verificaciones completas del PR #1526, el de
Mutual Ser, y sola pasaba. El defecto era de la prueba, no del motor:

- La prueba movía la rueda del ratón **una sola vez**, justo antes de que llegara la
  versión nueva, y después no tocaba nada más. En la prueba, el tope «sin tocar nada»
  es de 15 s; en la vida real es de 10 minutos.
- Con el equipo muy cargado, a la página le tomaba tiempo darse cuenta de la versión
  nueva: preguntarla, confirmarla y actualizar el service worker. A la prueba también
  le tomaba tiempo medir y tomar la foto. Entre las dos cosas se gastaban los 15 s.
- En la primera verificación el aviso salió. Cuando la prueba fue a hacer clic en
  «minimizar», la página ya se estaba recargando: «element was detached… navigated
  to /clasica?embebida=1».
- En la segunda verificación, cuando la página se dio cuenta de la versión nueva ya
  habían pasado los 15 s. Recargó de una vez, sin mostrar el aviso, y la prueba se
  quedó esperándolo: «Timeout 20000ms… #sds-version-aviso».
- En los dos casos la página hizo lo correcto, porque nadie la había tocado en 15 s.

**Qué se arregló.** Ahora la prueba hace lo que haría una persona que está leyendo:

- mueve la rueda cada 2 s mientras espera el aviso;
- la mueve otra vez antes de medir y antes de cada clic;
- así, los 15 s solo corren al final, cuando de verdad nadie toca nada;
- el «esperó» se cuenta desde el último toque.

No se cambió nada del motor ni de la página.

**Cómo se comprobó.** La falla se reprodujo a propósito: la prueba se corrió con la
página demorando a propósito la respuesta a «¿qué versión hay?».

| Demora | Prueba vieja | Prueba nueva |
|---|---|---|
| 4,5 s | pasó | pasó |
| 7 s | falló, con el mismo error de la segunda verificación | pasó |
| 7,9 s | — | pasó |
| 9,5 s | falló | falló |

Con 9,5 s no puede pasar ninguna de las dos, y está bien que sea así: la página no le
cree a una respuesta que tarda más de 8 s y la toma como si no hubiera llegado. Por
eso nunca se entera de la versión nueva. Ese caso no le puede pasar a la prueba de
verdad: 7,9 s es lo más lento que la página acepta, y con eso el arreglo pasa.

- El archivo de pruebas completo: pasaron las 75 pruebas, en 3 minutos.
- La verificación completa no alcanzó a correr el 14-12: el arreglo quedó quieto,
  porque Yesid pidió dejar lo demás («el resto déjalo») y trabajar solo en su Excel y
  en COOSALUD. Se subió el 17-12 (más abajo).

**De paso.** En la segunda verificación también falló una vez la prueba de
«importar recepción»: terminó la importación y la página no se recargó. La prueba no
decía por qué, y no se pudo reproducir. Se le agregó que, si vuelve a fallar, diga
qué estaba esperando la página.

**De paso, en el robot de COOSALUD.** Dos comentarios de los lanzadores decían que
los acuses se «copian» al ENV. Desde la v8 se pasan, así que se corrigieron:
`tools/RADICAR_COOSALUD.cmd`, renglones 16 y 17, y `tools/RADICAR_COOSALUD_TODO.cmd`,
renglón 5. Este pendiente venía de la nota de Mutual Ser del 14-12.

**El robot de Yesid no arrancó (17:55).** Yesid corrió el robot de COOSALUD con la
opción 0, sobre las facturas del disco E que se dejaron listas en
`D:\USUARIO CARTERA\Documents\RADICACION COOSALUD 14-12-2026`. Salió esto: «No
arranco: ya hay otra ventana 1 de 1 corriendo».

- El robot tiene un candado en la carpeta de salida
  (`RADICACION COOSALUD 10-12-2026\VENTANAS\ventana_1de1.candado`). Windows lo suelta
  solo cuando se cierra la ventana que lo tiene, así que había otra ventana del robot
  viva, la que trabaja sobre \\prime.
- Se le explicó a Yesid cómo encontrarla y cerrarla. Lo que ya envió queda anotado, y
  un envío cortado a la mitad se busca primero en el portal antes de mandarlo otra vez.
- También se le pasaron dos comandos de PowerShell, en sesión normal: uno para ver
  qué robot quedó corriendo escondido y otro para cerrarlo.
- Su PC todavía tenía la v7, la que copia los acuses. La v8 se baja sola y saca de
  DESCARGAS DE ACUSE lo que la v7 haya copiado.

**Lo que pasó después con lo demás de ese día:**
- Las otras cuatro pruebas que fallaron el 14-12 con el equipo cargado (dos de las
  fotos de la entrada y dos del clic en «Buscar» del robot de Nueva EPS) se arreglaron
  esa misma noche en otro chat:
  `bitacora/2026-12-14_1900_fotos-de-la-entrada-y-robot-nueva-eps-con-el-equipo-cargado.md`.
- La radicación de las facturas del disco E siguió en las notas de COOSALUD del 15-12 y
  del 16-12 (`bitacora/2026-12-15_1315_…` y `bitacora/2026-12-16_0900_…`).

**17-12-2026: se sube el arreglo.** La batería de ese día (main 1379dfae con los PR
#1553 y #1554 en su versión 8) salió ROJA por esta misma prueba: las dos de
`dictamen_escritorio`, con «Timeout 20000ms… #sds-version-aviso», igual que en la
segunda verificación del 14-12. La siguiente, con la versión 9 de esos PR, salió VERDE:
la falla va y viene según la carga del equipo. Yesid contestó «Subir arreglo prueba».

- El arreglo se montó sobre main 1379dfae. La prueba había cambiado en main el 14-12
  (`edf27453`: cada guion corre una vez por corrida), y el arreglo entró sin choques.
- **Se reprodujo otra vez, ya sobre main.** La respuesta a «¿qué versión hay?» se armó
  al preguntar y llegó 7,9 s después, como la de un servidor lento. Se corrió solo el
  escenario `dictamen_escritorio`, en una copia temporal del módulo que se borró al
  terminar. En la función `contexto` del guion, la ruta `**/sistema/version` quedó así:
  `const v = JSON.stringify(estado.version); await espera(7900); r.fulfill({ body: v })`.

| Vez | Prueba vieja (main) | Prueba nueva |
|---|---|---|
| 1.ª | falló: «Timeout 20000ms… #sds-version-aviso» | pasó |
| 2.ª | falló, igual | pasó |

- Con 7 s, y la versión leída al final de la espera, la prueba vieja pasó: la falla
  depende de en qué punto de una pregunta cambia la versión. Por eso en la batería
  falla unas veces sí y otras no.
- El archivo de pruebas completo, con el arreglo: pasaron las 75, en 3 minutos.
- `ruff format` y `ruff check --select F,W6`: limpios.
- Mientras tanto, a la 1:00 p. m., Yesid fusionó del #1552 al #1555 (entre ellos el #1553
  y el #1554). Se trajo main 25798167 a esta rama, sin choques. Así, la rama quedó igual
  al árbol que arma GitHub al fusionar este PR (`84489d33`), que es el que se verificó.
- La verificación completa (`bash scripts/verificar.sh`) sobre main 25798167 más este
  arreglo (17-12-2026, de 18:14 a 18:54 UTC) salió **ROJA por 14 de 41.457 pruebas**,
  todas de navegador. Al contenedor se le acabó la memoria:
  - el sistema cerró Chrome cinco veces entre las 18:39 y las 18:44 UTC («Target
    crashed»), y el servidor de prueba dejó de contestar («page.goto: Timeout 30000ms»);
  - los cuatro trabajadores usaban entre 2,3 y 3,8 GB cada uno, y `CLAUDE.md` dice cerca
    de 1,6 GB. Puede haber pesado también que Claude leía en esos minutos, en el mismo
    contenedor, los Excel de la corrida de las 205.
  - Entre las 14 estaban las dos del aviso de versión, pero no por lo que arregla este PR
    («Timeout 20000ms… #sds-version-aviso»): ni siquiera alcanzaron a abrir la página.
  - Corridas solas, de 18:56 a 19:02 UTC, **pasaron las 14**.
- A la 1:40 p. m., Yesid fusionó además el #1557, de OpenCode (SIMED y el «Enviar
  igual» de FAMISANAR, G-79). Se trajo main 14b94e57 a esta rama, sin choques.
- La batería completa otra vez, sobre main 14b94e57 más este arreglo (commit
  e8f2a2ff), con 3 trabajadores en vez de 4 para que quepa en la memoria
  (`PYTEST_XDIST_AUTO_NUM_WORKERS=3`, sin cambiar `scripts/verificar.sh`): **VERDE**.
  41.374 pruebas pasaron, 95 se saltaron y ninguna falló (17-12-2026, de 19:07 a 19:41
  UTC, 34 minutos). La cobertura de `glosa_service.py` quedó en 88,64 %, sobre su piso
  de 88,30 %. Esta vez el sistema no cerró ningún Chrome.
- **Fusionado.** Yesid fusionó el PR el 18-12-2026 a las 8:41 a. m. (main `0fd4d6db`).
  Antes de este habían entrado del #1558 al #1563: cinco el 17-12, entre las 2:26 y las
  5:15 p. m., y el #1562 el 18-12 a las 8:40 a. m. La batería VERDE no los incluía.
  Cuatro de ellos (#1558, #1561, #1562 y #1563) también cambiaron
  `docs/DECISIONES_DEL_AUDITOR.md`, igual que este. Por eso, después de fusionar, se
  revisó main:
  - en DECISIONES no se pisaron: P-338, P-339, P-340, NE-23, G-78 y G-79 están una sola
    vez, y pasó la prueba que vigila que el registro no repita números;
  - de lo que entró después de la batería, lo único de la página es
    `static/v2/v2-bandeja.js`, y no pregunta la versión por su cuenta;
  - sobre `0fd4d6db` pasaron las 75 pruebas del aviso (3 minutos) y las 271 del
    registro, la bitácora y NUEVA EPS (1 minuto).

  La batería completa no se volvió a correr sobre ese main.

#### PENDIENTE

- **Importar recepción:** si vuelve a fallar, el mensaje ya dice qué esperaba la
  página. Con eso se arregla la causa. El 17-12 falló con «la página esperaba: None»,
  pero en la caída por memoria, cuando la página ni siquiera cargaba: no cuenta como la
  falla de antes. Corrida sola, pasó.

#### LO QUE SIGUE

- Si la prueba del aviso vuelve a fallar en una batería, mirar primero si el aviso
  tardó más de 30 s en salir: ese es el tope nuevo, y el error lo dice.
- Si la batería del contenedor se vuelve a quedar sin memoria, correrla con
  `PYTEST_XDIST_AUTO_NUM_WORKERS=3 bash scripts/verificar.sh`: el 17-12 tardó 34
  minutos y no se cayó nada. `CLAUDE.md` dice que cada trabajador usa cerca de 1,6 GB;
  ese día usaron de 1,9 a 3,8 GB cada uno.

#### CHANGELOG

- `tests/test_frontend/test_la_pagina_se_recarga_sola.py`, escenario
  `dictamen_en_pantalla`:
  - función `toque()`, que mueve la rueda y guarda la hora del último toque;
  - toca cada 2 s mientras espera `#sds-version-aviso`, con un tope de 30 s y un
    error claro si no sale;
  - toca otra vez antes de medir, antes del clic en «minimizar» y antes de medir
    minimizado;
  - `espero` se cuenta desde el último toque.
- Mismo archivo, escenario `importar_recepcion`: si no recarga, guarda
  `decision_final` (lo que estaba esperando la página), y la prueba lo muestra.
- `tools/RADICAR_COOSALUD.cmd` y `tools/RADICAR_COOSALUD_TODO.cmd`: los comentarios
  dicen «pasa» en vez de «copia». Siguen en CRLF.
- No hubo ningún cambio en `static/` ni en `app/`.
