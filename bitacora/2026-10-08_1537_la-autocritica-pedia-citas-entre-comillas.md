### La autocrítica le pedía a la IA una cita entre comillas (08-10, tarde)

**La batería con el segundo intento de las citas** (`BATERIA_IA_20261008_b2_272c2759.xlsx`,
que mandó Yesid; código 272c2759, 78 escritos con Groq, 27 minutos):

| | D7 (11:28) | Con el segundo intento (14:01) |
|---|---|---|
| NO LISTO | 42 | **45** |
| Escritos con citas graves | 32 | **35** |

- **No mejoró.** Los análisis con cita tampoco tardaron más.
- Nada en el Excel decía si el segundo intento se pidió, si contestó o si el
  motor lo descartó: los registros del motor solo salen por la consola.

**Lo que se averiguó:**
- **En el camino de la batería, el segundo intento sí se pide.** Se comprobó
  con la medición sin IA y una IA falsa que inventa una cita:
  - N03 y N09 hicieron 2 llamadas y quedaron LISTO.
  - N24, de dos causales, quedó NO LISTO: la sección de la segunda causal la
    escribe otra llamada que no pasa por el reintento. Pero en la batería real
    las 2 citas graves de N24 estaban en el bloque principal, así que ese
    hueco no explica nada de lo de hoy.
- **La causa: la autocrítica, que corre DESPUÉS del segundo intento.**
  - Si la calificación del escrito (`evaluar_dictamen`) da menos de 70, le
    devuelve el escrito a la IA con los problemas.
  - Reemplaza el escrito por lo que conteste, sin mirar si quedó mejor.
  - Esa calificación tenía un punto, «Cita literal de normativa entre
    comillas», que le decía a la IA «Ninguna cita textual detectada».
  - En esa llamada la IA no tiene el texto de las normas, así que la cita que
    agregaba salía inventada.
  - Con los 63 escritos de la IA de la batería, la calificación vieja habría
    mandado la autocrítica en 49 y pedido una cita en 45. Es un estimado: se
    hizo sobre el escrito final, no sobre la primera respuesta.
  - En las pruebas no se veía: el servicio se crea sin llaves y la
    autocrítica no corre. En el PC corre siempre.
- **Otras dos órdenes que contradecían el D7:**
  - El encabezado de cada llamada a Groq: «si tienes CLÁUSULAS DEL CONTRATO en
    el prompt, CÍTALAS TEXTUALMENTE entre comillas». No distinguía el bloque
    literal de la ficha del contrato.
  - Las instrucciones del gestor: «DEBES citar TEXTUALMENTE las
    normas/sentencias que el gestor pidió», aunque su texto no viene en el
    prompt. Además, el patrón tomaba el texto de la EPS («LA IPS DEBE INCLUIR
    LA HISTORIA CLÍNICA…») como si fuera una orden del gestor.

**Lo que cambió:**
- **La calificación ya no pide una cita entre comillas.**
  - El punto se retiró. También sale de la lista de chequeo de la pantalla.
  - Un escrito vacío califica 0. Al retirar el punto había subido a 53,3.
- **La autocrítica:**
  - el pedido le dice a la IA que no agregue texto entre comillas ni le
    atribuya a una norma lo que no dice;
  - si la versión reescrita trae más hallazgos graves de citas que la de
    antes, se queda la de antes, con aviso;
  - si contesta sin un escrito utilizable, también hay aviso (antes se
    descartaba en silencio).
- **El encabezado de Groq y las instrucciones del gestor:** entre comillas,
  solo los bloques de normativa literal y de cláusulas literales. Lo demás se
  nombra por su número, sin comillas.
- **El patrón de las instrucciones del gestor** exige el sujeto («la respuesta
  debe citar…»). Así no toma el texto de la EPS.
- **Avisos del motor:**
  - «Retry no mejoró» dice con qué defectos venía cada respuesta;
  - «Validación post-gen no aplicada» pasó de depuración a aviso. Con ese
    error se apagaba en silencio toda la validación del escrito.
- **La batería (`tools/probar_ia.py`) anota cada llamada a la IA.**
  - En «Detalle», al final: «Llamadas a la IA» y «Segundo intento». La
    segunda dice si el intento se pidió, si contestó o falló, con qué se
    quedó el motor y qué hizo después la autocrítica.
  - En el «Resumen»: las banderas del motor (PRIMARY_AI, Quality Gate…) y
    cuántos segundos intentos se pidieron, contestaron y fallaron.

**Revisión en contra:**
- 2 revisores y un verificador por hallazgo.
- Se confirmaron y se arreglaron:
  - la orden de citar textualmente del gestor;
  - que la batería dijera «la autocrítica lo reescribió» cuando el motor
    había descartado la respuesta;
  - el aviso «no mejoró», que llegaba recortado.
- También se arregló un error propio: la guarda leía el pedido a la IA
  dentro de una expresión generadora y lo recibía vacío.
- Quedaron sin tocar, porque los verificadores los tumbaron:
  - la norma derogada en la guarda (no pasa en el uso real);
  - que la guarda compare cuántos hallazgos hay y no cuáles.
- El control se puso ROJO dos veces por este cambio, y las dos se arreglaron:
  - una prueba de cercanía en el código;
  - el escrito vacío que calificaba 53,3.

**Comprobado:**
- 23 pruebas nuevas:
  - `tests/test_services/test_la_autocritica_no_mete_citas.py`;
  - `tests/test_tools/test_probar_ia.py`;
  - `tests/test_services/test_el_reintento_quita_las_citas_inventadas.py`.
- Todas las que prueban un cambio fallan con el código de antes. La de
  control, la autocrítica que mejora sin inventar, pasa en los dos.
- **Lo que no se puede comprobar sin la IA de verdad:** cuántas citas
  inventadas quedan. Hay que repetir la batería, y ahora el Excel dirá qué
  pasó con cada análisis.

**Lo que se vio y no se tocó:**
- **N13:** «RESOLUCION 3047 DE 2008:» se vuelve un código de glosa «DE2008».
  El motor arma un bloque para un código que no existe.
- **El encabezado de Groq pide poner los correos del hospital** en la
  petición, y el prompt los prohíbe. La IA recibe dos órdenes contrarias.
- **N23-3 y los otros 3 escritos con un defecto que el motor no frenó**
  (bitácora de las 13:43).

#### PENDIENTE

- **Yesid:** correr la batería cuando el autodespliegue baje este cambio, en
  sesión normal: `cd C:\motor-glosas\repo` y luego
  `.\tools\PROBAR_IA_NUEVA.cmd`.
  - No hace falta `--corrida`.
  - Mandar el Excel.
- N13 («DE2008»).
- Los correos en el encabezado de Groq.
- El freno de «obra en el expediente» con el expediente vacío (N23-3).

#### LO QUE SIGUE

- Con el Excel nuevo:
  - leer la columna «Segundo intento» y el renglón del Resumen;
  - contar los NO LISTO (hoy 45; la meta es unos 10) y las citas graves (hoy
    35).

#### CHANGELOG

- `app/services/validador_dictamen.py`:
  - se retira `check_cita_literal_normativa` de `evaluar_dictamen`;
  - con el texto vacío, el puntaje es 0.
- `app/services/glosa_service.py`:
  - la autocrítica: el pedido sin comillas, la guarda
    (`_cuantas_citas_graves`) y el aviso de respuesta inútil;
  - el encabezado de Groq, como el D7;
  - los avisos «Retry no mejoró» y «Validación post-gen no aplicada».
- `app/services/glosa_ia_prompts.py`: la orden de citar en las instrucciones
  del gestor y el patrón con sujeto.
- `app/api/routers/glosas.py`: el comentario de la lista de chequeo.
- `tools/probar_ia.py`:
  - `anotar_llamadas`, `anotar_avisos`, `segundo_intento` y
    `resumen_de_los_reintentos`;
  - las columnas «Llamadas a la IA» y «Segundo intento»;
  - el renglón de las banderas del motor.
- Pruebas: 23 nuevas. `test_ronda17_routing_completo` amplía su ventana de
  cercanía, con el porqué.
