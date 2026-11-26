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
  pegó.

#### PENDIENTE

- Que Yesid pegue la parte del control del mes (`gi_en_controles.py`), para
  saber si en el control tienen el GI-33-5531-2026, el GI-33-5532-2026 o
  nada.
- P-11 sigue abierta: ponerles el GI sin rehacer el PDF del Dispensario.

#### LO QUE SIGUE

- Según lo que salga, armar su carpeta GI o llenar la copia del control (DS-21,
  `carpeta_gi_gr.py`), con el número que él diga.
