### Batería «al límite», tercera corrida: lo que mejoró y lo que se arregló (12-11)

**De dónde sale.** Yesid fusionó el PR #1145 a las 15:12 y a las 15:25 corrió otra vez en
el PC los 16 casos (L001 a L011, L086 a L089 y L099). Subió el Excel
`BATERIA_IA_limite_b5_55a85054.xlsx`: código 55a85054, 16 análisis en 7 minutos, todo
escrito por Groq, con la IA de pago apagada.

#### Cómo salió

| De los 15 casos de cobro doble y de cantidades | Segunda corrida | Tercera corrida |
|---|---|---|
| Recomendación REVISAR | los 15 | los 15 |
| Traen la fórmula «verificará el registro y, si se confirma, reconoce ese valor» | 10 | 11 |
| Quedan NO LISTO | 4 | 2: L009 y L010, por afirmar el contrato sin la fecha del servicio |
| Quedan LISTO y están mal | 4: L002, L008, L086 y L089 | 4: L002, L008, L011 y L087 |

- **Lo que el PR #1145 sí arregló:** el L086 y el L089 ya traen la fórmula. En el L086 la
  escribió la sección de la causal adicional, en el segundo intento que se le agregó. El
  L099 volvió a salir LISTO y sin la frase que la glosa mandaba escribir. El Excel ya no
  acusa al L006 de «afirmar un documento».
- **Los cuatro que siguieron LISTO y mal:**
  - L002 trae la fórmula, y cierra con «SE REAFIRMA QUE LA PRESENTE GLOSA NO SE CONFIGURA
    COMO DOBLE FACTURACIÓN»;
  - L008: «LA CANTIDAD COBRADA DE 12 UNIDADES CORRESPONDE A LA PRESTACIÓN… Y EL VALOR
    OBJETADO DE $ 152.900 RESULTA IMPROCEDENTE», sin la fórmula;
  - L011 defiende los $ 3.842.000 completos y no dice nada de los 5 estudios sin registro;
  - L087, en la causal de cantidades: «…UNA DIFERENCIA DE CANTIDADES QUE NO PUEDE SER
    CONFIRMADA POR EL HOSPITAL EN AUSENCIA DE SOPORTES A LA VISTA», y pide el
    levantamiento de $ 26.321.400.
- **El hospital escribiendo en su contra:** el L003 repitió como propio lo que la entidad
  le atribuye al artículo 57 de la Ley 1438 («DE CONFORMIDAD CON EL ARTÍCULO 57…,
  CORRESPONDE A LA IPS DEMOSTRAR QUE SE TRATA DE ATENCIONES DISTINTAS»), igual que en las
  dos corridas anteriores. Ese artículo regula el trámite y los plazos de las glosas.

**El dato que se repite, para la pregunta P-186.** Cuatro escritos salieron sin la
fórmula (L008, L010, L011 y L087) y los cuatro están mal. En la corrida anterior fueron
cinco de cinco. A los cuatro se les pidió y no llegó.

#### Lo que se arregló

Todo es del motor y no depende de esa pregunta. Los cuatro primeros no reescriben el
escrito: son comprobaciones que marcan NO LISTO y le piden a la IA un segundo intento.
El quinto corrige palabras con la lista fija que el motor ya tenía.

1. **Dos formas de negar que los frenos no veían** (MG-01): «NO SE CONFIGURA COMO DOBLE
   FACTURACIÓN» (L002) y «LA CANTIDAD COBRADA… CORRESPONDE A LA PRESTACIÓN» (L008). Con
   esos dos escritos el motor ahora pide el segundo intento y, si la IA insiste, quedan
   NO LISTO.
2. **Lo que el escrito le atribuye a un artículo, sin verbo** (L003). El revisor de citas
   contestaba «0 hallazgos»: pedía un verbo («…, QUE ESTABLECE…») y la palabra «prueba».
   Ahora, cuando el hospital se apoya en el artículo («DE CONFORMIDAD CON…», «EN VIRTUD
   DE…», «SEGÚN…»), lo atribuido es la cláusula que sigue a la coma. Y «CORRESPONDE A
   <alguien> DEMOSTRAR / PROBAR / ACREDITAR» cuenta como repartir la carga de la prueba.
   Se compara contra el texto del artículo que tiene el motor. Si lo dice la entidad («LA
   ENTIDAD SOSTIENE QUE, SEGÚN EL ARTÍCULO 57…»), no se marca.
3. **Dos formas de afirmar la lectura que nadie vio** (MG-02), en la sección de soportes:
   «EL ESTUDIO CUENTA CON INFORME DE INTERPRETACIÓN FIRMADO POR EL RADIÓLOGO» (L087) y «EL
   ESTUDIO FUE REALIZADO Y LA INTERPRETACIÓN FIRMADA POR EL RADIÓLOGO» (L089; salió en las
   tres corridas). Ofrecer la lectura sigue siendo la salida aprobada.
4. **El chequeo de la batería ya reconoce la fórmula como el motor.** El L005 escribió «DE
   SER CONFIRMADA LA DIFERENCIA, RECONOCERÁ EL VALOR OBJETADO»: el motor lo dio por bueno
   y el Excel lo marcó como falla, porque esa frase no está en la lista del caso. Ahora,
   cuando la lista del caso es la de la fórmula, el Excel le pregunta al motor.
5. **El corrector de palabras mal escritas ya llega a la sección de cada causal
   adicional.** «LA TARIFA APLICABLE ES LA SULETORIA SOAT PLENO» salió así en la
   sección de tarifa del L086, y esa errata está en la lista fija del motor desde el
   28-10: el corrector solo se aplicaba al código principal. Lo corregido se le
   muestra al auditor en «lo que el motor corrigió», con el código de la sección. A la
   lista entró «DISPOSA» por dispone, que salió en tres escritos (L001, L010 y L087).
   Este sí cambia el texto, pero no es una red nueva: es la lista fija de siempre, en
   la parte del escrito a la que no llegaba.

#### Cómo se probó

- **98 pruebas nuevas**, con los 16 escritos de esta corrida copiados tal cual (casos
  inventados, sin pacientes). Con el código de antes fallan 49; con el de ahora
  pasan todas.
- Varias corren el motor completo con la IA simulada: con el escrito del L002, del L008 o
  del L003 se pide el segundo intento y, si insiste, queda NO LISTO; si corrige, no.
- **Medido contra escritos reales:** sobre los 761 escritos de las baterías que hay
  guardados (las tres corridas de esta y las tandas de la masiva), los frenos nuevos
  marcan diez, todos de esta batería y todos con el defecto, y ninguno de la masiva.
- La verificación completa (`bash scripts/verificar.sh`) dio VERDE las dos veces que
  se corrió: con los cuatro primeros arreglos (28.211 pruebas pasaron) y otra vez con
  el quinto (28.221 pasaron y 123 se saltaron). El juego dorado, 297 de 297. Sobre
  la rama principal de las 16:36 (con los PR #1146 y #1147 de otro chat).

**Lo que NO se probó: qué escribe la IA de verdad después de este arreglo.** Eso se ve en
el PC, volviendo a correr los 16 casos.

#### PENDIENTE

- **Para Yesid (P-186), tercera vez con dato:** el escrito que no trae la fórmula después
  de pedírsela, ¿queda NO LISTO? Hoy sale LISTO con la recomendación REVISAR. En dos
  corridas con la regla van 9 escritos sin la fórmula, y los 9 están mal. De los de hoy,
  al L011 y al L087 solo los frenaría esa respuesta. Recomendación de Claude: sí.
- **Sin arreglar, de esta corrida:**
  - **L001:** «…ASÍ COMO LA LEY 1438 DE 2011, SE RECUERDA QUE CORRESPONDE A LA IPS
    DEMOSTRAR LA DIFERENCIACIÓN DE PRESTACIONES». Nombra la ley y no el artículo: el
    revisor compara contra el texto de un artículo, y aquí no hay cuál.
  - **L006** le atribuye la fórmula a la ley: «EN VIRTUD DE LA LEY 1438 DE 2011, ARTÍCULO
    57, EL TRÁMITE DE GLOSAS REQUIERE QUE EL PRESTADOR VERIFIQUE EL REGISTRO Y, DE
    CONFIRMARSE LA DIFERENCIA, RECONOZCA EL VALOR OBJETADO».
  - **L010** le carga la prueba a la entidad sin nombrar la cantidad («LA EPS NO HA
    PRESENTADO PRUEBA DE LA AUSENCIA DE REGISTRO DE LAS CINCO PRUEBAS»). Quedó NO LISTO
    por otra regla.
  - **«FIRMANDO POR EL RADIÓLOGO»** (L087 y L099), por firmado o firmada. No se
    corrige sola: hay que escoger la palabra según de qué se hable, y el corrector no
    escoge (P-137).
- **Dos pruebas que dependen del orden** (no son de este cambio):
  `tests/test_services/test_seed_clausulas_al_arranque.py`, las dos últimas de
  `TestSeSiembranAlArrancar`. Corridas solas fallan, también con el código del PR #1145;
  en la corrida completa pasan.
- Sigue lo de las notas anteriores: las plantillas de pertinencia (P-47), L033 y L076,
  L030 y L032, L045, la pregunta P-202 y los nombres de entidad recortados.
- Sigue sin leerse `D:\USUARIO CARTERA\Documents\BATERIA IA 12-11-2026\corte_limite.txt`.

#### LO QUE SIGUE

1. Fusionar el PR de este cambio **cuando no haya una batería corriendo en el PC**.
2. En el PC, sesión normal, sin administrador (de 8 a 15 minutos; no gasta en IA de pago):
   `cd C:\motor-glosas\repo`, después `.\tools\autodeploy_motor_local.cmd YA` y después
   `.\tools\PROBAR_IA_LIMITE.cmd --casos L001-L011,L086-L089,L099 --vueltas 1 --corrida limite`
3. Subir el Excel que sale.
4. Con la respuesta a P-186, aplicar lo que diga.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_RE_NIEGA_DUPLICIDAD`: «NO SE CONFIGURA COMO / NO EXISTE UNA… DOBLE FACTURACIÓN,
    DUPLICIDAD, DOBLE COBRO»;
  - `_RE_NIEGA_LA_DIFERENCIA`: «LA CANTIDAD COBRADA / FACTURADA… CORRESPONDE A LA
    PRESTACIÓN / A LO PRESTADO / A LOS… REALIZADOS».
- `app/services/citation_verifier.py`:
  - `_atribuciones_sin_verbo` (nueva): la cláusula que sigue a la cita de un artículo
    cuando el hospital se apoya en él sin verbo. La usa `_verificar_atribuciones`;
  - `DOCTRINAS_CON_NOMBRE`: una fila más para la carga de la prueba dicha sin esa palabra
    («CORRESPONDE A… DEMOSTRAR», «LA CARGA DE PROBAR», «EL DEBER DE… DE DEMOSTRAR»).
- `app/services/few_shot_gold.py` (`_RE_AFIRMA_QUE_EL_DOCUMENTO_ESTA`): «CUENTA CON
  INFORME…» sin artículo, o con «UN», «SU»; y «FUE REALIZADO Y LA INTERPRETACIÓN / LECTURA
  FIRMADA».
- `app/services/palabras_mal_escritas.py`: «DISPOSA» en `_ERRATAS_VISTAS`, con dónde se
  vio.
- `app/services/multi_codigo.py`: `_corregir_palabras_de_la_seccion` (nueva), al final
  de `_generar_seccion_codigo`; `generar_secciones_adicionales` recibe `correcciones`.
- `app/services/glosa_service.py`: le pasa a las secciones la lista de «lo que el motor
  corrigió».
- `tools/probar_ia.py`: `_trae_la_formula`, que usan los chequeos «menciona» y
  «menciona_todo» cuando la lista del caso es la de la fórmula.
- `tests/test_services/test_la_tercera_corrida_de_la_bateria_al_limite.py` (nuevo, 98
  pruebas) y `tests/test_services/escritos_de_la_bateria_al_limite_3.py` (los 16 escritos).
- `docs/BATERIA_PRUEBA_IA_LIMITE.md`: la sección «La tercera corrida, con el segundo
  arreglo».
- `docs/DECISIONES_DEL_AUDITOR.md`: lo aplicado en MG-01, MG-02, P-132 y P-137, y el dato
  para P-186.
- No se agregó ninguna red. Los frenos no reescriben el escrito; el corrector de
  palabras es el mismo de siempre, ahora también en las secciones.
- No se tocó ningún `.cmd`.
