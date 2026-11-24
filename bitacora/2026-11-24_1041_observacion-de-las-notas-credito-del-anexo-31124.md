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

#### PENDIENTE
- Que Yesid corra el bloque y suba el CSV. Con eso se llenan las columnas N y O
  del ANEXO, sin tocar nada más, y se avisa:
  - qué notas no aparecen;
  - cuáles no traen observación en el XML;
  - cuáles anulan una factura distinta a la del cuadro.
- No se sabe con certeza en qué campo del XML pone el DGH la observación. Se
  toma `cbc:Note`, que es lo más probable. El CSV trae además el motivo y la
  lista de archivos, por si está en otro lado.

#### LO QUE SIGUE
- Si este pedido se repite, pasar el script a `tools/` como un modo de
  `tools/extraer_notas_credito.py`. Hoy ese bot copia las carpetas de las notas,
  pero no lee la observación.
