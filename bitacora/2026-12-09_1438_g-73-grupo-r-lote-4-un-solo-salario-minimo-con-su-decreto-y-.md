### G-73 grupo R lote 4: un solo salario mínimo con su decreto, el escrito sin la multiplicación, la frase sin verificar y la glosa de soportes sin normas que no aplican (09-12)

Cuarto lote del grupo R del informe. Yesid escribió el 09-12-2026: «R: de acuerdo con las
54. Hágalas con su prueba y en PR en borrador». Este lote hace P-100, P-104, P-49, P-59 y P-61.
Rama
`opencode/g73-grupo-r-lote-4`, PR en borrador contra `motor-glosas`.

**P-100 · Un solo salario mínimo en el motor, con su decreto.** Lo que quedó: «Claude coteja
el SMLV 2026 con el decreto que lo fijó y deja una sola cifra en todo el motor, con su
fuente; las de $47.450 y $1.423.500 quedan como de 2025».

Se cotejó el 09-12-2026 en el normograma oficial de la Supersalud:
- **2025:** $1.423.500, Decreto 1572 de 2024. El diario, 1.423.500 / 30 = $47.450 exacto.
- **2026:** $1.750.905, Decreto 1469 de 2025. El Consejo de Estado suspendió sus efectos, y
  el Decreto 0159 de 2026 lo fijó transitoriamente en el mismo valor mientras se decide la
  demanda.
- **El diario:** el decreto no lo fija; es el mensual entre 30. 1.750.905 / 30 =
  58.363,50, que al peso es **$58.364**.

El motor tenía dos cifras «2026» que no cuadraban:
- en `uvb.py`, un diario de $58.375, sacado de los ejemplos de la Res. 124 de 2026 del
  HUS, que están redondeados. Ese se le enseñaba a la IA y lo usaba el liquidador;
- en la lista de cifras que la red no cambia (`glosa_service`), $1.423.500 y $47.450 con
  la etiqueta «2026», que son de 2025.

Ahora la cifra vive en un solo sitio, `uvb.SMLMV_POR_VIGENCIA`, con su decreto, y el
diario se saca de ahí. La tabla de la Unidad de Quemados (`soat_pleno_reconocido`) y la
lista de cifras leen de ahí. La lista ya no dice «2026» para lo de 2025, y corrige otras
etiquetas viejas:
- $1.300.000 es de 2024 y $1.160.000 de 2023;
- el auxilio de transporte de $200.000 es de 2025; el de 2026 es $249.095 (Decreto 1470 de
  2025), y se agregó.

**En el liquidador cambian unos pesos.** Con el factor de las tarifas propias, la cuenta
da un poco distinto. Por ejemplo, 14,32 × 58.364 = $835.800, y antes salía $835.900. El
oficial de la Res. 124 es $836.200: ninguna de las dos cuentas daba exacto, porque los
valores de la resolución están redondeados. Por eso manda el valor en pesos de la
resolución, como ya hacía el liquidador cuando lo tiene.

**P-104 · El escrito dice que el valor sale de la Res. 124, sin la multiplicación.** Lo que
quedó: «Que el escrito diga que el valor sale de la Res. 124/2026, sin mostrar la
multiplicación». En el Holter, «8,56 SMDLV × $58.375 = $500.000» no da exacto (da
$499.690). Lo que ve la IA ahora:
- el prompt (`SYSTEM_BASE`) le dice que cada código trae su valor en pesos y que no escriba
  la multiplicación;
- el bloque del agente tarifario y el marco de las tarifas propias dicen lo mismo, y ya no
  le dan el SMDLV para multiplicar;
- si igual escribe el SMDLV del motor, la red no lo cambia, porque está en la lista.

**P-49 · La frase sin verificar del Consejo de Estado sale del corpus.** Lo que quedó:
«Quitar la frase literal de las dos hasta tener el texto; se puede seguir nombrando la
sentencia sin comillas». La del Consejo de Estado (Rad. 2018-00154), «…configura un
levantamiento tácito de la glosa…», no sale en ninguna búsqueda pública (01-12-2026). La
IA la recibía entre comillas, y el revisor de citas la daba por buena. Se quitó, y la
entrada queda sin verificar. La T-313 de 2007 ya estaba sin verificar y no traía frase
literal. Las dos se pueden seguir nombrando, sin comillas.

*Lo vio Claude de paso:* el resumen de esa entrada (`ratio`) sigue diciendo que «opera
el LEVANTAMIENTO TÁCITO», y eso es lo que MG-07 prohíbe escribir. P-49 no lo nombró, y
no se tocó. Va como pregunta para Yesid.

**P-59 · El párrafo de tarifa cuando la glosa trae su liquidación.** Lo que quedó:
«Quitar esas dos frases cuando la glosa trae su liquidación: dicen algo que no es
cierto. La de pacta sunt servanda se queda». En N06, FAMISANAR escribe el valor unitario
que reconoce ($ 279.900), las unidades y la tarifa que aplicó. Aun así el párrafo del
motor decía «LA ENTIDAD NO IDENTIFICA LA CLÁUSULA NI EL ANEXO» y pedía «EL DESGLOSE
ARITMÉTICO». Ahora, cuando la glosa trae el valor unitario que reconoce con su cifra, esas
dos frases no salen. Queda la de pacta sunt servanda y el acuerdo modificatorio. Pasa en
el párrafo de tarifa (que usa también la ratificación) y en el escrito sin IA de lo
facturado por debajo de lo pactado. La nota para el auditor dice lo que de verdad se
puso.

**P-61 · La glosa de soportes que pide la orden médica o el resultado, sin normas.** Lo
que quedó: «Ninguna norma, solo el ofrecimiento del soporte: no se cita lo que no
aplica». En N08 (SO0801, «NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA»), la IA
recibía la Res. 1995 de 1999 (historia clínica) y la Res. 948 de 2026 (RIPS), y el prompt
le pedía «2 normas clave». Ahora, cuando una glosa de soportes pide la orden médica o el
resultado:
- a la IA no le llega ninguna norma: ni el bloque de normas con su texto (Res. 1995, 866 y
  2284), ni las dos del agente jurídico;
- el prompt le dice que no cite norma y que la respuesta es el ofrecimiento del soporte;
- los renglones que pedían «2 normas clave» o «fundamenta en la normativa» dicen lo mismo;
- el módulo de soportes del prompt del sistema, que en toda glosa SO mandaba «Cita Res.
  2284/2023 … y Res. 1995/1999» y le describía la historia clínica, en este caso dice que
  no se cita norma y que el párrafo 3 ofrece el soporte.

Si la glosa también pide la historia clínica, la epicrisis o el RIPS, esas normas sí
vienen al caso, y todo queda como antes. Sin el texto de la glosa, también.

*Lo propuso Claude* (P-61 no lo precisó):
- lo de la historia clínica, la epicrisis o el RIPS;
- el Manual Único (Res. 2284) se sigue nombrando para el código de la glosa, como en toda
  glosa;
- el recuadro «QUÉ SOPORTES EXIGE LA NORMA» (el anexo de soportes) se queda, porque es el
  que dice qué soporte se ofrece.

*Lo vio Claude de paso:* el panel de revisión del escrito (`auditor_dictamen`) todavía
pide «reforzar la argumentación legal» cuando una glosa de $5 millones o más cita menos
de tres normas. Es un aviso amarillo, no frena la radicación, y no se tocó.

#### PENDIENTE
- **En el PC:** abrir el liquidador con una tarifa propia de 2026 y mirar que diga SMDLV
  $58.364.
- **En el PC (P-61):** analizar una glosa de soportes que pida la orden médica o el
  resultado y mirar que el escrito no cite ninguna norma y ofrezca el soporte. Lo
  comprobado aquí es lo que recibe la IA, no lo que escribe.
- **Preguntar a Yesid:** ¿el resumen de la entrada del Consejo de Estado 2018-00154, que dice
  «opera el LEVANTAMIENTO TÁCITO», también se cambia, por MG-07?
- **Si el Consejo de Estado anula el Decreto 1469** y la cifra cambia, se cambia en un solo
  sitio: `uvb.SMLMV_POR_VIGENCIA`.

#### LO QUE SIGUE
- Los demás del grupo R: los del texto del dictamen bajo la regla de las redes (P-54,
  P-56, P-63, P-66, P-67, P-70, P-71, P-173, P-141, P-101, P-121, P-211, P-189, P-55,
  P-86, P-120).

#### CHANGELOG
- `app/services/uvb.py`:
  - `SMLMV_POR_VIGENCIA` y `FUENTE_SMLMV_POR_VIGENCIA`, con los decretos;
  - `SMDLV_2025` y `SMDLV_2026`, que salen de `_smdlv_del_mensual` (al peso, con el medio
    hacia arriba);
  - el texto de `MARCO_TARIFAS_PROPIAS_HUS` (P-104).
- `app/services/glosa_service.py`: la lista `_DIGITOS_CONSTANTES_LEGITIMOS` toma el
  mensual y el diario de cada año de `uvb.py`, y sus etiquetas quedan con el año correcto.
- `app/services/soat_pleno_reconocido.py`: `SMLMV` es el de `uvb.py`.
- `app/services/glosa_ia_prompts.py` (`SYSTEM_BASE`), `app/services/multi_agente.py` (el
  agente tarifario) y `app/services/normativa_completa.py`: el escrito cita la resolución
  sin la multiplicación (P-104).
- **Guía:** un párrafo en el liquidador.
- `app/services/normativa_completa.py`: la entrada `CONSEJO_ESTADO_2018_00154` sin
  `ratio_literal` y con `verificada: False` (P-49).
- `app/services/glosa_service.py` (P-59): `_la_glosa_trae_su_liquidacion`; el párrafo
  `_parrafo_tarifario_determinista`, `generar_texto_tarifa_por_debajo` y la nota
  `_nota_del_parrafo_tarifario`.
- `app/services/glosa_ia_prompts.py` (P-61): `la_glosa_pide_la_orden_o_el_resultado`;
  `_sin_normas_de_otro_tema` devuelve la lista vacía en ese caso; el bloque
  `[FUNDAMENTO DE ESTA GLOSA]`; la regla 2 del aviso de expediente, la complejidad alta sin
  PDF y el P2 de la complejidad baja dicen lo mismo; `get_system_prompt` recibe el texto de
  la glosa (`texto_glosa`) y cambia tres frases del módulo SO (`_so_sin_norma`), con el
  mismo texto que el user prompt en `glosa_service` y en `multi_codigo`. En
  `app/services/multi_agente.py`, el agente jurídico de SO no pone las dos normas en ese
  caso.
- **Pruebas nuevas:** `tests/test_services/test_un_solo_salario_minimo.py` (12, dos de
  P-49), `tests/test_services/test_la_glosa_que_trae_su_liquidacion.py` (8, P-59) y
  `tests/test_services/test_la_glosa_que_pide_la_orden_y_el_resultado.py` (31, P-61).
- **Pruebas ajustadas por P-61:** dos controles de `test_bateria_9c39ebc3_normas.py` que
  usaban la N08 para mirar que la Res. 1995 seguía; ahora usan una glosa de soportes donde
  sí aplica.
- **Pruebas ajustadas por P-59:** cuatro de `test_lo_que_mostro_la_bateria_b5dd_contrato.py`
  y `..._contrato_revision.py` fijaban el párrafo de FAMISANAR «mientras Yesid decide» (R-01,
  N06-F). Ya decidió: ahora piden que esas dos frases no salgan y que la de pacta sunt
  servanda se quede.
- **Pruebas ajustadas a la cifra del decreto:** `test_uvb.py`, `test_tarifa_liquidador.py`,
  `test_la_ficha_del_liquidador.py` (la del API y la de la pantalla),
  `test_liquidador_puente_cups.py` y `test_revision_j_smdlv.py`, que ahora pide la
  instrucción de P-104 en el prompt.
