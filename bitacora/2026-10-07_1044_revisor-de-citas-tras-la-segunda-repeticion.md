### La segunda repetición de las glosas grabadas y el revisor de citas (07-10)

Yesid volvió a repetir en el PC, sin IA, las 205 glosas grabadas desde el
01-10, ya con el #909 y el #912 (código `7ad5999f`). Resultado: 37 iguales,
10 cambiaron sin bloqueos nuevos, 157 «peores» y 1 que no se pudo repetir.

**Lo que se comprobó contra la primera repetición:**
- El arreglo de la comilla del acuerdo de voluntades (glosa #226) quedó bien:
  el hallazgo de la cláusula inventada ya no se pierde.
- Los 146 bloqueos de «falta la fecha del servicio» siguen, y es lo
  esperado: la repetición usa lo que se grabó, y esas glosas se grabaron sin
  fecha. El arreglo del #912 vale para las glosas que se importen de aquí en
  adelante.
- Lo nuevo son **59 citas marcadas como falsas**. Antes la red que el #912
  retiró (decisión de Yesid: «que quede NO LISTO») les quitaba las comillas y
  las dejaba como paráfrasis; ahora se quedan como están y el escrito sale NO
  LISTO.

**Las 59, leídas una por una:**
- **Unas 45 son inventadas de verdad.** Por ejemplo, «EL VALOR DE LA TARIFA SE
  DETERMINA CON BASE EN EL SALARIO MÍNIMO LEGAL VIGENTE» o «LA TARIFA
  APLICABLE SERÁ LA CONTENIDA EN EL MANUAL TARIFARIO SOAT VIGENTE». Que
  queden NO LISTO es lo decidido.
- **Dos eran verdaderas y salían como falsas** (#275 y #285, PROTEGER EPS):
  el art. 168 de la Ley 100 recortado con puntos suspensivos, «LA ATENCIÓN
  INICIAL DE URGENCIAS DEBE SER PRESTADA… SU PRESTACIÓN NO REQUIERE CONTRATO
  NI ORDEN PREVIA». El revisor juntaba los dos trozos, que en la ley no van
  seguidos, y no los encontraba. **Arreglado:** cada trozo se busca por su
  lado.
- **Otras son casi literales**, y están bien marcadas, porque una cita entre
  comillas se copia igual:
  - #157: el art. 87 del Decreto 2423 con «UNA» donde la norma dice «ALGUNA»;
  - #173: la cláusula segunda del contrato del Dispensario sin la palabra
    «LEGALES».
  Lo malo era el aviso: decía «puede ser una cita inventada» y el auditor
  tenía que ir a la norma a buscar qué cambiaba. **Arreglado:** ahora el aviso
  lo dice. Por ejemplo: «La cita copia el art. 87 del DECRETO 2423 DE 1996,
  pero no al pie de la letra: después de "…CUANDO", el escrito dice "UNA"
  donde la norma dice "ALGUNA"». Cuando la cita copia un texto largo y le
  inventa el final, el aviso dice hasta dónde coincide y cómo sigue el texto
  real. Cuando solo coincide una frase de cajón («EL SISTEMA GENERAL DE
  SEGURIDAD SOCIAL EN SALUD…»), no inventa de dónde salió: sigue diciendo que
  puede ser inventada.
- **Sin poder confirmar desde aquí** (no tengo el texto del contrato que está
  en la base del PC): la cláusula quinta del Dispensario (#256 a #258), la
  cláusula cuarta de COMPENSAR (#139) y la cláusula primera del contrato PPL
  (#237, «PRESTACIÓN DE SERVICIOS DE SALUD EXTRAMURAL…», que ya se había
  señalado el 06-10). La próxima repetición lo va a decir sola: ahora debajo
  de cada hallazgo nuevo sale su porqué.

**Dos cosas más que se arreglaron con lo mismo:**
- **El revisor buscaba las cláusulas con el nombre exacto de la entidad, y el
  prompt con el nombre parecido.** Si la glosa dice «COMPENSAR» y la cláusula
  está guardada como «COMPENSAR EPS», la IA la recibía, la citaba al pie de la
  letra y el revisor no la veía: NO LISTO por una cita verdadera. Ahora los dos
  la buscan con la misma regla.
- **La repetición se explica mejor:** debajo de cada hallazgo nuevo dice por
  qué; ya no tapa el número del artículo del Decreto 780 («ARTÍCULO <NÚMERO>»),
  y si el campo del paciente decía «VER SOPORTES» ya no tapa la palabra
  «soportes» en todo el informe.

**Comprobado:**
- 26 pruebas nuevas
  (`tests/test_services/test_lo_que_mostro_la_segunda_repeticion_del_07_10.py`),
  con los textos reales de la repetición. 18 fallaban con el código de antes;
  las otras cuidan que lo inventado siga marcado (también un final inventado
  corto después de los puntos suspensivos, que antes se escapaba en la
  revisión final).
- Re-medido sobre los 292 escritos de las baterías y el juego dorado: **las
  mismas citas marcadas que antes**, ninguna nueva y ninguna perdida. En 7 el
  aviso ahora dice exactamente qué cambia; por ejemplo, en la B21-1, que a la
  cita de la cláusula sexta de FAMISANAR «le falta "PARCIALMENTE"».

#### PENDIENTE

- **PARA DECIDIR (Yesid) — la limpieza de cláusulas borra las que sí se
  comprobaron.** Ya estaba anotado el 25-09; con el #912 pasa más. La limpieza
  borra la oración que transcribe una cláusula cuando entre los soportes no
  llegó el PDF del contrato, aunque la cláusula esté en la base del motor y
  el revisor la haya comprobado. Y escribe «Inventar la redacción de una
  cláusula es lo mismo que le reprochamos a la entidad», que en ese caso es
  falso. Antes no se notaba porque la red retirada les quitaba las comillas
  primero. En la repetición pasó en #174 (cláusula segunda del Dispensario) y
  #305. Arreglarlo es un dato, no una red nueva: que la limpieza respete lo
  que está en la base. Cambia qué cláusulas quedan en los papeles, así que lo
  decide Yesid.
- Confirmar el texto de la cláusula quinta del Dispensario, la cuarta de
  COMPENSAR y la primera del contrato PPL: lo dirá la próxima repetición.
- Las glosas del Dispensario ya importadas sin la fecha de recepción (ver la
  bitácora de «Re-analizar»).

#### LO QUE SIGUE

- Repetir otra vez las glosas grabadas cuando el PC tenga este cambio (sesión
  normal): `tools\REPETIR_GLOSAS_GRABADAS.cmd --desde 2026-10-01`. Ahora cada
  hallazgo nuevo trae su porqué.

#### CHANGELOG

- `app/services/citation_verifier.py`:
  - la huella de la cita se toma trozo por trozo, sin cruzar los puntos
    suspensivos (`_pedazos_de_la_cita`, `_pedazo_que_no_esta`); un trozo de
    tres palabras ya se compara (antes 25 letras);
  - `_donde_se_aparta` y `_fuentes_del_corpus`: el aviso de CITA_LITERAL_FALSA
    dice qué texto copió la cita y dónde se aparta;
  - `eps_de_las_clausulas` (nueva) y `_textos_de_las_clausulas`: las cláusulas
    se buscan con el mismo nombre de entidad que el prompt.
- `app/services/glosa_ia_prompts.py`: `get_clausulas_para_glosa` usa
  `eps_de_las_clausulas`, la misma regla de antes.
- `app/services/repeticion_glosas.py`: el porqué de cada hallazgo nuevo
  (`por_que_de_los_nuevos`); no tapa los numerales de norma («2.5.3.4.3.3») ni
  las palabras «soportes», «anexos», «ver» o «según» del campo del paciente.
- `tests/test_services/test_lo_que_mostro_la_segunda_repeticion_del_07_10.py`
  (nueva).
