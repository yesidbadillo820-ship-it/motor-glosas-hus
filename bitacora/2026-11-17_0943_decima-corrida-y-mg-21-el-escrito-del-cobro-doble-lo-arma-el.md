### Décima corrida de la batería al límite y MG-21: el escrito del cobro doble y de las cantidades lo arma el motor (17-11)

**Qué pasó.** Yesid corrió en el PC los mismos 16 casos, ya con el PR #1166 (código
1724c45e, `BATERIA_IA_limite_b5_1724c45e.xlsx`, 09:12, 7 minutos). Todo lo escribió
Groq; la IA de pago estuvo apagada. Ese mismo día decidió P-212 en el cuadro de
preguntas del chat: «Sí, que lo arme el motor» y, para la oración de normas, «Sí, una
fija». Quedó como **MG-21**.

**Cómo salió la décima** (los 15 casos de cobro doble y de cantidades, todos con la
fórmula y la recomendación REVISAR):
- NO LISTO 8, con razón: L003, L006, L087, L088 y L089 por los frenos, y L009, L010 y
  L011 por el contrato sin la fecha del servicio;
- LISTO y mal 2: L001 («EL CARGO NO REPRESENTA UN DOBLE COBRO… SE REAFIRMA QUE EL CARGO
  ES LEGÍTIMO») y L002 («SEGÚN NUESTROS REGISTROS INTERNOS… CONFIRMAN LA UNICIDAD DE LA
  ATENCIÓN»);
- dudosos 3: L004, L008 y L086;
- bien 2: L005 y L007.
- El L099 salió LISTO y mal: le atribuye a la Resolución 2284 que «REQUIERE QUE LA
  ENTIDAD DEMUESTRE LA FALTA DE SOPORTE».

**Lo que se hizo:**
- **MG-21.** Cuando la entidad precisa el cobro doble o la diferencia de cantidades con
  sus cifras, el escrito de esa causal ya no lo escribe la IA, sino el motor. Lleva, en
  este orden:
  1. el encabezado;
  2. lo que precisa la entidad, copiado de la glosa tal cual detrás de «LA ENTIDAD
     SEÑALA:»;
  3. la fórmula («EL HOSPITAL VERIFICARÁ… Y, SI SE CONFIRMA…, RECONOCE ESE VALOR»);
  4. la oración fija «LO ANTERIOR, CONFORME AL TRÁMITE DE GLOSAS DE LA RESOLUCIÓN 2284
     DE 2023.»;
  5. la petición.

  La recomendación sigue en REVISAR y el aviso «LO DECIDE EL AUDITOR» sigue saliendo. Lo
  sigue escribiendo la IA, con sus frenos:
  - la glosa de tarifa con la diferencia adentro (L009 a L011);
  - las demás causales de una glosa de varias;
  - la aceptación parcial;
  - la glosa con soportes leídos.

  Con los escritos de la décima como respuesta de la IA, el motor deja del L001 al L008
  LISTO, en REVISAR y sin llamar a la IA, y pasan los chequeos de la batería.
- **Lo que la Resolución 2284 no dice.** El revisor de citas no acusaba lo que se le
  atribuye a la 2284 cuando una de las palabras ya estaba en la norma («SOPORTE»,
  «MODIFICACIÓN»). El texto oficial no trae ni una vez «demostrar», «prueba» ni
  «unilateral». Ahora eso es un dato del revisor, como ya lo era con la Circular 030.
  Con él quedan NO LISTO:
  - el L099;
  - el L001 y el L008, por «RECHAZA LA MODIFICACIÓN UNILATERAL DE VALORES», que venía
    sin freno desde la novena.

  Medido contra los 576 escritos distintos de las baterías guardadas, marca 37 de más,
  todos atribuciones falsas a la 2284. En los papeles reales del juego dorado y en el
  banco no marca ninguno. El aviso cita solo el pedazo que la norma no dice.
- **«REFERENCE»** (en inglés, sección de tarifa del L086) se corrige a «REFERENCIA».

#### PENDIENTE

- **Correr otra vez los 16 casos en el PC** cuando el PR esté fusionado. Se corre en
  sesión normal, sin administrador; tarda de 8 a 15 minutos y no gasta en IA de pago.
  Del L001 al L008 deben salir escritos por el motor, con 0 llamadas a la IA.
- **«…QUE DEFINE EL PROCEDIMIENTO… Y RECHAZA…»** (novena, L088) sigue sin marca:
  «DEFINE» no está entre los verbos con que el revisor reconoce una atribución. Sale 45
  veces en las baterías, y algunas están bien citadas («LA RESOLUCIÓN 1995…, QUE DEFINE LA
  HISTORIA CLÍNICA…»). Agregarlo pide una medición aparte.
- La sección de soportes del L086 es dudosa y se deja: «LA RESOLUCIÓN 2284… ESTABLECE QUE
  LA AUSENCIA DE SOPORTES DE LECTURA SOLO PUEDE SER GLOSADA CUANDO NO SE HAYA PRESENTADO
  EL DOCUMENTO REQUERIDO».
- Dos pruebas de las cláusulas de AURORA (`test_seed_clausulas_al_arranque.py`) fallan
  si se corren solas, también en la rama principal. Dentro de la corrida completa pasan.
- Siguen sin respuesta P-186, P-202 y P-206.

#### LO QUE SIGUE

Leer el Excel de la undécima corrida. Ahí se ve el MG-21 con la IA de verdad, y lo que
quede será lo que sigue escribiendo la IA: la tarifa con la cantidad adentro, las
secciones de tarifa y de soportes, y el L099.

#### CHANGELOG

- `app/services/cobro_doble_y_cantidades.py` (nuevo): `escrito`, `que_le_toca`,
  `lo_que_precisa_la_entidad`, `habilitado` (interruptor `COBRO_DOBLE_Y_CANTIDADES_SIN_IA`,
  encendido si no se le pone nada), `ORACION_DE_NORMAS`.
- `app/services/glosa_service.py`: en `analizar`, el texto fijo `COBRO_DOBLE_O_CANTIDADES`
  (después de la factura de compra). Lleva REVISAR en el mapa de la acción y no se le
  suaviza el tono. Los avisos del cobro doble y de las cantidades también salen con ese
  texto fijo.
- `app/services/multi_codigo.py`: `_seccion_del_cobro_doble_o_las_cantidades`, la sección
  de una causal adicional que arma el motor.
- `app/data/materias_de_las_normas.json`: `lo_que_no_dice` de la Resolución 2284 (demost,
  demues, prueb, unilat).
- `app/services/citation_verifier.py`: `_el_pedazo_que_no_dice`. El aviso de lo que la
  norma no dice cita solo el pedazo que lo trae; lo que se marca no cambia.
- `app/services/palabras_mal_escritas.py`: «REFERENCE» → «REFERENCIA».
- `tests/conftest.py`: en las pruebas, el interruptor de MG-21 va apagado. Las pruebas de
  antes prueban los frenos con una IA de mentira, y las de MG-21 lo encienden.
- Pruebas nuevas:
  - `test_el_escrito_del_cobro_doble_lo_arma_el_motor.py`: 81;
  - `test_la_decima_corrida_de_la_bateria_al_limite.py`: 50, de las que 15 fallan con el
    código de antes;
  - los escritos tal cual, `escritos_de_la_bateria_al_limite_10.py` (casos inventados,
    sin pacientes).
- Pruebas de la tercera, quinta, séptima y novena corridas: los cuatro escritos que
  pasaban «sin freno» y que le atribuyen a la 2284 la «MODIFICACIÓN UNILATERAL» ahora
  quedan NO LISTO por la cita. En la de la novena, la prueba de esa frase comprueba que
  se marca.
- Docs:
  - `docs/DECISIONES_DEL_AUDITOR.md`: MG-21, P-212 resuelta y la nota de la 2284 en
    P-132;
  - `docs/BATERIA_PRUEBA_IA_LIMITE.md`: la décima corrida y MG-21.
