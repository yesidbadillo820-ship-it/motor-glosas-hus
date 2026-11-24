### gen_lote reparte las glosas que el DGH junta en un concepto (23-11)

**De dónde salió.** En el lote del Dispensario del 23-11
(`bitacora/2026-11-23_0951_…`), 5 de las 56 facturas frenaron en el robot del
SIMED con OBJECION_NO_CUADRA: HUS0000570851, 570858, 573903, 573876 y 573454.
En las cinco pasaba lo mismo. Donde el SIMED tiene dos glosas de $11.526, el
DGH trae un solo concepto de $23.052, y las demás objeciones de la factura
quedan corridas un número. Hubo que armar a mano, con las fotos de la grilla,
el Excel «según el SIMED». Quedó como tarea aparte, y Yesid pidió hacerla
aquí: «Haz esta tarea aquí».

**La pista estaba en el export.** Cuando el DGH junta glosas, la observación
del concepto trae una copia por glosa, separadas por `_x000D_`, y cada copia
termina con su valor («…EL CUAL SE ENCUENTRA VIGENTE$11526»). En las cinco
facturas, esos valores suman exacto el del concepto.

**Lo que hace ahora `gen_lote.py`.** Lo propuso Claude, y es lo mismo que se
hizo a mano el 11, el 19 y el 23-11:
- Si las copias traen cada una su valor y suman exacto el del concepto, cada
  copia va en su propia fila, con su valor y su texto, en el orden en que
  vienen. Las objeciones que siguen se corren de número, como en la grilla.
- Las CL de las médicas se reparten igual en la hoja PARA GESTION MEDICA,
  porque también ocupan su lugar en la grilla.
- En la hoja CONTROL, la columna «Aviso» dice de qué concepto del DGH sale
  cada parte («Parte 2 de 2 del concepto #1 del DGH (TA5701, $23.052)…»).
- Si las copias no suman exacto, o alguna no trae valor, no se adivina: el
  concepto va entero, como hoy, y «Aviso» dice por qué. Si en el SIMED son
  varias, el robot frenará esa factura con OBJECION_NO_CUADRA.
- El masivo del Ing. no cambia: va por concepto del DGH.

**Lo que se midió con el lote real del 23-11** (las 148 glosas del export):
- Las 5 que frenaron salen ahora **igual a la grilla del SIMED**, número por
  número y valor por valor, con las fotos de ese día.
- Las otras 51 facturas del Excel del robot salen idénticas.
- El total no se mueve: $24.615.006 antes y después. Las filas pasan de 141 a
  155.
- Cada parte lleva el mismo texto que tenía el concepto entero. Son glosas de
  tarifas, sin cifras (DS-08), y el texto sirve igual para cada una.
- Se repartieron 9 conceptos en 24 objeciones de 6 facturas: las 5 de arriba y
  la HUS0000574667, que es una de las parciales de las médicas.

**Lo que no cuadra en la HUS0000574667 (sin comprobar en el SIMED).** Esta
factura no se ha corrido en el robot, así que su grilla no se ha visto.
- Sus conceptos #9 y #10 (TA5801) traen las mismas 4 copias: 2 de $1.120.360
  y 2 de $418.996. Suman $3.078.712, que es justo #9 + #10: el DGH le puso a
  cada concepto las copias de los dos. Lo mismo pasa con el #11 y el #12 (2
  de $1.195.051 y 2 de $446.400). Además, dos copias de $1.120.360 dan
  $2.240.720, y el #9 vale $2.240.721: hay un peso de diferencia.
- Las copias de cada uno de esos 4 conceptos no suman su valor, así que van
  enteros, con el aviso. Muy probablemente el SIMED tiene ahí 2 glosas por
  concepto, pero eso no se puede repartir sin adivinar.
- El Excel de PARCIALES que se entregó el 23-11 está armado por concepto del
  DGH. Para esa factura no va a cuadrar con la grilla del SIMED. Su fila #2
  es la CL0101 entera ($1.279.443, aceptado $852.962). Pero la observación
  trae dos glosas: $426.481 por el día de egreso y $852.962 por los días 27 y
  28. La médica lo reparte en su propio texto: «ACEPTA GLOSA $852.962 ASI;
  $426.481 DIA 02 DE OCTUBRE… $426.481 POR 1 DIA DE ESTANCIA POR
  INPORTUNIDAD…». Repartir lo aceptado entre las dos objeciones lo decide
  Yesid con la grilla a la vista.

**Pruebas.** `tests/test_tools/test_gen_lote_reparte_las_glosas_que_junta_el_dgh.py`,
11 pruebas con las observaciones reales del export (no traen nombres de
pacientes):
- las grillas de las 5 facturas, como salieron en las fotos del SIMED;
- lo que no suma al peso, la copia sin valor y el `_x000D_` suelto del final
  (así llegan las glosas de las médicas), que no se reparten;
- la CL de las médicas, que se reparte y corre las siguientes.

Con el `gen_lote.py` de antes fallan 4, las que corren el Excel completo.

**El Excel de PARCIALES, rehecho (23-11).** Yesid lo pidió así: «rehaga el
excel de parciales de la HUS0000574667».
- Sale con el mismo nombre, `RESPUESTAS_DISPENSARIO_RTA_23112026_PARCIALES.xlsx`,
  y reemplaza al de la mañana. Trae una hoja LEEME que explica qué cambió.
- La HUS0000574667 pasa de 15 a 19 objeciones, como las da el `gen_lote.py`
  nuevo. Se repartieron 4 conceptos en 2 cada uno: la CL0101, la TA0301, la
  TA5701 y la última TA5801.
- Lo que la médica aceptó de la CL0101 ($852.962) se reparte como lo escribe
  ella misma: $426.481 del día de egreso (la #2, entera) y $426.481 de uno de
  los días 27 y 28 (la #3). Eso lo propuso Claude, leyendo el texto de la
  médica. Su texto va tal cual en las dos objeciones (DS-27).
- No cambia nada más: los textos son los mismos letra por letra, los totales
  son los mismos ($19.147.413 objetados y $1.279.443 aceptados), y siguen
  igual la HUS0000574679 y la hoja PARA DGH A MANO.
- El robot del SIMED lo lee bien (`leer_excel_respuestas`).
- Sin comprobar: las objeciones #11 a #14 (TA5801) van enteras. Si en el
  SIMED son 2 glosas cada una, el robot las deja sin contestar y no envía
  la factura (OBJECION_NO_CUADRA). Con sus pantallazos se ajustan.
- El script que lo armó es `rehacer_parciales_574667.py`, en el scratchpad
  del lote. No se commitea, porque lleva datos reales.

**Batería completa: VERDE.** Corrió `bash scripts/verificar.sh` sobre
`4cb57782`, que es el código del #1240. Seguía corriendo cuando Yesid fusionó
el PR, y terminó así:
- formato y errores, bien;
- juego dorado, 297 de 297;
- 31.826 pruebas pasaron y 153 se omitieron, en 16 minutos.

#### PENDIENTE

- Nada de este frente. Lo de las parciales sigue en LO QUE SIGUE.

#### LO QUE SIGUE

- Las parciales, cuando estén confirmados los trámites 197431 y 197469 en
  el DGH y estén las notas crédito:
  - correr el robot con el Excel de PARCIALES rehecho;
  - si la HUS0000574667 sale con OBJECION_NO_CUADRA en las #11 a #14, ajustar
    esas filas con los pantallazos de la grilla.
- En el próximo lote, mirar en la salida la línea «REPARTIDAS» y, si
  aparece, la línea «OJO». La primera dice cuántos conceptos se repartieron.
  La segunda dice cuáles traen copias que no suman.

#### CHANGELOG

- `tools/glosas_dispensario/glosa_motor.py`:
  - `glosas_que_junto_el_dgh(obs, valor)`: las partes de un concepto, o el
    concepto entero si no hay cómo repartir sin adivinar;
  - `copias_que_no_se_reparten(obs, valor)`: el aviso de por qué no se
    repartió;
  - el valor de cada copia se lee con `_dinero.a_entero`, el único lector de
    pesos de `tools/`.
- `tools/glosas_dispensario/gen_lote.py`:
  - `glosas_del_export()` entrega cada glosa ya repartida;
  - el aviso va en CONTROL, y `concepto_dgh` va en el dump;
  - la salida trae las líneas «REPARTIDAS» y «OJO».
- `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`: punto 12 de la sección 10, y el
  estado OBJECION_NO_CUADRA lo nombra.
- `tools/glosas_dispensario/README.md`: la excepción a la numeración 1..N.
