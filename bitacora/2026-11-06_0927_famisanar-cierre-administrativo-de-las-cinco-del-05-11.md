### FAMISANAR: el cierre administrativo de las cinco glosas iniciales del 05-11 (06-11)

Yesid, 06-11-2026: «FAMISANAR ya está respondido… El objetivo es cerrar
administrativamente FAMISANAR, no volver a trabajar casos que ya están
respondidos». Pidió verificar primero el estado de cada envío y decir
exactamente qué falta. También pidió que la bitácora separe tres cosas: la
respuesta elaborada, la respuesta enviada y el GI generado. Las respuestas son
las del 05-11 (`bitacora/2026-11-05_1642_famisanar-…`).

**Estado al 06-11, por la mañana.** Sale de los archivos del 05-11 y de la
bitácora. No hay ninguna evidencia posterior.

| Factura | Objeción DGH | Plan | Conceptos | Objetado | Vence (Cartera) | Elaborada | Cargada en DGH | Enviada a FAMISANAR | GI |
|---|---|---|---|---|---|---|---|---|---|
| HUS0000569027 | 196395 | Subsidiado | 6 | $2.056.200 | 05-11 (venció) | Sí, 05-11 | Sin evidencia | No | No |
| HUS0000567259 | 196507 | Contributivo | 35 | $865.900 | 06-11 | Sí, 05-11 | Sin evidencia | No | No |
| HUS0000568718 | 196499 | Contributivo | 4 | $6.600 | 06-11 | Sí, 05-11 | Sin evidencia | No | No |
| HUS0000570553 | 196498 | Contributivo | 10 | $75.852 | 06-11 | Sí, 05-11 | Sin evidencia | No | No |
| HUS0000571142 | 196500 | Contributivo | 8 | $97.900 | 06-11 | Sí, 05-11 | Sin evidencia | No | No |

En total son 63 conceptos por $3.102.452. «Vence» sale de la columna VENCE de
la hoja INICIAL de `GLOSAS_Y_DEVOLUCIONES_26_OCTUBRE.xlsx`. «Sin evidencia»
quiere decir que no hay trámite de DGH ni pantallazo (G-30). El export que se
tiene es del 26-10, y no muestra lo que se haya cargado después.

**Lo que se verificó del MASIVO del 05-11, sin modificarlo.** Se hizo con
`comprobar` de `tools/masivo_tramites_dgh.py`, comparando contra la hoja «I» del
libro, y salió OK:
- están los 63 renglones y las 34 columnas, iguales al export, y no falta
  ningún Oid;
- las cuatro columnas del cargue no tienen ninguna celda vacía. Todos los
  renglones van con RE9901 y aceptado $0;
- los 63 textos llevan la frase de MG-07. Ninguno trae corchetes ni «se dará
  por levantada»;
- la Res. 2765 de 2025, que citan las CO0601 y CO0701, es la que el motor usa
  para los servicios de 2026 (`app/services/few_shot_gold.py:636-644`);
- las tres diferencias de $100 se rehicieron y dan exacto, incluida la cifra de
  FAMISANAR: $114.200 y $156.200 salen de aplicar el 5 % antes de ajustar a la
  centena;
- la colonoscopia es SOAT 18504, del capítulo III, artículo 20, grupo 10
  (`cups_soat_homologacion.json.gz`). El liquidador da las mismas cinco líneas
  del texto.

**Lo que no cuadra, y se le dijo antes de tocar nada:**
1. **La suma del texto de la colonoscopia** (HUS569027, TA0801):
   - el texto dice que el grupo 10 vale $3.157.500, pero las cinco líneas que
     nombra suman $3.157.400;
   - las dos cifras salen del liquidador del motor: el total se saca de la suma
     de las UVB, y cada línea se ajusta a la centena por separado;
   - la defensa no cambia, porque lo facturado ($2.199.800) queda por debajo de
     cualquiera de las dos;
   - se propone poner $3.157.400 para que la suma cierre. Espera su visto bueno.
2. **El anexo firmado de FAMISANAR no se ha mirado en la colonoscopia.**
   - Lo decidió Yesid el 28-10: `PROPUESTA_2026_BASE_FINAL_FAMISANAR.xlsx` es el
     anexo del contrato S-13-1-03-1-04958, y su renglón manda sobre la modalidad
     general.
   - El anexo no está en el repositorio. Desde la nube no se puede ver qué dice
     del 452305.
   - Si dice $166.800, FAMISANAR tiene razón y la defensa no se sostiene.
   - En el motor del PC se mira en Gestión → Tarifas, con EPS «FAMISANAR» y
     CUPS «452305», si el anexo ya se importó.
3. **La fecha de cargue del MASIVO** dice 05-11. Si el Ing. Nelson lo carga
   hoy, tiene que decir la fecha real. Rehacerlo solo cambia esa columna, y
   también espera su visto bueno.

**Cómo se cierra, según lo que ya está decidido:**
- OT-10 y el cierre del 03-11 de la GI-33-5665-2026: un GI para el lote, que
  se envía con SOPORTES.zip y sin Excel.
- G-19: el número del GI lo da Yesid.
- G-36: el GI va en Word con el membrete de SINAC.
- G-30: la evidencia es el trámite de DGH y el correo enviado.

Los pasos son estos:
1. Cargar en DGH (Yesid o el Ing. Nelson) y sacar el reporte de trámite de las
   cinco.
2. Con ese reporte se arma SOPORTES, un PDF por factura (`HUS569027.pdf`…).
3. El GI va en Word y en PDF.
4. El correo va a `respuestaglosas@famisanar.com.co`, desde
   `radicadevoluciones@sinacsc.com`, con el GI y SOPORTES.zip.
5. El PDF del correo enviado se guarda en
   `D:\USUARIO CARTERA\Documents\GI-33-<consecutivo>-2026\` y se sube a DGH.

El último GI anotado en la bitácora es el GI-33-5665-2026 (FAMISANAR, 03-11).

**06-11, a media mañana: las cinco ya están cargadas en DGH, y el GI lo dio Yesid.**
- **Los trámites.** Yesid subió los cinco trámites de DGH, uno por factura. Él
  mismo los cargó a mano: elaboró y confirmó BPY, sin el MASIVO del Ing.
  - Son el 196238 (HUS567259), el 196239 (HUS568718), el 196241 (HUS569027), el
    196242 (HUS570553) y el 196244 (HUS571142).
  - Los cinco dicen «Confirmado», con RE9901 y aceptado $0.
  - Concepto por concepto, el valor y el texto son iguales a los del MASIVO del
    05-11: los 63, por $3.102.452. Se comprobó con un cruce que lee el PDF y el
    MASIVO.
  - Con eso quedan tomadas las decisiones de la ficha: la colonoscopia va con el
    texto tal cual (dice $3.157.500), las tres de $100 se defienden y el MASIVO
    no se usa, así que su fecha de cargue ya no importa.
- **Lo que no cuadra:** los cinco trámites dicen FECHA DOCUMENTO 03/11/2026,
  entre las 4:45 y las 4:50 p. m. Los textos se hicieron el 05-11 y se
  entregaron ese día a las 4:41 p. m. Las horas coinciden con el 05-11, pero la
  fecha dice 03-11. Se le dijo a Yesid; lo decide él.
- **El GI.** Yesid, 06-11: «GI-33-5678-2026» para FAMISANAR y «PARA MUTUAL SERIA
  LA GI-33-5679-2026». Se usan tal cual (G-19).
- **Lo que se entregó** (en el chat; no va al repositorio):
  `RESPUESTA GLOSAS FAMISANAR GI-33-5678-2026.zip`, con:
  - el oficio GI-33-5678-2026.docx, con el membrete de SINAC (G-36): la tabla
    de las cinco facturas con su trámite, la respuesta resumida por tipo de
    glosa (sin cifras nuevas) y la frase de MG-07. Le faltan el nombre y el
    cargo de quien firma, que no están en ningún registro;
  - SOPORTES: los cinco trámites con el nombre corto (HUS569027.pdf…), como en
    Z:, y SOPORTES.zip para el correo;
  - el correo para FAMISANAR, con la forma del de Chicamocha que se comprobó el
    03-11 contra los envíos reales;
  - el LEEME.

**Estado al cierre de esta tanda:**

| Factura | Elaborada | Cargada en DGH | Enviada a FAMISANAR | GI |
|---|---|---|---|---|
| Las cinco | Sí, 05-11 | Sí: trámites 196238 a 196244, «Confirmado» | Todavía no | GI-33-5678-2026, oficio armado sin la firma |

**Cerrado por Yesid (06-11, mediodía):** «famisanar eso ya esta okay eso ya
dejelo». FAMISANAR se da por cerrado y no se vuelve a tocar.
- No llegaron al chat el nombre de quien firma el GI ni el PDF del correo
  enviado: el envío lo hizo o lo hace Yesid por su cuenta.
- Para el informe de noviembre queda así: elaborada, cargada en DGH y GI
  asignado. Enviada, según Yesid, sin evidencia en el chat.

#### PENDIENTE

- Nada de FAMISANAR: Yesid lo dio por cerrado el 06-11.
- El GI-33-5679-2026 es para MUTUAL: se usa en la prioridad 2.

#### LO QUE SIGUE

- Con las decisiones y el número: el GI, SOPORTES, el correo y el LEEME. Después
  se pasa a MUTUAL (prioridad 2).

#### CHANGELOG

- Sin cambios de código. Solo esta nota.
