# Salud Total desde la Bandeja

**Qué es.** El archivo de respuesta de SALUD TOTAL (`RTAGLOSA_900006037_….txt`), armado
con lo que se contestó en la Bandeja. Antes salía de la pantalla «Salud Total», que
contestaba cada registro con una plantilla y no con la respuesta de la Bandeja.

Lo pidió Yesid el 30-11-2026: «la idea es que todo quede y que lo puedan hacer desde la
bandeja como ya hemos echo tdo». Las tres decisiones de ese día están en
`docs/DECISIONES_DEL_AUDITOR.md`, PN-90.

## Cómo se usa

1. En la Bandeja, se contesta la factura de SALUD TOTAL como cualquier otra, con
   «Analizar todos»: una respuesta por cada grupo de renglones con el mismo código y la
   misma observación (MG-24).
2. Se abre «Marcar radicada» de esa glosa. Aparece **«El archivo para Salud Total»**.
3. Se sube la notificación que mandó Salud Total: el `…Detalle.txt` del ZIP.
4. **«🔎 Revisar qué va»** dice, factura por factura de la notificación:
   - ✅ si va en el archivo, con cuántos registros salen de la Bandeja y cuántos en $ 0
     con la respuesta de siempre;
   - ❌ si no va, con el primer registro que falta y por qué;
   - y en «Lo que dice el archivo», cada respuesta distinta en sus 500 letras, para
     leerla antes de subirla.
5. **«⬇ Descargar el archivo»** baja el RTAGLOSA de las facturas completas.
6. Se sube con FileZilla a `RESPUESTA_GLOSA`, y en la misma ventana se deja el GI y el
   archivo como evidencia.

## Qué lleva cada registro

| Columna | De dónde sale |
|---|---|
| NumeroRad, factura, NUMREG, servicio, valor | La notificación, tal cual. |
| ValorAceptadoIPS | Lo que aceptó la respuesta de su grupo: $ 0 si no acepta, el valor del registro si acepta todo. Una aceptación parcial no se reparte: esa factura no va. |
| Código de respuesta | El de la respuesta de su grupo en la Bandeja (RE9901, RE9602…). |
| ConceptoRespuesta | El texto de ese código. |
| Observación IPS | La **versión corta** del escrito del grupo: hasta 500 letras, con lo esencial (no acepta, por qué y la norma), copiado del escrito. No lleva la plata del grupo ni los correos. La respuesta larga queda en la Bandeja y en el PDF. |

**Cómo se encuentra el grupo de un registro.** Por el código de glosa y la observación de
la entidad. La notificación trae el código de 4 letras (SO36) y la observación limpia, y
el libro trae el código de 6 letras (SO3601) y la observación con el valor pegado al
final («…TOPE SOAT$47800»). Si la notificación no trae observación, se compara el texto
del motivo.

**Lo que no se adivina.** Una factura no va en el archivo, y la ventana dice por qué, si
uno de sus registros:
- no tiene respuesta en la Bandeja;
- tiene renglones con respuestas distintas, y ni el valor ni el servicio dicen cuál es la
  suya;
- es de una factura que no está en la Bandeja o está asignada a otro gestor (PN-65).

Una glosa sin contestar en el archivo es una glosa aceptada. Por eso, antes de dejarla
por fuera sin decirlo, la factura entera no va.

**Los registros en $ 0.** Salud Total manda registros sin plata objetada: el 30-11 fueron
154 en la HUS0000566818, todos de tarifas. Cartera no los carga al libro. Van con la
respuesta de siempre de la pantalla de Salud Total, por familia de código (lo propuso
Claude, PN-90).

## SANITAS: su Excel, lleno con lo de la Bandeja (PN-91)

SANITAS se contesta por correo, respondiendo el Excel que ella manda
(`900006037.xlsx`, hoja «Glosa», 66 columnas). Lo pidió Yesid el 30-11-2026: «este mismo
sistema se podria implementar con sanitas que es por correo y toca reponder el excel que
ellos envian».

1. Se contesta la factura en la Bandeja, como cualquier otra.
2. En «Marcar radicada» de esa glosa aparece **«El Excel para SANITAS»**. Se sube el
   Excel que mandó SANITAS.
3. **«🔎 Revisar qué va»** dice, factura por factura, si se llena y, si no, cuál renglón
   falta y por qué.
4. **«⬇ Descargar el archivo»** baja el mismo Excel, con el mismo nombre, con tres
   columnas llenas:

| Columna | Qué lleva |
|---|---|
| ACEPTA | Lo aceptado del renglón, como número: 0 si no se acepta. |
| NO_ACEPTA | Lo glosado del renglón menos lo aceptado, como número. |
| OBSERVACIONES_RESPUESTA_GLOSA | El escrito entero del grupo, en un solo renglón: el mismo del PDF. |

5. **El correo** (PN-92, el del 03-11-2026, GI-33-5664-2026): asunto «SANITAS_NOTIFICACIÓN
   RESPUESTA A GLOSA INICIAL <GI>», a glosas@colsanitas.com,
   glosascuentasmedicas@colsanitas.com y recepcionfecm@fe.epssanitas.com, con el Excel
   lleno y el PDF con el GI por nombre (`GI-….pdf`).
   - Si el motor envía el correo («Enviar a SANITAS»), vuelve a llenar el Excel que se
     subió con lo que dice la Bandeja en ese momento y lo pega solo. No sale nada sin
     el Excel, si es de otra factura, si trae facturas de más o si un renglón no tiene
     una respuesta segura. El Excel que salió queda en la carpeta del GI.
   - Si lo envía usted, baje el Excel y adjúntelo con el PDF, y deje aquí el GI y la
     evidencia del envío.

**El escrito NO LISTO no va en el archivo** (PN-92): si el escrito de la factura no
puede salir a la entidad (NO LISTO, borrador del piloto o frenos de hoy), ni el Excel de
SANITAS ni el archivo de Salud Total se llenan, y la ventana dice el motivo. Es la misma
regla del envío por correo y del robot.

Así venía el que Yesid mandó respondido (HUS557819, 70 renglones). Con ese Excel en
blanco y un libro simulado, el motor lo devolvió igual: 0 celdas distintas.

**Lo que no se toca:** ningún renglón, ningún valor y nada de lo que ya esté escrito en
esas tres columnas. **Lo que no se adivina:** si un renglón no tiene una respuesta
segura, el Excel no se llena, ni siquiera en parte, y la ventana dice cuál falta.

## Lo que falta

- **El robot** que lo sube solo a `RESPUESTA_GLOSA`, comprueba que quedó y arma la
  evidencia y la carpeta del GI. Lo escogió Yesid («Robot desde la ventana»), y va con
  piloto y con su orden.
- **P-273**: qué significa el número del final del nombre (`_1`). La pantalla de Salud
  Total pone `_1` a la extemporánea o de fondo, `_2` a la ratificada y `_3` a lo demás,
  y dos archivos del mismo día se llaman igual.
- **SANITAS con varias facturas del mismo GI:** el paquete de «Radicar respuestas por
  entidad» todavía no tiene dónde subir el Excel, así que el motor no lo envía. Cada
  factura sale desde su «Marcar radicada», o el correo se manda a mano.

## El código

- `app/services/salud_total_desde_la_bandeja.py`: la versión corta, el cruce de cada
  registro con su grupo y el archivo.
- `app/services/sanitas_desde_la_bandeja.py`: el Excel de SANITAS, con el mismo cruce.
- `POST /glosas/{id}/salud-total/archivo` y `POST /glosas/{id}/sanitas/excel`
  (`app/api/routers/glosas.py`): revisan o, con `?descargar=1`, bajan el archivo. No
  escriben nada en la base.
- La ventana: `ARCHIVO_DE_LA_ENTIDAD`, `pasosDelArchivo` y `prenderElArchivo` en
  `static/v2/v2-bandeja.js`, los mismos para las dos entidades.
- Pruebas: `tests/test_services/test_salud_total_desde_la_bandeja.py`,
  `tests/test_services/test_sanitas_desde_la_bandeja.py` y
  `tests/test_frontend/test_salud_total_en_marcar_radicada.py`.
