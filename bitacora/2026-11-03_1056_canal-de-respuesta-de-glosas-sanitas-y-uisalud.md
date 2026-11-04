### Por dónde se contestan las glosas de SANITAS y de UISALUD (03-11)

**Lo que preguntó Yesid** (urgente, la primera vence el mismo 03-11): por qué
plataforma o a qué correo, y en qué formato, se contestan las glosas de dos
entidades del HUS. Gestor: Yesid Pérez.

| Factura | Entidad | Radicado (consecutivo DGH) | Valor | Notificada | Vence |
|---|---|---|---|---|---|
| HUS0000552338 | U220201 SANITAS EPS subsidiado | 196601 | $155.100 | 22-10 | 03-11 |
| HUS0000554623 | U220201 SANITAS EPS subsidiado | 196671 | $295.800 | 23-10 | 04-11 |
| HUS0000550157 | C240101 UISALUD (UIS) | 196675 | $207.300 | 23-10 | 04-11 |

**Lo primero que salió: las tres son GLOSAS RATIFICADAS, no iniciales.** Están
en la hoja RATIFICADA de la entrega del 03-11
(`Z:\…\01. NOTIFICACION GLOSAS Y DEVOLUCIONES\2026\11 NOVIEMBRE\03\GLOSAS Y DEVOLUCIONES 03 NOVIEMBRE.xlsx`,
renglones 20 a 22). En la hoja R el estado es «Glosa_Ratificada». El detalle de
la hoja R suma exacto lo de la tabla: $155.100, $295.800 y $207.300. Las
iniciales ya se contestaron, por correo:

| Factura | Glosa inicial | Respuesta | Enviada a la entidad |
|---|---|---|---|
| HUS0000552338 | $2.885.800 (DGH 192937) | GI-19-5558-2026 | 05-10, CORREO |
| HUS0000554623 | $10.233.200 (DGH 193691) | GI-19-5580-2026 | 15-10, CORREO |
| HUS0000550157 | $220.200 (DGH 191706) | GI-30-5502-2026 | 21-09, CORREO |

Salen del Excel de control de la coordinación:
`Z:\…\2. TRAMITE DE GLOSAS\2026\RESPUESTA GLOSAS (GI-GR-DEV)\<mes>.xlsx`,
hojas INICIAL, RATIFICADA y DEVOLUCIONES. Trae las columnas «CONSECUTIVO
GI/GR», «FECHA NOTIFICACION ENTIDAD», «MEDIO DE NOTIFICACION» y «ESTADO». En
el de octubre, las tres ratificadas (RATIFICADA, renglones 82 a 84) tienen
**esas columnas vacías: todavía no se han contestado**.

**El canal, según ese mismo control.** Se tomó una muestra: los dos primeros
renglones de cada entidad, por hoja y por mes, de 2025 y 2026.
- **SANITAS, ratificadas:** van por **CORREO** en casi todos los meses. Las
  últimas fueron GR-19-2236-2026 (23-09) y GR-19-2221-2026 (17-09). En dos
  consecutivos dice PLATAFORMA (GR-19-1825-2026 de febrero y GR-33-2083-2026
  de junio, este escrito «PALTAFORMA»), y no se sabe cuál.
- **SANITAS, devoluciones:** van por **PLATAFORMA**. Encaja con PRED WEB, que
  la ficha de entidades da para las devoluciones.
- **UIS / UISALUD:** solo hay respuestas a glosa inicial, siempre por
  **CORREO**: GI-11-3366-2025 (marzo de 2025), GI-33-4728-2026 (abril de
  2026) y GI-30-5502-2026 (septiembre de 2026). **A UIS nunca se le ha
  contestado una ratificada:** esta es la primera.
- **SIIFA no tiene ninguna de las tres facturas.** El auditor corrió
  `siifa_reporte_seguimientos.py --factura … --ver-campos` y salió «SIIFA no
  devolvió seguimientos» en las tres.

**El formato, según las carpetas de respuestas anteriores** (nombres de
archivo; el contenido no se ha leído):
- SANITAS ratificada (`09. SEPTIEMBRE\SANITAS\GLOSA RESPUESTA RATIFICADA\GR-19-2236-2026\`):
  - el oficio `GR-19-2236-2026.pdf`;
  - el Excel `900006037.xls`, con el NIT del HUS de nombre;
  - un PDF por factura (`HUS538897.pdf`, `HUS548650.pdf`);
  - el comprobante `RADICADO RTA GLOSA.pdf`.
- UIS (`09. SEPTIEMBRE\UIS\GI-30-5502-2026\`): el PDF de la factura
  (`HUS0000550157.pdf`) y `EVIDENCIA ENVIO CORREO.pdf`.

**Otras cosas que salieron:**
- `RADICAR_FACTURAS_ENTIDADES.xlsx` no está ni en D:\USUARIO CARTERA ni en
  Z:, hasta 4 niveles. La ficha del repositorio no tiene de dónde
  actualizarse.
- En SANITAS, la ratificada de la HUS0000554623 dice que «estos valores de
  glosa serán revisados de forma conjunta en el proceso de conciliación».

**Lo que se entregó:**
- `siifa_reporte_seguimientos.py --factura … --ver-campos`, para las tres
  facturas;
- un buscador de solo lectura, que dejó el informe
  `D:\USUARIO CARTERA\Documents\BUSQUEDA_CANAL_GLOSAS_03112026.txt`
  (331 segundos, 7.086 renglones);
- un lector de los comprobantes de envío, que saca el remitente, el
  destinatario y el asunto, muestra el Excel `900006037.xlsx` y copia todo a
  `D:\USUARIO CARTERA\Documents\PRUEBA_CANAL_GLOSAS_03112026`. Se probó con
  archivos de ensayo.

**Lo que mostraron los comprobantes de envío.** Yesid subió el ZIP
`PRUEBA_CANAL_GLOSAS_03112026.zip`, con lo que copió el lector. Todos los
PDF traen texto: son el correo enviado, impreso desde el webmail SOGo de
sinacsc.com.
- **SANITAS** (GI-19-5558-2026 del 05-10, GI-19-5580-2026 del 15-10 y
  GR-19-2236-2026 del 23-09):
  - se manda desde `radicadevoluciones@sinacsc.com` a
    **`glosas@colsanitas.com`**. `glosascuentasmedicas@colsanitas.com`, que
    da la ficha, no aparece en ninguno de los tres envíos;
  - el asunto es «SANITAS_NOTIFICACIÓN RESPUESTA A GLOSA RATIFICADA
    GR-19-2236-2026»; las iniciales dicen «… A GLOSA INICIAL …»;
  - el cuerpo: «SEÑORES / SANITAS EPS / De acuerdo al asunto me permito
    emitir trámites de respuestas a GLOSA RATIFICADA, en documentos adjuntos
    para su respectiva validación y pertinencia. / Consecutivo: … / Sin otro
    particular.»;
  - los adjuntos de la ratificada: un PDF por factura y `900006037.xls`. En
    las iniciales va también el oficio GI en PDF, y en la GI-19-5580 un
    `SOPORTES.zip`.
- **El Excel de SANITAS** (`900006037.xlsx` de GI-19-5558-2026) es el mismo
  archivo de notificación de la EPS: hoja «Glosa», 66 columnas, un renglón
  por objeción. El hospital llena las tres últimas: ACEPTA (0), NO_ACEPTA (el
  valor) y OBSERVACIONES_RESPUESTA_GLOSA (el texto). El archivo de 7 columnas
  que lee `organizar_objeciones_sanitas.py` es otra versión, más corta.
- **El oficio de remisión de la ratificada** (`GR-19-2236-2026.pdf`):
  - el título es «REMISION RESPUESTA GLOSA RATIFICADA», con el número de
    oficio, la entidad, el gestor y la fecha;
  - una tabla por factura: fecha y valor de la glosa, valor aceptado y valor
    no aceptado, más el total;
  - la nota del art. 57 de la Ley 1438 de 2011 y la firma del gestor.
- **UIS** (GI-30-5502-2026 del 21-09, desde `glosashus13@sinacsc.com`, y
  GI-33-4728-2026 del 10-04, desde `glosashus09@sinacsc.com`):
  - van a **`salud@uis.edu.co` y `facturacion.uisalud@uis.edu.co`**;
  - el asunto es «NOTIFICACION DE RESPUESTA GLOSA INICIAL UISALUD
    <consecutivo>»;
  - el adjunto es el PDF del «TRAMITE DE OBJECIÓN» impreso desde Dinámica,
    uno por factura (`HUS0000550157.pdf`, 4 páginas).
- **Lo que no cuadra:** en el comprobante de la GI-30-5502-2026 (21-09) solo
  figuran como adjuntos una JPG de 48,3 KiB y una PNG de 14,4 KiB. El PDF
  `HUS0000550157.pdf` no aparece; en el de abril (GI-33-4728) sí aparece el
  PDF de la factura. Puede que la respuesta inicial de esa factura le haya
  llegado a UIS sin el PDF: está por confirmar en la carpeta de enviados de
  `glosashus13@sinacsc.com`.
- Quedó como pendiente P-160 en `docs/DECISIONES_DEL_AUDITOR.md`, para que
  Yesid lo confirme.

**FAMISANAR y otra de SANITAS (03-11, segundo pedido).** Yesid trajo cinco
facturas más. Se corrió un buscador nuevo (`CANAL_FAMISANAR_03112026.txt`,
159 segundos), que lee las notificaciones, el control de cada mes y los
comprobantes de las respuestas más recientes.

| Factura | Entidad | DGH | Valor | Vence |
|---|---|---|---|---|
| HUS0000557569 | C260046 FAMISANAR contributivo ambulatorios | 196359 | $175.400 | 03-11 |
| HUS0000557819 | U220211 SANITAS contributivo | 196364 | $6.710.046 | 03-11 |
| HUS0000566599 | C260043 FAMISANAR contributivo | 196382 | $3.500 | 04-11 |
| HUS0000566602 | C260043 FAMISANAR contributivo | 196377 | $1.617.680 | 04-11 |
| HUS0000569053 | C260045 FAMISANAR subsidiado ambulatorios | 196381 | $2.057.800 | 04-11 |

- Las cinco son **glosa inicial**, administrativas, de la entrega del 26-10
  (`10 OCTUBRE\26\GLOSAS Y DEVOLUCIONES 26 OCTUBRE.xlsx`, hoja INICIAL,
  renglones 97 a 104). En el control de octubre (hoja INICIAL, renglones 1076
  a 1083) **no tienen GI y el ESTADO dice «#N/A»: no se han contestado.** La
  notificación dice gestora Karen Ortiz y el control dice Yesid Pérez.
- **FAMISANAR, glosa inicial:** por **correo a
  `respuestaglosas@famisanar.com.co`**, desde `radicadevoluciones@sinacsc.com`.
  Se comprobó con GI-19-5615-2026 (20-10) y GI-30-5637-2026 (26-10).
  - Asunto: «NOTIFICACION RESPUESTA A GLOSA INICIAL GI-…».
  - Adjuntos: el oficio GI en PDF y `SOPORTES.zip`, con un PDF por factura.
    No lleva Excel.
  - En el control de 2026, las iniciales de FAMISANAR dicen CORREO 1.744
    veces (más 5 «CORREO ELECTRONICO»), PLATAFORMA 124 y vacío 126. No se
    sabe cuál plataforma.
- **FAMISANAR, devoluciones:** por correo a
  `respuestadevoluciones@famisanar.com.co`, desde `devoluciones03@sinacsc.com`
  (DEV-16-568 y DEV-16-580, marzo). FAMISANAR contesta acusando recibo.
- **Lo que no cuadra:**
  - El texto de los dos correos de octubre dice «consecutivo: GI-30-5637-2025»
    y «GI-19-5615-2025», pero los consecutivos son de 2026: la plantilla del
    correo trae el año viejo.
  - En `SOPORTES` de GI-30-5637-2026 quedó
    `HUS0000561944-TAMIZAJE NEONATAL..pdf.crdownload`, una descarga que no
    terminó. Puede que ese soporte no haya llegado completo dentro del zip.
- SIIFA: falta la salida del comando de las cinco facturas. FAMISANAR sí
  registra glosas del HUS en SIIFA.

#### PENDIENTE
- La salida de SIIFA de las cinco facturas del segundo pedido.
- Que Yesid confirme P-160 y diga si se completa la ficha de entidades
  (`entidades.json`: UIS sin canal de glosas, SANITAS con un correo que no
  se usa).
- Revisar si el correo de la GI-30-5502-2026 (UIS, 21-09) llevó el PDF de la
  respuesta.
- Qué plataforma se usó en las dos ratificadas de SANITAS que dicen
  PLATAFORMA (febrero y junio): nadie lo ha dicho.
- Contestar las tres ratificadas: la HUS0000552338 vence el 03-11, y las
  otras dos el 04-11. El consecutivo GR lo pone el auditor.
- Cuando Yesid confirme el correo de UIS, anotarlo en
  `docs/DECISIONES_DEL_AUDITOR.md` (5.5) y en la ficha «UIS» de
  `tools/suite_cartera_hus/config/entidades.json`, que hoy está vacía en
  glosas.

#### LO QUE SIGUE
- Con la salida del lector, el correo y el formato confirmados, y la
  respuesta a las tres ratificadas.
