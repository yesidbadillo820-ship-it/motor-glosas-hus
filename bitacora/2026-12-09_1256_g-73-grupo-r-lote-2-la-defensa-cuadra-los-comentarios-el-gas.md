### G-73 grupo R, lote 2: la defensa cuadra, los comentarios, el gasto sin el modelo y el candado de tarifas (09-12)

Segundo lote del grupo R del informe. Yesid escribió el 09-12-2026: «R: de acuerdo con
las 54. Hágalas con su prueba y en PR en borrador». Este lote hace cuatro, de pantalla y
de plata, sin tocar las redes del texto del dictamen. Rama `opencode/g73-grupo-r-lote-2`,
PR en borrador contra `motor-glosas`.

**P-91 · Restaurar una versión: la cifra defendida también tiene que cuadrar.** «📜
Versiones → Restaurar» ya frenaba una versión que no decía la misma plata en una
aceptación. En una defensa (RE9901 y los demás códigos que no aceptan) comparaba solo el
código. Por eso una versión que defendía $ 804.000 se restauraba aunque la glosa hoy
tuviera $ 80.400 objetados. Ahora la celda VALOR OBJETADO del cuadro de la versión tiene
que decir lo objetado de hoy, con un peso de tolerancia. Si no cuadra, sale «No se
restauró» con las dos platas: «dice RE9901: no acepta la glosa y defiende $ X objetados».
Una defensa vieja que no trae la cifra se compara solo por el código, como antes: no se
inventa una cifra que el papel no dice.

**P-114 · La caja de comentarios del equipo está en «Herramientas».** Las funciones que
pintan y mandan los comentarios existían, pero no había caja donde pintarlos. Ahora está
al final de «Herramientas»: «💬 Comentarios del equipo», con el número de comentarios, el
espacio para escribir y **Enviar**. Son los mismos comentarios de la mesa de
conciliación. Sale en el resultado de «Analizar glosa». En las ventanas de los
conceptos del lote no, porque la caja es una sola por pantalla.

**P-208 · Coordinación ve el gasto de la IA sin el nombre del modelo.** Es la regla del
06-10: el proveedor y el modelo de la IA solo los ve administración. Coordinación sigue
viendo cuántas veces se usó la IA, cuánto costó y cuánto tarda. Lo que ya no le llega:
- «Informes» → «Uso de la IA»: la tabla «Por modelo de IA». En su lugar la pantalla dice
  «El detalle por modelo de IA lo ve administración.»
- «Gobierno de IA»: la lista «Por modelo». El gasto, el caché y las glosas más caras
  siguen.
- Lo que costó una glosa: la columna del modelo dice «IA».
- El desglose por modelo del motor (`/sistema/metricas-ia/por-modelo`, sin botón en la
  página): solo los totales.

**Lo que salió de paso, con la misma regla:**
- **La línea de tiempo de cada glosa** le decía a todos, también al gestor, con qué modelo
  escribió cada llamada: «claude-sonnet-4-6 (anthropic) · tardó 2,5 s». Lo había puesto
  así Claude el 12-11 (PN-36), sin que Yesid lo decidiera, y chocaba con su regla del
  06-10. Ahora coordinación, el gestor y consulta leen «tardó 2,5 s». Administración lo
  ve completo.
- **El asistente le contaba el gasto de la IA a cualquier gestor.** La pantalla se lo
  niega («Solo coordinación y administración ven el gasto de IA»). La herramienta del
  asistente pedía el resumen sin usuario y se lo daba entero, con el gasto de cada
  persona y los modelos. Ahora el asistente cumple lo mismo que la pantalla: al gestor
  le contesta que ese gasto lo ven coordinación y administración, a coordinación se lo
  da sin los modelos, y a administración completo.

**P-194 · El candado de tarifas frena solo las respuestas que hablan de tarifas, y mira
todas las tarifas cargadas.** El candado es el que no deja radicar un escrito cuando se
cargaron tarifas de esa entidad después de escribirlo. Hasta hoy:
- **frenaba todas las respuestas de la entidad**, menos los textos fijos, aunque el
  escrito no hablara de plata (una historia clínica que faltaba, por ejemplo);
- **miraba solo las primeras 80 tarifas** cargadas después del escrito, de cualquier
  entidad. Con un tarifario grande de otra entidad, la de la glosa no aparecía y el
  candado no avisaba.

Ahora frena solo si el escrito habla de tarifas: una glosa TA siempre. Las demás, si el
escrito nombra la tarifa, el manual tarifario (SOAT pleno, manual ISS 2001), sus
unidades (UVB, UVR) o el valor pactado. «SOAT» solo no cuenta, porque también es la
póliza del accidente. Y mira todas las tarifas cargadas: le pregunta a la base qué
entidades cargaron tarifas después del escrito, una vez cada una, sin traer las tarifas.
El chequeo del contrato (el escrito que niega el contrato o usa RE9602 cuando hay
tarifa) tenía el mismo tope, de 200, y quedó igual: mira todas las entidades con tarifa.

#### PENDIENTE
- **Lo que falta del grupo R:**
  - de pantalla y datos: P-73, la casilla de aseguradora por el NIT; P-85 y P-87, la IA
    de pago solo en lo complejo;
  - los del texto del dictamen, con la regla de las redes: P-49, P-54, P-56, P-59, P-61,
    P-63, P-66, P-67, P-70, P-71, P-173, P-141, P-101, P-121, P-211, P-189, P-55, P-86 y
    P-120;
  - P-100 y P-104: el salario mínimo 2026, que hay que cotejar con el decreto publicado.
- **El paquete de evidencia de una glosa** (`/glosas/{id}/paquete-evidencia.json`, sin
  botón en la página) sigue llevando el modelo de cada llamada a la IA, para cualquier
  usuario. Es el paquete para el equipo legal o la entidad en una disputa, y ahí el
  modelo puede ser parte de la prueba. No se tocó: queda dicho por si Yesid lo quiere
  igual que lo demás.

#### LO QUE SIGUE
- En el PC, después de fusionar:
  - entrar como coordinación a «Informes» → «Uso de la IA» y mirar que diga «El detalle
    por modelo de IA lo ve administración»;
  - abrir una glosa analizada → «Herramientas» → «💬 Comentarios del equipo», escribir uno
    y verlo en la mesa de conciliación.
- Grupo R, lote 3 (P-73, P-85 y P-87).

#### CHANGELOG
- **P-91.** `app/services/plata_de_la_version.py`: en las defensas (`_NO_ACEPTA`) se lee
  `_la_celda_valor_objetado` del papel de la versión y tiene que cuadrar con lo objetado
  de hoy. La frase: «dice RE9901: no acepta la glosa y defiende $ X objetados».
- **P-114.** `static/index.html`: `cajaDeComentarios(glosaId, destino)` arma la caja
  (`#thread-box`, `#thread-list`, `#thread-input`, `#thread-count`), y `renderResult` la
  pone al final de «Herramientas» (con `typeof`, para el arnés de las pruebas).
- **P-208.**
  - `app/api/routers/sistema.py`: `metricas_ia`, `metricas_ia_por_glosa` y
    `metricas_ia_por_modelo` quitan el proveedor y el modelo si no es administración, y
    devuelven `ve_los_modelos`. Usan `es_admin` de `app/services/estado_ia_modelos.py`,
    el mismo criterio de la regla del 06-10, sin repetirlo.
  - `app/api/routers/gobierno_ia.py`: `/gobierno-ia/resumen`, igual.
  - `app/services/expediente.py`: `eventos_para` le quita a la llamada a la IA el
    proveedor y el modelo (`_SOLO_ADMINISTRACION`) si no es administración.
  - `app/services/asistente_maestro.py`: la herramienta `gobierno_ia` exige
    coordinación o administración y pasa el usuario.
  - `static/index.html`: `cargarMetricasIa` y `gobPintar` dicen quién ve los modelos;
    `verMetricasIaGlosa` pone «IA» en vez de «?».
- **P-194.** `app/services/dictamen_stale.py`:
  - `habla_de_tarifas(codigo_glosa, texto)` y `_HABLA_DE_TARIFAS`;
  - el chequeo por fecha (el candado) solo corre si el escrito habla de tarifas, y
    consulta una fila por entidad (`group_by` con el último cargue), sin tope;
  - `_eps_tiene_tarifas` mira las entidades distintas con tarifa activa, sin el tope de
    200.
- **Guía:** «⚠ Dictamen obsoleto», «Uso de la IA», «Gobierno de IA», y dos párrafos
  nuevos antes de «Los atajos del pie de la pantalla»: los comentarios y Restaurar.
- **Pruebas nuevas:**
  - `tests/test_frontend/test_la_caja_de_comentarios_del_equipo.py` (4);
  - `tests/test_frontend/test_el_gasto_de_la_ia_sin_el_modelo.py` (3);
  - en `tests/test_api/test_restaurar_version_no_cambia_la_plata.py`,
    `TestLaDefensaTambienCuadra` (4);
  - en `tests/test_api/test_metricas_ia_endpoint.py`,
    `TestCoordinacionVeElGastoSinElModelo` (6);
  - en `tests/test_api/test_metricas_ia_por_modelo.py`, `TestCoordinacionSinLosModelos`
    (2);
  - en `tests/test_api/test_gobierno_ia.py`, la de coordinación y la de la herramienta
    del asistente;
  - en `tests/test_api/test_timeline_glosa.py`, la de administración;
  - en `tests/test_services/test_dictamen_stale.py`, `TestSoloLasQueHablanDeTarifas`
    (13) y `TestMiraTodasLasTarifas` (3, con una base de verdad y 250 tarifas de otra
    entidad).
- **Pruebas ajustadas a lo que decidió Yesid:**
  - las que esperaban que coordinación o el gestor vieran el modelo:
    `test_el_expediente_dice_lo_que_hay.py`, `test_timeline_glosa.py`,
    `test_gobierno_ia.py` y `test_metricas_ia_por_modelo.py` (ahora con un usuario
    administrador);
  - `test_metricas_ia_endpoint.py` usaba el rol «ADMIN», que no existe en el motor: el
    administrador es SUPER_ADMIN;
  - el stub de `test_dictamen_stale.py` contesta la consulta por entidad.
