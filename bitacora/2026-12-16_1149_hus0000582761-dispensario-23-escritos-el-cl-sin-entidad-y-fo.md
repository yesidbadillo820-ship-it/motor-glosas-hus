### HUS0000582761 dispensario: 23 escritos, el CL sin entidad y FOMAG 585876 (16-12)

Esto forma parte de radicar hoy las facturas vencidas de la hoja de Cartera. Yesid pegó la salida
de «Analizar todos» de la **HUS0000582761** (Dispensario, glosa #10113, objeción DGH 199118,
$8.832.193 objetados): 36 renglones, 23 dictámenes y todos NO LISTO. Mandó también el trámite de
objeción del DGH, con la respuesta médica del CL0101. Dijo: «se esta demorando mucho en cada
análisis».

- **23 escritos para los 36 renglones.** Van uno por grupo de renglones, como los junta el motor
  (MG-24): los 12 de terapia respiratoria (939403), los 2 de terapia física (931001) y los 2
  hemogramas (902210) van juntos, con el total del grupo. Se entregaron en
  `escritos_HUS0000582761.json`, para `tools/pegar_escritos_en_el_motor.py`, y en un `.txt`.
- **Las 22 TA** usan el mismo molde de la HUS0000583503, con las palabras de esta glosa. La
  entidad dice que se «excede el valor pactado contractualmente en el 440 DIGSA DMBUG 2025, según
  oficio de junio 4 de 2026». La respuesta:
  - la atención fue desde el 06-10-2026 (ingreso del RIPS);
  - la entidad no prueba que el contrato rigiera en esas fechas;
  - el oficio no está en los soportes, y un oficio no cambia un contrato (art. 1602 del Código
    Civil);
  - la glosa no muestra su liquidación.

  No dicen que el contrato «venció» (DS-09).
- **El 890701.** El freno del motor muestra que la glosa de ese renglón nombra «endocrinología»,
  pero el servicio es la consulta de urgencias por medicina general. El escrito lo señala.
- **El CL0101 (#1613689, UCI del 15-10).** Va la respuesta médica del DGH: ese día había
  ventilación mecánica no invasiva, con criterios de UCI según el consenso ACMI de 2022, y la
  autonomía médica (art. 17 de la Ley 1751). En el DGH dice «ACMI»; la asociación colombiana de
  cuidado intensivo se abrevia AMCI. Se le avisó a Yesid.
- **Comprobado.** Los 23 escritos se pasaron por lo mismo que corre la herramienta
  (`escrito_a_mano.dictamen_con_el_escrito` y `escrito_cambiado.revisar`), en una copia del motor
  igual a la del PC (226c8b5dc):
  - 22 salen LISTO;
  - el CL0101 sigue NO LISTO por «No se sabe a qué entidad se le responde». Ese aviso lo pegó el
    análisis al final del dictamen, por fuera del escrito, y no se quita al cambiar el escrito.

  Por eso se le pidió a Yesid volver a analizar solo ese renglón, con la entidad escogida, antes
  de la herramienta.
- **FOMAG HUS0000585876** (TA0201, $89.900). Salió LISTO con el escrito fijo del motor (P-44).
  Está vencida desde el 15-12: los 15 días hábiles se cuentan desde el 23-11, y el 8-12 fue
  festivo. Se le indicó «Marcar respondida» y «🤖 Radicar en Horus».

#### PENDIENTE

- Que Yesid vuelva a analizar el CL0101 de la 582761 con la entidad escogida y corra la
  herramienta: primero sin guardar, después con `--aplicar`.
- **Por qué el primer concepto de «Analizar todos» quedó sin entidad.** Lo pegado muestra el campo
  «Entidad» vacío. El CL0101 salió con «LA ENTIDAD RESPONSABLE DE PAGO» y con el aviso, y los
  otros 22 con «DISPENSARIO MEDICO BUCARAMANGA». Falta ver si pasa siempre con el primero.
- **Lo lento.** De los 23 análisis, 22 no los aprobó el control de calidad. Cada uno se escribió
  hasta 3 veces y por eso la factura tardó unos 20 minutos. La causa es la misma de la 583503: la
  IA recibe las tarifas del 440 en servicios de octubre y las cita (tarea del 440).
- **El recuadro «Tarifa pactada encontrada en el contrato».** En la FOMAG 585876 muestra como
  pactada la tarifa propia del HUS (Res. 054/124), no la del contrato de FOMAG. Es el mismo
  recuadro de `analizar.py` que en el Dispensario muestra el 440.

#### LO QUE SIGUE

- Escrito fijo del motor, sin IA, para las TA del Dispensario que invocan el 440 «según oficio de
  junio 4 de 2026» en servicios desde el 31-07-2026. Saldría LISTO sin gastar IA ni tiempo.
- Arreglar la entidad del primer concepto de «Analizar todos».

#### CHANGELOG

Sin cambios de código en esta nota. Los escritos y el script que los arma viven en el scratchpad
de la sesión, no en el repositorio, porque llevan datos de la factura.
