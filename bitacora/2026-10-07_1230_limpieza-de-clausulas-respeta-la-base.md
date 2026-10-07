### La limpieza de cláusulas respeta las que están en la base (07-10)

**La decisión de Yesid (07-10):** «sí, que respete las cláusulas que están en
la base».

**El problema (anotado desde el 25-09):**
- Hay una limpieza del motor que borra la oración donde el escrito copia una
  cláusula entre comillas cuando entre los soportes no llegó el PDF del
  contrato.
- La borraba también cuando la cláusula estaba cargada en la base del motor.
  Pero esas cláusulas el motor mismo se las da a la IA para que las cite
  textualmente: la IA no las inventó.
- Además escribía «Inventar la redacción de una cláusula es lo mismo que le
  reprochamos a la entidad»: una acusación falsa.
- Desde el #912 pasaba más, porque ya no hay una red que les quite las
  comillas antes. En la repetición del 07-10 pasó en #174 y #305.

**Cómo quedó:**
- **La cláusula que sale de la base se queda en el escrito**, aunque venga
  recortada con «…» o con su encabezado adentro («CLÁUSULA OCTAVA, NUMERAL 3:
  …»).
- **Si la copia no es exacta, también se queda, y el revisor de citas la
  marca:** el escrito sale NO LISTO con un aviso que dice qué cambia. Por
  ejemplo: «al escrito le falta "LEGALES"», o «el escrito dice "OPORTUNIDAD"
  donde el contrato dice "RACIONALIDAD"». Se arregla en segundos, en vez de
  perder la cláusula.
- **Lo que no sale de la base se sigue borrando, como antes:**
  - la cláusula inventada;
  - la de otra entidad;
  - la que empieza como la real y sigue con otro contenido;
  - el texto de la cláusula octava presentado como si fuera la décima.
- **El aviso ahora dice la verdad cuando borra:** «ese contrato no estaba
  entre los soportes y la cláusula no está entre las cargadas en el motor».

**La revisión adversarial tumbó la primera versión, y se corrigió antes de
entregar.**
- Doce revisores automáticos atacaron el cambio. Lo grave que encontraron: la
  primera versión respetaba la cláusula con solo mirar su comienzo. Además,
  el revisor de citas no ve las citas entre comillas curvas sin un verbo como
  «establece».
- Resultado: una cláusula real con el final inventado («…SIN QUE PUEDA OPONER
  GLOSAS DE PERTINENCIA…», cuando la real dice lo contrario) podía quedar en
  un escrito LISTO sin aviso. Se reprodujo con el motor completo.
- **Ahora:**
  - solo se respeta la copia exacta, o casi exacta, trozo por trozo;
  - el revisor de citas revisa toda cita de cláusula, con cualquier comilla y
    de cualquier largo.
- **De paso se arregló lo que salía falso siendo verdadero:**
  - referencias como «ART. 168 LEY 100 DE 1993:», que es como el prompt le
    muestra la ley a la IA;
  - el artículo 2.5.3.4.3.3 del Decreto 780;
  - las anotaciones «(SUBRAYADO FUERA DE TEXTO)»;
  - los puntos suspensivos escritos «. . .».
- **Los avisos se volvieron más claros:**
  - las cifras salen enteras: «$3.235.000.000» donde el contrato dice
    «$3.235.050.000»;
  - el cambio se ve aunque esté en la primera palabra;
  - si la cláusula repite una ley, el aviso nombra la cláusula.
- **Las demás piezas que miran la base la buscan igual:**
  - las redes de contratos inventados, de tarifa y de números de cláusula
    buscan la base con el mismo nombre de entidad;
  - el número de cláusula se compara por palabra completa: «CLÁUSULA 5» ya no
    pasa por estar dentro de «2025»;
  - la red de EPS inventada ya no confunde «COMPENSAR EPS VIGENCIA 2025»,
    dentro de la cláusula, con el nombre de otra EPS.

**Comprobado:**
- 59 pruebas en `tests/test_services/test_la_limpieza_respeta_las_clausulas_de_la_base.py`.
  38 fallan con la primera versión, y las otras cuidan lo que no debía
  cambiar.
- El caso de la revisión, corrido con el motor completo: la cláusula con el
  final inventado ya no queda en el papel.
- Re-medido sobre los 292 escritos de las baterías y el juego dorado: salen
  marcadas las mismas citas, ni una de más ni una de menos.
- Control local completo: VERDE (16.819 pruebas).

#### PENDIENTE

- **PARA DECIDIR (Yesid) — el prompt se contradice con las cláusulas.** El
  texto fijo del prompt dice «NUNCA pongas entre comillas el texto de una
  cláusula… Las cláusulas no se verifican contra nada» (desde el GL-154,
  01-09). En el mismo prompt, el bloque de cláusulas de la base dice «CITA
  TEXTUALMENTE». Las dos cosas ya no son ciertas a la vez: las de la base sí
  se verifican, y ahora se respetan. Propuesta: que la prohibición diga
  «salvo las del bloque CLÁUSULAS LITERALES». No se tocó, porque cambia lo
  que escribe la IA en todos los escritos y solo se comprueba con una corrida
  real.
- **La base del repositorio tiene una palabra partida:** la cláusula Quinta de
  FAMISANAR dice «prese nte». Si la IA escribe «PRESENTE», el revisor la
  marca, y el aviso pide copiar el error. Hay que corregir el dato contra el
  PDF del contrato, y revisar si la base del PC tiene más casos así.
- **Nombres de entidad cortos o genéricos** («SALUD», «POLICIA») pueden tomar
  las cláusulas de otra entidad. Pasa igual en el prompt. Los nombres reales
  vienen del catálogo y no se vio ningún caso, pero queda anotado.

#### LO QUE SIGUE

- Repetir otra vez las glosas grabadas cuando el PC tenga este cambio (sesión
  normal): `tools\REPETIR_GLOSAS_GRABADAS.cmd --desde 2026-10-01`. La #174 y
  la #305 deberían dejar de mostrar el aviso de la cláusula quitada si su
  cláusula está en la base.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_clausulas_transcritas_sin_respaldo(…, eps=None)`: con la entidad, deja
    la oración si todas sus citas salen de la base;
  - `_RE_CLAUSULA_TRANSCRITA` se arma con `citation_verifier.CITA_DE_CLAUSULA`;
  - `_clausulas_cargadas` y las consultas de cláusulas de
    `_neutralizar_contratos_inventados` y de la red de tarifa usan
    `eps_de_las_clausulas`;
  - OT-001 compara el número por palabra;
  - `_neutralizar_eps_inventada` respeta «<EPS> EPS <palabra>»;
  - aviso nuevo de la cláusula quitada.
- `app/services/citation_verifier.py`:
  - `Clausula`, `textos_de_las_clausulas`, `numero_de_clausula_citada`,
    `_sin_encabezado`, `_alinear`, `cita_de_clausula_cargada`;
  - la forma `clausula_transcrita` con `CITA_DE_CLAUSULA`;
  - trozos cortos en la revisión final;
  - `_PREFIJO_DE_REFERENCIA` ampliado;
  - anotaciones y «. . .» en `_RE_PUNTOS_SUSPENSIVOS`;
  - `_normalizar` con ° y º;
  - avisos: `_origen_de_la_cita` por alineación, `_recorte` con cifras
    enteras, `_desde_donde_no_esta`.
- `app/services/repeticion_glosas.py`: el porqué de cada hallazgo nuevo se
  resta por (llave, detalle).
- `tests/test_services/test_la_limpieza_respeta_las_clausulas_de_la_base.py`
  (nueva).
