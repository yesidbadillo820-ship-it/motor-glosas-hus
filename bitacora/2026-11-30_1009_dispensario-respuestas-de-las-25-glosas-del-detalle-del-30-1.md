### Dispensario: respuestas de las 25 glosas del DETALLE.xlsx (30-11)

**Qué llegó (30-11-2026).** Yesid subió `DETALLE.xlsx` y escribió: «ayudame a darle
una respuesta a estas glosas que son de dispensario». Es un export del DGH con una
sola hoja, DETALLE, de 9 columnas: la factura, el código, el Oid, el nombre del
concepto, el servicio (código y descripción), el valor, el centro de costo y la
observación.

**Cómo es el lote.**
- 25 glosas de 23 facturas, por **$1.025.490**.
- Códigos: TA0201 (11), TA0801 (10), SO6101 (2), TA0601 (1) y TA5701 (1). Ninguna
  es CL médica.
- Facturas de la HUS0000568995 a la HUS0000574566. Las vecinas de los lotes del 23
  y el 26-11 son del 26-09 al 19-10-2026: servicios de septiembre y octubre,
  después del 30-07.
- Lo que dice el Dispensario en las de tarifa:
  - 13: «SE RECONOCE SEGÚN ACTA DE RECONOCIMIENTO DEL GASTO A TARIFAS DEL
    CONTRATO 440… SIN MODIFICATORIO PARA INCREMENTO PARA LA ANUALIDAD 2026»;
  - 7: «SERVICIO SIN CONTRATO CON ACUERDO DE TARIFAS SE RECONOCE A … SEGUN
    OFERTA ECONOMICA DE TARIFAS DE LA IPS»;
  - 2 citologías: «SIN ACUERDO DE VOLUNTADES VIGENTE NI COTIZACIÓN PREVIA… SE
    RECONOCE SOAT UVB SEGUN DECRETO 1760 DE 2022».
- Las 2 SO6101 glosan el total de la factura por la fecha de ingreso del RIPS
  frente a la de la factura electrónica. La de la HUS0000570064 agrega además un
  mayor valor.
- La TA0601 es un insumo, FMQ1352 (jeringa del inyector de contraste), «SIN
  LISTADO DE PRECIOS PARA VERIFICACION DEL VALOR FACTURADO».

**Lo que no trae el export.**
- La entidad: se tomó del mensaje de Yesid. Además, 13 glosas citan el contrato 440
  del Dispensario.
- La fecha de la glosa, así que no se sabe cuándo vencen. Los Oid (1606115 a
  1606208) son de la misma tanda que el lote del 26-11, que tenía glosas del 09 y
  el 11-11. Es lo más probable, sin comprobar: si es así, vencen en estos días.
- Las 34 columnas del export de SEGUIMIENTO, que necesita el MASIVO del Ing.
  (DS-22).

**El cruce (DS-02).** Ninguna de las 23 facturas ni de los 25 Oid está en los
lotes del 23 y el 26-11, ni en la bitácora ni en el registro.

**Cómo se respondió.**
- Con `gen_lote.py`, sin el contrato (DS-09). Se le pasó una copia del DETALLE con
  dos columnas más, porque el generador las exige: la entidad y el ValorObjecion
  (el mismo valor del concepto). El original no se tocó.
- Todas con RE9901 y aceptado $0 (DS-03). Las de tarifa, sin cifras (DS-08).
- Las 20 de tarifa están bien. El «acta de reconocimiento del gasto» y la «oferta
  económica» se contestan como un valor tomado de otro documento, que no desconoce
  la tarifa del año.
- Las 2 citologías llevan el párrafo de las «adiciones presupuestales». Es el
  texto literal de Cartera del 17-09 para el «sin acuerdo de voluntades» del
  Dispensario (`app/services/acuerdo_de_voluntades.py`), y va porque el
  Dispensario tiene el contrato 440 (MG-22).

**Lo que se ajustó en el chat.**
- **Las 2 SO6101.** El generador les puso la plantilla de «falta de soporte», que
  no contesta lo del RIPS y además repetía «se solicita el levantamiento». Llevan
  un texto de este lote, con el mismo encabezado y el mismo cierre del motor:
  - la objeción no discute que la consulta se prestó;
  - el RIPS es el soporte de información de la factura electrónica (Res. 948 de
    2026, la que rige desde el 14-05-2026; la 2275 de 2023 está derogada);
  - una diferencia de fecha en un campo no motiva desconocer el valor total;
  - se ofrecen el RIPS y el registro de la atención, sin decir qué contienen
    (MG-03);
  - la HUS0000570064 contesta además el mayor valor con el texto de tarifas, sin
    cifras.
- **La TA0601 del FMQ1352** quedó con la plantilla de dispositivos del motor, y va
  también a PARA CONFIRMAR. El módulo del 17-09 avisa que el numeral 2.8.8 de la
  Res. 1885 de 2024 sí exige la lista de precios, y falta el acto de Costos que
  fija el precio (P-24), como las FMQ del 23-11. El texto del 17-09 no se usó:
  habla de factura de compra, que la glosa no pide.

**Dos huecos de los generadores** (no se arreglaron hoy; quedan propuestos como
tarea aparte):
- `factura_de_compra.es_de_este_lote()` busca «LISTA DE PRECIOS» y no reconoce
  «LISTADO DE PRECIOS». A su vez, `glosa_motor.clasificar()` manda a tarifas una
  TA con «LISTADO DE PRECIOS» cuando el texto dice «DIFERENCIA»: ese
  «diferencias» es del encabezado del concepto que antepone el DGH. Por eso la
  TA0601 no llegó sola a PARA CONFIRMAR.
- `glosa_motor.py` no tiene plantilla para la SO61 (campos del RIPS): la manda a
  la genérica de soporte.
- Y `gen_lote.py` no corre con este export de 9 columnas, porque exige la columna
  de la entidad.

**El Excel** (`respuestas_glosa_DISPENSARIO_30NOV.xlsx`, DS-06). Se armó en el chat
y no está en el repositorio, porque trae datos reales. Tiene estas hojas:
- RESUMEN;
- Respuestas Glosa, la que lee el robot del SIMED;
- CONTROL: la plantilla de cada glosa, su Oid y lo que se ajustó;
- PARA CONFIRMAR: las 2 SO6101, para confrontar la fecha del RIPS, y la TA0601;
- PARA DGH: las 25 con su Oid, RE9901, $0 y el texto, para registrar el trámite.

El lector del robot lee 23 facturas, 25 objeciones, $1.025.490 objetados y $0
aceptados. La numeración va de 1 a N, los textos tienen de 1.355 a 1.999
caracteres y no hay ninguno vacío. No aparece el contrato, ni normas prohibidas
(DS-11), ni la Res. 2275, ni «SE ANEXA», ni cifras en las de tarifa.

#### PENDIENTE

- Que Yesid mire las 3 de PARA CONFIRMAR antes de radicar.
- La fecha de las glosas, para saber cuándo vencen.
- Registrar el trámite en el DGH: a mano con la hoja PARA DGH, o con el MASIVO del
  Ing. si manda el export de SEGUIMIENTO de estas 25.
- Subirlas al SIMED con el robot: piloto con la HUS0000568995 ($1.700), todas con
  `--sin-soportes` y la segunda pasada (DS-16). Los comandos van en el chat.
- La tarea de los tres huecos de los generadores.

#### LO QUE SIGUE

- Con las salidas del robot: contar los pantallazos (DS-19) y armar el GI con el
  número que dé Yesid (DS-20).

#### CHANGELOG

Sin cambios de código.
