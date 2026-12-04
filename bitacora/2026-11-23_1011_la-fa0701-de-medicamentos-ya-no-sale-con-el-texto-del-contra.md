### La glosa FA0701 de medicamentos ya no sale con el texto del medio de contraste (23-11)

**De dónde salió.** Al arreglar las FA que caían en tarifas por el encabezado
del DGH (`bitacora/2026-11-23_1003_…`), se vio que en una FA0701 pasaba algo
parecido. El encabezado trae «MEDICAMENTOS» y «CANTIDADES», y con esas dos
palabras la regla 8 de `glosa_motor.clasificar` le daba la plantilla
INSUMO_MEDICAMENTO. Esa plantilla habla solo del medio de contraste: «el medio
de contraste facturado fue administrado… para la realización del estudio
radiológico contrastado…». Quedó como tarea aparte, y Yesid pidió hacerla
aquí: «Haz esta tarea aquí».

**Lo que se encontró al buscar un caso real.** La única FA0701 real que hay en
el repositorio es la del Dispensario con el **iobitridol** («SE OBJETA MEDIO DE
CONTRASTE UTILIZADO…»), que guardan dos pruebas del motor. Esa **sí** es de
contraste, y la plantilla le queda bien. La plantilla se escribió para eso: la
AU0701 de julio de 2026 (`docs/ENTREGA_MODULO_GLOSAS_DISPENSARIO_SIMED.md`). El
defecto no es la plantilla, sino a quién se la daba la regla 8.

**Lo que se midió antes de tocar.** Se tomaron las 148 glosas reales del lote
del 23-11, los 2 textos reales del iobitridol y 6 glosas de prueba. Antes del
arreglo, las 8 de medicamentos salían con el texto del contraste:
- una dipirona y un omeprazol de una FA0701;
- una cefazolina de una AU0701;
- y una FA0701 que alega «MAYOR VALOR… SOAT», que es de tarifa.

**El arreglo** (`tools/glosas_dispensario/glosa_motor.py`, cambio mínimo):
- **Texto del contraste, solo para el contraste.** Se reconoce por lo que dice
  la glosa o por el nombre del servicio: «CONTRASTE», el iobitridol, el
  iohexol, el iopamidol, el gadolinio y el bario, entre otros. Ese texto quedó
  igual.
- **Cualquier otro medicamento** recibe un texto que no nombra el contraste:
  lo ordenó el médico tratante (autonomía, art. 17 de la Ley 1751), y el uso y
  la cantidad se acreditan con la orden médica y el registro de administración
  de la historia clínica, donde se verifica cada unidad. No niega lo que diga
  la historia. Ofrece esos dos documentos como pide el P-117, y lleva la
  petición una sola vez.
- **Si la entidad alega precio** («MVC», «MAYOR VALOR», «SOAT», «TARIFA»,
  «PRECIO», «VALOR PACTADO», «UVB») en lo que ella escribió, la regla 8 no
  la toma y queda como tarifa.

**Lo que se comprobó:**
- Los 2 iobitridol reales siguen con el texto del contraste.
- En el lote real no cambia ninguna de las 141 respuestas, letra por letra, y
  «Problemas de formato» sigue en NINGUNO.
- En las de prueba:
  - la dipirona, el omeprazol y la cefazolina salen con el texto de
    medicamentos;
  - el iohexol se reconoce por el nombre del servicio;
  - la del precio va a tarifas.
- **9 pruebas nuevas**, y sin el arreglo fallan 5. Las otras 4 vigilan lo que
  no debe cambiar.
- Con todas las pruebas que tocan el generador del Dispensario: 395 pasan.

**El límite (mandamiento 3).** Solo los dos del iobitridol son casos reales.
Todavía no ha llegado una FA0701 real que no sea de contraste: el texto
nuevo de medicamentos se probó con glosas de prueba.

#### PENDIENTE

- Cuando llegue una FA0701 real que no sea de contraste, mirar que el texto
  nuevo le quede bien (mandamiento 12).

#### LO QUE SIGUE

- La batería completa con este cambio, el de las FA y el del PR #1236.

#### CHANGELOG

- `tools/glosas_dispensario/glosa_motor.py`:
  - `_ALEGA_PRECIO` y la regla 8, que no toma la glosa que alega precio;
  - `_MEDIO_DE_CONTRASTE`, `es_medio_de_contraste`,
    `MEDICAMENTO_SIN_CONTRASTE` y `arg_insumo_medicamento`;
  - `_arg_con_dato` para las plantillas que cambian con lo que dice la glosa;
  - `argumento`, `_argumento` y `arg_sin_contrato` reciben el servicio, que
    les pasa `redactar`.
- `tests/test_tools/test_la_plantilla_de_medicamentos_solo_habla_de_contraste_si_lo_es.py`
  (nuevo, 9 pruebas).
- Docs: `docs/CONTEXTO_DISPENSARIO_GLOSAS.md` (punto 10) y
  `docs/ENTREGA_MODULO_GLOSAS_DISPENSARIO_SIMED.md` (INSUMO_MEDICAMENTO).
