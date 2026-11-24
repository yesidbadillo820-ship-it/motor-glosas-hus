### Observación de las notas crédito del ANEXO del paquete 31124 (24-11)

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

#### PENDIENTE
- Encontrar la nota crédito correcta de las 22 facturas. Se le dio un segundo
  bloque, también probado contra un servidor armado a propósito. El bloque
  recorre `202607`, luego `202608` y `202606`, y se queda con las notas cuyo XML
  dice anular cada factura. El resultado queda en
  `D:\USUARIO CARTERA\Documents\NOTAS_CREDITO_31124\NOTAS_DE_LAS_22_FACTURAS_31124.csv`.
  Con ese archivo se completa la N de esas filas. La F no se cambia; el número
  correcto se le dice aparte.

#### LO QUE SIGUE
- Si este pedido se repite, pasar el script a `tools/` como un modo de
  `tools/extraer_notas_credito.py`. Hoy ese bot copia las carpetas de las notas,
  pero no lee la observación.
