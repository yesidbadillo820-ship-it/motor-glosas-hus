### Los conceptos del DGH que llegan aparte (02-12)

**02-12-2026.** Yesid recibió dos glosas de FAMISANAR, la **HUS0000577354** ($ 69.700) y
la **HUS0000576726** ($ 87.100), no con el libro de siempre sino en dos partes:
- la lista de Cartera (GLOSAS_01_DICIEMBRE), con solo la factura, el valor y las
  fechas;
- aparte, la exportación del DGH de cada factura (hoja «CRRPRECEPCIONOBJECION»), que es
  la que trae los conceptos.

Subió solo la lista, y en el motor las dos glosas salían «Causal sin nombre en el
catálogo», «La entidad no escribió un motivo» y «Sin servicio identificado».

**Lo que se le dijo para salir del paso hoy.** El motor ya sabía leer esa exportación.
Se probó con los tres archivos de Yesid en una base de prueba:
- la 577354 quedó con 7 conceptos (4 CO0601 y 3 CO0701);
- la 576726 quedó con 6 (3 CO0601, 2 CO0701 y 1 TA0801 de $ 100);
- las sumas cuadran con el libro.

Yesid los subió por «Importar recepción» y analizó la 577354. El motor escribió los 7
conceptos con su texto fijo de cobertura, sin IA. Se revisaron contra los datos del
motor, y se pueden radicar:
- los artículos 14, 33, 40 (parágrafo), 50 y 53 de la Res. 2765 de 2025;
- el omeprazol en el Anexo 1, A2 n.° 1134 (CUM 41072, ATC A02BC01);
- la hioscina en el A1 n.° 561;
- la solución salina en el A1 n.° 979;
- el lactato de Ringer de la 576726 también está: A1 n.° 626.

**Dos defectos que salieron al probarlo, arreglados en la rama
`opencode/conceptos-sin-oid`:**
1. **Subir dos veces la misma exportación repetía los conceptos.** Esa exportación no
   trae el número (Oid) de cada concepto, que era con lo que el motor sabía si ya lo
   tenía. Con los archivos reales: 14 conceptos y $ 139.400 en una glosa de 7 y
   $ 69.700.
   - Ahora, sin el Oid, el motor reconoce el concepto por su causal, su servicio, su
     centro de costo y su valor, y lo actualiza en vez de repetirlo.
   - Dos renglones iguales del mismo archivo siguen siendo dos.
   - Si después llega el libro de siempre, con el Oid, el concepto lo recibe y no se
     repite.
   - El renglón sin Oid no le borra el Oid ni el consecutivo al concepto que ya los
     tiene.
2. **La página mandaba a subirla otra vez.** Como el archivo no trae glosas nuevas,
   decía «⚠ 0 glosas detectadas · No se leyó ninguna fila», y en «Importaciones
   recientes», «✗ sin glosas: revise el archivo… vuelva a subirlo». Era justo lo que
   repetía los conceptos.
   - Ahora el resultado dice «conceptos del DGH», con la factura, cuántos entraron
     nuevos y cuántos ya estaban, y que no hace falta volver a subirlo.
   - Si los conceptos no encuentran su glosa (la exportación antes que la lista), lo
     dice en ámbar, con lo que hay que hacer.

**Probado:**
- 36 pruebas nuevas, con datos armados con la forma exacta de los archivos reales;
- los tres archivos reales en una base de prueba: la segunda subida deja 7 conceptos y
  $ 69.700;
- se dañaron a propósito las tres reglas (buscar el concepto que ya está, no borrar el
  Oid, tomar cada concepto una sola vez), y cada una hizo fallar su prueba;
- los dos avisos, mirados en la pantalla a lo ancho y a 390 px.

**Lo que se vio en las glosas y queda para Yesid** (no se tocó nada en el PC):
- la HUS0000576726 tiene dos glosas. La #12028 es la del libro, y ahí caen los 6
  conceptos. La #12030 tiene código N/A y un escrito sobre «CONSULTA URGENCIAS
  GINECOBSTETRICIA», que FAMISANAR no glosó: no se radica. Si la quiere quitar, en
  «Historial» se elimina con su motivo y queda 30 días en la papelera;
- por el libro, las dos vencían hoy (02/12); por la fecha del documento en el DGH
  (12/11), vencen el 04/12. Según P-293, manda el DGH y el 02/12 es el margen.

#### PENDIENTE
- **Yesid:** radicar hoy las dos glosas por correo a FAMISANAR:
  - la 577354 (#12029): marcarla respondida, bajar el PDF radicable y «Marcar radicada»;
  - la 576726 (#12028): analizarla con «Analizar todos (6)» y leer a mano el TA0801 de
    $ 100 (LDH), que va por tarifa;
  - decidir si elimina la #12030.
- **Yesid:** fusionar y desplegar el arreglo de la importación.

#### LO QUE SIGUE
- F5, los límites por función, cuando Yesid despliegue F2 (#1385) y confirme que el
  motor arranca (PU-16).

#### CHANGELOG
- `app/services/recepcion_service.py`:
  - `huella_del_concepto()`: la causal, el servicio, el centro de costo y el valor de un
    concepto;
  - `_procesar_filas_conceptos()` busca el concepto que ya está en la glosa antes de
    crear otro, cuando el renglón no trae el Oid o trae uno que el motor no tiene, y no
    borra el Oid ni el consecutivo con una celda vacía;
  - el resumen trae `conceptos_facturas` y los totales de facturas y de huérfanos.
- `app/services/lotes_recepcion.py`: `conceptos_del_dgh()`, que va en el historial de
  las importaciones sin glosas. El resumen se lee una sola vez.
- `static/importar-recepcion.html`:
  - `htmlConceptosDelDgh()`: el aviso al terminar de subir;
  - la insignia «✓ conceptos del DGH» (o «⚠ conceptos sin su glosa») en «Importaciones
    recientes».
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`, 3.10: «Cuando los conceptos llegan aparte».
- Pruebas nuevas:
  - `tests/test_services/test_conceptos_del_dgh_sin_oid.py` (18);
  - `tests/test_api/test_importar_recepcion_dice_los_conceptos_del_dgh.py` (18).
