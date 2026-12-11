### OBJECIONES DGH: «error inesperado» con el export que trae «SERVICIOS DE FACTURAS DGH» (10-12)

**Lo que reportó Yesid (10-12, a las 4:07 p. m.).** En la pantalla de
OBJECIONES para DGH, al subir los archivos de un lote, le salió: «No se armó el
archivo de OBJECIONES: el motor tuvo un error inesperado con estos archivos. No
quedó nada para subir a DGH».

**Lo que mostró el registro.** Se le pasó un comando de solo lectura para sacar
de `data\servidor.log` la traza del error (`Objeciones DGH: falló el armado`).
Había dos fallas, una encima de la otra:

1. **El nombre de la columna.** El export del DGH traía la columna del código
   del DGH como **«SERVICIOS DE FACTURAS DGH»**, un nombre que el motor no
   conocía. Las otras ocho columnas eran las de siempre. Sin esa columna el
   botón se para, a propósito, con el aviso de DGH-13: con el CUPS, DGH
   rechaza los procedimientos.
2. **El aviso no llegó a la pantalla.** En Windows no se pudo borrar la carpeta
   temporal del botón: «el proceso no tiene acceso al archivo porque está
   siendo utilizado por otro proceso» (WinError 32). Ese segundo error tapó el
   primero, y la pantalla dijo «error inesperado» en vez del aviso claro.

**Por qué el archivo quedó abierto** (se comprobó aquí, midiendo los archivos
abiertos del proceso). El lector del export (`leer_servicios_dgh`) sí cierra el
libro. Pero el lector de filas había quedado a medio camino y tenía el archivo
abierto, y el error que iba saliendo lo mantenía vivo. Cerrar el libro no basta
mientras ese lector siga abierto.

**Para seguir ya**, sin esperar el arreglo, se le dijo a Yesid: en el export,
cambiar el encabezado de A1 de «SERVICIOS DE FACTURAS DGH» a «SERVICIOS DGH»,
guardar y volver a subirlo. Esa columna trae el código del DGH: en el export de
AXA de esta mañana, con las mismas nueve columnas, ahí va por ejemplo el 19177G,
cuando el CUPS es 903603.

**Lo que se arregló:**

- **El nombre nuevo.** «SERVICIOS DE FACTURAS DGH» quedó en la lista de nombres
  de la columna del código (`COLUMNAS_DGH_SERVICIOS`), sin quitar los viejos.
  Es lo que manda la regla DGH-13 («agregar el nombre nuevo», sin preguntar).
- **El archivo ya no queda abierto.** El lector cierra primero el lector de
  filas y después el libro.
- **El aviso claro llega siempre.** Si Windows no deja borrar algo de la
  carpeta temporal, ese error ya no reemplaza al de verdad
  (`ignore_cleanup_errors`).

**Cómo se probó:**

- La prueba nueva tiene 5 casos. Con el código anterior fallan 4; la que pasa es
  la que vigila que los nombres viejos sigan.
- **Con un caso real.** El export de AXA de esta mañana (HUS0000578509), con el
  encabezado cambiado al nombre nuevo, arma el mismo archivo de OBJECIONES,
  celda por celda, que con el nombre de siempre: 20 renglones por $2.868.271.
- Pasan también 1.432 pruebas vecinas: el cruce, las OBJECIONES de cada
  entidad, FAMISANAR y AXA.
- **Con el trabajo de OpenCode.** El PR #1486 (G-73, lote 4) toca los mismos
  dos archivos. Se armó aparte una mezcla de prueba de los dos cambios: no
  chocan, y sobre el código mezclado pasan las 5 pruebas nuevas y las 136 de
  ese PR.
- **El verificador completo** (`bash scripts/verificar.sh`): VERDE, con 39.701
  pruebas que pasaron y 250 que se saltaron, en 25 min 42 s. La corrida
  anterior salió ROJO por una sola prueba del navegador, la del aviso de
  versión nueva en la pantalla del dictamen, que no tiene que ver con
  OBJECIONES. Esa prueba tiene una carrera de tiempos, y se arregla aparte
  (nota «la prueba del aviso del dictamen…» del mismo día).

#### PENDIENTE

- Que Yesid vuelva a subir el lote, con el encabezado cambiado o cuando el
  arreglo esté fusionado y desplegado, y diga si DGH lo carga sin errores.
- Si queda una carpeta temporal sin borrar (`%TEMP%\objeciones-*`), es porque
  otro lector dejó un archivo abierto. Hoy no hay forma de verlo desde la
  pantalla. Con el arreglo, el caso conocido ya no deja nada.

#### LO QUE SIGUE

- Lo de la caída de la página del 10-12: los avisos de 2:00 a 3:59 p. m. y la
  orden de Yesid sobre el autodespliegue.

#### CHANGELOG

- `tools/_cruce_dgh.py`:
  - `COLUMNAS_DGH_SERVICIOS["codigo"]` suma «SERVICIOS DE FACTURAS DGH» y
    «SERVICIOS_DE_FACTURAS_DGH»;
  - `leer_servicios_dgh` cierra el generador de filas en el `finally`, antes de
    `wb.close()`.
- `app/services/objeciones_dgh_service.py`: la carpeta temporal de `procesar`
  usa `ignore_cleanup_errors=True`.
- `tests/test_tools/test_objeciones_dgh_el_export_del_10_12.py` (nuevo, 5
  pruebas):
  - el nombre nuevo se lee como la columna del código;
  - los nombres viejos siguen;
  - el botón ya no se para con ese export;
  - el export no queda abierto cuando el lector se para (se mide en Linux con
    `/proc/self/fd`);
  - con la carpeta temporal que no se deja borrar, como en Windows, igual
    llega el aviso de DGH-13.
