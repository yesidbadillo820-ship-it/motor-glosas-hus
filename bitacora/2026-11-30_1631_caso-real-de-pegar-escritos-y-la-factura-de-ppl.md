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

#### PENDIENTE

- HUS0000566818: «Marcar respondida». Después, el archivo único de Salud Total con la
  HUS0000568783, cuando esa también esté LISTO.
- HUS0000568783: «Analizar todos». Claude revisa los escritos con los soportes y arma
  el archivo para la herramienta.
- HUS0000577048 (PPL): «Analizar todos» y revisión, hoy.
- De antes: en el concepto 189 de la 566818, el recuadro «Servicio objetado» dice
  «código 1065», y 1065 es la cantidad de renglones del grupo, no un servicio. Y
  «Analizar todos» partió en 8 grupos lo que eran 3.

#### LO QUE SIGUE

- Seguir con la 568783 y la PPL usando la herramienta, sin pegar nada a mano.
