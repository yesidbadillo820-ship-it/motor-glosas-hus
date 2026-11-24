# Cómo completar el consolidado de glosas aceptadas

Herramienta para llenar, en el consolidado mensual de glosas aceptadas, las
columnas de **respuesta**, **número** y **fecha** de trámite o acta, cruzando
cada factura contra la CIRCULARIZACIÓN DE GLOSAS.

## Uso normal (doble clic)

1. Doble clic en **`GLOSAS ACEPTADAS.bat`**.
2. Le pide los dos archivos de Excel, uno por uno:
   - el **consolidado de glosas aceptadas** del mes,
   - la **CIRCULARIZACIÓN DE GLOSAS** del año.
3. Le pregunta si quiere **rehacer** las filas de tipo ACTA que ya estaban
   diligenciadas. Responda:
   - **N** si es la primera vez que procesa ese archivo,
   - **S** si ya lo había procesado y quiere volver a generarlo.
4. Al terminar deja, en la misma carpeta del consolidado, dos archivos:
   - `... - DILIGENCIADO.xlsx` — el consolidado con las columnas llenas,
   - `... - REVISAR.csv` — la lista de casos que necesitan su revisión.

También puede **arrastrar los dos Excel** encima del `.bat`: no importa en qué
orden, la herramienta reconoce sola cuál es cuál.

## Qué escribe

En la columna de respuesta va **un párrafo por cada glosa aceptada** del acta,
separados por una línea en blanco. Solo entran las que dicen que la ESE HUS
acepta: las que la entidad levantó, las ratificadas y las no aceptadas se
quedan por fuera, porque una nota crédito documenta lo aceptado.

Los renglones que repiten el mismo texto **no se agrupan**: dos renglones
iguales son dos glosas distintas, y agruparlos escondería la plata de uno.

Si un renglón aceptado trae además una línea que **ratifica** («EN
CONCILIACION SE RATIFICA GLOSA POR $96.838…»), esa línea se quita: solo va lo
que se acepta. La línea quitada queda escrita en la columna de novedades y en
el `REVISAR.csv`, para que usted la vea. Antes se quitaba a mano.

El número y la fecha del acta solo se escriben si la celda venía vacía. Nunca
se pisa un dato que usted ya haya puesto. Las filas de tipo TRÁMITE no se
tocan nunca, ni siquiera con la respuesta vacía: esas salen en el
`REVISAR.csv`.

## El formato oficial GFI-CAR-FO-18 (desde octubre de 2026)

La herramienta también lee el **GFI-CAR-FO-18** (formato de glosas aceptadas
por notas crédito, hoja «FORMATO»):

- El encabezado viene en dos renglones (6 y 7). La respuesta es la columna
  **W**, «RESPUESTA A LA GLOSA INICIAL Y/O ACTA».
- No trae columna de tipo. La fila de **trámite** se reconoce porque en
  «Nº TRAMITE Y/O ACTA» trae el consecutivo de DGH (por ejemplo `195911`), y no
  se toca. La de **acta** trae `NO. ACTA 895`.
- La columna **GESTOR DEL ACTA** y la de novedades van **al final** del formato
  (AZ y BA), no pegadas a la respuesta: insertar una columna en el medio
  correría todas las del análisis de responsabilidad.

Pegada a la derecha de la respuesta se agrega la columna **GESTOR DEL ACTA**:
quién llevó la conciliación de esa acta, según la hoja CONCILIACIONES
REALIZADAS de la circularización. Si el acta no está en esa hoja, la celda
queda vacía y el caso sale en el `REVISAR.csv`.

Si la circularización trae alguna cifra escrita como **fórmula** (por ejemplo
`=E9917`), se toma el resultado que muestra Excel, no el texto de la fórmula.

## La columna de novedades

Al final del archivo se agrega la columna **NOVEDAD ACEPTADO VS NOTA CREDITO**,
que solo se llena cuando hay algo que mirar. Avisa dos cosas distintas:

- **Diferencias de plata**: cuando lo aceptado en el acta no coincide con lo
  que acreditó la nota crédito. Dice por cuánto y para qué lado.
- **Errores de redacción en el acta**: cuando el texto de un renglón anuncia
  una cifra distinta a su propio valor aceptado. El valor registrado puede
  estar bien y el texto mal; esto lo detecta.

Cuando la propia nota explica la diferencia —«SE ACREDITA $540.900 LA
DIFERENCIA ESTÁ APLICADA COMO SANEAMIENTO»— y esa cifra es la que acreditó la
nota, la novedad **lo dice**: sigue apareciendo, pero ya explicada, para que
usted se concentre en las que no tienen explicación.

No se reportan como diferencia (porque no lo son):

- el primer renglón que encabeza con el total de la nota y después lo
  desglosa servicio por servicio;
- un renglón que acepta varias partidas que suman su valor («ACEPTA $12.600 …
  ACEPTA $49.770 … ACEPTA $501.225»);
- una primera cifra que es de una nota anterior («ACEPTÓ EN GLOSA INICIAL
  $857.830 SEGÚN NOTA CRÉDITO …») cuando lo conciliado sí cuadra.

## El reporte REVISAR.csv

Además de las novedades, el reporte avisa:

- la **fecha** de la fila que no coincide con la que registra la
  circularización para esa acta (la fecha **no** se cambia: se avisa para que
  usted confirme cuál es la real);
- el **acta que no está** en la hoja CONCILIACIONES REALIZADAS (queda sin
  gestor).

## Si el archivo tiene varias hojas

Se trabaja la hoja que está **visible**, empezando por la que estaba abierta
(la activa). Las hojas ocultas no se tocan, y la herramienta lo dice al
terminar. Así pasó en octubre de 2026: la hoja vieja «FORMATO» venía oculta y
se trabajó la «FORMATO (2)», la de los ítems.

Para escoger otra hoja a mano, desde la línea de comandos:
`--hoja="NOMBRE DE LA HOJA"`.

## Si algo falla

- **"No se encontró Python"**: instálelo desde python.org y marque la casilla
  *Add Python to PATH* durante la instalación.
- **"la celda tiene la fórmula … sin resultado guardado"**: abra el archivo en
  Excel, guárdelo y vuelva a correr la herramienta.
- **"No se hallaron las columnas"**: el formato del consolidado cambió. La
  herramienta ubica las columnas por el texto del encabezado; si un mes viene
  con otros nombres, hay que agregarlos en `COLUMNAS_BD` dentro del script.

## Desde la línea de comandos

```
python completar_tramite_glosas_aceptadas.py ACEPTADAS.xlsx CIRCULARIZACION.xlsx SALIDA.xlsx REPORTE.csv [--rehacer]
```
