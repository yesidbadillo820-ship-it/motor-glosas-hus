### Pre-auditoría: el oficio de devolución ya imprime la observación completa (21-10)

**Qué pidió Yesid:** mostró una factura del ADRES auditada con cinco
observaciones separadas con «//», y el PDF del oficio de devolución, que sacaba
la segunda cortada: «… Y EL… [texto recortado: 84 letras más en el sistema]».
Sus palabras: «pero el pdf me lo saca asi pero no es mucho y la idea es que
salga todo».

**La causa** (`app/services/oficio_devolucion_pdf.py`):
- El PDF tenía un tope de **1.200 letras** por factura y lo repartía por partes
  iguales entre las observaciones.
  - Con cinco, a cada una le tocaban 240 letras.
  - La segunda tenía unas 324 y se cortó, aunque el texto entero (unas 1.050
    letras) cabía en el cupo.
- El tope se había puesto el 16-09 porque una fila más alta que la hoja tumbaba
  el PDF entero («No se pudo descargar»). Fue un arreglo del síntoma.

**Lo que se hizo:**
- **La fila de una factura se parte entre hojas.** La librería del PDF
  (ReportLab 4.2.5) lo permite. Con eso ya no hace falta recortar, y la
  observación sale entera.
- **Primero se parte dentro de la fila que llega al final de la hoja**
  (`splitByRow=0`). Al revés, la librería repetía el encabezado azul a mitad de
  hoja, antes de la factura siguiente. Se vio en las imágenes del PDF.
- **No se parte una fila si en la hoja caben menos de unos tres renglones**
  (`splitInRow=36`). En ese caso la factura pasa entera a la hoja siguiente.
- **El tope sube a 20.000 letras por factura**, solo contra un dato absurdo
  (unas ocho hojas de una sola factura). Si se llega a recortar, el oficio lo
  dice.
- La decisión quedó en `docs/DECISIONES_DEL_AUDITOR.md` como PA-01, sección
  5.9, que es nueva.

**Comprobado:**
- La forma del caso real, con datos inventados porque el real traía la
  dirección del paciente: las cinco observaciones salen enteras en el texto del
  PDF.
- 12 facturas de 2.500 letras y una de 8.000 salen enteras.
- Una palabra de 5.000 letras sin espacios no tumba el oficio.
- Un oficio de 14 facturas mezcladas se miró en imágenes:
  - las cortas no se parten;
  - las largas siguen en la hoja siguiente;
  - el encabezado sale una sola vez por hoja;
  - el total, la nota y las firmas salen al final.
- Las pruebas nuevas fallan con el código anterior. La del encabezado también
  falla si se vuelve a partir primero entre filas.

**Un límite que queda:** en la hoja siguiente, la continuación de una factura
partida trae solo el resto de la observación. El número de factura queda en la
hoja anterior.

#### PENDIENTE

- Que Yesid descargue de nuevo el oficio de la factura que mostró, ya con el
  motor actualizado, y confirme que sale completo. Esa es la prueba con el caso
  real.

#### LO QUE SIGUE

- Después de fusionar el PR, actualizar el motor con
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal,
  sin «Ejecutar como administrador», sin bots corriendo).

#### CHANGELOG

- `app/services/oficio_devolucion_pdf.py`:
  - `MAX_LETRAS_MOTIVO` pasa de 1.200 a 20.000;
  - la tabla de facturas usa
    `Table(..., repeatRows=1, splitByRow=0, splitInRow=36)`;
  - los comentarios cuentan la historia.
- `tests/test_services/test_oficio_sale_completo.py` (nuevo): el caso de Yesid
  con datos inventados, lo largo que sigue en la hoja siguiente, el encabezado
  una vez por hoja y que solo se recorta un dato absurdo, avisando.
- `tests/test_services/test_oficio_devolucion_pdf_no_muere.py`: la prueba de
  «cuando se recorta lo dice» usa un texto de más de 20.000 letras.
