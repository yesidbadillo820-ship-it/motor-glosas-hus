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

## Lo que falta

- **El robot** que lo sube solo a `RESPUESTA_GLOSA`, comprueba que quedó y arma la
  evidencia y la carpeta del GI. Lo escogió Yesid («Robot desde la ventana»), y va con
  piloto y con su orden.
- **P-273**: qué significa el número del final del nombre (`_1`). La pantalla de Salud
  Total pone `_1` a la extemporánea o de fondo, `_2` a la ratificada y `_3` a lo demás,
  y dos archivos del mismo día se llaman igual.

## El código

- `app/services/salud_total_desde_la_bandeja.py`: la versión corta, el cruce de cada
  registro con su grupo y el archivo.
- `POST /glosas/{id}/salud-total/archivo` (`app/api/routers/glosas.py`): revisa o, con
  `?descargar=1`, baja el archivo. No escribe nada en la base.
- La ventana: `pasosDeSaludTotal` y `prenderSaludTotal` en `static/v2/v2-bandeja.js`.
- Pruebas: `tests/test_services/test_salud_total_desde_la_bandeja.py` y
  `tests/test_frontend/test_salud_total_en_marcar_radicada.py`.
