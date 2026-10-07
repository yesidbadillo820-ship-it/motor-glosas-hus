### La limpieza de cláusulas respeta las que están en la base (07-10)

**La decisión de Yesid (07-10):** «sí, que respete las cláusulas que están en
la base».

**El problema (anotado desde el 25-09):**
- Hay una limpieza del motor que borra la oración donde el escrito copia una
  cláusula entre comillas, cuando entre los soportes no llegó el PDF del
  contrato.
- La borraba también cuando la cláusula estaba cargada en la base del motor.
  Esas cláusulas el motor mismo se las da a la IA para que las cite
  textualmente, así que la IA no las inventó.
- Además escribía «Inventar la redacción de una cláusula es lo mismo que le
  reprochamos a la entidad»: una acusación falsa.
- Desde el #912 pasaba más, porque ya no hay una red que les quite las
  comillas antes. En la repetición del 07-10 pasó en #174 y #305.

**Cómo quedó:**
- **La cláusula de la base copiada al pie de la letra se queda en el
  escrito.** Se reconoce aunque venga:
  - recortada con «…»;
  - con su encabezado adentro («CLÁUSULA OCTAVA, NUMERAL 3: …», «CLÁUSULA N°
    8:»);
  - partida en dos renglones de la base, como la Octava de AURORA;
  - en una oración que nombra dos cláusulas.
- **La copia casi exacta se borra, como antes, pero el aviso dice qué no
  coincidía.** Por ejemplo: «no copiaba al pie de la letra la cargada en el
  motor (la cláusula SEGUNDA del contrato: … al escrito le falta "LEGALES").
  Si la cláusula sirve a la defensa, cópiela tal como está antes de
  radicar».
- **Lo que no sale de la base se sigue borrando**, con el aviso de siempre,
  que ahora dice la verdad: «la cláusula no está entre las cargadas en el
  motor». Eso incluye:
  - la cláusula inventada;
  - la de otra entidad;
  - el texto de la octava presentado como si fuera la décima;
  - la oración donde, junto a una cita real, va otra inventada.

**Por qué solo la copia exacta: tres rondas de revisión adversarial.**
- La primera versión dejaba también las copias «casi» exactas, confiando en
  que el revisor de citas las marcara (NO LISTO).
- Doce revisores automáticos encontraron que no siempre las ve. Una cláusula
  real con el final inventado, entre comillas curvas y sin un verbo como
  «establece», quedaba en un escrito LISTO sin aviso. Se reprodujo con el
  motor completo.
- Se corrigió, y una segunda ronda de nueve revisores encontró más formas de
  colarse:
  - una segunda cita alterada en la misma oración;
  - una cita corta con «SÍ EXONERA» donde la cláusula dice «NO EXONERA»;
  - comillas curvas con un trozo real adentro.
- Con eso se cambió la regla: **solo se respeta la copia exacta**. Así nada
  alterado queda en el papel, sin depender de que el revisor lo vea.

**De paso, en el revisor de citas:**
- **Ahora revisa toda cita de una oración que nombra una cláusula**, con
  cualquier comilla y de cualquier largo. Eso sirve cuando el contrato sí
  llegó entre los soportes y la limpieza no corre.
- **Dejaron de salir falsas citas verdaderas:**
  - referencias como «ART. 168 LEY 100 DE 1993:», que es como el prompt le
    muestra la ley a la IA;
  - el artículo 2.5.3.4.3.3 del Decreto 780;
  - los puntos suspensivos escritos «. . .»;
  - «N°» y «1°» frente a «n.°» y «1.» del texto real;
  - los cierres «ETC.» y «[ÉNFASIS AÑADIDO]».
- **Las anotaciones «(SUBRAYADO FUERA DE TEXTO)» se quitan sin cortar la
  cita.** Antes podían esconder una palabra quitada.
- **Los avisos se volvieron más claros:**
  - las cifras salen enteras: «$3.235.000.000» donde el contrato dice
    «$3.235.050.000»;
  - el cambio se ve aunque esté en la primera palabra;
  - si la cláusula repite una ley, el aviso nombra la cláusula;
  - el aviso no inventa qué dice el texto real cuando no lo sabe.

**Las demás piezas que miran la base la buscan igual:**
- las redes de contratos inventados, de tarifa y de números de cláusula
  buscan la base con el mismo nombre de entidad;
- el número de cláusula se compara por palabra completa: «CLÁUSULA 5» ya no
  pasa por estar dentro de «2025»;
- la red de EPS inventada ya no confunde «COMPENSAR EPS VIGENCIA 2025»,
  dentro de la cláusula, con el nombre de otra EPS;
- la repetición de las glosas grabadas resta el porqué de cada hallazgo por
  su detalle.

**Comprobado:**
- 88 pruebas en
  `tests/test_services/test_la_limpieza_respeta_las_clausulas_de_la_base.py`,
  con los casos de las tres rondas de revisión.
- El caso de la revisión, corrido con el motor completo: la cláusula con el
  final inventado ya no queda en el papel.
- Re-medido sobre los 292 escritos de las baterías y el juego dorado: salen
  marcadas las mismas citas, ni una de más ni una de menos.
- Control local completo: VERDE (16.848 pruebas).

**Tercera ronda de revisión adversarial (07-10, tarde).**
- Nueve revisores automáticos más. Confirmaron 6 huecos reproduciéndolos y
  dejaron 21 más sin verificar. Se arreglaron todos los que tenían arreglo
  sin decisión de Yesid.
- **La causa de casi todos era una sola pieza: la que empareja las
  comillas.** Exigía comillas del mismo tipo, 20 letras o más y nada entre
  comillas adentro. Por eso no veía:
  - la cita corta alterada («SÍ EXONERA A AURORA»);
  - las comillas que no casan («“…»», «“…"») ni las rectas con espacio;
  - la cláusula con un término entre comillas adentro («… A LA “IPS” …»);
  - la cita que va en el renglón de abajo de «ESTABLECE LO SIGUIENTE:», o
    después de una sigla («AURORA S.A. DICE:»).

  Y al revés: tomaba una pareja corta («OCTAVA, NUMERAL 3», «PLAZOS») por una
  comilla suelta y borraba la cláusula bien copiada, diciendo que era
  inventada.
- **Ahora las comillas se emparejan como una pila,** de cualquier largo y
  tipo, anidadas, con las curvas puestas al revés, y saltando el HTML.

**Lo demás que se arregló:**
- **Las cifras se comparan con su signo y enteras.** Antes «SOAT – 3%», «SOAT +
  3%» y «SOAT 3%» eran la misma copia, porque al comparar se quitaban los
  signos. Y «$3.235.050» pasaba por «$3.235.050.000».
- **Unos puntos suspensivos ya no se pueden saltar un «NO».** «…EN LA PRESENTE
  CLÁUSULA… EXONERA A AURORA» decía lo contrario de la cláusula, y pasaba como
  copia exacta.
- **El número de la cláusula se lee en más formas:** «DECIMOCTAVA», «VIII»,
  «15ª», «LA OCTAVA CLÁUSULA», «… Y LA PRIMERA, PARÁGRAFO TERCERO». Con el
  contrato entre los soportes, el revisor ahora avisa cuando el texto es el
  de otra cláusula.
- **El nombre de la cláusula entre comillas no es una cita.** El prompt le
  pide a la IA el identificador exacto («Acuerdo Tarifario 2025»), y salía
  como cita falsa. Tampoco lo es «CLÁUSULA NOVENA DEL CONTRATO 12076-359-2025»,
  ni una palabra sola. «N°» y «No.» son lo mismo.
- **Regresión frente a producción, corregida.** La segunda ronda había
  acotado de más la referencia de la norma. Citas verdaderas como «EL
  ARTÍCULO 57 DE LA LEY 1438 DE 2011 DISPONE: …», «(MINSALUD)», «– TRÁMITE
  DE GLOSAS:» o «MODIFICADO POR EL DECRETO 441 DE 2022» salían como
  inventadas.
  - Ahora se aceptan otra vez, pero el paréntesis tiene que ser el nombre
    de la norma o una sigla corta.
  - «(QUE OBLIGA A PAGAR TODO SIN GLOSA)» se sigue revisando.
- **Las anotaciones se quitan solo con sus palabras.** «(SUBRAYADO FUERA DE
  TEXTO Y SIN GLOSA ALGUNA)» se quitaba entera, y el agregado no se revisaba.
- **El aviso al auditor dice la verdad en cada oración que se quita:**
  - qué no coincidía;
  - que las comillas no cierran;
  - o que la cláusula no está cargada.

  Si son varias, las nombra todas. Antes decía «una cláusula», nombraba
  solo la primera y dejaba «».).».
- **La oración se borra hasta el final de su última cita.** Antes, si la
  segunda cita llevaba «S.A.» adentro, su final quedaba suelto en el escrito.
- **Más rápido:** con 10 citas alteradas y 200 cláusulas, la limpieza tarda
  0,2 segundos. La revisión había medido entre 1,3 y 3,4.

**Comprobado en la tercera ronda:**
- 47 pruebas nuevas. Con el código de antes fallan 41; las otras 6 son
  guardas de lo que ya funcionaba (la rapidez, las comillas de adentro de
  FOMAG, «Nº 5», el paréntesis inventado, el salto común y «…CINCO MIL»,
  que la limpieza ya quitaba).
- Los guiones con que los revisores reprodujeron cada hueco ya no lo
  reproducen, salvo los dos que se anotan en PENDIENTE.
- Se volvió a medir contra producción (#918) sobre los 292 escritos de las
  baterías y el juego dorado, con la base vacía y con las cláusulas de la
  semilla. Cambia 1 escrito, y es un acierto: el papel real de la 549506
  (c08, FAMISANAR) pone entre comillas, como si fuera la cláusula Sexta, una
  frase que la Sexta no dice.
- Un paso atrás, a propósito. Por un momento se pidió la palabra completa
  también al final de la cita, para ver «…CINCO MIL» donde el texto dice
  «…CINCO MILLONES». Tres pruebas viejas lo frenaron: la regla del 07-10 dice
  que una cita recortada al final vale aunque quede media palabra, porque el
  prompt viejo cortaba los artículos en la letra 300. Se dejó como estaba.
- Control local completo: VERDE (16.937 pruebas).

#### PENDIENTE

- **PARA DECIDIR (Yesid) — el prompt se contradice con las cláusulas.** El
  texto fijo del prompt dice «NUNCA pongas entre comillas el texto de una
  cláusula… Las cláusulas no se verifican contra nada» (desde el GL-154,
  01-09). En el mismo prompt, el bloque de cláusulas de la base dice «CITA
  TEXTUALMENTE». Las dos cosas ya no son ciertas a la vez: las de la base sí
  se verifican, y ahora se respetan. Propuesta: que la prohibición diga
  «salvo las del bloque CLÁUSULAS LITERALES, copiadas al pie de la letra». No
  se tocó, porque cambia lo que escribe la IA en todos los escritos y solo se
  comprueba con una corrida real.
- **La base del repositorio tiene una palabra partida:** la cláusula Quinta de
  FAMISANAR dice «prese nte». Si la IA la copia bien («PRESENTE»), no coincide
  y se borra. Hay que corregir el dato contra el PDF del contrato, y revisar
  si la base del PC tiene más casos así.
- **Nombres de entidad cortos o genéricos** («SALUD», «POLICIA») pueden tomar
  las cláusulas de otra entidad. Pasa igual en el prompt. Los nombres reales
  vienen del catálogo y no se vio ningún caso, pero queda anotado.
- **Cláusulas que la limpieza no ve** (ya pasaba antes): la cita en el renglón
  de abajo, tras una sigla («AURORA S.A. DICE:»), con un punto entre
  «CLÁUSULA» y la comilla («CLÁUSULA 8.1»), con comillas al revés o con
  comillas adentro. Desde la tercera ronda, el revisor de citas sí las ve y
  deja el escrito NO LISTO si están alteradas: no pasan en silencio, pero no
  se borran solas.
- **El texto de la glosa entre comillas en la misma oración de una cláusula
  bien copiada:** la limpieza borra la oración entera, porque no tiene la
  glosa para comparar. El aviso ahora dice exactamente por qué. Arreglarlo
  pide pasarle la glosa a la limpieza.
- **«…CINCO MIL» donde la cláusula dice «…CINCO MILLONES»,** con el contrato
  entre los soportes: el revisor acepta una cita recortada al final aunque
  quede media palabra (regla del 07-10, batería del 06-10). Sin el contrato,
  la limpieza la quita.
- **Para mirar en la próxima repetición:** ahora el revisor revisa toda cita
  de dos palabras o más en una oración que nombra una cláusula. Un término
  entre comillas que no está en ninguna norma ni cláusula («GLOSA
  EXTEMPORÁNEA») saldría como cita falsa. En los 292 escritos medidos no pasó
  ninguna vez.

#### LO QUE SIGUE

- Repetir otra vez las glosas grabadas cuando el PC tenga este cambio (sesión
  normal): `tools\REPETIR_GLOSAS_GRABADAS.cmd --desde 2026-10-01`.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_clausulas_transcritas_sin_respaldo(…, eps=None, diferencias=None)`:
    deja la oración si todas sus citas son copia exacta de la base;
  - `_RE_CLAUSULA_TRANSCRITA` se arma con `citation_verifier.CITA_DE_CLAUSULA`;
  - aviso nuevo con lo que no coincidía;
  - `_clausulas_cargadas` y las consultas de cláusulas de
    `_neutralizar_contratos_inventados` y de la red de tarifa usan
    `eps_de_las_clausulas`;
  - OT-001 compara el número por palabra;
  - `_neutralizar_eps_inventada` respeta «<EPS> EPS <palabra>» si lo que
    sigue no es otra EPS conocida.
- `app/services/citation_verifier.py`:
  - nuevas: `Clausula`, `textos_de_las_clausulas`, `comillas_de`,
    `hay_comillas_sueltas`, `citas_de_clausula`, `numeros_de_clausula_citados`,
    `_sin_encabezado`, `cita_de_clausula_cargada` (copia exacta),
    `diferencia_con_la_base`, `_alinear` (índice de tríos);
  - la forma `clausula_transcrita`;
  - anotaciones y referencias sueltas;
  - `_PREFIJO_DE_REFERENCIA` acotado;
  - `_normalizar` con ° y º;
  - avisos con cifras enteras y cambios adivinados.
- `app/services/repeticion_glosas.py`: el porqué de cada hallazgo nuevo se
  resta por (llave, detalle).
- `tests/test_services/test_la_limpieza_respeta_las_clausulas_de_la_base.py`
  (nueva; 135 pruebas con las tres rondas).
- Tercera ronda, `citation_verifier.py`:
  - `_emparejar` (pila de comillas, con caché), `comillas_de`,
    `hay_comillas_sueltas`;
  - `citas_de_clausula` con `_FIN_DE_ORACION_DE_LA_CITA` (no corta en «:\n»
    ni en siglas) y bisección;
  - `_cifras`, `_cifras_en_la_fuente`, `_cifra_distinta`,
    `_negacion_saltada`, `_cifras_o_negacion_distintas`, `_de_otra_clausula`;
  - `es_identificador_de_clausula` con `_SOLO_LA_REFERENCIA_DE_LA_CLAUSULA`;
  - `_normalizar` con «ª» y `_MARCA_DE_NUMERO`; `_normalizadas`;
  - `numeros_de_clausula_citados`: romanos, «DECIMOCTAVA», el ordinal antes,
    «Y LA PRIMERA», sin leer dentro de otra cita;
  - `_prefijo_de_referencia(con_cola)` con `_cola_de_la_referencia_valida`;
  - `_ANOTACIONES_DE_QUIEN_CITA` solo con sus palabras.
- Tercera ronda, `glosa_service.py`: la limpieza recorre las oraciones con
  `finditer`, borra hasta el final de la última cita
  (`_RE_RESTO_TRAS_LA_CITA`) y deja un motivo por oración;
  `_aviso_de_clausulas_borradas` (nueva).
