### Estética, etapa 8 (primera parte): la pantalla ya no baja librerías de internet, no dice «HTTP 500» y nada dice «listo» con un bloqueo (06-10)

Es la primera parte de la etapa 8 del plan de estética, «una sola paleta, poco a
poco», aprobado completo por Yesid el 06-10. Tiene lo que había quedado anotado
para esta etapa.

**1. Los gráficos y el Excel ya no se bajan de internet.**
- La pantalla bajaba Chart.js (los gráficos del tablero) y SheetJS (Excel) de
  `cdn.jsdelivr.net` cada vez que se abría. Si la red del hospital no alcanzaba
  ese sitio, salía «No se pudo cargar: el tablero».
- Eso se vio en el contenedor, que no tiene internet. En el PC del hospital
  cargaba: el arreglo es para que no dependa de eso.
- Ahora el propio motor los sirve desde `static/vendor/`:
  - salen del registro oficial de npm, sin tocarlos, y su huella coincide con
    la que publica el registro;
  - `static/vendor/LEEME.md` dice de dónde salieron, su licencia y su huella.
- **Medido en el navegador, sin internet:**
  - Chart.js 4.4.0 carga desde el motor;
  - al entrar no sale ningún aviso de error;
  - el tablero dibuja sus 5 gráficos;
  - no se pidió nada a internet, salvo las letras, que si no llegan se
    reemplazan por las del sistema.
- La prueba del navegador ya no le simula los gráficos a la pantalla. Si algún
  día se vuelven a pedir afuera, el contenedor sin internet lo nota.

**2. Los avisos ya no dicen «HTTP 500» a secas.**
- 66 avisos de la página y 6 de `healthtech.js` decían «HTTP 500» (o 404, o
  502) cuando el servidor no explicaba el error.
- Ahora dicen, en palabras, «el servidor respondió con error 500 sin
  explicación», y si fue un 502, 503 o 504 agregan «(estaba caído o
  reiniciándose)».
- Es la misma función que ya usaba «Analizar», desde el 05-10.
- Quedan algunos que ya dicen qué falló y solo agregan el número entre
  paréntesis, como «No se pudieron cargar las cláusulas (HTTP 500)». Esos
  están bien.

**3. Con un concepto «no listo», el resumen del lote ya no dice «listo».**
- Al terminar «Analizar todos», el resumen ponía el visto bueno verde y «PDF…
  listo para radicar ante la EPS», aunque los conceptos dijeran «⛔ NO LISTO
  PARA RADICAR». Eso va contra lo decidido el 28-09: con un bloqueo, ningún
  indicador dice listo.
- Ahora dice «⚠ Lote completado — 3 dictámenes generados… pero 3 de ellos dicen
  «NO LISTO PARA RADICAR»: ábralos y arregle lo que dice cada uno antes de
  radicar».

**4. El verde de la paleta existía solo de nombre.**
- `--c-verde` se usaba en nueve sitios (la mesa de conciliación, el piloto
  automático, el acta, las medallas del resultado) y nunca estuvo definido.
  Todos caían en un verde de reserva de 3,3 a 1 como letra.
- Ahora está definido:
  - en claro, el mismo verde de «RESPONDIDA» (5,48 a 1);
  - en oscuro, un verde claro;
  - en el papel del resultado, el del claro.
- No se tocó el código de la mesa, que es de otra sesión que la está
  trabajando: el arreglo entra por el color base.

**De paso:** el resumen del lote decía «desplázate con la rueda del mouse».
Ahora dice «desplácese». La prueba del «usted» también busca esas formas.

#### PENDIENTE

- **La sugerencia «aceptar» de la mesa de conciliación sigue en 3,79 a 1.** Usa
  el naranja de la paleta (`--c-amber`), que es el mismo del botón activo del
  menú, el naranja que pidió Yesid. Oscurecerlo cambia todos los naranjas del
  motor; es para decidirlo con él. Va en la segunda parte de esta etapa.
- **«Consulta Normativa» se queda con mayúscula.** Es el nombre propio de la
  pantalla: lo usan el título, el buscador y los mensajes del servidor
  («búsquelo en Consulta Normativa»), con pruebas que lo exigen. Cambiarlo solo
  en el menú lo dejaría disparejo.
- **La mesa avisa mal dos errores** (`toast` con dos datos en vez de tres: «No
  se pudo bajar el soporte», «No se pudo quitar»). Sale el aviso, pero en azul y
  con la palabra «error» como mensaje. Es código de la otra sesión; se le avisa
  a Yesid.
- **Pregunta abierta a Yesid:** ¿el botón «Marcar factura como RESPONDIDA» debe
  esconderse mientras haya conceptos «no listos», como ya pasa cuando falta
  alguno?

#### LO QUE SIGUE

- La segunda parte de la etapa 8: las tarjetas, avisos y botones con los
  colores del sistema de diseño, pieza por pieza, con capturas del antes y el
  después.

#### CHANGELOG

- `static/vendor/chart.umd-4.4.0.js`, `static/vendor/xlsx.full.min-0.18.5.js` y
  `static/vendor/LEEME.md` (nuevos).
- `static/index.html`:
  - Chart.js y SheetJS desde `/static/vendor/`;
  - los 66 `'HTTP ' + r.status` pasan a `_respuestaSinExplicacion(r.status)`;
  - «Error: HTTP» del diagnóstico de proveedores, en palabras;
  - resumen del lote: `_noListos`, sin «listo para radicar» ni el visto bueno
    verde si hay alguno bloqueado;
  - `--c-verde` definido en `:root`, en `body.dark` y en el papel oscuro;
  - «desplázate» pasa a «desplácese».
- `static/healthtech.js`: `_motivoHttp` (usa `window._respuestaSinExplicacion`)
  en sus 6 avisos.
- `tests/test_frontend/test_el_motor_no_depende_de_internet.py` (nueva): ningún
  script de internet; los archivos, tal cual, con su encabezado y su huella.
- `tests/test_frontend/test_el_lote_como_tablero.py`: con un bloqueo, el
  resumen no dice listo.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`:
  - en el código, que no quede «HTTP» a secas y que el verde exista;
  - en el navegador, el resumen del lote con «⚠» si hay «no listos»;
  - el barrido del «usted» atrapa también «desplázate» y parecidos.
- `tests/test_frontend/navegador/pantalla.js`: ya no le simula los gráficos a la
  pantalla.
