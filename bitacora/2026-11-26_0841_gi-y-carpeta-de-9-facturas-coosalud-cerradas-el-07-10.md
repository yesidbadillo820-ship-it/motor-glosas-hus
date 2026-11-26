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

**La carpeta, con la fecha del pantallazo (26-11).** Yesid: «armala con la
fecha del pantallazo 07/10». Se le dio un bloque para el PC (P-11):
- Un script copia de la copia del control (`GI NOVIEMBRE 11-11-2026\CONTROL\09
  SEPTIEMBRE.xlsx`) los renglones de las 9, tal cual. Deja vacíos el GI, la
  fecha y el medio, y agrega la fila del control. Si una factura no está una
  sola vez, o no es de COOSALUD o de YESID, no arma nada.
- `armar_gi_notificacion.py` corre con `--gi-coosalud GI-33-5531-2026`,
  `--raiz "D:\USUARIO CARTERA\Documents\GI COOSALUD 07-10-2026"` y
  `--buscar-tambien` sobre `CIERRES VCO 07-10-2026`. La carpeta del Dispensario
  (`Documents\GI-33-5531-2026`) no se toca.
- Queda:
  - `GI COOSALUD 07-10-2026\GI-33-5531-2026\SOPORTES` con los 9 pantallazos;
  - el PDF de 10 hojas;
  - `9 FACTURAS COOSALUD 07-10-2026_GI.xlsx`, con el GI, el 07/10/2026,
    PLATAFORMA y la fila del control, para pasar las celdas al control de Z:.
- Se probó con un control y carpetas simulados:
  - las 9 quedaron con GI-33-5531-2026, 07/10/2026 y PLATAFORMA;
  - el PDF del Dispensario y el control siguieron intactos;
  - el pantallazo de la HUS545287, que estaba en la misma carpeta, no entró.

**Armada en el PC (26-11).** Yesid corrió el bloque:
- el script tomó las 9 del control, en las filas 1083, 1092, 1104, 1105,
  1108, 1120, 1122, 1124 y 1357;
- el bot dio 9 filas con GI, 9 con evidencia (fecha y PLATAFORMA puestas) y 0
  sin evidencia. Ninguna quedó marcada para revisar;
- en `D:\USUARIO CARTERA\Documents\GI COOSALUD 07-10-2026\GI-33-5531-2026\`
  quedaron SOPORTES, con 9 pantallazos, y `GI-33-5531-2026.pdf`, con «OK: 9
  paginas» más la carátula;
- al lado quedaron `9 FACTURAS COOSALUD 07-10-2026_GI.xlsx` y `_GI_CONTROL.xlsx`.

La carpeta del Dispensario no se tocó: el bot solo escribió en `GI COOSALUD
07-10-2026`.

**Otras 4 (26-11, tarde).** Yesid preguntó: «que GI le dimos a estas facturas
HUS0000366685 HUS0000366738 HUS0000366960 HUS0000367516».
- En el registro no consta ningún GI para ellas.
- La HUS366738 y la HUS366960 son del LOTE 03 del paquete del 09-10 (DGH
  196260 a 196270). Ese lote fue en el MASIVO del 19-10, todo con RE9502. En
  VCO, la planilla del 14-10 les puso RE9502 con la fecha de la factura (P-58).
- La HUS366685 y la HUS367516 no salen en ningún archivo del proyecto.
- Se le dio el mismo bloque de búsqueda, con estas 4: el control del mes y las
  carpetas GI de Documentos y de Z:.
- **Lo que mostró el PC:**
  - **HUS366685 y HUS367516: GI-33-5595-2026.** Su pantallazo de cierre, del
    09/10/2026, está en `D:\USUARIO CARTERA\Documents\GI-33-5595-2026\SOPORTES`
    y en Z:, en `…\RESPUESTA GLOSAS (GI-GR-DEV)\10. OCTUBRE\COOSALUD\RESPUESTA
    GLOSA INICIAL\GI-33-5595-2026\SOPORTES`.
    - Ese GI no estaba en la bitácora. Es el de los cierres del 09-10 del
      paquete del 09-10.
  - **HUS366738 y HUS366960: sin GI.** Se cerraron en VCO el 14/10/2026: son
    del LOTE 03 y se contestaron después del resto. Su pantallazo solo está en
    `CIERRES VCO 09-10-2026\SOPORTES` y no entraron al GI-33-5595-2026.
  - **En el control de octubre, las 4 tienen el GI vacío** (filas 974 a 977).
    Son dos copias del 11-11:
    - `Downloads\_ORGANIZADO\01_EXCEL\10 OCTUBRE_GI.xlsx`, sin fecha ni medio;
    - `GI NOVIEMBRE 11-11-2026\CONTROL\10 OCTUBRE.xlsx`, la copia de Z:, con
      «notificada 29/10/2026, PLATAFORMA».

    Esa fecha no cuadra con los pantallazos, que son del 09/10 y del 14/10.
- La ruta del GI-33-5595-2026 en Z: se anotó en P-12 como ejemplo real.

**El GI del paquete del 09-10 (26-11, tarde).** Yesid: «es que me falta
colocarle el gi a estas», con una tabla del control de 390 facturas de
COOSALUD, todas a su nombre:
- 379 entregadas el 13-10 y 11 el 20-10, que son el LOTE 03;
- fecha del documento en DGH y notificación de la objeción del 09-10-2026.

Es el paquete del 09-10 completo. Las 390 se pasaron a un TXT y se contaron:
no hay ninguna repetida.
- Lo que ya se sabía: el GI-33-5595-2026 existe en Documentos y en Z:
  (`10. OCTUBRE\COOSALUD\RESPUESTA GLOSA INICIAL`), con los cierres del
  09/10/2026. Las cerradas después (14/10, como la HUS366738 y la HUS366960)
  no están en ninguna carpeta GI.
- **Lo que ya decía la bitácora del 11-11:** en el control de Z: sus 390 de
  octubre quedaron «con fecha 29/10/2026 y PLATAFORMA, sin GI. El número lo da
  él (CO-31)». Ese día el otro chat no sabía de la carpeta GI-33-5595-2026.
  - Por DS-21, la fecha y el medio que ya están escritos no se tocan; solo
    falta el GI.
  - Las que no estén en ninguna carpeta GI llevan el número que él dé (DS-20).
- Se le dio un bloque que solo lee (`gi_paquete_0910.py`, unos 350 renglones, con
  las 390 adentro). Para cada factura busca:
  - su primer pantallazo de cierre de VCO entre el 09-10 y el 08-11-2026, y la
    carpeta GI donde está, en Documentos y en Z:;
  - su fila en la copia del 11-11 del control de octubre.

  *Lo propuso Claude:* los pantallazos del 09-11 en adelante son del paquete
  siguiente (GI-33-5701-2026). Se muestran, pero no dan el GI.

  Deja en `D:\USUARIO CARTERA\Documents\GI COOSALUD 09-10-2026\`:
  - `GI PAQUETE COOSALUD 09-10-2026 - FACTURA POR FACTURA.xlsx`, con estas hojas:
    - RANGOS: las celdas de la columna del GI, en tramos de filas seguidas, con
      la primera y la última factura de cada tramo. Así se comprueba que la copia
      del 11-11 sigue alineada con el control de Z: antes de escribir;
    - FECHA DEL PANTALLAZO: las celdas de la fecha, por si él decide poner la
      del pantallazo, como con las 9 del 07-10. No se aplica sola;
    - FACTURAS, CARPETAS GI y LEEME;
  - si hay facturas «SIN GI», `SIN GI - ENTRADA DEL BOT DEL GI.xlsx`: sus
    renglones del control, tal cual. En pantalla sale el comando del bot del GI
    con `GI-33-NNNN-2026`, que se cambia por el número que él dé.
  - No toca el control, ni Z:, ni las carpetas. No escribe en filas que ya
    tienen GI, ni en las de otro gestor o de otra entidad.
  - Mientras recorre Z:, avisa cada 30 segundos que sigue buscando.
- **Cómo se probó.** Con un PC y un Z: de ensayo, con las 390 y el GI en la
  columna T. Todo salió como se esperaba:
  - un pantallazo viejo (07/09) no contó;
  - uno del 11/11 quedó aparte, y la que solo tiene ese salió «SOLO HAY
    PANTALLAZOS DESDE EL 09-11»;
  - dos carpetas GI el mismo día salieron «VARIOS GI», sin escoger;
  - los tramos se cortaron en la fila de otro gestor, en la que ya tenía GI y en
    las que no llevan el 5595;
  - la fila sin fecha ni medio salió con la fecha del pantallazo y PLATAFORMA;
  - el bot del GI (el de la rama principal), corrido con el comando que da la
    pantalla, armó la carpeta, sus 3 pantallazos y el PDF. Dejó el 29/10 que
    traían.

#### PENDIENTE

- El paquete del 09-10 (390): que Yesid corra el bloque y pegue la salida.
  Con eso:
  - él escribe el GI-33-5595-2026 en los tramos de RANGOS del control de Z:,
    después de mirar la primera y la última factura de cada tramo;
  - para las que salgan «SIN GI», él da el número (o decide si entran al 5595)
    y corre el comando que da la pantalla;
  - el 29/10 de la fecha se queda (DS-21) mientras él no diga otra cosa. Los
    pantallazos dicen 09/10 o 14/10.

- Que Yesid pase al control de Z: las celdas de las 9, en esas filas:
  - el GI: va GI-33-5531-2026 donde hoy dice «#N/A»;
  - la fecha: va 07/10/2026 donde hoy dice 24/09/2026.
- La copia de la carpeta en Z:, en la carpeta de COOSALUD del mes de la
  respuesta (octubre). Va cuando él lo pida.
- La HUS0000545287, la décima del grupo, no se incluyó: no estaba en su
  lista.
- Las 4 de octubre (Yesid decide):
  - si en el control de Z: se pone el GI-33-5595-2026 a la HUS366685 y la
    HUS367516, y con qué fecha;
  - qué GI llevan la HUS366738 y la HUS366960. Con el número que él dé se les
    arma la carpeta, como la del GI-33-5531-2026.

#### LO QUE SIGUE

- Según lo que salga, armar su carpeta GI o llenar la copia del control (DS-21,
  `carpeta_gi_gr.py`), con el número que él diga.
