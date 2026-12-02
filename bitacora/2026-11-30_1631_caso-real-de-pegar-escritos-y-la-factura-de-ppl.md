### La herramienta de pegar escritos pasó su primer caso real: la HUS0000566818 quedó LISTO (30-11)

**Lo que pasó.** Yesid corrió `tools\pegar_escritos_en_el_motor.py` en el PC con la
HUS0000566818 de SALUD TOTAL (glosa del libro #9455), con el archivo de los tres escritos
que Claude armó con los soportes: SO3601, FA0601 y FA5701.
- **El ensayo**, sin `--aplicar`, encontró los 1.328 renglones en 8 grupos. Los tres
  grupos SO3601 que estaban NO LISTO por el aviso viejo de la ubicación (26, 25 y 2
  renglones) salían LISTO. Los otros dos grupos SO3601 (1.065 y 22) recibían el mismo
  texto con «LEVANTAMIENTO TOTAL», y los de FA0601 y FA5701 ya estaban así.
- **Con `--aplicar`** quedó igual que en el ensayo: los 8 grupos LISTO. Antes,
  arreglarlo pedía pegar el texto con «Corregir a mano» grupo por grupo.
- La batería de la herramienta (PR #1330) dio VERDE: 34.662 pruebas, 0 fallas. La del
  arreglo del aviso (PR #1328) también: 34.637, 0 fallas. Yesid fusionó los dos antes
  de que terminaran, y se le avisó al terminar.

**La factura de PPL.** Yesid preguntó cuál es. Según la lista de las 15 facturas del
libro del 17-11 es la **HUS0000577048**: 6 renglones por $ 4.791.295, y vence el 30-11.
La entidad viene como «FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA LA PREVISORA S.A.
PPL 2024», con el NIT 830053105, que es el de la ficha de FOMAG. Por su regla del 18-11
(OT-13: «guiarse por el numero nit») se contesta con esa ficha.

**Segundo caso real: la HUS0000568783 (SALUD TOTAL subsidiado, glosa del libro #9454).**
«Analizar todos» dejó los 29 renglones LISTO, en 21 escritos. Al leerlos contra el
archivo que mandó Salud Total (el Detalle de la notificación 1486 del 02-10), 7 estaban
mal aunque el motor los diera por LISTO:
- **CO0601, los 9 insumos ($ 109.500):** el escrito le daba la razón a la entidad. Decía
  que los insumos «corresponden a elementos integrados en la tarifa integral de la
  estancia», que es justo lo que alega Salud Total. Los frenos no lo vieron.
- **CO0601, el paquete de cirugía ($ 125.800):** la entidad dice que está incluido en
  los derechos de sala, y el escrito contestaba que «está cubierto».
- **TA2301, Rx de tórax:** el motor tomó la tarifa ambulatoria del manual del HUS
  (871121AMB, $ 62.200), y según el Detalle se cobraron 2 a $ 140.000.
- **TA2301, TAC de abdomen:** el motor citó $ 3.274.700, y se cobró $ 1.337.500.
- **TA2301, TAC de tórax, internación y toracostomía:** decían «manual de tarifas
  propias del HUS» y cerraban pidiendo el pago «conforme al manual tarifario SOAT».

Claude armó los 7 escritos de reemplazo. El ensayo de la herramienta dio los 7 LISTO, y
Yesid los guarda con `--aplicar`. Los valores cobrados de los escritos salen del
Detalle de Salud Total.

**Lo que el motor tiene distinto de Salud Total en esa factura:** el Detalle trae 30
renglones con valor, por $ 4.860.390. El libro y el motor tienen 29, por $ 4.821.440.
Falta FLUOROSCOPIA COMO GUÍA PARA PROCEDIMIENTOS ($ 102.700, registro 625649907). Y los
derechos de sala de pequeña cirugía, que la entidad objetó por $ 31.950, en el motor
están por $ 95.700, con la observación de la fluoroscopia. Además, la pantalla dice que
vence en 9 días y el libro de Cartera dice 30-11.

**El archivo único de Salud Total (RTAGLOSA_900006037_30112026_1.txt).** Yesid guardó los 7
escritos con `--aplicar` (GUARDADOS, los 7 LISTO). En «Marcar radicada» de la 566818 subió
la notificación 1486, y «Revisar qué va» dijo lo que se esperaba: la 566818 sí va (411
registros, $ 177.638.251: 257 con la respuesta de la Bandeja y 154 en $ 0 con la de
siempre). La 568783 no va, porque el registro de la fluoroscopia no tiene renglón en el
libro y el motor no adivina cuál de las 8 respuestas TA2301 le toca. Yesid bajó el TXT
de la 566818 y Claude le agregó los 39 registros de la 568783. Para armarlos usó las
mismas funciones del motor (`responder`, `para_el_archivo`, `generar_txt_respuesta`,
cp1252) con los escritos guardados. Además:
- la fluoroscopia ($ 102.700) se contestó con RE9602 y un texto escrito aparte: no está
  en el motor;
- en los 7 grupos corregidos, la versión corta se escribió a mano. La del motor dejaba
  «FACTURADA POR.» y «CO0601 POR.», porque quita la plata del grupo aunque también sea
  lo facturado, y dejaba fuera la razón principal.

El archivo final tiene 450 registros, 12 campos cada uno, por $ 182.498.641. Ese es el
que se sube a FileZilla.

#### PENDIENTE

- HUS0000566818 y HUS0000568783: subir el RTAGLOSA de 450 registros a `RESPUESTA_GLOSA`
  y «Marcar radicada» en las dos con el mismo GI.
- En la 566818 la notificación suma $ 177.638.251 y el libro $ 177.349.951
  ($ 288.300 más). Igual, todos los registros van contestados.
- Motor: `version_corta` quita la cifra del grupo también cuando es lo facturado
  («FACTURADA POR.»). Y la versión corta del SO3601 de la 566818 se corta en 500 letras
  sin la petición.
- Motor: en la 568783 hay escritos que dicen que se facturó con el manual propio del
  HUS (los 5 TA2301 corregidos) y otros que dicen «SOAT pleno» (consulta, sutura,
  derechos de sala, TA0601, TA0701). Salud Total objeta alrededor de un tercio de casi
  todos los renglones, así que muy probablemente paga el SOAT pleno y el HUS cobró más.
  Sin comprobar. Que Yesid decida qué texto va para Salud Total sin contrato.
- HUS0000577048 (PPL): «Analizar todos» y revisión, hoy.
- Motor: el recuadro azul de tarifa sigue diciendo $ 62.200 (Rx) y $ 3.274.700 (TAC de
  abdomen), porque la herramienta solo cambia el escrito. Por lo leído en el código, el
  TXT lleva el escrito y no el recuadro. El PDF sí lo lleva.
- Motor: el cruce con el manual del HUS escogió la línea ambulatoria (AMB) para un
  paciente de urgencias, y en el TAC de abdomen una línea que no es la cobrada. Antes de
  citar la tarifa del manual, debería compararla con lo cobrado en la factura o en el
  Detalle de la entidad.
- Motor: el texto fijo de tarifas cierra con «conforme al manual tarifario SOAT» aunque
  arriba diga que se facturó con el manual propio del HUS. Y el freno no detecta un
  escrito que le da la razón a la entidad (el de los insumos).
- De antes: en el concepto 189 de la 566818, el recuadro «Servicio objetado» dice
  «código 1065», y 1065 es la cantidad de renglones del grupo, no un servicio. Y
  «Analizar todos» partió en 8 grupos lo que eran 3.

#### LO QUE SIGUE

- Seguir con la 568783 y la PPL usando la herramienta, sin pegar nada a mano.
