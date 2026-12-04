### NUEVA EPS: los certificados vacíos, los de facturas no radicadas y las notas de ajuste (03-12)

**Cómo le fue al robot en el portal de verdad (lo que mandó Yesid del PC).**
- Primera cuenta: 3.322 lotes bajados y 1 que ya estaba; ninguno sin certificado y
  ninguno con error. Tardó de las 10:01 a las 11:17, a un segundo por lote.
- Segunda cuenta: 1.300 lotes bajados, sin errores (11:01 a 11:35).
- El consolidado de las 11:41 traía 5.686 certificados, 57.188 facturas y
  $ 240.352.532.549,25, con **207 certificados que «no cuadran o no se leyeron»** y una
  factura en dos lotes. La tercera cuenta seguía bajando.
- En cada mes salía el aviso «no pude leer la pantalla: Execution context was destroyed».
  No es un error: el «Filtrar» del portal recarga la página, y el robot lo toma como la
  señal de que llegó la tabla nueva. Se le dio a Yesid un comando que compara, mes por
  mes, los lotes listados con los que tienen fecha de ese mes.

**Qué eran los que no cuadraban.** Yesid mandó una muestra (`MUESTRA_REVISAR_NUEVA_EPS.zip`)
con los 192 que había en ese momento. Se miraron los PDF como imagen, uno de cada clase.
Ninguno es un PDF dañado; así los entrega el portal:
- **170 vacíos.** Sin fecha de radicación, sin «Total Radicado» y con las dos tablas en
  blanco, aunque dicen «Cantidad de facturas: 12». De esos lotes el certificado no dice
  qué facturas eran.
- **20 con todas sus facturas en «FACTURAS NO RADICADAS».** Tampoco traen fecha ni total.
  El lector buscaba el «Total Radicado» en todo el certificado, y tomaba el valor de la
  primera factura NO radicada. Por eso decía «el total no cuadra con las filas».
- **2 de «RADICACIÓN NOTAS DE AJUSTE».** Otro título, y debajo de cada factura, «Número
  nota:» con el número (por ejemplo `DGNA_170426082829263`), partido en dos renglones.

**Qué se arregló (versión 03-12-2026-D del robot y del consolidado).**
- **El lector** (`tools/consolidar_certificados_nueva_eps.py`):
  - la fecha, la cantidad y el «Total Radicado» se leen solo de los datos del lote, antes
    de las tablas;
  - el certificado vacío y el de todas no radicadas se reconocen y ya no salen como
    error. Si un certificado dice que radicó (trae fecha o total) y no se le lee ninguna
    factura, eso sí va a REVISAR;
  - el certificado de notas de ajuste se reconoce por el título. El número de la nota se
    lee de la celda de la tabla del PDF, donde viene entero. Si no se puede leer, la fila
    queda en REVISAR; no se arma con pedazos.
- **El Excel** trae dos hojas nuevas y dos columnas nuevas:
  - `NOTAS DE AJUSTE`: lote, radicado, factura, valor y número de la nota. No van en
    `FACTURAS RADICADAS` ni suman en el valor radicado, y no cuentan como «factura en
    varios lotes»;
  - `SIN FACTURAS RADICADAS`: los lotes vacíos y los de todas no radicadas, con la fecha,
    la cantidad y el «Total Facturado» que Mis Radicaciones muestra de cada uno (lo anota
    el robot al listar);
  - en `NO RADICADAS`, la columna «¿QUEDÓ RADICADA EN OTRO LOTE?»;
  - en `RESUMEN POR LOTE`, la columna «QUÉ ES».
- **El Excel tardaba seis minutos, callado.** Con 57.188 facturas se demoró de las 11:35
  a las 11:41. La causa: por cada fila le preguntaba a la hoja cuántas filas llevaba, y
  esa pregunta recorre todas las celdas. Aquí, 19.200 filas pasaron de 23 segundos a 2, y
  108.000 filas tardan 12 segundos. Ahora avisa cuando empieza a escribir y cuando guarda.
- **El límite de enlaces de Excel.** Una hoja admite 65.530 enlaces y Excel pide «reparar»
  el libro que trae más. Con más de 60.000 filas, el enlace al certificado va como fórmula
  (`=HYPERLINK`), que no cuenta para ese límite.
- **Las lecturas guardadas** van ahora en `_robot\lecturas\<versión>\`. Una ventana que
  sigue bajando con la versión anterior y el consolidado nuevo ya no se pisan.
- **Releer todos los PDF.** Al cambiar el lector hay que leerlos todos otra vez, y de uno
  en uno serían más de veinte minutos. Con 200 o más por leer, la lectura se reparte
  entre varios procesos (uno menos que los núcleos del PC, máximo 6). Aquí, 240
  certificados reales pasaron de 41 segundos a 14 con 3 procesos. Si el PC no deja abrir
  procesos, sigue de a uno y lo dice.
- El registro del robot dice qué trajo cada certificado: «18 facturas», «certificado
  VACÍO», «todas NO RADICADAS» o «notas de ajuste».

**Qué quedó comprobado y qué no.**
- Comprobado con los certificados reales: los 10 PDF distintos de la muestra y el del lote
  657906 se leen todos sin nada en REVISAR. Las dos notas salen con su número
  (`DGNA_170426082829263` y `DGNA_170926145404101`).
- Sin comprobar: que el enlace por fórmula abra el PDF en el Excel del PC (aquí solo hay
  LibreOffice, que muestra bien el texto). Y qué significa para NUEVA EPS un lote vacío o
  una factura «no radicada»: el certificado no lo dice.

**Lo que se supo después (el mismo 03-12, a mediodía).**
- **En el PC corrió todo el día la versión A**, la del primer paquete. Se supo porque el
  consolidado se presentó como «versión 03-12-2026-A». Los paquetes B y C no se
  desempacaron: Yesid dejó corriendo «los primeros comandos». Lo que cambia:
  - los certificados bajados están bien: la versión A ya comprobaba que cada archivo
    fuera un PDF y que fuera de su lote;
  - la versión A no tiene la comprobación de «lotes con fecha de otro mes» ni la de «el
    portal no respondió a Filtrar». Son de la versión C. La explicación que se le dio del
    aviso «no pude leer la pantalla» vale igual, pero esas dos garantías no;
  - la versión D del robot todavía no ha corrido contra el portal de verdad.
- **El paquete D no se desempacó a la primera:** el ZIP no estaba en Descargas y el
  comando corrió otra vez el consolidado viejo. Como el PR #1400 ya estaba fusionado, se
  le dijo que lo corriera desde `C:\motor-glosas\repo\tools\`, mirando antes que el
  archivo diga `VERSION = "03-12-2026-D"`.
- **La batería salió ROJA después de fusionado el #1400.** Yesid lo fusionó a los cinco
  minutos de abierto, con la batería en 76 %. Falló una sola prueba, de 36.594: la guardia
  de errores tragados (`test_no_hay_except_mudos_nuevos`). `listado_del_portal` se saltaba
  callado un avance que no se podía leer. Ahora lo dice. Se arregló en un PR aparte.
- **Falta comprobar el último día de cada mes.** El robot filtra cada mes desde el día 1
  hasta el último. Si el «Hasta» del portal no incluyera ese día, esos lotes no saldrían
  en ningún mes. No está comprobado con datos reales. Se le dio a Yesid un comando que
  lo mira en los avances: cuántos lotes hay del último día de cada mes.

#### PENDIENTE

- **El último día de cada mes:** ya llegó la salida del comando, y ningún lote cae en el
  último día de ningún mes. Lo que se hizo con eso está en
  `bitacora/2026-12-03_1229_nueva-eps-el-ultimo-dia-de-cada-mes-en-el-listado.md`.
- **Volver a listar las tres cuentas:** ya no es con la versión D y `--relistar`. Con la
  versión E basta `--todos` en cada cuenta, cuando ninguna esté bajando: vuelve a filtrar
  sola todos los meses, con las comprobaciones que la versión A no tiene.
- **En el PC:** poner la versión D del consolidado y rehacerlo. No hay que bajar nada otra
  vez. La primera vez relee todos los certificados.
- **La tercera cuenta:** falta su resumen final.
- **Los lotes sin facturas radicadas** (190 en la muestra): Yesid decide qué se hace con
  ellos. El «Resumen» de cada lote en el portal tiene una pestaña «Facturas» que el robot
  todavía no lee.
- **La factura que sale en dos lotes:** mirarla en la hoja REVISAR del consolidado nuevo.
  Si era la nota de ajuste de una factura, ya no sale.
- SIMED desde «Marcar radicada»: sigue pendiente el ensayo en el PC
  (`bitacora/2026-12-03_1016_simed-desde-marcar-radicada-de-la-bandeja.md`).

#### LO QUE SIGUE

- Revisar con Yesid el consolidado de las tres cuentas hecho con la versión D.
- Si pide saber qué facturas tenían los lotes vacíos: que el robot lea la pestaña
  «Facturas» del Resumen de esos lotes.

#### CHANGELOG

- `tools/consolidar_certificados_nueva_eps.py` (versión 03-12-2026-D):
  - `_datos_del_lote`: el encabezado del certificado, antes de la primera tabla. La fecha,
    la cantidad, el total y el usuario se buscan ahí;
  - `Certificado.tipo`, `vacio`, `solo_no_radicadas`, `sin_radicadas`, `que_es`;
    `FilaRadicada.con_nota` y `nota`; `es_nota`;
  - `leer_pdf` devuelve el texto y los números de las notas (`_notas_de_las_tablas`, con
    `extract_tables` solo en las páginas que traen «Número nota:»);
  - `Consolidado.filas` (sin notas), `notas`, `sin_radicadas`, `donde_se_radico`;
    `listado_del_portal` lee `_robot\avance_*.json`; `cifras_de`;
  - `_llenar` escribe las filas llevando la cuenta del renglón (ya no usa `max_row`);
  - `MAX_ENLACES_POR_HOJA` y `_enlazar(..., por_formula)`;
  - `_ruta_lectura`: una carpeta por versión;
  - `consolidar` mira primero lo ya leído (`lectura_guardada`) y reparte el resto
    (`_leer_repartido`, `MIN_PARA_REPARTIR`, `_procesos`);
  - `fecha_del_portal` vive aquí y el robot la toma de aquí.
- `tools/descargar_certificados_nueva_eps.py` (versión 03-12-2026-D): `lo_que_trae`.
- `tools/LEEME_certificados_nueva_eps.txt`: las hojas nuevas y los tres certificados.
- Arreglo de la guardia (PR aparte): `listado_del_portal` avisa el avance que no pudo
  leer.
- `tests/test_tools/test_certificados_nueva_eps.py`: de 62 a 107 pruebas. Los tres
  certificados reales quedaron grabados como texto, sin el nombre de quien radicó.
