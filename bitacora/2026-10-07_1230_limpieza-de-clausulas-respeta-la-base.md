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
- **Cláusulas que la limpieza nunca vio** (ya pasaba antes): comillas simples
  rectas, o un punto entre «CLÁUSULA» y la comilla («CLÁUSULA 8.1»,
  «CONTRATO NO. 0525 DICE: “…”»). El revisor de citas ve algunas de ellas,
  pero no todas.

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
  (nueva).
