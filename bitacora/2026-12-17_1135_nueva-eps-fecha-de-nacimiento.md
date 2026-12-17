### NUEVA EPS: la fecha de nacimiento del paciente y la columna 3 de la verificación (17-12)

**17-12-2026.** Yesid mandó la foto del PDE y de la factura del DGH de la HUS602250:
«claro y toca estar muy pendientes porque por ejemplo en la foto que le envio mira y
dime que esta mal».

- **Lo que estaba mal en la foto.** Los dos papeles traen el mismo número de documento,
  pero el PDE dice RC (registro civil) y una fecha de nacimiento, y la factura dice
  cédula y otra fecha. Uno de los dos está mal, y la máquina no puede saber
  cuál: lo dicen la historia clínica o la copia del documento del paciente. Lo clínico
  de la foto (si el diagnóstico del PDE va con el servicio facturado) es de Yesid.
- **Por qué no lo había visto el robot.** La revisión previa ya comparaba el tipo de
  documento (NE-19), pero nadie comparaba la fecha de nacimiento. Y la columna 3 de la
  verificación de las 205 («…y sean del paciente») solo miraba el número: en un caso
  así habría dicho «SÍ… y el PDE es del paciente», en verde.
- **Lo que se arregló (versión 8 del robot; versión 3 de la opción 6):**
  - la revisión previa compara la fecha de nacimiento que escribe cada PDF con la del
    RIPS, hoja por hoja, con las mismas reglas del tipo de documento (P-332): en rojo si
    la otra fecha está en la letra del PDF, y la factura se retiene; en amarillo si esa
    hoja se leyó con OCR, si el PDF trae también la fecha del RIPS o si es la lista de
    chequeo del HUS (NE-20). Solo cuenta la fecha que va con su rótulo («Fecha
    Nacimiento:», «Fecha Nac»): una fecha suelta puede ser la del ingreso. Si el RIPS
    no trae la fecha, no se compara. La hoja SOPORTES del Excel trae dos columnas más:
    la fecha que escribe cada PDF y la del RIPS;
  - la columna 3 de la verificación mira ahora el número, el tipo y la fecha del PDE
    contra los del JSON. En un caso como el de la foto dice, en rojo: «NO: EL PDE TRAE
    OTRO TIPO DE DOCUMENTO: dice RC (hoja 1), el RIPS CC; EL PDE TRAE OTRA FECHA DE
    NACIMIENTO: dice … (hoja 1), el RIPS …». Si el PDE trae también los datos del
    JSON, dice POR MIRAR, en amarillo. Si la que no cuadra es la factura y no el PDE, la
    columna 3 queda bien y la factura sale en «LO QUE NO ES DE LA HOJA2».
- **Se probó con un caso real** (mandamiento 12): el envío ENV-241772 (HUS605398) que
  Yesid había subido. La autorización, la factura, la epicrisis y la historia escriben
  la misma fecha que el RIPS, y no salió ninguna alarma falsa. En los otros envíos de
  prueba el RIPS no trae la fecha, y no se comparó nada. Las pruebas automáticas usan
  datos inventados.
- **Se corrigió antes de subir:** en las pruebas y en los comentarios habían quedado las
  fechas de la foto y la de la autorización. Se cambiaron por fechas inventadas; en el
  repositorio no queda ningún dato del paciente.
- Las 205 conviene correrlas con esta versión y no con la 7, para que la columna 3 vea
  el tipo y la fecha.
- Lo propuesto quedó en `docs/DECISIONES_DEL_AUDITOR.md` como P-338 (lo propuso Claude),
  con una nota en NE-19.

#### PENDIENTE

- P-338: que Yesid diga si la fecha distinta retiene la factura (rojo) o solo avisa
  (amarillo). Mientras tanto, va en rojo si está en la letra del PDF.
- HUS602250: mirar en la historia clínica o en la copia del documento cuál papel está
  bien (el PDE o la factura), y corregir el otro antes de responder la glosa.
- La verificación completa (main, el arreglo del clic en «Ingresar» del PR #1553 y este
  cambio, todo junto): ROJO por 2 de 41.286 pruebas (17-12-2026, de 16:41 a 17:12, sobre
  main 1379dfae más el #1553 y el #1554 en su versión 8). Las dos son del aviso de
  versión nueva de la página del dictamen
  (`tests/test_frontend/test_la_pagina_se_recarga_sola.py`, `dictamen_escritorio`):
  «Timeout 20000ms… #sds-version-aviso». Es la prueba inestable que se estudió el 14-12
  y quedó quieta por orden de Yesid. Corrido solo, ese archivo pasa entero (75 de 75), y
  las pruebas de NUEVA EPS pasaron todas. Con ROJO no se fusiona. La de la versión 9 se
  anota en
  `bitacora/2026-12-17_1207_nueva-eps-lo-que-salio-de-la-corrida-de-las-205.md`.
- Fusionar este PR y el #1553 es decisión de Yesid.

#### LO QUE SIGUE

- Yesid instala el ZIP de la versión 8 en `C:\ROBOT NUEVA EPS RADICACION` y corre las
  205 con la opción 6. Sube `NUEVA EPS GLOSAS_VERIFICADO_17122026.xlsx`, y se revisa la
  columna 3 factura por factura.

#### CHANGELOG

- `tools/revision_previa_nueva_eps.py`, versión «17-12-2026 (8)»:
  - `NACIMIENTO_DISTINTO` y su «Qué hacer»;
  - `nacimientos_del_rips()`, que lee `fechaNacimiento` del JSON;
  - `fechas_de_nacimiento()`, que lee el rótulo con DD/MM/AAAA, AAAA-MM-DD o «4 jul
    1990», y solo cuenta las fechas de 1900 a hoy;
  - `revisar_nacimiento()`, que va junto a `revisar_tipo_documento()` en las dos lecturas
    de `revisar_soportes()`;
  - `_como_se_leyo()`: el nivel y la nota, que ahora comparten los dos;
  - `Soporte.nacimiento` y dos columnas en la hoja SOPORTES.
- `tools/verificar_glosas_nueva_eps.py`, versión «17-12-2026 (3)»:
  - `DATOS_DEL_PACIENTE` y `_dato_del_paciente()` en `_punto_3()`;
  - `rojos_fuera_de_las_8()` no cuenta dos veces lo que ya dice la columna 3;
  - los textos de la guía.
- `tools/radicar_nueva_eps.py`: versión «17-12-2026 (8)».
- `tools/LEEME_radicar_nueva_eps.txt`: las dos versiones y la fecha de nacimiento.
- Pruebas:
  - en la revisión previa: 14 formas de escribir la fecha, la fecha distinta en rojo, la
    misma fecha sin hallazgo, la leída con OCR y la mezclada en amarillo, y el RIPS sin
    fecha;
  - en la verificación: la columna 3 en NO, en POR MIRAR y en SÍ, la factura con otra
    fecha fuera de la columna 3, y el texto de cada dato.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-338 y la nota en NE-19.
