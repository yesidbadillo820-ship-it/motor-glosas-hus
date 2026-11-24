### Revisión de actas y trámites de OCTUBRE 2026 (20-11)

**Qué pidió Yesid:** con «GFI-CAR-FO-18_FORMATO_GLOSAS_ACEPTADAS_POR_NOTAS_CREDITO_OCT_2026 -
DILIGENCIADO_1.xlsx» (el que salió el 19-11, ya con sus observaciones en la columna BB)
y la circularización de glosas 2026: «mirar si cuadra todo lo de las actas y también lo
de los trámites».

**El archivo no se modificó.** Se entregó por chat «REVISION GLOSAS ACEPTADAS OCT 2026 -
ACTAS Y TRAMITES.xlsx», con tres hojas:
- un RESUMEN con lo que hay que corregir;
- la hoja ACTAS, con las 78 filas;
- la hoja TRAMITES, con las 61 filas.

**Actas (78):**
- La herramienta se volvió a correr con esta circularización y da **lo mismo que el
  archivo en las 78 filas**: respuesta, gestor y novedad, con 0 diferencias.
- **La plata cuadra al peso en las 74 filas** que están en la circularización.
- No queda ningún «RATIFICA» en las respuestas.
- Lo pendiente son fechas y las dos actas que faltan (ver PENDIENTE).

**Trámites (61), revisados por primera vez:**
- La circularización no trae trámites, así que se cuadraron con el propio archivo:
  - la respuesta (W) contra la observación de la nota (X) y contra el valor acreditado
    (Q = O − P);
  - el número y la fecha del trámite que cita la nota;
  - el orden de las fechas: glosa, luego trámite, luego nota.
- **59 de 61 cuadran en plata.**
- Varias respuestas repiten el mismo párrafo, uno por cada ítem de la glosa (lo hace el
  DGH). Las cifras repetidas suman el valor exacto de la nota, así que no es error.
- Ninguna factura de trámite aparece también aceptada en un acta de la circularización.

#### PENDIENTE
- **Fila 41, HUS0000554610, trámite 193784:** la respuesta dice «ESE HUS NO ACEPTA GLOSA
  POR FA0801…», que es el texto de otra glosa. La nota acredita $857.830 por la tarifa del
  paquete IVE (TA0301). Hay que cambiar la W por el texto de la nota; va en el informe.
- **Fila 63, HUS0000561939, trámite 195772:** la respuesta dice $1.315.200 + $5.000 +
  $140.000 = $1.460.200. La nota dice $1.310.200 + $5.000 + $140.000 = $1.455.200, que es lo
  acreditado. Sobran $5.000 en la W.
- **Fila 57, HUS0000530383:** la nota dice «trámite 192797 de 25/06/2026». La glosa es del
  28/09/2026, así que esa fecha de la nota está mal; la fila dice 05/10/2026.
- **Fila 68, HUS0000564496:** la nota dice que el trámite 195800 es del 28/10 y la fila
  dice 27/10.
- **Acta 899:** 52 filas dicen 14/10/2026. La circularización, CONCILIACIONES REALIZADAS y
  la fila 70 dicen 22/10/2026.
- **Acta 895, HUS0000471110:** la fila y la nota dicen 24/09/2026; la circularización dice
  02/10/2026.
- **Fila 127, HUS0000461740:** la glosa es del 28/10/2026, después del acta 899 que la
  concilia.
- **Actas 896 y 914:** siguen sin estar en la circularización (4 facturas sin gestor).
  Yesid ya lo anotó en su columna OBSERVACION.

#### LO QUE SIGUE
- **El chequeo de trámites existe solo en este chat**, en el espacio temporal del
  contenedor (`auditar_oct.py` e `informe_oct.py`). Si se quiere todos los meses, hay que
  pasarlo a `tools/completar_tramite_glosas_aceptadas.py` como una revisión de trámites,
  con sus pruebas.
- Siguen en pie las mejoras de septiembre:
  - redondear los centavos de la novedad;
  - mostrar las fechas que no cuadran también en el Excel;
  - avisar una glosa aceptada en dos actas.
