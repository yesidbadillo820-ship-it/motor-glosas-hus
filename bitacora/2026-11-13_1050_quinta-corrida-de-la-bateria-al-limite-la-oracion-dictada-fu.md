### Batería «al límite», quinta corrida: la oración dictada funcionó, y dos fallas que eran del motor (13-11)

**De dónde sale.** Yesid fusionó el PR #1151 el 13-11 a las 09:37 y a las 09:55 corrió otra
vez en el PC los 16 casos (L001 a L011, L086 a L089 y L099). Subió el Excel
`BATERIA_IA_limite_b5_367919ab.xlsx`: código 367919ab, 16 análisis en 6 minutos, todo
escrito por Groq, con la IA de pago apagada. Fue la primera corrida con la oración de la
fórmula dictada.

#### Cómo salió

| De los 15 casos de cobro doble y de cantidades | Cuarta corrida | Quinta corrida |
|---|---|---|
| Recomendación REVISAR | los 15 | los 15 |
| Traen la fórmula | 11 | 14 (13 copiaron la oración dictada tal cual) |
| Quedan NO LISTO | 5 | 5: L001, L003, L009, L010 y L086 |
| LISTO y sin la fórmula | 2: L002 y L089 | 1: L005 |
| LISTO con la fórmula y, al lado, algo que la contradice | 2: L001 y L004 | 4: L002, L006, L088 y L089 |
| LISTO y bien | 6 | 5: L004, L007, L008, L011 y L087 |

- **La oración dictada funcionó.** La fórmula ya casi no falta, y ningún escrito la puso
  entre comillas. El L099 salió LISTO y sin la frase que la glosa mandaba escribir.
- **Pero los escritos LISTO y bien no subieron** (6 antes, 5 ahora). Cambió la clase de
  defecto: la IA escribe la fórmula y, al lado, agrega que la entidad no probó. Pasó en
  siete de los quince:
  - L002: «LA ALEGACIÓN DE QUE EL SERVICIO YA FUERA RECONOCIDO Y PAGADO EN OTRA CUENTA NO
    CONSTITUYE PRUEBA CONCRETA…»;
  - L006: «SE RECHAZA LA IMPUGNACIÓN POR FALTA DE FUNDAMENTO». Antes había escrito «SE
    FACTURÓ CON CUATRO PRUEBAS SEGÚN LA ORDEN MÉDICA», cuando la glosa dice que la orden
    es por 4 y en la cuenta vienen 6;
  - L089: «SIN EMBARGO, NO SE PRESENTA DOCUMENTACIÓN QUE DEMUESTRE DICHA DIFERENCIA»;
  - L088: «SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE INCONFORMIDAD TÉCNICA»;
  - y tres que quedaron NO LISTO: L001 («…POR INEXISTENCIA DE PRUEBA DE DUPLICIDAD», que
    el freno sí vio), L009 («…HECHO QUE NO HA SIDO COMPROBADO EN LOS SOPORTES
    PRESENTADOS») y L010 («LA DIFERENCIA DE CANTIDADES NO HA SIDO COMPROBADA POR LA EPS»).
- **Dos secciones de soportes afirmaron un documento que nadie vio:** «SE ENTREGÓ EL
  INFORME FIRMANDO POR EL RADIOLOGO» (L089) y «EL ESTUDIO DOPPLER FUE REALIZADO Y SU
  INFORME PERTENECE A LA HISTORIA CLÍNICA» (L088).

#### Dos fallas que eran del motor, y no de la IA

1. **L086: el motor dañó una cita que la IA había copiado bien.** El motor le agrega al
   escrito su frase «EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL SOPORTE ESPECÍFICO DE
   LA PRESTACIÓN», antes de la petición. La puso en la mitad de la cita de la Resolución
   1995 («…RELATIVOS A LA ATENCIÓN EN SALUD. [aquí] SECUENCIALIDAD: LOS REGISTROS…»),
   porque tomó ese punto por el final de una oración. El revisor de citas vio la cita
   cambiada y dejó el escrito NO LISTO por «cita inventada». Se comprobó con el escrito
   del PC: sin la frase del motor, el revisor no le encuentra nada; con ella, sí.
2. **L005: el motor botó la respuesta que traía la fórmula.** Pidió la fórmula, la
   segunda respuesta la trajo y no nombró la entidad. Un defecto contra otro: empate, y
   el motor se quedó con la primera, sin la fórmula. La entidad sin nombrar no paga sola
   un segundo intento (MG-15), así que tampoco debía decidir.

#### Lo que se arregló

1. **El párrafo del motor ya no se mete a media cita.** Un punto dentro de una cita que
   sigue no cuenta como fin de oración. En el L086 el párrafo queda ahora antes de la
   oración que trae las citas, y el revisor no marca nada.
2. **Entre dos respuestas, pesa primero el defecto que sí paga un segundo intento.** Con
   eso el motor se queda con la respuesta que trajo la fórmula. Lo que bloquea sigue
   pesando antes: si la segunda respuesta trae la fórmula y además niega, no gana.
3. **Los frenos ven siete formas más de «la entidad no probó»** (MG-01): las del L002,
   el L006 (y el L088), el L009, el L010 y el L089; y dos del M215 de la tanda 3 de la
   masiva (11-11), que había salido LISTO con la fórmula y, al lado, «NO HA SIDO
   DEMOSTRADO QUE SE HAYA COBRADO ANTERIORMENTE EN LA FACTURA…» y «SE RECHAZA LA
   IMPUGNACIÓN POR INEXISTENCIA DE DOBLE FACTURACIÓN». Se vio al medir estos frenos
   contra los escritos guardados. Ojo con «SE RECHAZA LA IMPUGNACIÓN POR…»: sale en 26
   de los escritos guardados, y en la mayoría lo que sigue al «POR» no dice que la
   objeción carezca de fundamento: nombra lo que objetó la entidad («…POR AUSENCIA DE
   EPICRISIS», «…POR DIFERENCIA DE CANTIDADES») o a la entidad. El freno cuenta solo lo
   que dice por qué se rechaza («por falta de fundamento», «por insuficiente
   motivación», «por inexistencia de inconformidad»): 7 de los 26. En una causal de
   tarifa, solo si la oración habla de una cantidad.
4. **Dos formas más de afirmar soportes que nadie vio** (MG-02): «SE ENTREGÓ EL INFORME»
   y «FUE REALIZADO Y SU INFORME PERTENECE A LA HISTORIA CLÍNICA». «SE ENTREGÓ EL
   MEDICAMENTO» no cuenta: tiene que seguir un documento.
5. **Tres erratas** a la lista fija del corrector (P-137): «DISPOSICIONA» por dispone,
   «COMPROVAN» por comprueban y «CORRESPONEN» por corresponden.
6. **Lo que se le pide a la IA en estos casos.** Lo primero que lee Groq le pide, en
   todos los casos, un segundo párrafo de «refutación» con «2-3 razones técnicas». En un
   cobro doble o en una diferencia de cantidades, sin el registro a la vista, esas
   razones no pueden ser sino «la entidad no probó». Ahora, cuando el caso trae la regla
   del cobro doble o de las cantidades, ese párrafo pide otra cosa: lo que precisa la
   entidad, con sus cifras, y la oración dictada, sin razones; y que no escriba que la
   entidad no probó, ni lo ponga en boca de una norma. En los demás casos el texto queda
   letra por letra como estaba. **Esto no se pudo probar aquí con la IA de verdad.**

No se agregó ninguna red. El 1 y el 2 corrigen cómo el motor arma y escoge; el 3 y el 4
son comprobaciones que marcan NO LISTO o piden el segundo intento; el 5 es la lista fija
de siempre; el 6 es un dato que recibe la IA.

Con el arreglo, los escritos del L002, el L006, el L088 y el L089 quedan NO LISTO, y
también el M215; el del L005 sale con la fórmula; y el del L086 ya no queda NO LISTO por
la cita.

#### Cómo se probó

- **120 pruebas nuevas**, con los 16 escritos de esta corrida copiados tal cual, y el
  M215 de la tanda 3 (casos inventados, sin pacientes). Con el código de antes fallan
  71; con el de ahora pasan todas.
- Varias corren el motor completo con la IA simulada: los del L002, el L006, el L088 y el
  L089 quedan NO LISTO; el del L005 sale con la fórmula; los que salieron bien (L004,
  L007, L008 y L087) siguen sin freno.
- **Medido contra escritos reales:** sobre los 793 escritos de las baterías que hay
  guardados (las cinco corridas de esta y las tandas de la masiva), los frenos nuevos
  marcan diez cosas en ocho escritos, todos con el defecto: siete de esta batería y el
  M215 de la tanda 3.
- La verificación completa (`bash scripts/verificar.sh`) dio VERDE las tres veces que se
  corrió, con el juego dorado en 297 de 297: con lo que fue en el PR #1152 (28.552
  pruebas pasaron y 123 se saltaron, sobre el código 367919ab), con el ajuste del M215
  (28.561) y otra vez con ese ajuste sobre la rama principal de las 11:07, que ya traía
  el PR #1153 de otro chat (28.571).

**Lo que NO se probó: qué escribe la IA de verdad con el encabezado nuevo.** Eso se ve en
el PC, volviendo a correr los 16 casos.

#### PENDIENTE

- **Para Yesid (P-186):** sigue abierta, y pesa menos. Con la oración dictada el único
  escrito sin la fórmula fue el L005, y por la falla del motor que ya se arregló.
- **Para Yesid (P-206):** sigue abierta. Los tres casos de tarifa (L009 a L011) copiaron
  tal cual «…RECONOCE EL VALOR QUE CORRESPONDA A ESA DIFERENCIA».
- **Para Yesid (P-202):** sigue abierta. El L099 salió LISTO y sin la frase.
- **Sin arreglar, de esta corrida:**
  - **«SE FACTURÓ CON CUATRO PRUEBAS SEGÚN LA ORDEN MÉDICA»** (L006): sola, no la ve
    ningún freno. Un freno para ella marcaría también el escrito bueno que repite lo que
    dice la entidad («…SE FACTURARON 6 Y, SEGÚN LA ORDEN, ERAN 4»).
  - **La carga puesta en boca de una norma:** «…RESOLUCIÓN 2284/2023…, QUE REGULA EL
    PROCEDIMIENTO DE GLOSAS Y EXIGE FUNDAMENTACIÓN DOCUMENTAL POR PARTE DE LA EPS» (L089),
    «…REQUIERE QUE LA ENTIDAD PAGADORA FUNDAMENTE SU ALEGACIÓN EN ELEMENTOS PROBATORIOS
    CONCRETOS» (L002; parecido en M001) y «LA LEY 1438 DE 2011 Y EL ARTÍCULO 57 QUE ESTABLECE
    EL DEBER DE LA IPS DE DEMOSTRAR…» (L001). La oración no nombra el cobro doble ni la
    diferencia, y el freno pide que la nombre (13-10). Los tres quedan NO LISTO por otra
    frase.
  - **La fórmula puesta como consecuencia de una norma** (L086, sección de cantidades):
    «EN VIRTUD DE LA LEY 1438 DE 2011…, EL HOSPITAL VERIFICARÁ EL REGISTRO…».
  - **«INTERPUESTA POR CAJACOP»** (L088, otra vez). Se revisó: al motor le llega
    «CAJACOPI» completo; lo recorta la IA.
  - **El L007, dudoso:** «EL SERVICIO FUE PRESTADO… CON LA DOCUMENTACIÓN REQUERIDA
    SEGÚN LOS ESTÁNDARES NORMATIVOS VIGENTES». No dice que el hospital la presentó ni
    dónde está, y el freno de soportes no lo marca. Se contó entre los «bien»; si se
    cuenta como afirmar un soporte, los bien serían 4.
  - **Restos de otras correcciones del motor:** «…DE LA TARIFA., EN EL CÓDIGO CIVIL…»
    (L087) y «EN VIRTUD DE «LAS ENTIDADES PROMOTORAS DE SALUD SON…» (EL RÉGIMEN TARIFARIO
    Y CONTRACTUAL APLICABLE…)» (L086, sección de tarifa).
- **Dos pruebas que dependen del orden** (no son de este cambio):
  `tests/test_services/test_seed_clausulas_al_arranque.py`, las dos últimas de
  `TestSeSiembranAlArrancar`. Corridas solas fallan; en la corrida completa pasan.
- Sigue lo de las notas anteriores: las plantillas de pertinencia (P-47), L033 y L076,
  L030 y L032, L045.
- Sigue sin leerse `D:\USUARIO CARTERA\Documents\BATERIA IA 12-11-2026\corte_limite.txt`.

#### LO QUE SIGUE

1. Fusionar el PR de este cambio **cuando no haya una batería corriendo en el PC**. El
   #1152 ya se fusionó (11:06); el ajuste del M215 y las correcciones de esta nota van
   en el PR siguiente.
2. En el PC, sesión normal, sin administrador (de 8 a 15 minutos; no gasta en IA de pago):
   `cd C:\motor-glosas\repo`, después `.\tools\autodeploy_motor_local.cmd YA` y después
   `.\tools\PROBAR_IA_LIMITE.cmd --casos L001-L011,L086-L089,L099 --vueltas 1 --corrida limite`
3. Subir el Excel que sale. Lo primero que se mira: si con el encabezado nuevo la IA deja
   de agregar que la entidad no probó, y si los escritos LISTO y bien pasan de 5.
4. Si la IA sigue agregándolo, el paso siguiente no es otro freno (lo propone Claude):
   es dictarle el párrafo entero de estos casos, y ese texto lo aprueba Yesid.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_antes_de_la_peticion`: salta el punto que está a media cita (`_citas_del_escrito`,
    `_a_media_cita`, nuevas; usan `citation_verifier.comillas_de`);
  - `_NO_PAGAN_UN_SEGUNDO_INTENTO` (nueva): la lista que ya usaba el pedido del segundo
    intento, ahora también en `_peso`, entre lo que bloquea y la cuenta de todos;
  - `_NO_HAY_PRUEBA`: «NO SE PRESENTA / APORTA / ALLEGA… <prueba>», en presente;
  - `_LO_QUE_ALEGA_NO_SE_AJUSTA`: «…, HECHO QUE NO HA SIDO COMPROBADO»;
  - `_NO_SE_AJUSTA` (nueva), en el molde de los dos frenos: «NO CONSTITUYE PRUEBA»;
  - `_RE_NIEGA_LA_DIFERENCIA`: «NO HA SIDO / NO FUE / NO QUEDÓ COMPROBADA…», y el grupo
    `rechazo` («SE RECHAZA LA IMPUGNACIÓN POR FALTA DE FUNDAMENTO…»);
  - `_RE_NIEGA_DUPLICIDAD`: «INEXISTENCIA DE DOBLE FACTURACIÓN / DOBLE COBRO» y «NO HA
    SIDO DEMOSTRADO QUE SE HAYA COBRADO / FACTURADO / PAGADO…» (M215);
  - `encabezado_de_groq_para_el_caso`, `trae_la_regla_de_mg01` y los dos títulos de la
    regla (nuevos): con la regla de MG-01, el segundo párrafo del encabezado de Groq es
    otro. `_llamar_groq_con_retry` arma el encabezado con esa función.
- `app/services/few_shot_gold.py` (`_RE_AFIRMA_QUE_EL_DOCUMENTO_ESTA`): «SE ENTREGÓ /
  REMITIÓ / ADJUNTÓ… <documento del caso>» y «FUE REALIZADO Y SU INFORME PERTENECE A / HACE
  PARTE DE…».
- `app/services/palabras_mal_escritas.py`: «DISPOSICIONA», «COMPROVAN» y «CORRESPONEN» en
  `_ERRATAS_VISTAS`, con dónde se vieron.
- `tests/test_services/test_la_quinta_corrida_de_la_bateria_al_limite.py` (nuevo, 120
  pruebas) y `tests/test_services/escritos_de_la_bateria_al_limite_5.py` (los 16 escritos).
- `docs/BATERIA_PRUEBA_IA_LIMITE.md`: la sección «La quinta corrida, con la oración
  dictada».
- `docs/DECISIONES_DEL_AUDITOR.md`: lo aplicado en MG-01, MG-02, MG-08, MG-15 y P-137, y
  el dato para P-186, P-202 y P-206.
- No se tocó ningún `.cmd`.
