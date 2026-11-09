### Dispensario: acta 910, las notas siguen sin CUV (09-11)

Yesid pidió armar las carpetas, tipificar los nombres y subir al SIMED las
notas 337389, 337442, 337443, 337384 y 337388 (las cinco de octubre del acta
910). Antes de subir se volvió a correr `tools/notas_acta_dispensario.py`,
que es el que arma y tipifica, pero solo lo que tiene el CUV bueno.

**Resultado: 0 de 6 listas. No se subió nada, y no se armó ninguna carpeta.**

- Las cinco de octubre siguen **CUV_RECHAZADO** con RVG01 «Execution Timeout
  Expired»: la misma falla del validador del 30-10, no un error del RIPS
  (DS-24). Hay que volver a pedirle a SISTEMAS que las revalide, sin corregir
  nada.
- La **306287** (la 248222 de abril, HUS0000486731) sigue **SIN_RIPS**, y el
  acta dice que ese valor ya se aceptó en el trámite inicial N° 165334 del
  20-04-2026. Sigue pendiente que Yesid decida si va.

**Por qué no se armaron las carpetas «para adelantar»:** cuando SISTEMAS
revalide, el share tendrá un ResultadosDoker nuevo, con el CUV bueno. Una
carpeta armada hoy llevaría el CUV rechazado, y ese es justo el archivo que el
SIMED acepta y deja mal radicado (DS-23).

**Rutas reales** (para no volver a buscarlas):
- Carpeta del acta: `D:\USUARIO CARTERA\Documents\DISPENSARIO_ACTA_910\`
  (`NOTAS\` y `PDF_NC\`).
- El acta: `D:\USUARIO CARTERA\Downloads\ACTA Nº 910 ESE HUS-DISPENSARIO BGA.xlsx (NUMERO DE NOTA).xlsx`.
  Lleva «.xlsx» dos veces y una «º»: se busca con
  `Get-ChildItem "D:\USUARIO CARTERA\Downloads" -Filter "ACTA*910*DISPENSARIO*.xlsx"`.

#### PENDIENTE

- Que SISTEMAS revalide las 337384, 337388, 337389, 337442 y 337443. Se le
  dio a Yesid el correo y el comando para ver la fecha de la última
  validación de cada una.
- La 306287: decide Yesid si va en «Facturas Conciliadas» o si ya quedó con
  el trámite de abril.

#### LO QUE SIGUE

- Cuando SISTEMAS avise, el mismo comando del robot. Con las notas en LISTA:
  el piloto con la 337442 (la de menor valor, $443.987) en «Facturas
  Conciliadas», con `--con-cabeza`, `--reporte` y `--evidencias-dir`; luego
  las demás con la lista, nunca con `--todas`.

#### Corrección del mismo día: SISTEMAS sí las había revalidado

El listado de fechas mostró que las cinco notas **sí** se revalidaron: cuatro
el 05-11 y la 337388 el 09-11 a las 9:23. Pero el robot seguía diciendo
«timeout del 30-10».

**La causa:** el nombre del archivo de validación lleva la fecha DÍA-MES-AÑO
(`ResultadosDoker_HUS523846_051126122828000.json` es del 05-11-26), y los
robots escogían «la última» ordenando por el nombre. Por nombre, `301026…`
(30-10) queda después de `051126…` (05-11), así que ganaba la vieja.

Pasaba en cuatro sitios, y uno era peligroso:
- el veredicto del CUV (`verificar_cuv_notas.py`): leía el rechazo viejo;
- **el CUV que se copia al paquete** (`notas_acta_dispensario.py`): habría
  copiado el rechazado aunque existiera uno bueno, y el SIMED lo acepta y deja
  la nota mal radicada (DS-23);
- el consolidador viejo (`consolidar_carpetas_notas.py`): tomaba la primera que
  diera el disco;
- el bot de renombrar de la semana pasada (`renombrar_rips_cuv.py`), que
  comparaba el número tal cual. Error de Claude.

Ahora los cuatro escogen la más nueva por FECHA, leída de la marca del nombre
(y, si no la trae, de la fecha del archivo). La regla vive en un solo sitio,
`verificar_cuv_notas.la_validacion_mas_nueva`; `renombrar_rips_cuv.py` la
repite porque se usa suelto, y una prueba vigila que las dos digan lo mismo.
También se corrigió el comando de la guía, que ordenaba por nombre.

**Lo que no se sabe todavía:** si la revalidación del 05-11 y del 09-11 salió
bien o volvió a fallar. Eso lo dice el comando que se le dio a Yesid, que lee
la más nueva por fecha.

#### CHANGELOG (corrección)
- `tools/verificar_cuv_notas.py`: `fecha_de_la_validacion()` y
  `la_validacion_mas_nueva()`; `_resultados_json()` las usa.
- `tools/notas_acta_dispensario.py`: `cuv_de_la_nota()` usa la misma regla.
- `tools/consolidar_carpetas_notas.py`: `buscar_json_origen()` igual.
- `tools/renombrar_rips_cuv.py`: `_mas_nueva()` compara fechas, no números.
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: el comando ordena por fecha.
- `tests/test_tools/test_la_validacion_mas_nueva.py`: 13 pruebas, con el caso
  real (30-10 contra 05-11) y la que vigila que las dos copias de la regla no
  se separen.

#### Las cinco quedaron VALIDADAS y listas; el SIMED cambió la pantalla

- Con el arreglo de la fecha (#1101, gate VERDE), el robot del acta dio **5 de
  6 LISTAS por $11.602.671** (lo que acepta el acta menos la 306287). Yesid
  comprobó en el PC que el `CUV_` de cada carpeta es el bueno (las cinco «CUV
  OK»). Formato de la fecha confirmado con archivos reales:
  `ResultadosDoker_NCDGH337384_051126122828280.json` = 05-11-26 12:28:28.
- **El piloto de la 337442 dio TIMEOUT.** El SIMED cambió la página «Glosas
  Factura» de «Facturas Conciliadas»: el campo único «Nota Credito
  Conciliacion» (nombre interno `FCTNOTCRECONGLO`) ahora es una **tabla**,
  «Nota Credito Conciliación Glosa», con columnas «Nro Nota Credito» y
  «Soportes», cinco filas, un botón de soportes por fila y «[[Nueva fila]]».
  La ventanita de soportes ahora es la misma de la respuesta de glosa,
  «Cargar Soportes Rta IPS». El robot no encontró el campo y se paró **antes
  de escribir nada**.
- Ojo que se vio en la captura de Yesid: en la HUS404136 se escribió de prueba
  la 306287, que es de otra factura. Se le pidió no confirmar.

#### PENDIENTE (portal nuevo)

- El volcado de la tabla nueva (ids y nombres) con un comando de consola que
  solo lee, para reescribir `campo_nota_de()` y el botón de soportes.
- El piloto de la 337442 a mano, anotando tres cosas: si acepta el número solo
  o pide «NCDGH337442»; si el número queda en la fila después de Confirmar; y
  qué dice el botón verde. De eso depende la pasada 2 del robot.

#### El robot ya trabaja con la tabla nueva

Con el volcado que hizo Yesid en el PC se supieron los nombres de la tabla:
`FCTNCNRO_0001…` (la nota), `vCSOPORTES_0001…` (sus soportes) y
`Gridlevel1Container_NewRow` («[Nueva fila]»). `tools/cargar_soportes_simed.py`
ahora:

- **Pasada 1:** escribe la nota en la primera fila libre, abre los soportes de
  ESA fila y sube los tres con «Iniciar subida», esperando verlos «Activo».
- **Pasada 2:** si la nota ya quedó guardada en una fila, no la vuelve a
  escribir (así no se duplica); si no, la escribe y confirma.
- **Nunca** escribe encima de una fila que tiene otra nota; si las cinco están
  ocupadas, pide «[Nueva fila]».
- Si una factura todavía muestra la página vieja, usa el campo de antes.
- La pantalla de la respuesta de glosa (`--pantalla rta-glosa`) no cambió.

**No probado todavía contra el portal** (mandamiento 12): eso lo dice el piloto.
Queda una duda que solo el portal contesta: si en la tabla nueva basta el
número solo («337442», como en las actas 858 y 869) o pide el completo
(«NCDGH337442», como la respuesta de glosa). El robot escribe el número solo;
si el portal responde «3690 – no corresponde con el reportado ante el
Ministerio», hay que cambiarlo.

#### CHANGELOG (tabla nueva)

- `tools/cargar_soportes_simed.py`: `FilaNota`, `escoger_fila()` (la decisión,
  sin navegador), `fila_de_la_nota()`, `_escribir_en()`, `_nota_en_la_tabla()`,
  `_soportes_de_la_fila()` y `_esperar_iframe_soportes()`. La pasada 2 de la
  página vieja quedó, sin cambios, en `_retipear_campo_viejo()`.
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: sección de la página nueva, con sus
  nombres.
- `tests/test_tools/test_simed_tabla_de_notas.py`: 18 pruebas, con una página
  de mentiras que tiene los mismos nombres de la real.

#### Segundo piloto (337442, HUS523897): el portal pide el número completo

El robot sí subió los archivos, pero la nota quedó **RECHAZADA** («Pendiente
soportes obligatorios de la NC 337442»). Con la captura y el volcado de la
ventanita que mandó Yesid se vio por qué:

- En la fila 1 quedó escrito `337442`. El PDF y el XML quedaron «Activo»
  (09/11/26 10:58), pero al **Confirmar la ventanita** el portal revisó el CUV
  y abrió su «RESULTADO DE ERRORES»: «El Numero de la NC no corresponde con el
  reportado ante el Ministerio - HUS523897». **El Ministerio la tiene como
  `NCDGH337442`.** Es la misma regla de la respuesta de glosa del 14-10.
- «Activo» no sale mientras sube: sale al Confirmar la ventanita, y ahí mismo
  el portal revisa el CUV. El robot esperaba un minuto entero a un «Activo»
  que no iba a llegar, y no se daba cuenta del rechazo: seguía, guardaba la
  nota sin CUV y el botón verde decía «Pendiente».
- El botón «Iniciar subida» quedó como un cuadrito azul sin letrero.

Lo que hace el robot desde ahora:

- Escribe en la tabla el **número completo, sacado del XML** de la nota
  (`NCDGH337442`), y sube los tres soportes con ese mismo número (copias; la
  carpeta no se toca). El campo de la página vieja sigue con el número solo.
- Sigue apenas los tres quedan subidos, da Confirmar a la ventanita y, si sale
  el «RESULTADO DE ERRORES», **para esa nota** con `SOPORTE_RECHAZADO`.
- Si una fila ya tiene la nota escrita distinto (la HUS523897 tiene `337442`
  en la fila 1), **para** con `NOTA_CON_OTRO_NUMERO` y no toca nada: borrar una
  fila guardada lo decide quien está en el portal.

**Muy probable, sin comprobar todavía (mandamiento 3):** que con `NCDGH337442`
el CUV pase. Lo comprueba la HUS523897 hecha a mano con el número completo.

#### PENDIENTE (segundo piloto)

- La HUS523897 a mano: borrar la fila 1 (`337442`) con su X, escribir
  `NCDGH337442` en una fila libre y subir los tres con ese número; Confirmar;
  botón verde; foto en `EVIDENCIA`.
- Fusionado el arreglo y corrido `tools\autodeploy_motor_local.cmd YA`: piloto
  del robot con la **337388** (HUS523847, la más chica que queda), y después
  las otras tres con la lista del acta.
- La **306287**: Yesid decide si va.

#### CHANGELOG (segundo piloto)

- `tools/cargar_soportes_simed.py`: `numero_completo()` (el número del XML,
  ahora también para la tabla de «Facturas Conciliadas»);
  `NotaConOtroNumero` y `escoger_fila()` compara la nota escrita igual, no solo
  por los dígitos; `estado_de_la_cola()` y `_filas_de_la_cola()` (cola
  «template-upload» / subido «template-download» del cargador de jQuery);
  `_revisar_errores_al_confirmar()` después del Confirmar de la ventanita (en
  la tabla y en la respuesta de glosa); `_iniciar_subida()` prueba primero
  `button.start:not([disabled])`; estado `NOTA_CON_OTRO_NUMERO` en el reporte.
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: el número completo, el «Activo» al
  Confirmar y los dos estados nuevos.
- `tests/test_tools/test_simed_tabla_de_notas.py`: 35 pruebas (17 nuevas),
  con la ventanita imitada como el cargador de jQuery del portal.

#### Comprobado: con el número completo la nota pasa (337388, 11:58)

Con el arreglo fusionado (#1104, gate VERDE: 25.433 pruebas) y el
autodespliegue corrido, el piloto del robot con la **337388 (HUS523847)**
salió **OK** en menos de un minuto: escribió `NCDGH337388` en la fila 1, subió
los tres soportes con ese número, el portal no puso reparo al Confirmar, la
pasada 2 guardó la nota y el botón verde dijo «Registro completado».
Evidencia: `EVIDENCIA\HUS523847_20261109_115804.png`; reporte:
`reporte_carga_simed_910_337388.csv`.

Con eso deja de ser una suposición: **en la tabla nueva va el número completo
del Ministerio.**

Las copias de la 337442 con el número completo quedaron en
`D:\USUARIO CARTERA\Documents\DISPENSARIO_ACTA_910\SUBIR_A_MANO\337442`
(el XML dice `NCDGH337442`).

#### LO QUE SIGUE (acta 910)

- El robot, una nota a la vez y con su propio reporte: 337389, 337384,
  337443 y, de última, la 337442. Si la fila 1 de la HUS523897 sigue con
  `337442`, el robot para ahí con `NOTA_CON_OTRO_NUMERO` sin tocar nada.
- La **306287**: Yesid decide si va.

#### Cuatro de cinco cargadas (12:02–12:04); la 337442 se paró

Con el comando de una nota a la vez, cada una con su reporte:

| Nota | Factura | Valor (acta 910) | Resultado | Evidencia |
|---|---|---|---|---|
| 337388 | HUS523847 | $1.051.720 | OK (piloto, 11:58) | `HUS523847_20261109_115804.png` |
| 337389 | HUS523882 | $1.399.011 | OK | `HUS523882_20261109_120258.png` |
| 337384 | HUS523846 | $3.871.287 | OK | `HUS523846_20261109_120352.png` |
| 337443 | HUS524009 | $4.836.666 | OK | `HUS524009_20261109_120446.png` |
| 337442 | HUS523897 | $443.987 | **TIMEOUT**, no se tocó | `debug_screenshots\120529_timeout_337442.png` |

Cargado: **$11.158.684** de los $11.602.671 de las cinco (los valores son
los del acta que leyó `notas_acta_dispensario.py`). Los reportes están en
`D:\USUARIO CARTERA\Documents\DISPENSARIO_ACTA_910\reporte_carga_simed_910_<nota>.csv`.

La 337442: en la página de la HUS523897 el robot no encontró ninguna casilla
de la tabla para escribir (esperó 5 s), se fue al campo de la página vieja y
ahí esperó 20 s más. No escribió, no subió y no confirmó nada. Es la factura
que quedó con `337442` guardado en la fila 1 desde el segundo piloto. Falta
ver en la foto qué mostraba la página antes de arreglar el robot.
