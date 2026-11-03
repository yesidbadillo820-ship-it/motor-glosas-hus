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

#### PENDIENTE
- El correo exacto de SANITAS y de UIS sale de los comprobantes de envío.
  Falta que Yesid corra el lector y pegue la salida. La ficha da para SANITAS
  `glosas@colsanitas.com` y `glosascuentasmedicas@colsanitas.com`; para las
  glosas de UIS no da ningún correo.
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
