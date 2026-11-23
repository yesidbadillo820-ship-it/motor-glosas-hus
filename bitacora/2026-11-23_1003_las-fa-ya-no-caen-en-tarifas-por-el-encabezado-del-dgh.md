### Las glosas FA ya no caen en tarifas por el encabezado del DGH (23-11)

**De dónde salió.** En el lote del Dispensario del 23-11 (ENTREGA_GLOSAS_YESID),
la HUS0000572961 (FA2301, «053103H BLOQUEO PLEJO LUMBOSACRO», $2.062.104)
salió del generador con la plantilla de TARIFAS, con la cifra incluida, y el
propio control de `gen_lote.py` la marcó como «Problemas de formato». La glosa
no habla de precio. Pide aclarar el código, porque según la entidad la
historia clínica describe un bloqueo del nervio supraescapular. Ese día se le
escribió un texto a mano, solo para ese lote, y la causa quedó como tarea
aparte. Yesid pidió hacerla aquí: «Haz esta tarea aquí».

**La causa.** El export del DGH antepone a lo que escribe la entidad el
encabezado del concepto. El de toda FA terminada en 01 (las de cantidades del
catálogo de la Res. 2284) dice «… PRESENTAN DIFERENCIAS CON LAS CANTIDADES QUE
FUERON FACTURADAS». La regla 13 de `clasificar` buscaba la palabra
«DIFERENCIA» en todo el texto, encabezado incluido.

**Lo que se midió antes de tocar.** Se clasificaron 240 glosas: las 148 reales
del lote y una de prueba por cada FA terminada en 01 del catálogo, con cuatro
cosas que puede escribir la entidad.
- **11 de las 12 FA** salían como TARIFA con cualquier texto: una cantidad, un
  «no se realizó», un código que no corresponde. La que se salvaba era la
  FA0101, por su propia regla.
- Las TA y las AU no tenían el problema.

**El arreglo** (`tools/glosas_dispensario/glosa_motor.py`):
- En un código que no es TA, las palabras de tarifa se buscan en lo que
  escribió la entidad, sin el encabezado. La función que quita el encabezado
  vivía en `gen_lote.py`, y ahora vive en `glosa_motor.py` para los dos.
- La glosa que cuestiona el procedimiento o el código facturado («NO GUARDA
  CORRESPONDENCIA … CON EL PROCEDIMIENTO FACTURADO», «SE SOLICITA ACLARACIÓN
  DEL PROCEDIMIENTO FACTURADO») tiene su plantilla, ACLARACION_CODIGO:
  - dice que la objeción no alega que el servicio no se prestó;
  - dice que la propia objeción reconoce lo que registra la historia, si lo
    dice;
  - dice que el concepto FA de cantidades no señala ninguna, si es el caso;
  - dice que eso no autoriza a descontar el valor total;
  - ofrece la historia clínica (MG-02), y no la niega.
- Lo que no entra en la regla nueva: si la entidad dice además que el
  servicio no se hizo, el diagnóstico que «no guarda correspondencia», y las
  AU.
- `gen_lote.py` deja esa glosa además en la hoja nueva **CONFRONTAR CON LA HC**
  y lo dice en la consola (DS-04 y DS-05). La plantilla está preguntada en
  P-240.

**Lo que se comprobó:**
- **Con el lote real**, cambia solo la HUS0000572961: las otras 140 respuestas
  salen idénticas, letra por letra. «Problemas de formato» queda en NINGUNO.
  El texto nuevo dice lo mismo que el que se le puso a mano en el paquete del
  23-11.
- En las de prueba:
  - las FA de cantidades y de «no se realizó» pasan a FACTURACION;
  - las que alegan tarifa siguen en TARIFA;
  - las de aclaración pasan a ACLARACION_CODIGO;
  - las TA y las AU quedan igual.
- **31 pruebas nuevas**, y sin el arreglo fallan 15. Las otras 16 vigilan lo
  que no debe cambiar.
- Las del lote, las del P-117 (todas las plantillas que nombran un soporte) y
  las que exigen que el bot y la pantalla busquen igual: 164 pasan.

**Lo que se vio de paso y no se tocó.** En una FA0701 (medicamentos), el
encabezado dice «MEDICAMENTOS» y «CANTIDADES», y con esas dos palabras la
regla 8 la manda a INSUMO_MEDICAMENTO. Esa plantilla habla del **medio de
contraste**. Se comprobó con una glosa de prueba y no con una real. Quedó
propuesta como tarea aparte.

#### PENDIENTE

- **P-240:** que Yesid diga si la plantilla de «aclarar el código» le sirve
  así.
- La FA0701 con la plantilla del medio de contraste (tarea aparte, sin caso
  real todavía).

#### LO QUE SIGUE

- La batería completa de este cambio y del PR #1236, que Yesid ya fusionó.

#### CHANGELOG

- `tools/glosas_dispensario/glosa_motor.py`:
  - `lo_que_dice_la_entidad` (traída de gen_lote) y
    `todo_lo_que_dice_la_entidad`;
  - la regla 13 busca en lo que escribió la entidad si el código no es TA;
  - regla 9-pre, `_CUESTIONA_EL_CODIGO` y `_DICE_QUE_NO_SE_HIZO`;
  - plantilla ACLARACION_CODIGO (`arg_aclaracion_del_codigo`), en los dos
    modos, con la historia clínica en `DOCUMENTOS_QUE_INVOCA`.
- `tools/glosas_dispensario/gen_lote.py`: importa `lo_que_dice_la_entidad`, y
  hoja CONFRONTAR CON LA HC con su aviso en CONTROL y en la consola.
- `tests/test_tools/test_las_fa_no_caen_en_tarifas_por_el_encabezado.py`
  (nuevo, 31 pruebas).
- Docs: `tools/glosas_dispensario/README.md`,
  `docs/CONTEXTO_DISPENSARIO_GLOSAS.md` (punto 10) y P-240 en
  `docs/DECISIONES_DEL_AUDITOR.md`.
