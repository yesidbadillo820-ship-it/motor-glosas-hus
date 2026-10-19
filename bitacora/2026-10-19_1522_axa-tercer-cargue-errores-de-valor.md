### AXA: el tercer cargue ya no rechaza códigos; ahora pide el valor de cada servicio (19-10)

**Lo que pasó.** Yesid subió la tercera versión del archivo de AXA (133
renglones, $23.595.888). DGH contestó al grabar con la hoja
VALIDACIONIMPORTACION (`errores_axa_1.xlsx`), que trae 54 mensajes.

**Lo bueno: ya no hay errores de código.**

- Pasaron los procedimientos con su código SOAT.
- También pasaron los honorarios por grupo, ahora con el código del
  procedimiento de su cirugía.
- Ninguno de los 54 topes es de un procedimiento. El 5160 recibió un renglón de
  $1.513.500, que es más de lo que vale el honorario del cirujano ($980.500).
  O sea, la cuenta tiene la cirugía entera en ese código, como se supuso
  (P-80).

**Lo que falta: el valor.** Los 54 mensajes son todos «El VALOR OBJECION no
puede ser mayor al valor del servicio (X)» y caen en medicamentos y materiales.
DGH mide cada renglón contra lo que AXA paga por ese servicio, línea por línea.
Ese valor (el VR ENT) no está en el export de servicios facturados, que sólo
trae lo facturado. Así se ve en los mensajes:

- **El TRAMADOL** tiene 2 líneas de $900, y el renglón llevaba $1.564.
- **La PIPERACILINA** llevaba $384.800 en un renglón, y su línea más grande
  vale $77.000.
- **24 de los topes son $0.** Son servicios que no se le cobran a AXA: la
  factura vale $36.749.788 para AXA, y el export suma $42.741.986.

El archivo de errores al grabar dice el tope, pero no el renglón ni el
servicio. Se probó a emparejar los mensajes con los renglones en orden. Los
topes que no son cero calzan casi todos con el valor de una línea del
servicio, pero con varias reglas posibles los 24 de $0 no se pueden ubicar con
certeza. Armar otra versión a ojo sería volver a fallar.

**Lo que se le pidió a Yesid** (P-82), de la factura HUS0000554411 en DGH, una
de estas dos cosas:

- el export de la pantalla de glosas, con Tipo, Id RIPS, Servicio y Valor; o
- el PDF de la factura a la entidad (FCRPFacturaEntidad), con CANT, VR UNIT,
  VR PAC y VR ENT.

**La factura de DGH (la noche del mismo día).** Yesid mandó la factura de la
entidad exportada a Excel (`HUS0000554411.xlsx`). Trae, por código, la
cantidad, el valor unitario y el VR ENT, que es lo que paga AXA. Suma
$36.749.788. Con ella se explicaron los 54 errores, uno por uno:

- **24 errores de $0.** Son medicamentos y materiales que están en el export
  pero no en la factura de AXA. No se le cobran a AXA y no se pueden objetar.
- **30 errores de tope.** DGH junta los renglones de un mismo servicio que
  llevan el mismo código de glosa, y compara esa suma con el valor de UNA
  línea de la cuenta, no con todo el código. A la PIPERACILINA, AXA le paga
  $231.000 (15 unidades), pero el tope fue $77.000. A la ENOXAPARINA, el tope
  fue $9.672, que es la última línea, cortada.
- **Una sola manera de repartirlos.** Con esa regla, los 54 mensajes sólo se
  pueden repartir entre los servicios de una manera.

**El cuarto archivo** (110 renglones, $22.905.576):

- Ningún servicio pasa el tope que dio DGH. Ninguno de varias unidades pasa
  lo que DGH ya le aceptó.
- La única excepción es el TORNILLO, que sube hasta 3 unidades ($2.830.800).
  DGH ya le aceptó más de 2 unidades en una sola línea, así que esa línea
  tiene por lo menos 3.
- No se usa ningún código que no esté en la factura de AXA.
- El MVC se mide ahora con las unidades que se le cobraron a AXA (15 de
  PIPERACILINA), no con las del export (37).
- **NO CUADRA por $690.312.** Con los topes seguros no queda cupo en los
  suministros de AXA, y lo que falta queda en REVISAR como NO VA.

Mientras se hacía, se encontró y se arregló una falla del bot: el resto de los
materiales se completaba en el TRAMADOL 100 y el ÁCIDO TRANEXÁMICO, que AXA
dijo que reconoce completos. Ahora eso no pasa en ninguna parte de la factura.

#### PENDIENTE

- **Decide Yesid (P-82)** qué hacer con los $690.312, entre tres opciones:
  - subir el cuarto archivo así, que debería pasar pero no cuadra;
  - ponerlos en el TORNILLO, que cuadra pero DGH lo rechaza si tiene el
    TORNILLO en dos líneas;
  - mandar el export de la pantalla de glosas de DGH con el Id RIPS (P-34).
    Así se objeta línea por línea y cabe todo.

#### LO QUE SIGUE

- Si el cuarto cargue vuelve con errores al grabar, se corre el bot con
  `--factura-dgh HUS0000554411.xlsx`. Se le pasan los dos pares de
  `--errores-al-grabar`: el del tercer cargue con su archivo, y el nuevo con
  el suyo.

#### CHANGELOG

- **`tools/organizar_objeciones_axa.py`:**
  - `leer_factura_dgh()`: la factura de la entidad en DGH, exportada a Excel.
    Se para si los renglones no dan el total de la factura.
  - `_lineas_posibles()` y `tope_en_la_cuenta()`: lo más que se puede objetar
    en cada servicio.
  - `topes_al_grabar()` con `_detalles_del_archivo()`, `_mensajes_al_grabar()`
    y `_alinear()`: saca cada tope de los errores al grabar, sólo si se puede
    repartir de una sola manera.
  - `ajustar_a_la_cuenta()` y `Servicio.facturado`: el cupo es una cosa y lo
    facturado otra.
  - `construir_filas(..., cuentas=)`.
  - Las órdenes `--factura-dgh` y `--errores-al-grabar`.
  - `codigos_en_la_cuenta(..., en_la_cuenta=)`.
  - Los servicios que AXA reconoce completos quedan excluidos en toda la
    factura.
  - `avisos_del_lote(..., cuentas)`.
- **Pruebas** en `tests/test_tools/test_organizar_objeciones_axa.py`:
  - la lectura de la factura;
  - los topes;
  - el reparto de los errores al grabar, con el empate de las dos DIPIRONAS;
  - el archivo topado con la cuenta;
  - el TRAMADOL 100;
  - la línea de comandos.
- **`docs/DECISIONES_DEL_AUDITOR.md`**: P-82 con la factura y las opciones.
