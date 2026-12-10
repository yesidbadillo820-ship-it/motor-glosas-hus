### auditoria guane comparta: el sello de recibido de comparta (10-12)

**10-12-2026.** Claude propuso buscar en las facturas escaneadas el sello de recibido de
Comparta: diría factura por factura cuáles quedaron radicadas, y como el texto ya está
leído, sin repetir el OCR. Yesid contestó: «si hazlo».

**Lo que se hizo:** una herramienta nueva, `tools\SELLOS_RADICACION_AUDITORIA.cmd`. Solo
lee la base de la auditoría.

- Mira las páginas de los dos PDF de cada factura reclamada: el de la descarga de la
  acreencia y el del archivo de la Clínica (el ZIP de facturación).
- En cada página busca una palabra de recibido (RECIBIDO, RADICADO, RADICACIÓN,
  RECEPCIÓN, VENTANILLA) con una fecha cerca.
  - Si el nombre de Comparta también está cerca, la marca «SELLO DE COMPARTA».
  - Si no está, o si dice «NO» antes, «POSIBLE SELLO», para mirarla a mano.
  - No cuentan el «RECIBÍ A SATISFACCIÓN», la firma del usuario ni el texto clínico.
- De cada factura dice la fecha del sello, en qué PDF y en qué página está, qué es esa
  página, la frase y dónde está el PDF. Avisa si la fecha es anterior a la factura o la
  misma, si dice «NO» antes, si cerca dice devolución o rechazo, y si la página es de la
  atención. Separa la factura sin PDF de la que tiene el PDF sin leer.
- Entrega `SELLOS_DE_RADICACION_<fecha>.xlsx` y el resumen para el chat, solo con cifras.

**Lo que no dice:** busca en el texto, no en la imagen. Un sello que el OCR no leyó no
aparece, y «sin sello en el texto» no prueba que la factura no se radicó (GC-06). Las
palabras son preliminares hasta que corra con el caso real. Un sello puede ser de otro
trámite, como la acreencia o el recurso: por eso trae el año.

**Antes de la primera corrida real, Claude repasó el detector** con casos armados a
propósito. Encontró siete fallas y las arregló en el mismo PR:
- «NO RADICADO» contaba como sello. Ahora queda como posible sello, con su aviso.
- Una devolución o un rechazo cerca no se avisaba. Ahora sí.
- No leía la fecha con el mes primero («FEB 15 2019», «febrero 15 de 2019») ni con el
  año primero («2019 FEB 15»).
- Le faltaban «RECEPCIÓN» y los plurales («RECIBIDAS»).
- Tomaba como fecha del sello una fecha con su propio rótulo («FECHA DE VENCIMIENTO»).
  «ATENCIÓN» y «SERVICIO» solo cuentan como rótulo con «FECHA» delante, porque sueltos
  pueden ser del sello («OFICINA DE ATENCIÓN»).
- No leía la fecha con una O en vez de un cero («15/O2/2O19»), un error común del OCR en
  los sellos de tinta.
- El texto clínico («PACIENTE RECIBIDO EN URGENCIAS», «MUESTRA RECIBIDA») podía salir como
  sello. Ahora no cuenta, y si la palabra cae en una página de la atención, se avisa.

**Probado con datos armados, todavía no con el caso real** (mandamiento 12): 70 pruebas
nuevas. De 43 daños hechos a propósito al programa, las pruebas notaron los 43. En 22.000
páginas de prueba tardó 22 segundos.

**PR #1494, fusionado el 10-12 a las 15:06.** La batería local sobre ese mismo código dio
VERDE: 39.281 pruebas pasaron y 259 se saltaron, en 31:02, y la cobertura de
`glosa_service.py` quedó en 88,08 % (piso: 87,70 %). El CI de GitHub no corrió por la
falla de pago de la cuenta. Ningún trabajo tuvo máquina, así que el despliegue del PC lo
aplica como NOCORRIO.

**10-12, 10:54: la primera corrida con el caso real** (la corrió Yesid; fuente
`RESUMEN_PARA_EL_CHAT_SELLOS_20261210_105407.txt`). Las cifras suman al peso, y la plata
de la 8.1 es la misma de las glosadas ($325.304.839):

| Lo que muestra el texto | Reclamadas | Reclamado | Con la 8.1 | En juego |
|---|---:|---:|---:|---:|
| sello de Comparta | 617 | $58.363.004 | 173 | $28.878.561 |
| posible sello | 341 | $67.148.954 | 163 | $54.956.444 |
| sin sello en el texto | 3.299 | $367.879.032 | 1.340 | $187.417.933 |
| sin PDF | 138 | $92.437.611 | 65 | $54.051.901 |

- Los 958 sellos son de 2019 a 2021: ninguno de la acreencia ni del recurso.
- 817 están en la página de la factura, y 917 los marcó la palabra RADICADO.
- Avisos para revisar primero:
  - 36 con la fecha antes de la factura y 38 con la misma fecha;
  - 23 con devolución o rechazo cerca;
  - 58 en una página de la atención.

**Lo que se vio en la hoja ESCANER** de `CONCILIACION_GUANE.xlsx`, el libro que subió
Yesid el 09-12: la fecha de radicación está en 3.606 renglones, y son solo 29 fechas. La
Clínica radicó por lotes, por ejemplo 759 facturas el 13-05-2021. Lo propuso Claude, con
GC-08 y G-68: la versión 2026-12-10.2 cruza la fecha de cada sello con la del escáner, y
arma una tabla por lote. Donde coinciden, el sello de Comparta y el registro de la Clínica
dicen lo mismo; para las que no muestran sello, el lote dice qué oficio buscar.

- La opción es `--conciliacion`. Solo lee NRO FACTURA, FECHA RADICACION y OBSERVACION, nunca
  la columna del paciente, y no cambia el libro.
- Se probó el lector con el libro real, aquí, solo con conteos: 4.159 números, 29 fechas,
  624 «NO REPORTA», 18 mal escritas y 85 «DEVOLUCION».
- Pruebas: 97. De 65 daños hechos a propósito, las pruebas notaron los 65. Otro daño
  mostró un renglón que sobraba, y se quitó.
- **PR #1497, fusionado el 10-12 a las 16:28.** La batería local sobre ese mismo código dio
  VERDE: 39.335 pruebas pasaron y 259 se saltaron, en 27:06; la cobertura de
  `glosa_service.py` quedó en 88,08 %. El CI de GitHub no corrió por la falla de pago
  de la cuenta (NOCORRIO).
- **La primera búsqueda del libro en el PC no lo encontró** en Descargas, el Escritorio ni
  la carpeta de la auditoría. Se le dio a Yesid una búsqueda más amplia, y si tampoco
  aparece, debe copiar el libro a `09_HALLAZGOS_E_INCONSISTENCIAS`.

**10-12, 11:45: el cruce con el escáner, con el caso real.** Fuente:
`RESUMEN_PARA_EL_CHAT_SELLOS_20261210_114534.txt`. El libro estaba en
`D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx`, con espacio en el nombre. Por eso
no lo encontró la primera búsqueda.

- **De 830 sellos con fecha en el escáner, solo 62 coinciden (7,5 %).** De los 768 que no,
  8 están a 3 días o menos y 4 caen en la fecha de otro lote.
- Si fueran recibidos de Comparta por lote, sus fechas se repetirían cerca de las 29
  fechas del escáner, y no pasa. Algo no es lo que parece: la fecha que toma el detector,
  que «RADICADO» sea el sello de Comparta, o que el escáner anote la radicación. **Ni los
  sellos ni el escáner se usan como prueba de la fecha hasta aclararlo** (GC-06).
- 13 de los 29 lotes tienen al menos un sello que coincide. El del 22/01/2020 (378
  facturas) no tiene ningún sello en el texto.
- 270 facturas reclamadas no están en el escáner y 631 están sin fecha.

**La versión 2026-12-10.3** suma el diagnóstico, sin nombres:
- los días que separan el sello de la factura y del escáner, por tramos;
- la fecha de sello que más se repite en cada lote;
- lo que rodea la fecha del sello. Solo se ven los rótulos de una lista fija; lo demás va
  como «…» y los números como «#».

Pruebas: 119. De 13 daños hechos a propósito al diagnóstico, las pruebas notaron los 13.
Yesid lo fusionó (PR #1498) y lo corrió a las 12:43.

**Lo que mostró el diagnóstico (12:43), y la corrección con el Excel.** Fuente:
`RESUMEN_PARA_EL_CHAT_SELLOS_20261210_124314.txt`.

Con el resumen solo, Claude concluyó que la fecha leída era la del sello y que iba de 4 a 27
días antes que el escáner. Eso se le dijo a Yesid y entró en la primera v6 del informe.
Yesid subió el Excel, `SELLOS_DE_RADICACION_20261210_124314.xlsx`, y sus frases mostraron
otra cosa. Se revisaron con un filtro sin nombres.
- **La fecha que tomó el detector casi nunca es la del sello:**
  - en 393 de los 958 es el encabezado de impresión («USUARIO: … FECHA: … HORA: …
    PAGINA:»);
  - en 281, la fecha de la factura electrónica («DOCUMENTO GENERADO EL … POR EL PROVEEDOR
    TECNOLOGICO»);
  - en 99, otra «FECHA:».

  Por eso el desfase era ordenado: la Clínica imprimía las facturas del lote unos días antes
  de radicarlo.
- **La fecha del sello lleva el mes en letras** («10 MAR 2020»). El OCR lee el año como
  «2070», así que el detector la descarta y toma la impresa.
- **Con la fecha propia del sello, el escáner cuadra en 165 de 203 (81 %):** 141 iguales y
  24 con el «1» del día perdido, en 16 de 18 lotes.
- **Por su forma, lo más probable es que el sello sea de Comparta:** «COMPARTA … fecha …
  RADICADO … CUENTAS MEDICAS». En 148 de 153, «COMPARTA» va a 40 letras o menos antes de la
  fecha.
- Se le volvió a entregar la v6 corregida (nota de 2026-12-10_1210).

**La versión 2026-12-10.4 (10-12, tarde).** Arregla la causa de las fechas equivocadas:
- no toma las fechas impresas: el encabezado de impresión y la de la factura electrónica;
- lee como «202x» el año «207x» del fechador;
- deja como sello, sin fecha y con su aviso, el que va junto a «CUENTAS MÉDICAS» o pegado a
  «COMPARTA»;
- entre dos sellos del mismo nivel, prefiere el que trae fecha.

Con las frases reales del Excel, las que coinciden con el escáner pasan de 62 a 142, y las
de otra fecha, de 766 a 65; 613 quedan como sello sin fecha legible. Pruebas: 138, y de 20
daños hechos a propósito las pruebas notaron los 20.

**Lo que mostró la versión 2026-12-10.4 en el PC (13:56).** Fuente:
`RESUMEN_PARA_EL_CHAT_SELLOS_20261210_135621.txt`. A las 13:49 corrió todavía la
2026-12-10.3, porque el autodespliegue pasó segundos antes de la fusión; se repitió con una
condición que solo corre el bot si ya llegó la versión nueva.
- 971 sellos y posibles sellos (578 en el archivo de la Clínica, 393 en la acreencia). Con
  la 8.1 son 332, con $100.099.639 en juego.
- La fecha del sello se lee en 328 y no se lee en 643.
- **Frente al escáner, 169 de 232 tienen la misma fecha (73 %)**, en 18 de los 29 lotes.
  En 15 de los 22 lotes con algún sello legible, la fecha que más se repite es la del lote.
- En el lote del 13/05/2021, 11 de 17 dicen 03/05/2021: lo más probable es el «1» perdido.
- Tres lotes del registro parecen tener la fecha mal escrita: 10/03/2023, 10/09/2020 y
  10/05/2020, donde el sello dice 10/03/2020, 10/03/2020 y 10/06/2020. Lo dedujo Claude.
- Seis lotes no muestran ningún sello, entre ellos el del 22/01/2020 (378) y el del
  01/02/2019 (60).
- Detalle en la guía, «Lo que mostró la versión 2026-12-10.4 en el PC». Con esto se rehízo
  el informe único del 10-12 (nota de 2026-12-10_1210).

#### PENDIENTE

- ~~Correrla en el PC con el caso real~~: hecho el 10-12 a las 10:54 (arriba).
- ~~Correr la versión 2026-12-10.2 con `--conciliacion`~~: hecho el 10-12 a las 11:45.
- ~~Correr la versión 2026-12-10.3~~: hecho el 10-12 a las 12:43 (arriba).
- ~~Claude: la versión 2026-12-10.4 del detector~~: hecha (abajo), en su PR.
- ~~Yesid: correr la versión 2026-12-10.4 en el PC~~: hecho el 10-12 a las 13:56 (arriba).
  El informe del 10-12 ya tiene sus cifras.
- **Yesid: confirmar en 2 o 3 PDF que el sello es de Comparta** (en la imagen, no en el
  texto). Basta decir de quién es y qué fecha trae, sin nombres de pacientes. Uno de ellos,
  del lote del 13/05/2021, para ver si dice 3 o 13 de mayo.
- **Preguntar a la Clínica** por las fechas de los lotes 10/03/2023, 10/09/2020 y
  10/05/2020 del registro, que no cuadran con el sello, junto con lo demás del libro de
  conciliación.
- **Revisar a mano una muestra** de la hoja `Con_sello` y otra de `Posible_sello`, con la
  frase y la página. Eso dice si las palabras sirven o hay que afinarlas.

#### LO QUE SIGUE

- Con el cruce: por cada lote sin ningún sello que coincida (11 de los 29; en 6 no hay
  ningún sello), buscar el oficio de radicación sellado de esa fecha (en el archivo de la
  Clínica o en el CD, P-230).
- Lo de antes sigue igual: las 127 por buscar con soportes en el archivo de la Clínica,
  la búsqueda por paciente y el CD (P-230).

#### CHANGELOG

- `tools/auditoria_documental/sellos_radicacion.py` (nuevo, versión 2026-12-10): el
  detector (`sello_en`, `fechas_en`, con `_NO_ES_SELLO`, `_NO_ANTES`, `_DEVOLUCION`,
  `_ROTULO`, `_CERO_DEL_OCR` y `_UNO_DEL_OCR`), el mejor sello por lugar (`sello_de_los_pdf`, con el aviso de la página de
  la atención según `ls.ATENCION`), el resultado de la factura, los avisos, la unión de
  los lugares (`juntar_lugares`), el Excel y el resumen. Usa `ls.objetivos`,
  `ls.documentos_de`, `ls.folios_de` y `rl.pdfs_con_solo_el_numero`, sin cambiarlos.
- `tools/SELLOS_RADICACION_AUDITORIA.cmd` (nuevo, CRLF): el lanzador. Sesión normal.
- `tests/test_tools/test_sellos_radicacion_auditoria.py` (nuevo): 70 pruebas; 97 con la
  versión 2026-12-10.2.
- Versión 2026-12-10.3: `tramo`, `forma_sin_nombres`, `seccion_de_lo_que_rodea` y
  `seccion_de_la_fecha_mas_repetida`; `sello_en` guarda lo que hay antes de la fecha y
  después de la palabra.
- Versión 2026-12-10.2 de `sellos_radicacion.py`: `leer_escaner`, `_numero_del_escaner`,
  `_fecha_del_escaner`, `cruce_con_el_escaner`, `lotes_del_escaner`,
  `seccion_del_escaner`, tres columnas más y la hoja `Por_lote_del_escaner`; la opción
  `--conciliacion`.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la sección «El sello de recibido de Comparta en el
  PDF de cada factura (10-12)».
- `tools/auditoria_documental/sellos_radicacion.py` (versión 2026-12-10.4):
  - `_fecha_impresa`, con `_FECHA_SOLA`, `_USUARIO`, `_PAGINA` y `_PROVEEDOR`;
  - «GENERADO EL» en `_ROTULO`;
  - `_ano_del_fechador`, para las tres formas con el mes en letras;
  - el sello sin fecha legible: `_CUENTAS_MEDICAS`, `PEGADO` y el aviso `SIN_FECHA`;
  - `_rango` en `sello_en` y en `sello_de_los_pdf`;
  - el que trae fecha, primero, en `resultado_de_factura`;
  - el estado `SELLO_SIN_FECHA` en `cruce_con_el_escaner` (con `hay_sello`);
  - la columna «ilegible» en el cruce y en los lotes (`TITULOS_LOTES`);
  - las devueltas con sello contadas por el resultado;
  - el diagnóstico solo con los sellos que traen fecha.
- `tests/test_tools/test_sellos_radicacion_auditoria.py`: 138 pruebas (19 más).
- La corrida de las 13:56 no cambió código: quedó en la guía, en «Lo que mostró la versión
  2026-12-10.4 en el PC».
