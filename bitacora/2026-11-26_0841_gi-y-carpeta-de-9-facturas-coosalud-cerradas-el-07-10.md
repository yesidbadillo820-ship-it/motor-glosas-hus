### COOSALUD: dónde está la carpeta y qué GI tienen 9 facturas cerradas el 07-10 (26-11)

Yesid preguntó: «necesito mirar donde esta la carpeta y que GI tienen estas
facturas». Las facturas son HUS0000547360, 548817, 550988, 551596, 552146,
555837, 556521, 556938 y 552185.

**Lo que dice el registro del proyecto**
(`bitacora/2026-10-07_1042_cerrar-en-vco-las-10-de-coosalud-…`):
- Son 9 de las 10 facturas de COOSALUD que se cerraron en VCO la mañana del
  07-10-2026, con la respuesta de su trámite de DGH. La décima es la
  HUS0000545287, la médica.
- Venían de los paquetes de septiembre. El 22 y 23-09 quedaron a medias:
  - a 7 mixtas les faltaba la calidad;
  - a la 547360, además, los soportes;
  - a la 551596 y la 552185, los soportes.
- Sus pantallazos de cierre (`HUS…_cierre.png`, del 07/10/2026) quedaron en
  `D:\USUARIO CARTERA\Documents\CIERRES VCO 07-10-2026`. Ese día la carpeta
  tenía 58, y Yesid los contó.
- El GI que él dio el 30-09 para esas 10 es el GI-33-5531-2026 (CO-31). No se
  puso con el bot, porque con la carpeta de siempre rehacía el PDF del
  Dispensario del mismo número (P-11).
- Se entregó `CERRADAS EN VCO 07-10-2026 - 58 FACTURAS COOSALUD.xlsx` con la
  columna del GI vacía.
- Que hoy estén en una carpeta GI, o con GI en el control, no consta.

**Lo que se le dio:** un bloque para el PC que solo lee.
- Un script corto busca en los controles del mes del PC (`09 SEPTIEMBRE`,
  `10 OCTUBRE`… y sus copias `_GI`, hoja INICIAL) el CONSECUTIVO GI, la
  fecha y el medio de cada factura. Busca en Descargas, el Escritorio y
  Documentos.
- `tools/buscar_gi_facturas.py` con las 9 busca pantallazos, reportes del
  robot y archivos de carpetas GI. Recorre Documentos y también la carpeta de
  respuestas de Z: por su nombre de red: `\\Prime\servidor_cartera_glosas\…
  \2026\RESPUESTA GLOSAS (GI-GR-DEV)`.
- El script se probó con controles armados a propósito.

**Lo que mostró el PC (26-11).** Yesid pegó la salida de
`buscar_gi_facturas.py`:
- **Las 9 tienen su pantallazo de cierre del 07/10/2026**, y solo está en
  `D:\USUARIO CARTERA\Documents\CIERRES VCO 07-10-2026\HUS…_cierre.png`.
  El veredicto de las 9 es «SUBIDA … (carpeta sin GI)».
- **Ninguna está en una carpeta GI**, ni en Documentos ni en la carpeta de
  respuestas de Z: del 2026. El bot leyó 1.341 reportes y archivos de carpetas
  GI, y ninguno las nombra.
- Su único reporte es `reporte_vco_22sep.csv`, de la corrida del 22-09:
  - PENDIENTE_PDX en la 547360, la 551596 y la 552185;
  - OK_CALIDAD_ABIERTA en las 6 mixtas.

  Cuadra con la bitácora del 07-10.
- La primera parte del bloque, la del control del mes, no vino en lo que
  pegó. La volvió a correr sola.

**El control del mes (26-11).** `gi_en_controles.py` revisó 17 controles del
PC. Las 9 están solo en
`D:\USUARIO CARTERA\Documents\GI NOVIEMBRE 11-11-2026\CONTROL\09 SEPTIEMBRE.xlsx`,
hoja INICIAL: la copia del control de Z: que se sacó el 11-11 a las 17:07.
- Filas 1083, 1092, 1104, 1105, 1108, 1120, 1122, 1124 y 1357, todas a
  nombre de YESID PEREZ.
- **CONSECUTIVO GI: «#N/A» en las 9.** Son de las 136 con «#N/D» para las
  que Yesid dio el GI-33-5531-2026 el 30-09 (CO-31). Ese número nunca se
  escribió.
- **Notificación: 24/09/2026, PLATAFORMA.** No cuadra con la evidencia. El
  22/23-09 quedaron abiertas, con la calidad o los soportes pendientes, y el
  pantallazo de cierre es del 07/10/2026. Cambiarla lo decide él.
- `armar_gi_notificacion.py` no toma filas que traen algo en el GI, y
  «#N/A» cuenta. Para armar su carpeta con el bot hay que darle un Excel de
  entrada propio, como el del GI-33-5701-2026, en otra carpeta para no rehacer
  el PDF del Dispensario (P-11).

#### PENDIENTE

- P-11: si se les arma la carpeta GI-33-5531-2026 de COOSALUD (aparte de la
  del Dispensario) y qué fecha de notificación va: la del control (24/09) o
  la del pantallazo (07/10). La décima del grupo es la HUS0000545287.

#### LO QUE SIGUE

- Según lo que salga, armar su carpeta GI o llenar la copia del control (DS-21,
  `carpeta_gi_gr.py`), con el número que él diga.
