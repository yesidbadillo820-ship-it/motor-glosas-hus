### SIIFA HUS — el pendiente del 23-10 cruzado con lo que el hospital respondió en Dinámica (28-10)

**Lo que pidió el auditor:** «ya llego para cargar el del hus». Mandó
`PENDIENTES_23OCT.xlsx`. Trae la hoja SEGUIMIENTOS, con lo que SIIFA tenía
sin responder del HUS el 23-10: 214 renglones, 78 facturas, $52.666.629.
Trae también cuatro hojas de Dinámica con los trámites de objeción de esas
facturas: glosa inicial, glosa total, devoluciones y ratificada. Son 1.268
renglones, todos «Confirmado».

**El cruce** sigue la misma regla del HUS del 28-09:
- por factura y causal, primero el servicio de Dinámica con el mismo valor,
  uno a uno;
- si no, la suma de la causal;
- si ni así cuadra, no se sube.

Se usa la respuesta a la glosa inicial o total, no la de la ratificada. El
código, el texto y la fecha son los de Dinámica; la fecha es el día en que el
hospital respondió. Lo propuso Claude: aceptar $1 de diferencia por redondeo,
que en este lote es solo la factura HUS524626 de SANITAS. Queda dicho en la
columna MOTIVO de cada renglón.

| Hoja | Renglones | Facturas | Valor | Qué se hace |
|---|---|---|---|---|
| RESPUESTAS | 150 | 56 | $42.144.071 | Se cargan |
| NO_CUADRA | 1 | 1 | $227.200 | Decide el auditor |
| SIN_RESPUESTA_EN_DGH | 63 | 24 | $10.295.358 | Hay que escribirlas |

- En RESPUESTAS van 101 con RE9901, 32 con RE9502 (el hospital alegó que la
  glosa es extemporánea), 9 con RE9702 (aceptó la glosa), 6 con RE9801 (la
  aceptó en parte) y 2 devoluciones con RE9601.
- Las 2 devoluciones estaban en Dinámica con RE9901, que es de glosa. Su
  texto dice que el HUS no las acepta, así que van con RE9601, como la de
  Comfenalco del 28-09.
- 20 textos pasan de 1.500 caracteres: se recortan en el último punto, porque
  SIIFA no recibe más.

**Verificación independiente:** tres revisores (el cruce, las reglas de SIIFA y
lo que falta). *Pendiente de su resultado al momento de esta nota.*

**Lo que no cuadraba en el informe de pendientes.** La hoja RESUMEN decía «Es
TODO lo que SIIFA tiene registrado de la IPS (respondido y sin responder)»,
aunque el informe se había bajado con `--sin-respuesta` y traía solo lo
pendiente. Se arregló: ahora la nota dice qué trae el informe de verdad.

#### PENDIENTE
- Cargar las 150 (piloto primero) y verificarlas.
- NO_CUADRA: la HUS465912 (TA2301, $227.200), para la que Dinámica tiene
  $814.461 en esa causal.
- Las 63 sin respuesta en Dinámica, con su vencimiento. Muchas de FAMISANAR
  ya estaban en la lista del 28-09.

#### LO QUE SIGUE
- Con las verificaciones, el Word del cargue.

#### CHANGELOG
- `tools/siifa_reporte_seguimientos.py`: nueva `alcance()`, que arma la nota
  de la hoja RESUMEN según lo que trae el informe: solo lo pendiente o todo,
  de una factura o de unas fechas. `escribir_xlsx()` recibe esa nota, y
  `main()` se la pasa.
- `tests/test_tools/test_siifa_reporte_seguimientos.py`: 2 pruebas nuevas.
  Las dos fallan con el código anterior.
