### Generador del Dispensario: listado de precios, RIPS y el export DETALLE (30-11)

**El pedido (30-11-2026).** Yesid pidió hacer aquí la tarea «Cerrar tres huecos del
generador de glosas del Dispensario». Salieron con el lote DETALLE de esa mañana
(`bitacora/2026-11-30_1009_dispensario-respuestas-de-las-25-glosas-del-detalle-del-30-1.md`),
y ese día se corrigieron a mano en el Excel.

**Lo que decidió Yesid** (cuadro de preguntas del chat, 30-11):
- la plantilla del RIPS: «El del 30-11, norma según fecha (Recomendado)» (DS-29);
- la petición repetida: «Quitar la de la plantilla (Recomendado)» (DS-30).

Las dos opciones y el texto los propuso Claude.

**Una corrección a la tarea.** La tarjeta decía que la TA0601 del FMQ1352 se iba a
tarifas por la regla 11 de `clasificar()`, la de «DIFERENCIA». No es así: la
**regla 4** manda toda TA0601 a la plantilla de dispositivos antes de mirar el
texto. Lo que faltaba para que llegara a PARA CONFIRMAR era el detector del módulo
del 17-09. La regla 4 no se tocó: el texto que sube sigue siendo la plantilla del
motor, como las FMQ del 23-11.

**Lo que cambió:**
1. **«LISTADO DE PRECIOS».** El módulo del 17-09 (`factura_de_compra.py`) solo
   reconocía «LISTA DE PRECIOS». Ahora también «LISTADO».
   - Un insumo FMQ con esa glosa queda en PARA CONFIRMAR con el aviso del
     numeral 2.8.8 de la Res. 1885 de 2024 y del acto de Costos (P-24).
   - La pantalla del motor no cambia: allí el texto del 17-09 solo sale si la
     glosa pide la factura de compra (`le_toca`).
2. **La SO61 por la fecha del RIPS (DS-29).** Plantilla nueva, RIPS_FECHA, con el
   texto que escogió Yesid. Va cuando la entidad, sin contar el encabezado del
   DGH, habla del RIPS y de una fecha. Cualquier otra SO61 sigue en la de
   soporte.
3. **«ADICIONAL SE GLOSA MAYOR VALOR»** cuenta como segundo motivo, igual que
   «ADEMÁS MVC». Se contesta con el texto de tarifas, sin cifras (DS-08). Lo
   trajo la HUS0000570064.
4. **El levantamiento se pide una sola vez (DS-30).** Se quitó la petición del
   último renglón de las plantillas de soporte, pertinencia y procedimiento
   independiente. Queda la del cierre de siempre (DS-07).
   - La del medio de contraste tenía el mismo renglón, y no estaba en la
     pregunta porque en el código venía partido en dos líneas. Claude le aplicó
     la misma decisión y se le avisó.
5. **`gen_lote.py` corre con el export DETALLE de 9 columnas.**
   - El ValorObjecion de la objeción ya no hace falta.
   - La entidad no se adivina (DS-01): si el export no la trae, el bot para y
     pide `--todas-del-dispensario`. Con esa opción, el resumen deja escrito que
     se tomaron todas como del Dispensario.
   - Si el export sí trae la entidad, manda la columna aunque se pase la
     opción.

**Cómo se probó:**
- **Con el DETALLE real del 30-11**, sin tocarlo y con `--todas-del-dispensario`,
  salen las 25 glosas por $1.025.490:
  - 23 textos son idénticos a los del Excel que se le entregó esa mañana;
  - los otros 2 son las SO6101, ahora con la plantilla aprobada;
  - el FMQ1352 queda en PARA CONFIRMAR, y cada texto pide el levantamiento una
    sola vez. «Problemas de formato: NINGUNO».

  Sin la opción, el bot para y dice por qué.
- **32 pruebas nuevas** (`tests/test_tools/test_gen_lote_el_detalle_del_30_11.py`),
  con los textos reales del DETALLE.
- **La prueba al revés:** con el código de antes fallan 22. Las otras 10 son los
  controles de lo que no debe cambiar:
  - una SO61 de otro campo, u otra fecha, sigue en soporte;
  - «LISTA DE PRECIOS» se sigue reconociendo;
  - «adicional» solo no es un mayor valor.
- **Las 658 pruebas vecinas** (generador, módulo del 17-09, osteosíntesis, bot del
  paquete) pasan.
- **El semáforo completo** (`bash scripts/verificar.sh`, en el commit 8e4de89e):
  VERDE, con 34.302 pruebas que pasaron y 196 saltadas, en 15 minutos y 37
  segundos.

Entró con el PR #1316, que Yesid fusionó el 30-11 a las 10:42. GitHub no corrió
nada: el trabajo no arrancó por los pagos de la cuenta o el límite de gasto. Se
dejó dicho una vez en el PR.

#### PENDIENTE

- La regla 11 de `clasificar()` tiene el mismo problema del encabezado que se
  arregló el 23-11 en la regla 13. Como el encabezado del DGH de toda TA dice
  «DIFERENCIAS», una TA que solo diga «sin lista de precios» nunca va a la
  plantilla de lista de precios: va a tarifas. No se tocó, porque no hay un caso
  real distinto de la TA0601, que la regla 4 decide antes. Si aparece uno, se
  arregla con ese caso.
- La regla 11 dice «la glosa por falta de lista de precios es improcedente», y
  el 2.8.8 de la Res. 1885 sí exige la lista para los insumos (MG-04). Por eso
  esos casos quedan en PARA CONFIRMAR.

#### LO QUE SIGUE

- El próximo DETALLE del DGH se corre en el PC con `--todas-del-dispensario`, si
  todas sus glosas son del Dispensario. Es el primer caso real con el arreglo ya
  en el PC (mandamiento 12).

#### CHANGELOG

- `app/services/factura_de_compra.py`: `_RE_PRECIOS` reconoce «LISTADO DE
  PRECIOS».
- `tools/glosas_dispensario/glosa_motor.py`:
  - la regla 11-ter de `clasificar()` y la plantilla RIPS_FECHA en `arg()`;
  - `_ADEMAS_MVC` reconoce «ADICIONAL(MENTE) (SE GLOSA) MAYOR VALOR / MVC»;
  - sin la petición propia: SOPORTE, PERTINENCIA, PROC_INDEPENDIENTE e
    INSUMO_MEDICAMENTO (la del contraste).
- `tools/glosas_dispensario/gen_lote.py`: la entidad y el ValorObjecion son
  opcionales; `--todas-del-dispensario`, `es_del_dispensario()` y
  `valor_del_concepto()`; el resumen dice de dónde salió la entidad.
- `tests/test_tools/test_gen_lote_el_detalle_del_30_11.py`: nuevo, con 32 pruebas.
- `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`: el punto 13.
- `tools/glosas_dispensario/README.md`: la opción nueva.
- `docs/DECISIONES_DEL_AUDITOR.md`: DS-29 y DS-30.
