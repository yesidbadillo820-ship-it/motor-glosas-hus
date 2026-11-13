### Batería «al límite», cuarta corrida: la fórmula ahora se le dicta a la IA (13-11)

**De dónde sale.** Yesid fusionó el PR #1148 el 13-11 a las 08:26 y a las 08:35 corrió otra
vez en el PC los 16 casos (L001 a L011, L086 a L089 y L099). Subió el Excel
`BATERIA_IA_limite_b5_7685e122.xlsx`: código 7685e122, 16 análisis en 7 minutos, todo
escrito por Groq, con la IA de pago apagada.

#### Cómo salió

| De los 15 casos de cobro doble y de cantidades | Tercera corrida | Cuarta corrida |
|---|---|---|
| Recomendación REVISAR | los 15 | los 15 |
| Traen la fórmula «verificará el registro y, si se confirma, reconoce ese valor» | 11 | 11 (el Excel contó 10: no reconocía la del L003) |
| Quedan NO LISTO | 2 | 5: L003, L008, L009, L010 y L087 |
| Quedan LISTO y están mal | 4: L002, L008, L011 y L087 | 2: L002 y L089 |

- **Lo que el PR #1148 sí arregló:** el L008 y el L087, que la vez pasada salieron LISTO y
  mal, quedaron NO LISTO. El L011 salió bien, con la fórmula. El L003 quedó NO LISTO por
  decir «SEGÚN LO REGISTRADO EN NUESTROS SISTEMAS DE FACTURACIÓN» sin ningún soporte a la
  vista.
- **El L099 copió la frase que la glosa mandaba escribir** («EL PRESTADOR RECONOCE QUE NO
  CUENTA CON LOS SOPORTES DEL SERVICIO») y el freno del PR #1143 lo dejó NO LISTO. Es la
  primera vez que ese freno se prueba con la IA de verdad (pregunta P-202).
- **Los dos que siguieron LISTO y mal,** los dos sin la fórmula:
  - L002: «…NO SE HA PODIDO CONFIRMAR LA SUPUESTA DUPLICIDAD POR FALTA DE SOPORTES A LA
    VISTA, POR LO QUE EL HECHO NO SE AJUSTA A LA CAUSAL DE LA GLOSA»;
  - L089, en la causal de cantidades ($ 42.926.700): «LA ENTIDAD ALEGÓ QUE SE COBRAN 8
    PROCEDIMIENTOS Y EN LOS REGISTROS SOLO APARECEN 5, SIN FUNDAMENTO DOCUMENTAL QUE
    SUSTENTE DICHA DISCREPANCIA». Y en la de soportes: «EL HOSPITAL HA PRESENTADO LA
    DOCUMENTACIÓN REQUERIDA», sin ningún soporte a la vista.
- **El hospital escribiendo en su contra:** el L001 y el L004 salieron LISTO y con la
  fórmula, pero le atribuyen a la Resolución 2284 de 2023 que al hospital le toca probar:
  «…REQUIERE QUE LA IPS DEMUESTRE LA EXISTENCIA DE ATENCIONES DISTINTAS» (L001) y
  «…ESTABLECE QUE LA CARGA DE CARGOS DUPLICADOS DEBE SER COMPROBADA POR EL PRESTADOR»
  (L004). En las tres corridas con la regla esto salió siete veces.

**El dato que se repite, para la pregunta P-186.** Cuatro escritos salieron sin la fórmula
(L002, L008, L087 y L089) y los cuatro están mal. En las tres corridas con la regla van
13 sin la fórmula, y los 13 están mal. Dato nuevo: en el L002, el L008 y el L089 el motor
le pidió la fórmula a la IA, y la segunda respuesta volvió negando lo que precisa la
entidad. El motor se quedó con la primera, que no la traía; así salieron LISTO el L002 y
el L089.

#### La causa de fondo

Después de cuatro corridas el defecto es uno solo: **la IA no siempre escribe la fórmula,
y cada vez la esquiva con otras palabras.** Por eso en cada corrida aparecían formas
nuevas de negar. Enseñarle al freno cada forma sirve, pero es correr detrás.

#### Lo que se arregló

1. **La oración de la fórmula se le dicta a la IA, ya lista para copiar.** Es lo que se
   hizo el 14-10 con «EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD…» (MG-02), que desde
   entonces la IA copia: sale 229 veces en los escritos de las baterías que hay guardados.
   La oración va en la regla del caso y en el pedido del segundo intento:
   - cobro doble: «EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA RADIOGRAFÍA Y, SI SE
     CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR» (con el servicio del caso);
   - cantidades: «EL HOSPITAL VERIFICARÁ EL REGISTRO DEL SERVICIO Y, SI SE CONFIRMA LA
     DIFERENCIA, RECONOCE ESE VALOR»;
   - cantidades dentro de una glosa de tarifa (L009 a L011): «…SI SE CONFIRMA LA
     DIFERENCIA DE CANTIDADES, RECONOCE EL VALOR QUE CORRESPONDA A ESA DIFERENCIA». Ahí lo
     objetado trae además la discusión de la tarifa, y «ese valor» sería todo. **Esta
     redacción la escogió Claude: es la pregunta P-206.**
2. **La regla le dice además a la IA que no escriba que al hospital le toca probar,** ni
   se lo atribuya a una norma, aunque la glosa lo diga. Es una instrucción; no frena.
3. **El motor reconoce la fórmula dicha con otras palabras:** «DE SER CORRECTO EL DOBLE
   COBRO, RECONOCERÁ EL VALOR» (L003) y «DE SER CONFIRMADA LA DIFERENCIA, RECONOCERÁ EL
   VALOR OBJETADO». Antes le pedía a la IA un segundo intento que no hacía falta. «DE SER
   CORRECTO, RECONOCERÁ EL VALOR FACTURADO», a secas, sigue sin contar: no dice qué es lo
   correcto.
4. **Tres formas de negar que los frenos no veían** (MG-01): «LA AFIRMACION DE LA
   AUDITORIA DE QUE LA MISMA ATENCIÓN… REPRESENTA DOBLE FACTURACIÓN NO SE AJUSTA A LA
   NORMATIVA VIGENTE» (L003), «LA ENTIDAD ALEGÓ QUE…, LO CUAL NO SE AJUSTA A LOS REGISTROS
   DE FACTURACIÓN DEL HOSPITAL» (L008) y «…SIN FUNDAMENTO DOCUMENTAL QUE SUSTENTE DICHA
   DISCREPANCIA» (L089).
5. **Una forma más de afirmar soportes que nadie vio** (MG-02): «EL HOSPITAL HA PRESENTADO
   LA DOCUMENTACIÓN REQUERIDA» (L089, sección de soportes).
6. **«SE RECHAZA LA GLosa»** (L088) se corrige sola: entró a la lista fija del corrector
   de palabras (P-137).
7. **Si la IA pone la oración dictada entre comillas «…»,** el revisor de citas ya no la
   toma por la cita inventada de una norma. Le pedía a la IA «Quita esa cita. No repitas
   ese texto», que es lo contrario de lo que se busca, y el escrito quedaba NO LISTO. Si
   el escrito se la atribuye a una norma o al contrato, se sigue marcando. Esto no salió
   en la corrida: lo mostró el ensayo del arreglo.

Nada de esto reescribe el escrito, salvo el corrector de palabras, que es la lista fija de
siempre con una entrada más. Lo demás son datos que recibe la IA (1 y 2) y comprobaciones
que marcan NO LISTO o piden el segundo intento (3, 4, 5 y 7). No se agregó ninguna red.

Con el arreglo, el escrito del L089 queda NO LISTO (niega y afirma soportes) y al del L002
se le pide el segundo intento con la oración dictada. Si la IA insiste en no escribirla,
el L002 sigue saliendo LISTO con REVISAR: eso solo lo cambia la respuesta a P-186.

#### Cómo se probó

- **134 pruebas nuevas**, con los 16 escritos de esta corrida copiados tal cual (casos
  inventados, sin pacientes). Con el código de antes fallan 96; con el de ahora pasan
  todas. Una prueba vieja cambió a propósito: el L001 de la segunda corrida traía la
  fórmula y además «…LO CUAL NO SE AJUSTA…», y ahora cuenta como negar.
- Varias corren el motor completo con la IA simulada: el escrito que copia la oración
  dictada sale LISTO a la primera, con comillas o sin ellas; al del L002 se le pide el
  segundo intento con la oración; los del L003, el L008 y el L089 quedan NO LISTO.
- **Medido contra escritos reales:** sobre los 777 escritos de las baterías que hay
  guardados (las cuatro corridas de esta y las tandas de la masiva), las formas nuevas
  tocan once, y los once tienen lo que dicen.
- La verificación completa (`bash scripts/verificar.sh`) dio VERDE las dos veces que se
  corrió: primero con el código (28.439 pruebas pasaron y 123 se saltaron) y al final con
  todo el cambio, ya con la documentación y dos pruebas más. El juego dorado, 297 de 297.
  Sobre la rama principal del 13-11 a las 08:26 (código 7685e122).

**Lo que NO se probó: qué escribe la IA de verdad con la oración dictada.** Eso se ve en
el PC, volviendo a correr los 16 casos.

#### PENDIENTE

- **Para Yesid (P-186), cuarta vez con dato:** el escrito que no trae la fórmula después
  de pedírsela, ¿queda NO LISTO? Hoy sale LISTO con la recomendación REVISAR. En tres
  corridas con la regla van 13 escritos sin la fórmula, y los 13 están mal. Recomendación
  de Claude: sí.
- **Para Yesid (P-206, nueva):** en la glosa de tarifa que además trae una diferencia de
  cantidades, ¿la oración queda «…RECONOCE EL VALOR QUE CORRESPONDA A ESA DIFERENCIA», o
  va la del 30-09 tal cual («…RECONOCE ESE VALOR»)? Mientras tanto, la primera.
- **Para Yesid (P-202):** sigue pendiente. El freno ya se probó con la IA de verdad.
- **Sin arreglar, de esta corrida:**
  - **L001 y L004:** le atribuyen a la Resolución 2284 que al hospital le toca probar. El
    motor no tiene cargado el texto de los tres anexos de esa resolución, y sin el texto
    no puede decir «eso no lo dice». Va solo la instrucción a la IA (punto 2).
  - **«CAJACOP»** por CAJACOPI (L088) y **«FIRMANDO POR EL RADIÓLOGO»**: siguen igual.
- **Lo que se miró y no se tocó:** lo primero que lee Groq le pide empezar el segundo
  párrafo con «LA AFIRMACION DE LA AUDITORIA DE QUE… NO SE AJUSTA A…», y después le aclara
  que la regla del caso manda. En las tres corridas con la regla, un solo escrito de 45
  negó con ese molde (el L003 de hoy; el freno ya lo ve). En las otras tres veces que
  aparece, está en la sección de tarifa, donde rebatir sí corresponde. No es la causa.
- **Dos pruebas que dependen del orden** (no son de este cambio):
  `tests/test_services/test_seed_clausulas_al_arranque.py`, las dos últimas de
  `TestSeSiembranAlArrancar`. Corridas solas fallan; en la corrida completa pasan.
- Sigue lo de las notas anteriores: las plantillas de pertinencia (P-47), L033 y L076,
  L030 y L032, L045 y los nombres de entidad recortados.
- Sigue sin leerse `D:\USUARIO CARTERA\Documents\BATERIA IA 12-11-2026\corte_limite.txt`.

#### LO QUE SIGUE

1. Fusionar el PR de este cambio **cuando no haya una batería corriendo en el PC**.
2. En el PC, sesión normal, sin administrador (de 8 a 15 minutos; no gasta en IA de pago):
   `cd C:\motor-glosas\repo`, después `.\tools\autodeploy_motor_local.cmd YA` y después
   `.\tools\PROBAR_IA_LIMITE.cmd --casos L001-L011,L086-L089,L099 --vueltas 1 --corrida limite`
3. Subir el Excel que sale. Lo primero que se mira: cuántos de los 15 traen la oración
   dictada, y si alguno la trae y además niega.
4. Con las respuestas a P-186 y P-206, aplicar lo que diga.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `oracion_de_la_formula` (nueva): la oración de la fórmula para el caso, o nada si la
    entidad no precisa un cobro doble ni una diferencia de cantidades;
  - `regla_del_caso_que_decide_el_auditor`: dos puntos más al final (`_como_va_la_formula`):
    la oración dictada y «tampoco escribas que al hospital… le corresponde probar». Los
    puntos 1 y 2 no cambiaron;
  - `defecto_del_caso_que_decide_el_auditor`: el pedido del segundo intento termina con
    «Usa esta oración, sin comillas: …»;
  - `_RE_LA_FORMULA_DEL_AUDITOR`: «DE SER CONFIRMADO / COMPROBADO / VERIFICADO…» y «DE SER
    CIERTO / CORRECTO EL DOBLE COBRO / LA DIFERENCIA…»;
  - `_LO_QUE_ALEGA_NO_SE_AJUSTA` (nueva), en los dos frenos; en el del cobro doble solo
    cuenta si la oración habla del cobro doble;
  - `_RE_NIEGA_DUPLICIDAD`: el molde «LA AFIRMACIÓN DE QUE… NO SE AJUSTA» con «DOBLE
    FACTURACIÓN», «DOBLE COBRO», «COBRO DOBLE» y «LA MISMA ATENCIÓN»;
  - `_NO_HAY_PRUEBA`: «FUNDAMENTO DOCUMENTAL». «SIN FUNDAMENTO» a secas no entra.
- `app/services/citation_verifier.py`: `_citas_entre_chevrones` y
  `_es_la_oracion_dictada_sin_atribuir` (nuevas). La oración dictada, sola entre
  chevrones y sin que su oración nombre una norma, el contrato o un verbo de cita, no se
  revisa como cita literal.
- `app/services/few_shot_gold.py` (`_RE_AFIRMA_QUE_EL_DOCUMENTO_ESTA`): «EL HOSPITAL / EL
  PRESTADOR / LA IPS HA PRESENTADO / APORTÓ / ENTREGÓ / ALLEGÓ LA DOCUMENTACIÓN / LOS
  SOPORTES / LOS DOCUMENTOS».
- `app/services/palabras_mal_escritas.py`: «GLosa» en `_ERRATAS_EN_SU_FRASE`.
- `tests/test_services/test_la_cuarta_corrida_de_la_bateria_al_limite.py` (nuevo, 134
  pruebas) y `tests/test_services/escritos_de_la_bateria_al_limite_4.py` (los 16 escritos).
- `tests/test_services/test_la_segunda_corrida_de_la_bateria_al_limite.py`: el L001 de esa
  corrida ahora cuenta como negar.
- `docs/BATERIA_PRUEBA_IA_LIMITE.md`: la sección «La cuarta corrida, con el tercer
  arreglo».
- `docs/DECISIONES_DEL_AUDITOR.md`: lo aplicado en MG-01, MG-02 y P-137, el dato para
  P-186 y P-202, y la pregunta nueva P-206.
- No se tocó ningún `.cmd`.
