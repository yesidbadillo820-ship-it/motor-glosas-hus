### Observación de las notas crédito del ANEXO del paquete 31124 (24-11, cerrado)

**Qué pidió Yesid.** Con «ANEXO_CUADRO_NOTAS_CREDITO_31124.xlsx» (hoja CUADRO
DETALLADO): sacar la observación de cada nota crédito y ponerla en las columnas
N y O. La N es para la nota de la columna F (148 notas) y la O para la de la G
(8 notas). Las notas están en el servidor de factura electrónica. Él lo dio con
su acceso directo de red, «factura_electronica_net22 (172.16.32.83)», que abre
`\\172.16.32.83\factura_electronica_net22`.

**El cuadro.** Es la relación de facturas anuladas por nota crédito y de las
facturas que las reemplazan: paquete de glosa 31124 (inicial 30052),
consolidado de radicación 474158 del 01/08/2025, causal 4012.
- 148 facturas y 156 notas, pero solo 151 números distintos.
- Hay notas repetidas en facturas distintas:
  - la 322153 en 3 facturas;
  - la 322126, la 322106 y la 322209 en 2 cada una.
- Una nota anula una sola factura, así que el XML dirá a cuál pertenece.

**Cómo se hace.** Claude no ve el servidor desde la nube, y el PC no estaba
conectado a la sesión. Se le dio un bloque de PowerShell para la sesión normal.
El bloque:
- guarda y corre un script de Python que solo lee;
- busca cada nota en `<AAAAMM>\FACTURAS_NOTA\` (la carpeta puede llamarse
  `309306` o `NCDGH337521`);
- lee el XML de la nota y saca la observación (`Note`), el motivo, la factura
  que anula, la fecha y el valor;
- deja
  `D:\USUARIO CARTERA\Documents\NOTAS_CREDITO_31124\OBSERVACIONES_NOTAS_31124.csv`.

El script se probó aquí contra un servidor armado a propósito, con estos
casos:
- carpeta con NCDGH y carpeta con solo el número;
- nota que solo viene dentro del documento adjunto;
- nota repetida en dos meses;
- carpeta sin XML y XML dañado;
- tildes guardadas en latin-1;
- nota que anula otra factura.

Para probar el bloque, Claude intentó bajar PowerShell al contenedor. El control
de seguridad de Claude Code no lo dejó, porque no permite bajar y ejecutar
programas de internet. No se intentó por otro lado, y por eso se hizo en Python.

El script vive solo en este chat (lleva los 156 números de nota y de factura) y
no se subió al repositorio.

**Cuidado con la rama (lo anotó Claude).** El primer intento de subir esta nota
reemplazaba la rama a la fuerza, y el permiso se negó. Habría borrado la nota
de octubre del 20-11, que todavía no está en la rama principal. Se rehízo sin
forzar: desde la rama remota, juntando la principal.

**Resultado (24-11, con el CSV que corrió Yesid).** Todas las notas estaban en
el servidor. 134 eran de su factura; la mayoría está en `202607`, y las «212…» en
`202507`.
- **N llena en 126 filas y O llena en las 8.** Es el texto de la nota tal cual, y
  se comprobó una por una contra el XML.
- En la copia solo cambiaron 148 celdas de la N y 8 de la O.
- Entregado: «ANEXO_CUADRO_NOTAS_CREDITO_31124 - CON OBSERVACIONES.xlsx».
- **La observación de casi todas:** «SE REALIZA NOTA CRÉDITO AJUSTADO AL
  SANEAMIENTO DE CARTERA, SEGÚN PLAN DE MEJORAMIENTO APROBADO POR LA
  SUPERINTENDENCIA DE SALUD 2026, PROYECTO DE ACUERDO 020 DE JULIO 2026…».
- Las 8 notas «212…» de la F son de julio de 2025: notas parciales de glosas
  aceptadas, trámites 123…. En esas filas, la nota de la G (julio de 2026) vale
  justo lo reclamado (E).
- **22 filas tienen en la F un número que no es una nota de esa factura.** En
  esas filas, la N quedó en rojo y con el porqué entre [corchetes]; no se puso la
  observación de otra factura.
  - 16 son el número de la misma factura: filas 53, 58, 64, 79, 81, 84, 119, 122,
    124, 126, 128, 133, 137, 139, 141 y 147. Las de las filas 133 y 147 son,
    además, notas débito.
  - 5 son notas de otra factura del mismo cuadro:
    - la 322153 es de la fila 138, no de la 129 ni de la 135;
    - la 322126 es de la fila 12, no de la 25;
    - la 322106 es de la fila 97, no de la 109;
    - la 322209 es de la fila 148, no de la 134.
  - En la fila 9, la nota 302065 es de la HUS462231, de una devolución de NUEVA EPS.
- **42 notas de saneamiento por el valor completo van ante la DIAN con el concepto
  1** («Devolución parcial…») y no con el 2 («Anulación de factura electrónica»).
  Son 34 de la F (filas 6, 8, 12, 20, 28, 33, 35, 39, 42, 43, 46, 48, 49, 50, 51,
  54, 56, 61, 66, 69, 72, 74, 75, 77, 87, 96, 98, 100, 106, 107, 112, 113, 114 y
  153) y las 8 de la G. Se le dijo como dato; si eso importa para la ADRES lo
  decide él.

**Cerrado (24-11, con el segundo CSV).** Se ubicó la nota crédito de las 22
facturas, todas en `202607`:
- **22 de 22**, una por factura, todas del 29/07/2026;
- todas valen justo lo reclamado (E);
- ninguna estaba en otra fila del cuadro.

Algunas eran un dígito mal escrito: en la fila 9 dice 302065 y la nota es la
322065; en la fila 25 dice 322126 y es la 322186. Las demás, en
«ANEXO_CUADRO_NOTAS_CREDITO_31124 - CON OBSERVACIONES.xlsx»:
- **N con las 148 observaciones y O con las 8**, comprobadas una por una contra
  el XML de cada nota.
- **La columna F no se cambió.** Las 22 celdas equivocadas van en rojo y con un
  comentario que dice la nota correcta y de quién es el número que estaba.
- Cada factura tiene una sola nota de saneamiento (148):
  - 104 van con el concepto DIAN 2, «Anulación de factura electrónica»;
  - 44 van con el 1, «Devolución parcial…», aunque son por el valor completo:
    36 de la F y las 8 de la G.

**Valores (24-11, tarde).** Yesid devolvió el archivo («pero antes de seguir
colocale los valores»). Su copia era igual a la entregada; solo la había vuelto a
guardar en Excel. Se entregó «ANEXO_CUADRO_NOTAS_CREDITO_31124 - CON
OBSERVACIONES Y VALORES.xlsx»:
- En la I va la fecha y en la J el valor de la nota que anula cada factura. Los
  dos datos salen del XML de la nota, con centavos.
  - En las 22 filas de la F equivocada, es la nota correcta.
  - **Columna P nueva, «VALOR NOTA CREDITO 2»**, con el valor de las 8 notas de
    la G. La pidió Yesid: «en la columna P sacar el valor de esa segundas notas
    de las que estan en la columna G». La fecha de cada una va en un
    comentario. En esas 8 filas, la I y la J quedaron con la nota 1 (la de la
    F), igual que la N y la O.
  - Antes, en esas 8 filas, la J tenía la nota de la G y la de la F iba en un
    comentario. Fue una propuesta de Claude, y se cambió con este pedido.
- J155 y P155 suman cada columna:
  - nota 1: **$736.312.597,50**;
  - nota 2: **$72.346.761**;
  - las dos juntas, $808.659.358,50, contra $802.451.589 de lo reclamado (E).
  La diferencia son las 8 notas parciales de 2025 de la F ($6.207.770), menos los
  50 centavos de la fila 56.
- La única diferencia es la fila 56, HUS311535, nota 322170: la nota vale
  $3.351.412,50 y lo reclamado es $3.351.413.

**Los PDF de las notas (24-11, tarde).** Yesid pidió, con la lista de las 148
facturas (la misma del ANEXO y en el mismo orden): «me traigas solo el PDF de la
nota credito que se realizo a estas facturas». Se le dio un bloque de
PowerShell para la sesión normal, solo de lectura del servidor. El bloque:
- copia **156 PDF**: uno por factura, y dos en las 8 facturas que tienen nota 1
  (de 2025) y nota 2 (de 2026);
- en las 22 facturas con la F equivocada, trae la nota correcta;
- los saca de la carpeta exacta de cada nota (`<AAAAMM>\FACTURAS_NOTA\<nota>\nc…pdf`;
  202607, y 202507 para las «212…»);
- los deja en `D:\USUARIO CARTERA\Documents\NOTAS_CREDITO_31124\PDF_NOTAS_CREDITO\`,
  nombrados `NC_<nota>_<factura>.pdf` como manda DS-23;
- deja un reporte, `PDF_NOTAS_CREDITO_reporte.csv`.

Las 134 carpetas que ya se habían listado traen un solo `nc…pdf`; las de las 22
notas corregidas no se habían listado.

**Corrido en el PC (24-11):** «RESUMEN: 156 de 156 PDF copiados (11.7 MB) en
D:\USUARIO CARTERA\Documents\NOTAS_CREDITO_31124\PDF_NOTAS_CREDITO». No hubo
ninguna excepción: cada carpeta tenía un solo PDF de la nota, también las de
las 22 notas corregidas.

#### PENDIENTE
- Que Yesid diga si se pone en la F el número correcto de las 22 notas. Se le
  ofreció; no se hizo sin su orden.
- Que decida si importan para la ADRES las 44 notas de saneamiento con el
  concepto 1, «Devolución parcial», y no el 2, «Anulación», aunque son por el
  valor completo. Son las filas 6, 8, 9, 12, 14(G), 20, 26(G), 28, 33, 35, 36(G),
  39, 40(G), 42, 43, 45(G), 46, 48, 49, 50, 51, 53, 54, 55(G), 56, 61, 62(G), 66,
  69, 72, 74, 75, 77, 83(G), 87, 96, 98, 100, 106, 107, 112, 113, 114 y 153.

#### LO QUE SIGUE
- Si este pedido se repite, pasar el script a `tools/` como un modo de
  `tools/extraer_notas_credito.py`. Hoy ese bot copia las carpetas de las notas,
  pero no lee la observación.
