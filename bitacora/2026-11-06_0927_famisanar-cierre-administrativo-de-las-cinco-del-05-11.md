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

#### PENDIENTE

- **Decide Yesid:**
  - la colonoscopia: mirar primero el renglón del 452305 en el anexo;
  - si las tres diferencias de $100 se defienden o se aceptan;
  - si se corrige la suma a $3.157.400;
  - quién carga en DGH: si es el Ing. Nelson, se rehace el MASIVO con la fecha
    real.
- **El número del GI.**
- **Las evidencias:**
  - el reporte de trámite de DGH de las cinco;
  - después del envío, el PDF del correo.

#### LO QUE SIGUE

- Con las decisiones y el número: el GI, SOPORTES, el correo y el LEEME. Después
  se pasa a MUTUAL (prioridad 2).

#### CHANGELOG

- Sin cambios de código. Solo esta nota.
