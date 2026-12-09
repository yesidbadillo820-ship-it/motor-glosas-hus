### SIIFA: lo que ya tenía respuesta no se cuenta como error (07-12)

Yesid: «Haz esta tarea aquí: "Que el bot de SIIFA no cuente como error lo ya
respondido"».

**Qué pasaba.** SIIFA no deja cambiar una respuesta. Cuando el bot manda una y
ese seguimiento ya tiene otra, SIIFA contesta «ya tiene un registro previo de
respuesta y no se puede modificar». El bot lo anotaba como `ERROR`, terminaba
con «Hubo errores — revisar el CSV y reintentar», y en cada reintento volvía
a salir igual, aunque no hubiera nada que hacer.

**Caso real: el cargue del ISABU de hoy.** De unas 54.000 respuestas, 4
quedaron así: la glosa 26718769 (ISFE7178792) y las devoluciones 16093708,
17769641 y 14028195. Las tres devoluciones salieron así desde el primer
intento, entre las 10:59 y las 11:03, los minutos en que SIIFA se quedó sin
conexiones a su base de datos.

**Lo que hace ahora el bot (`tools/responder_glosas_siifa.py`):**
- **Ese rechazo ya no es un error.** En el reporte queda con un estado propio,
  `YA_TENIA_RESPUESTA`, y con lo que dijo SIIFA.
- **El final separa las dos cuentas:** «Terminado: 12256 OK, 0 con error, 2 que
  SIIFA ya tenía respondidas». «Hubo errores» solo sale si hay errores de
  verdad.
- **Al relanzar no las vuelve a mandar,** ni con el mismo comando ni con
  `--saltar-csv`. También reconoce los reportes de antes, donde quedaron como
  `ERROR` con ese mensaje.
- **Un error de verdad sigue siendo error.** La devolución 16679054, que no
  entró por la caída de SIIFA, sigue saliendo como `ERROR` y entra al
  reintentar.
- **No se anota como `OK`, porque no se sabe de quién es la respuesta que
  quedó.** Lo más común es que sea la del bot: la respuesta entró, SIIFA se
  demoró en confirmar, el bot la mandó de nuevo y ahí SIIFA contestó que ya la
  tenía. Así pasó en Socorro el 18 y 19-08-2026 con 756, y al verificar SIIFA
  las tenía todas. Pero también puede ser la de alguien que la respondió a
  mano.
- **El bot deja escrito el comando para comprobarlas.** Es el verificador con
  una opción nueva, `--solo-ya-tenian`, que pregunta nada más por las facturas
  de esas respuestas (no por todo el cargue) y saca una hoja corta,
  `ya_tenian_respuesta_<reporte>.xlsx`.

**Los otros tres que leen el reporte quedaron de acuerdo:**
- el verificador (`siifa_verificar_cargue.py`) las comprueba: compara el
  código y la fecha con lo que se mandó y muestra el texto que quedó;
- el corrector (`siifa_corregir_rechazadas.py`) ya no las arma para volver a
  subir;
- el informe del cargue (`siifa_informe_del_cargue.py`) sigue igual: cuenta lo
  que SIIFA tenga.

Qué quiere decir cada estado quedó escrito una sola vez, en
`tools/siifa_estados.py`, y los cuatro lo leen de ahí.

**Cómo se probó.**
- 23 pruebas nuevas, con los dos mensajes reales de SIIFA (el de glosa y el
  de devolución). Una corre el comando tal cual lo deja escrito el bot.
- El arreglo se rompió a propósito de 30 maneras y las pruebas las notaron
  todas.
- Ensayo con los tres reportes reales de hoy (PARTE_2, PARTE_3 y PARTE_4)
  contra un SIIFA de mentira: en la PARTE_3 lee 12.256 cargadas y 2 que SIIFA
  ya tenía, al relanzar no manda ninguna y termina con «0 OK, 0 con error»;
  en la PARTE_2 manda solo la que de verdad faltaba.
- Control de calidad completo (`bash scripts/verificar.sh`): VERDE, 38.070
  pruebas, sobre el mismo commit que se subió.

**Lo que no está comprobado.**
- No se ha corrido contra SIIFA de verdad: eso solo se puede hacer desde el
  PC de cartera.
- El verificador compara el código y la fecha, no el texto. Si alguien
  respondió a mano el mismo día y con el mismo código, hay que leer el texto
  en la columna `OBSERVACION_EN_SIIFA`.
- De las 4 del ISABU, sigue sin confirmarse que la respuesta que quedó sea la
  del archivo. Lo que sí se vio: en el informe de pendientes de SIIFA de las
  11:56 ya no figura ninguna de las cuatro.

**Fusionado (09-12).** El auditor fusionó el PR #1442. Con el código ya
fusionado se ensayaron los comandos de comprobación, con los archivos reales
del 07-12 y un SIIFA de mentira:
- del reporte real de la PARTE_3 salen las 2 devoluciones (16093708 y
  17769641) y del de la PARTE_4 sale la 14028195; solo se consultan sus
  facturas;
- para la glosa 26718769 se armó un reporte con la forma del real, porque el
  de POR_APROBAR no se tiene en el chat;
- si la respuesta que quedó fuera de otro (otro código, otra fecha), la hoja
  dice «REGISTRADA CON DIFERENCIAS».

Se le pasaron al auditor los tres comandos para el PC.

**Lo que se vio en el ensayo.** El archivo de devoluciones del ISABU iba sin
fecha de respuesta, porque el bot puso la del día. En esas, el verificador
solo compara el código, y aun así el aviso final dice «el código y la fecha
que quedaron son los de este archivo».

#### PENDIENTE
- El resultado de los tres comandos de comprobación en el PC: las hojas
  `ya_tenian_respuesta_*.xlsx` de las 4 del ISABU.
- Corregir el aviso final de `siifa_verificar_cargue.py --solo-ya-tenian`:
  cuando el archivo va sin fecha, que diga que solo se comparó el código. Va
  con el próximo cambio del bot de SIIFA; no justifica un PR solo.

#### LO QUE SIGUE
- Probar en un cargue de verdad que el final diga «N que SIIFA ya tenía
  respondidas» y que el comando que deja escrito funcione tal cual.

#### CHANGELOG
- `tools/siifa_estados.py` (nuevo): los estados del reporte y qué quiere decir
  cada uno. Sin dependencias.
- `tools/responder_glosas_siifa.py`: estado `YA_TENIA_RESPUESTA`; `procesar()`
  devuelve tres cuentas (OK, error, ya tenían) y recibe `ya_tenian`;
  `leer_previos()` e `ids_que_no_se_mandan()` devuelven las cargadas y las que
  SIIFA ya tenía por separado; `retomar_reporte()` devuelve las dos; el
  mensaje final y el comando de comprobación. Se quitó `ESTADOS_TERMINALES`.
- `tools/siifa_verificar_cargue.py`: `ids_del_reporte(ruta, solo_ya_tenian)`
  y la opción `--solo-ya-tenian` (exige `--reporte`).
- `tools/siifa_corregir_rechazadas.py` y `tools/siifa_informe_del_cargue.py`:
  leen los estados de `siifa_estados.py`.
- `tools/README_siifa.md` (tabla de estados) y
  `docs/CARGUE_SIIFA_PASO_A_PASO.md` (paso 6).
- Pruebas: `tests/test_tools/test_siifa_estados.py` (nuevo) y casos nuevos en
  las de los cuatro lectores.
