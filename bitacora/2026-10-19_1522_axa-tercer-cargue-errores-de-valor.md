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

#### PENDIENTE

- **Que Yesid mande el valor por servicio de la factura** (P-82). Con eso:
  - cada renglón se parte línea por línea, sin pasar lo que AXA paga por esa
    línea;
  - los servicios de $0 no se usan;
  - lo que no quepa se completa en otros servicios con cupo (OT-06);
  - si viene el Id RIPS, se llena IDRIPS (P-34).

#### LO QUE SIGUE

- Con ese archivo: que el bot de AXA lea el valor por línea y vuelva a armar
  el archivo COMPLETO (DGH-01), con las fechas del 08-10 que puso Yesid.
