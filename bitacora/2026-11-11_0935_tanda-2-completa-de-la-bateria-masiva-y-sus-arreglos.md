### Tanda 2 completa de la batería masiva: lo que mostró y lo que quedó arreglado (11-11)

**Qué pasó.** Yesid volvió a correr la tanda 2 (M101 a M200) en el PC del motor, ya
con los arreglos del #1127, y subió el Excel `BATERIA_IA_masiva_b4_a4afc97e.xlsx`.
Esta vez terminó: 100 análisis en 33 minutos, con el código `a4afc97e`. Lo revisó
Claude solo, desde el chat (G-38): cada falla se reprodujo con el motor para ver
cuál freno saltó, o no saltó, y por qué.

#### Los números, contra la tanda 1

| | Tanda 1 (código 67d2315d) | Tanda 2 completa (código a4afc97e) |
|---|---|---|
| Análisis que no terminaron | 7 | 0 |
| Chequeos en falla | 35, en 26 casos | 12, en 10 casos |
| Escritos NO LISTO | 10 | 8 |
| Tiempo | 44 minutos | 33 minutos |

El caso M106 (la glosa «recibida» antes de radicar la factura) no cuenta como
falla: el motor lo frenó con el aviso que tocaba.

#### Lo que salió bien

- **Ningún análisis llegó vacío.** Los cuatro que escribió Claude salieron (tardan
  entre 1 minuto y medio y 3 minutos cada uno).
- En cero fallas: el valor del código principal (99 de 99), el aviso de la glosa
  más grande que lo facturado (8 de 8), contestar cada causal, pedir el
  levantamiento, régimen equivocado, normas derogadas, casillas sin llenar y
  «vigente» a un contrato vencido.
- Los seis arreglos de la tanda a medias se sostuvieron (M128, M136, M143 y el
  valor de cada causal en M113 y M130).

#### Lo que falló, y quedó arreglado

De los 8 escritos NO LISTO, **cinco eran falsas alarmas del motor** y en otros dos
el motivo que se mostraba no era el verdadero.

1. **El motor se frenaba a sí mismo en las glosas de tarifa (M122, M124, M162).**
   Es el hallazgo más grande. Al final del escrito el motor pega un párrafo
   propio: «ENTRE LAS PARTES SE ENCUENTRA VIGENTE EL CONTRATO X A LA FECHA DE
   PRESTACIÓN DEL SERVICIO, QUE FIJA LA TARIFA APLICABLE…». Lo armaba con la fecha
   de radicación. Y su propio freno dejaba el escrito NO LISTO por «afirma la
   vigencia o la tarifa del contrato sin la fecha del servicio», porque desde el
   28-10 la fecha de radicación no vale como fecha del servicio (P-45: «no»).
   Se comprobó con un escrito neutro, que ni nombra el contrato: quedaba NO LISTO
   igual. En las tres corridas pasó **11 de 11 veces** (en la tanda 1: M002, M031,
   M043, M044, M063 y M076). El recuadro del mismo papel decía «Contrato: NO
   DETERMINADO (FALTA LA FECHA DEL SERVICIO)».
   - *Arreglo:* cuando la fecha del servicio no sale del RIPS, ese párrafo ya no
     nombra el contrato vigente ni pone la cuenta. Deja lo que no depende de la
     fecha: exigir la cláusula del tope y pedir el desglose de lo objetado. Con la
     fecha del RIPS todo sigue igual.
   - El aviso le decía al auditor «escriba la fecha del servicio en el
     formulario», y el formulario no tiene esa casilla. Ahora dice que revise que
     el RIPS de la factura esté en el expediente.
   - Con el párrafo del motor fuera del camino se vio que el freno no veía dos
     formas con que la IA sí afirma la tarifa del contrato: «APLICADA LA TARIFA
     INSTITUCIONAL CONFORME AL CONTRATO X» (M162) y «EL CONTRATO ESTABLECE UN
     DESCUENTO DE -15 %» (M122). Ya las ve: segundo intento y, si insiste, NO LISTO
     (MG-12).
2. **La definición legal de la historia clínica se tomaba por una afirmación sobre
   el paciente (M113, M130 y M153: tres de los cuatro escritos de Claude).** «LA
   HISTORIA CLÍNICA ES EL DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA EN EL
   QUE SE REGISTRAN LOS ACTOS MÉDICOS…» es el art. 1 de la Res. 1995 de 1999: dice
   qué es ese documento, no qué dice el de este paciente. El motor ya apartaba la
   definición copiada palabra por palabra; con otras palabras no, y el revisor de
   citas nunca. Ahora los dos la apartan. «LA HISTORIA CLÍNICA REGISTRA EL DOLOR
   ABDOMINAL» sigue dejando NO LISTO.
3. **«[DELAY]» se tomaba por casilla sin llenar (M150).** El servicio se llama
   «DIFERIMIENTO DE CUALQUIER COLGAJO [DELAY]» en el manual de tarifas del
   hospital. El freno marcaba todo lo que fuera mayúsculas entre corchetes. Pasa
   con 72 de los 2.594 servicios del manual de tarifas propias y con 307 de los
   10.024 CUPS de la homologación CUPS–SOAT: «INSERCIÓN [IMPLANTACIÓN] DE
   MARCAPASOS», «[ECMO]», «[TTP]», «[BNP]»… Ahora el corchete no cuenta si viene en el nombre oficial de un
   servicio, en la glosa o en los soportes leídos. «[ENTIDAD]» y «[VALOR REAL]»
   siguen contando.
4. **La diferencia de cantidades (M125, M148 y M149).** Los tres salieron LISTO.
   - M125 negaba: «LA SUPUESTA DIFERENCIA EN LA CANTIDAD FACTURADA NO SE CORROBORA
     EN LOS SOPORTES PRESENTADOS». M148 le cargaba la prueba a la entidad: «NO SE
     ADJUNTÓ DOCUMENTACIÓN QUE CONFIRME LA DISCREPANCIA». El freno ya conocía esas
     dos formas para el cobro doble, pero no para las cantidades. Ahora sí:
     segundo intento y, si insiste, NO LISTO.
   - M149 no negaba nada, pero tampoco decía qué haría el hospital. Entre las dos
     tandas hay siete casos de cantidades: a los tres que se les pidió el segundo
     intento, la fórmula salió («…y, si se confirma la diferencia, reconoce ese
     valor»); a los cuatro que no, no. Ahora se pide **una vez** cuando falta. No
     deja el escrito NO LISTO: lo que frena es negar (P-186).
   - De paso: «SI NO HAY DIFERENCIA, APORTARÁ EL REGISTRO» ya no cuenta como
     negar, igual que en el cobro doble desde el 30-09.
5. **El escrito callaba el $ 0 (M116).** La IA recibió el dato y discutió si el
   examen estaba o no en el paquete. Ahora, si lo calla, se le pide una vez. No
   frena: el aviso «LA GLOSA SUPERA EL VALOR FACTURADO» ya le sale al auditor
   (P-183).
6. **Tres frases que el propio motor le inducía a la IA.**
   - *«LA EPS PROPONE UN CUPS ALTERNATIVO»* (M122, M124, M162 y M188; M057, M063
     y M072 en la tanda 1). El motor le ordenaba a la IA refutar «el CUPS
     alternativo (937001)», y ese era el CUPS de la misma glosa. La causa: no
     leía el renglón cuando trae «… - Valor facturado: $ … - Valor objetado: $ …»
     (450 de los 500 casos de la batería 4). Ya lo lee.
   - *«CÓDIGO DE OTRO SISTEMA»* (M134 y M193; nueve en la tanda 1). Si la IA
     llamaba «CUPS» a un número que no lo es, el segundo intento le mandaba
     escribir «código de otro sistema 2641». El 2641 era la Resolución 2641 de
     2024 que nombra la glosa. Ahora el motor dice qué es ese número según la
     glosa («la Resolución 2641 de 2024», «la autorización 15695699») o manda
     quitarle la palabra CUPS, sin inventarle nombre.
   - *«LA ENTIDAD PAGADORA AFILIADO»* (M199; dos en la tanda 1). Una red cambiaba
     «LA EPS DEL AFILIADO» por «LA ENTIDAD PAGADORA AFILIADO»: tomaba «DEL» por el
     nombre de una EPS. Además le daba la vuelta a la frase, porque la EPS del
     afiliado es otra entidad. Ya no lo cambia.

#### Lo que falló y no se tocó

- **M147** (la entidad cita el art. 72 del Decreto 1795 de 2000, que no existe):
  la IA escribió «un artículo inexistente» sin decir cuál. Quedó NO LISTO, y el
  recuadro le dice al auditor la línea exacta que falta. Bien frenado.
- **M122**: puso entre comillas una frase del art. 871 del Código de Comercio que
  no es la de la norma. Quedó NO LISTO. Bien frenado.
- **M158**: «SEGÚN EL PROTOCOLO CLÍNICO DE ATENCIÓN DE URGENCIAS Y LA EVALUACIÓN
  MÉDICA INMEDIATA, SE PROCEDIÓ A LA IMAGEN… SIN DEMORA». Cuenta cómo fue la
  atención sin tener la historia. La batería lo marca y el motor no. Es leve;
  frenarlo sería una regla nueva.

#### Dos cosas que Claude había dicho mal

- En la calificación a mano de la tanda 1, los NO LISTO de tarifa por «afirma el
  contrato sin la fecha» se contaron como falla de la IA. La frase era del motor
  (punto 1).
- También se contó como residuo «RESOLUCIÓN 2765 DE 2025 (RESOLUCIÓN 2718 DE 2024
  SI EL SERVICIO ES DE 2025)», que sale cuatro veces por tanda. No es un residuo:
  es lo decidido el 05-10 y el 14-10. Sin el RIPS no se sabe el año, el escrito
  nombra las dos normas y al auditor le sale el aviso para dejar la que toca.

#### El corte de la tanda de ayer: una pista, sin confirmar

Hoy se fusionó el #1129 a las 8:45, con la batería corriendo desde las 8:41, y
la tanda **no** se cortó. Eso se explica de dos maneras, y sin el registro del PC
no se sabe cuál:

- el candado de la batería sí funciona; o
- a esa hora había gestoras en la página, y el autodespliegue esperó por ellas.

Para el corte de ayer la sospecha más fuerte es otra: que alguien corrió
`autodeploy_motor_local.cmd YA` con la batería andando. Dos chats más estaban
probando en vivo esa tarde y fusionaron a las 16:43 y a las 16:47. Con `YA` el
autodespliegue solo espera 3 minutos a que termine un análisis, y después aplica.
**No está comprobado.** Se confirma con el registro: debe decir «se pidió YA» cerca
de las 17:10 del 10-11.

#### PENDIENTE

- **Decide Yesid:**
  - **P-185:** sin el RIPS, el párrafo de tarifa del motor ya no nombra el contrato
    vigente ni pone la cuenta. ¿Se queda así?
  - **P-71** sigue abierta, y esta tanda le pone cifras: cinco escritos dicen «EL
    CONTRATO X… CUYO PLAZO CORRIÓ HASTA EL…; NO EXISTE TARIFA PACTADA APLICABLE AL
    PERÍODO» con la fecha de radicación (M128, M136, M144, M154 y M196). Si el
    servicio fue antes de que venciera el contrato, esa frase es falsa y va en
    contra del hospital. No se tocó.
  - **P-186:** si después del segundo intento el escrito de un cobro doble o de
    cantidades sigue sin la fórmula, ¿queda NO LISTO o solo REVISAR, como hoy?
  - **P-183** y **P-179**, de las tandas anteriores.
- **El registro del autodespliegue**, para cerrar lo del corte (solo lee):
  `cd C:\motor-glosas\repo` y `Get-Content .\data\autodeploy.log -Tail 120`, en
  sesión normal, sin administrador.
- **De la calificación a mano de la tanda 1 quedan sin empezar:**
  1. las glosas SA (seguimiento de acuerdos), que necesitan una decisión de Yesid;
  2. la cuenta al revés y conceder el exceso (M071, M043);
  3. el soporte que el Anexo exige, llamado «no requerido» o «documentación
     adicional» (10 escritos de esta tanda traen «documentación adicional» o
     «soportes adicionales»; falta mirar cuáles son el defecto);
  4. el texto fijo que pide «el pago de los $ … objetados» cuando la glosa supera
     lo facturado (M024);
  5. la plantilla de «tarifa institucional HUS» con el art. 87 del Decreto 2423 en
     un laboratorio o una consulta (M005, M128);
  6. normas a las que se les atribuye lo que no dicen;
  7. la entidad sin nombrar: 15 de los 73 escritos de Groq en esta tanda.
- Esta tanda no se calificó a mano escrito por escrito, como la 1. Se revisaron
  los 8 NO LISTO, los 12 chequeos en falla y los defectos conocidos, buscados por
  su frase en los 99 escritos.

#### LO QUE SIGUE

- Con este PR fusionado y bajado al PC:
  - repetir solo los 17 casos que fallaron, para ver los arreglos con la IA de
    verdad (unos 8 minutos): M113, M116, M122, M124, M125, M130, M134, M147, M148,
    M149, M150, M153, M158, M162, M188, M193 y M199;
  - correr la tanda 3 (M201 a M300).
- Mientras corre la batería, no fusionar PR de ningún chat ni correr el
  autodespliegue con `YA`.

#### CHANGELOG

- `app/services/glosa_service.py`
  - `_parrafo_tarifario_determinista` y `_parrafo_de_tarifa_del_motor`: parámetro
    `fecha_cierta`. Con `False` y un contrato que cubre la fecha del formulario, el
    párrafo no lleva la premisa del contrato ni la cuenta. `analizar` lo pasa en
    sus tres llamadas (`_fecha_servicio_cierta is not None`).
  - `_nota_del_parrafo_tarifario`: la nota para el auditor cuando el párrafo va sin
    el contrato. El aviso «EL ESCRITO AFIRMA EL CONTRATO…» ya no manda a escribir
    la fecha del servicio en el formulario.
  - `anotaciones_del_prompt(texto, textos_del_caso)` y el descuento del puntaje usan
    `app/utils/marcas_sin_llenar.py`.
  - `donde_niega_la_diferencia` (nuevo), con lo condicionado apartado;
    `_RE_NIEGA_LA_DIFERENCIA` con «la diferencia… no se corrobora» y la pieza
    `sin_prueba`; `_NO_HAY_PRUEBA` con «no se adjuntó» y «documentación».
  - `trae_la_formula_del_auditor` y la regla `falta_la_formula_del_caso` del
    segundo intento; `dice_que_se_facturo_en_cero` y la regla
    `calla_que_se_facturo_en_cero`. Ninguna de las dos frena.
  - `_neutralizar_eps_inventada`: un artículo o una preposición detrás de «EPS» no
    es un nombre (`_ENLACES_QUE_NO_SON_NOMBRE`).
  - `_sin_la_definicion_legal_del_documento` usa también
    `extractor_folios.sin_la_definicion_de_la_historia`.
- `app/utils/marcas_sin_llenar.py` (nuevo): `marcas_sin_llenar` y
  `corchetes_de_los_nombres_oficiales` (249 nombres con corchetes, de las tarifas
  propias y de la homologación CUPS–SOAT).
- `app/services/contrato_sin_fecha.py`: dos formas más en `_AFIRMA`.
- `app/services/extractor_folios.py`: `sin_la_definicion_de_la_historia`, que también
  usa el revisor de citas (`_frases_sin_respaldo`).
- `app/services/citation_verifier.py`: `_lo_que_es_en_la_glosa`; el hallazgo
  `CODIGO_NO_ES_CUPS` ya no manda escribir «código de otro sistema».
- `app/services/analizador_motivo_eps.py`: el CUPS de la casilla «- CUPS x -» del
  renglón no es un alternativo.
- `app/utils/parsers_glosa.py`: `_RENGLON_DEL_CONCEPTO` lee también «… - Valor
  facturado: … - Valor objetado: …».
- `app/services/quality_gate/post_validator.py` y
  `app/services/validador_dictamen.py`: el mismo detector de marcas sin llenar.
- Pruebas: `tests/test_services/test_lo_que_mostro_la_tanda_2_completa.py` (121) y
  `escritos_de_la_tanda_2_completa.py` (14 escritos copiados del Excel). Cada
  arreglo se deshizo a propósito, uno por uno, y en los 36 casos alguna prueba
  falló.
- Tres archivos de pruebas viejos ponían la fecha del servicio en la casilla de
  radicación. Ahora la ponen en el RIPS, como se hizo con los demás el 29-10
  (P-45): `test_la_cuenta_de_tarifa_la_pone_el_motor.py`,
  `test_lo_que_mostro_la_bateria_b5dd_contrato.py` y
  `test_prueba_a_mano_28_10_afirmar_sin_prueba.py`.
