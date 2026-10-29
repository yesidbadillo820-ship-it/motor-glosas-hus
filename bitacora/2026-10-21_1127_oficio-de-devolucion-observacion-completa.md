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
  (unas once hojas de una sola factura, medido con texto en mayúsculas). Si se
  llega a recortar, el oficio lo dice.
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
- De las nueve pruebas nuevas, cinco fallan con el código anterior: las del
  caso de Yesid, las 12 facturas de 2.500 letras, la de 8.000 letras y el tope.
  Las otras cuatro pasan también con el código viejo y son guardas: la palabra
  sin espacios, el encabezado, las facturas cortas y el aviso del recorte. La
  del encabezado sí falla si se vuelve a partir primero entre filas (da
  «2 <= 1»). *(Corregido el mismo 21-10: antes decía que fallaban todas.)*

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

### El mismo 21-10, más tarde: lo que encontró la revisión en contra (PR #994 ya fusionado)

Se lanzó una revisión en contra del cambio: 19 agentes, con tres miradas
(el PDF, los casos borde y las pruebas), y cada hallazgo se intentó refutar
corriéndolo. Quedaron 15 confirmados. Los que importaban:

- **Mi arreglo partía también las facturas cortas.** Al partir primero dentro
  de la fila, cualquier factura que llegaba al pie de la hoja se partía. Una
  del ADRES (seis renglones de entidad) dejaba «EN SALUD» suelto arriba de la
  hoja siguiente, sin número de factura. Pasaba en 18 de 64 oficios normales
  de dos hojas.
- **El tope se seguía repartiendo por partes iguales.** Con 10 observaciones,
  una de 2.100 letras se recortaba aunque la factura entera tuviera 2.271. Es
  el mismo defecto de Yesid, solo que con un número más grande.
- **La continuación podía quedar de un solo renglón** arriba de la hoja
  siguiente.
- **Una factura partida cambiaba de color:** azul en una hoja y blanca en la
  otra.
- **El recorte se hacía sobre el texto ya escapado:** un «&» contaba como 5
  letras y el corte podía caer dentro de un «&amp;».
- **Textos del registro y de la bitácora que no eran ciertos:** «ocho hojas»
  (son once), «fallan todas con el código viejo» y PA-01, que ponía como
  decisión de Yesid la solución que eligió Claude.

**Arreglado:**
- Solo se parte una factura más alta que una hoja entera, o la primera de la
  hoja 1 si no cabe. Las demás pasan enteras, como antes
  (`_clase_tabla_facturas`).
- A cada lado del corte quedan por lo menos tres renglones
  (`MINIMO_AL_PARTIR = 30` puntos).
- El tope cuenta las observaciones juntas. Solo si se pasan de 20.000 se
  reparte, y el corte se hace sobre el texto que escribió el auditor.
- El color va por factura, y el pedazo de arriba de la factura partida se
  cierra con su raya.

**Comprobado:**
- 64 oficios de facturas cortas: con el código fusionado se partían 18, ahora
  0.
- 216 oficios con una factura larga en distintas posiciones: antes había 7
  continuaciones de 1 o 2 renglones, ahora ninguna.
- En ningún caso se repite el encabezado a mitad de hoja.
- Revisado en imágenes.
- Hay cinco pruebas nuevas, y las cinco fallan con el código fusionado.

**Queda sin arreglar (menor):** si el corte cae justo en el renglón en blanco
entre dos observaciones, la continuación puede arrancar con uno o dos
renglones vacíos. No se pierde texto.
