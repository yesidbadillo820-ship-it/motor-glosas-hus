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

#### PENDIENTE

- **Correrla en el PC con el caso real** y subir el `RESUMEN_PARA_EL_CHAT_SELLOS` (solo
  cifras). El PR ya está fusionado: basta `autodeploy_motor_local.cmd YA` antes.
- **Revisar a mano una muestra** de la hoja `Con_sello` y otra de `Posible_sello`, con la
  frase y la página. Eso dice si las palabras sirven o hay que afinarlas.

#### LO QUE SIGUE

- Lo propone Claude, sin aprobar todavía: cruzar la fecha del sello con la fecha de
  radicación de la hoja ESCANER de `CONCILIACION_GUANE.xlsx`. Serían dos fuentes
  distintas para la misma fecha. Necesita la ruta de ese libro en el PC.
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
- `tests/test_tools/test_sellos_radicacion_auditoria.py` (nuevo): 70 pruebas.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la sección «El sello de recibido de Comparta en el
  PDF de cada factura (10-12)».
