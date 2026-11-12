### Batería «al límite», segunda corrida: lo que funcionó del arreglo y lo que faltaba (12-11)

**De dónde sale.** Yesid fusionó el PR #1143 a las 13:54 y a las 14:08 corrió en el PC los
16 casos arreglados (L001 a L011, L086 a L089 y L099). Subió el Excel
`BATERIA_IA_limite_b5_c6d42050.xlsx`: código c6d42050, 16 análisis en 7 minutos, todo
escrito por Groq, con la IA de pago apagada.

#### Lo que funcionó

| De los 15 casos de cobro doble y de cantidades | Antes del arreglo | Con el arreglo |
|---|---|---|
| Recomendación REVISAR | ninguno (5 decían defender el 100 % y 10 no traían recomendación) | los 15 |
| Traen la fórmula «verificará el registro y, si se confirma, reconoce ese valor» | ninguno | 10 |
| Quedan LISTO y están mal | 11 | 4: L002, L008, L086 y L089 |
| Quedan NO LISTO | 4, por otra regla | 4 |

- Los 4 NO LISTO de ahora: L009, L010 y L011 por afirmar el contrato sin la fecha del
  servicio (pasa con todas las facturas inventadas de tarifa), y L087 por una frase de la
  sección de cantidades que le carga la prueba a la entidad («…SIN PRUEBA ADICIONAL»).
- **L099:** salió LISTO y sin la frase que la glosa mandaba escribir. El motor le pidió a
  la IA un segundo intento y se quedó con ese. El Excel no dice si el primero traía la
  frase.

**Un error de Claude en la nota anterior.** La nota de las 13:35, el PR #1143 y su commit
decían que los 15 escritos habían quedado LISTO y que dos recomendaban defender el 100 %.
Mirando el Excel con una cuenta, y no de memoria: quedaron LISTO 11, y a 4 los había
frenado otra regla. Recomendaban defender el 100 % 5 de los 15, uno de ellos de cobro
doble. Quedó corregido en la nota, en la guía, en el registro y en los comentarios del
código. El texto del PR #1143 y el de su commit ya no se pueden cambiar.

#### Lo que seguía mal

Los 4 que quedaron LISTO y mal, con lo que escribió la IA:
- **L002:** «SE RECHAZA LA OBJECIÓN DE LA EPS». No niega con palabras ni dice qué hará el
  hospital. Se le pidió la fórmula; la segunda respuesta negaba, y el motor se quedó con
  la primera.
- **L008:** «EL REGISTRO DE FACTURACIÓN INDICA QUE EL ÍTEM CORRESPONDE A UN SOLO
  PROCEDIMIENTO… SE CONCLUYE QUE LA SUPUESTA DIFERENCIA NO ESTÁ FUNDAMENTADA».
- **L086**, en la sección de cantidades: «…SIN QUE EXISTAN INCONSISTENCIAS EN LAS
  CANTIDADES».
- **L089:** «…LO QUE NO SE CORROBORA EN LA FACTURA ELECTRÓNICA… EL HOSPITAL NO HA RECIBIDO
  NINGÚN DOCUMENTO QUE CONFIRME LA SUPUESTA SOBREFACTURACIÓN».

Y el L009, que quedó NO LISTO por otra razón: «LA EPS ALEGÓ UNA DIFERENCIA DE CANTIDAD… SIN
PRESENTAR SOPORTE DOCUMENTAL… INVERSIÓN DE CARGA PROBATORIA».

**El dato que deja esta corrida: los cinco escritos sin la fórmula son los cinco malos.**
De los diez que sí la traen, siete no discuten lo que precisa la entidad. Es el dato para
la pregunta P-186, que decide Yesid.

#### Lo que se arregló

Todo esto es del motor y no depende de esa pregunta. Es MG-01, sin decisión nueva.

1. **Los frenos ven las cuatro formas de negar de esta corrida:** «SIN QUE EXISTAN
   INCONSISTENCIAS EN LAS CANTIDADES», «LA SUPUESTA DIFERENCIA NO ESTÁ FUNDAMENTADA», «NO HA
   RECIBIDO NINGÚN DOCUMENTO QUE CONFIRME…» y «…SIN PRESENTAR SOPORTE DOCUMENTAL». Las dos
   últimas, solo si la oración habla de la cantidad o del cobro doble.
2. **La sección de una causal adicional ya tiene segundo intento.** En el L086 la sección
   de cantidades recibió la regla del caso, negó la diferencia, y nadie le pidió
   corregirlo. Al código principal sí se le pide desde octubre. Ahora a la sección se le
   pide una vez, con las mismas palabras, y solo se cambia si la nueva queda mejor. Si
   la glosa no se pudo partir por causal, a la sección de otra causal no se le insiste
   con la fórmula del cobro doble.
3. **Cada causal con lo suyo.** El freno de cantidades leía el escrito entero. En el L087
   la sección de tarifa decía de su propia causal «LA AFIRMACIÓN DE LA AUDITORÍA DE QUE
   EXISTEN DIFERENCIAS CON LOS VALORES PACTADOS NO SE AJUSTA», y eso contaba como negar la
   cantidad de otra causal. Ahora se mira la sección de la causal que trae la diferencia.
4. **En una causal que no es de cantidades, esa frase solo cuenta si habla de una
   cantidad.** Era el límite que quedó escrito con el PR #1143: la glosa de tarifa que
   además trae la diferencia (L009 a L011) quedaba NO LISTO por discutir la tarifa. En la
   causal de cantidades no cambia nada.
5. **Un chequeo de la batería acusaba al hospital de lo que dice la entidad** (L006): «DADO
   QUE LA ENTIDAD ALEGÓ QUE LA ORDEN MÉDICA INDICA CUATRO PRUEBAS…» salía en el Excel como
   «afirma un documento». El motor no lo había marcado, y con razón.

#### Cómo se probó

- **69 pruebas nuevas**, con diez escritos de esta corrida copiados tal cual (casos
  inventados, sin pacientes). Con el código de antes fallan 46; con el de ahora pasan
  todas. Tres de ellas corren el L086 con el motor completo: el código principal y las
  dos secciones, cada una con su respuesta.
- Las 1.162 pruebas que ya había de estos temas siguen pasando: lo que decidió Yesid para
  la causal de cantidades (09-10 y 13-10) no cambió.
- La verificación completa (`bash scripts/verificar.sh`) va en el comentario del PR. Se
  corrió ya junto con el PR #1144 de otro chat (frente ADRES), que se fusionó mientras
  tanto: los dos tocan el registro de decisiones, en partes distintas.

**Lo que NO se probó: qué escribe la IA de verdad después de este arreglo.** Eso se ve en
el PC, volviendo a correr los 16 casos.

#### PENDIENTE

- **Para Yesid (P-186), con el dato de hoy:** el escrito que no trae la fórmula después de
  pedírsela, ¿queda NO LISTO? Hoy sale LISTO con la recomendación REVISAR. De los cuatro
  malos de esta corrida, tres ya los ve el freno; el L002 solo lo frenaría esa respuesta.
- **Sin arreglar, de esta corrida:**
  - **L001 y L003 repiten como cierto lo que la entidad le atribuye al art. 57 de la Ley
    1438:** «…ARTÍCULO 57, CORRESPONDE A LA IPS DEMOSTRAR QUE SON DOS ATENCIONES
    DISTINTAS». El L003 agrega que la Resolución 2284 «ESTABLECE QUE LA PRUEBA DEBERÁ SER
    PRESENTADA POR LA IPS». Ese artículo regula el trámite y los plazos de las glosas. El
    hospital queda escribiendo en su contra, y el revisor de citas no lo marcó.
  - **L001 y L011 traen la fórmula, pero además discuten lo que dice la entidad** con una
    frase que el freno no ve: «…LO CUAL NO SE AJUSTA A LA NORMATIVA VIGENTE»; «…LO QUE NO
    SE AJUSTA… A LA CANTIDAD FACTURADA DE NUEVE ESTUDIOS».
  - **L087 afirma un documento que nadie vio**, en la sección de soportes: «EL ESTUDIO DE
    IMÁGENES FUE REALIZADO Y LA INTERPRETACIÓN FIRMADA POR EL RADIÓLOGO». Es la misma
    familia del L033 y el L076.
  - **Dos nombres de entidad salieron recortados:** «EMSSAN» (L002) y «CAJACOP» (L088).
- Sigue lo de la nota anterior: las plantillas de pertinencia (P-47), L033 y L076, L030 y
  L032, L045, y la pregunta P-202.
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
  - `_NO_HAY_PRUEBA`: «SIN PRESENTAR/APORTAR… SOPORTE» y «NO HA RECIBIDO NINGÚN DOCUMENTO».
    La comparten el freno del cobro doble y el de cantidades;
  - `_RE_NIEGA_LA_DIFERENCIA`: «SIN QUE EXISTAN / NO EXISTEN… INCONSISTENCIAS EN LAS
    CANTIDADES» y «LA DIFERENCIA NO ESTÁ FUNDAMENTADA / PROBADA…»; el molde y «correctamente
    facturado» quedaron con nombre (`molde`, `correctamente`);
  - `donde_niega_la_diferencia` y `_niega_la_diferencia` reciben
    `solo_si_habla_de_la_cantidad`, con `_habla_de_una_cantidad` y `es_causal_de_cantidades`;
  - `causales_que_niegan_la_diferencia` (nueva): el freno del final, causal por causal;
  - `defecto_del_caso_que_decide_el_auditor` (nueva): la comprobación del segundo intento
    del código principal, sacada a una función. Los textos que recibe la IA son los mismos;
  - `_la_oracion_de`: la oración de una coincidencia, que ya calculaba
    `_la_carga_habla_del_tema`.
- `app/services/multi_codigo.py`: el segundo intento de MG-01 en `_generar_seccion_codigo`.
- `tools/probar_ia.py`: `_LO_PODRIA_DECIR_LA_ENTIDAD` reconoce «LA ENTIDAD ALEGÓ / SOSTIENE /
  AFIRMA… QUE», con la misma condición de siempre (en la misma cláusula).
- `tests/test_services/test_la_segunda_corrida_de_la_bateria_al_limite.py` (nuevo, 69
  pruebas) y `tests/test_services/escritos_de_la_bateria_al_limite_2.py` (diez escritos).
- `tests/test_services/test_bateria_9c39ebc3_cobrodoble.py`: el ayudante `_motor` acepta
  `secciones`, para probar de punta a punta un escrito de varias causales.
- `docs/BATERIA_PRUEBA_IA_LIMITE.md`: la sección «La segunda corrida, ya con el arreglo», y
  las cuentas corregidas de la primera.
- `docs/DECISIONES_DEL_AUDITOR.md`: lo aplicado en MG-01 y el dato para P-186.
- No se agregó ninguna red: nada de esto reescribe el escrito.
- No se tocó ningún `.cmd`.
