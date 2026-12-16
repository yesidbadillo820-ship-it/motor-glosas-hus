### HUS0000583503 Dispensario: los 13 escritos y la tarifa del 440 que llegó a la IA (16-12) (Claude Code)

La factura vencía hoy. Es del Dispensario Médico de Bucaramanga, glosa #10114, con 13 renglones y
$ 8.879.920 objetados. «Analizar todos» dejó 1 renglón LISTO y 12 NO LISTO. Yesid pegó la salida y
el trámite de objeción del DGH (N.º 198657), donde el hospital ya había registrado la respuesta de
la CL0101. El PDF no se guardó en el repositorio, porque trae datos del paciente.

**Lo que se hizo:**
- **Se armaron los 13 escritos** y se le entregaron en dos archivos: uno para
  `tools/pegar_escritos_en_el_motor.py`, que los pega todos de una vez, y otro de texto para
  «Corregir a mano».
  - **CL0101 ($ 849.931):** va la respuesta que el hospital ya registró en el DGH. El paciente
    ingresó el 7, pasó a cuidado intermedio el 8 y egresó el 11. Se facturaron 3 días de
    intermedio y 1 de habitación múltiple, y el día 11 no se facturó. Se quitaron el «folio 24»
    que el revisor de citas no halló y el párrafo de tarifas, que no tocaba en una CL.
  - **Las 12 TA (mayor valor cobrado):** la entidad dice que los valores se ajustan al contrato
    440-DIGSA-DMBUG-2025, «vigente según oficio de junio 4 de 2026». El escrito no dice que el
    contrato venció (DS-09). Contesta que la entidad no acredita que el contrato rigiera del 7 al
    11 de octubre, que el oficio no está en los soportes y que un oficio no cambia un contrato sin
    las dos partes (Código Civil, art. 1602). También dice que la glosa no muestra la
    liquidación. Todas van con RE9901 y $ 0 aceptado (DS-03).
  - **La TA0101 de $ 27.901, que el motor dio por LISTO, también se cambió.** Su texto llamaba
    «inexistente» al contrato, y eso le sirve a la entidad.
- **Los 12 escritos de las TA pasaron por los mismos frenos que «Corregir a mano»**
  (`escrito_cambiado.revisar`) y ninguno quedó NO LISTO. El de la CL0101 no se pudo comprobar del
  todo, porque el texto de su glosa venía cortado en lo pegado.
- La redacción de las TA la propuso Claude (G-75). Yesid no la ha aprobado todavía.

#### PENDIENTE

- **Si el oficio del 4 de junio de 2026 prorrogó el contrato 440, Yesid lo dice y los textos
  cambian.** DS-09 dice que el 440 terminó el 30-07-2026 sin prórroga. Si hubo prórroga, en 4
  renglones lo facturado pasa lo pactado: 890701, 360105, 360102 y 360601.
- **La IA recibió las tarifas del 440 en servicios de octubre.** Escribió «$ 951.610 pactado» y
  otras cifras, y el quality gate las frenó: de ahí salieron 9 de los 12 NO LISTO. En el
  repositorio, la regla del 11-11 (`sin_la_fila_de_un_contrato_que_no_regia`) sí aparta esa fila
  para el 08-10-2026 (se comprobó). No se sabe por qué en el PC no la apartó; hace falta el
  registro del motor de ese análisis. Además, el recuadro «📋 Tarifa pactada encontrada en el
  contrato» y «Lo que usted va a auditar» se arman con una segunda consulta (`analizar.py`,
  `evaluar_glosa_tarifa`) que no aplica esa regla: muestran el 440 como «pactado».
- **El freno de las cifras del quality gate** (`check_valores_no_fabricados`) solo acepta las
  cifras que están en el texto de la glosa. Frenó también lo facturado que el motor leyó de la
  factura ($ 91.980, $ 2.390.102). El freno de las medidas sí mira lo que recibió la IA. Hay que
  decidir con cuidado qué fuentes cuentan, porque la tarifa de un contrato que no regía no debe
  pasar.

#### LO QUE SIGUE

- Atender la HUS0000582761, la otra factura del Dispensario. Seguramente trae las mismas TA del
  440, y los textos de esta sirven de molde.
- Buscar la causa de lo del 440 con el registro del PC, y arreglarla.

#### CHANGELOG

- Sin cambios de código. Los escritos y el script que los arma y los revisa quedaron en el
  espacio de trabajo de la sesión, no en el repositorio.
