### Mutual Ser: la prueba que fallaba a veces (14-12)

**14-12-2026, tarde.** Yesid pidió hacer en este chat la tarea «Arreglar la prueba
inestable del robot de Mutual Ser».

**Qué pasaba.** En la verificación completa del 14-12 (la segunda corrida del
[PR #1523](https://github.com/yesidbadillo820-ship-it/motor-glosas-hus/pull/1523)) falló
una prueba del robot de Mutual Ser, con «no pude seleccionar el código 'RE9901' de la
respuesta inicial (no apareció la opción)». Sola pasaba siempre: 8 de 8, y otras 8 de 8
con el equipo cargado. En la corrida siguiente también pasó. Ese PR no tocaba el robot.

**La causa.** Para la respuesta inicial, el robot hace clic en el botón «CÓDIGO RESPUESTA
DE GLOSA GENERAL», abre la lista y escoge RE9901. Para que saliera la opción se daba 6
segundos, contados con el reloj. Si en ese rato el computador se quedaba quieto unos
segundos, el plazo se gastaba sin que el robot mirara. En la verificación corren 4 tandas
de pruebas a la vez, y en un PC puede pasar con el antivirus, el Excel o la red. Entonces
el robot abría la lista ya tarde, se quedaba sin plazo con la opción a la vista y pulsaba
Escape. Con eso la lista volvía a ser botón, ya no había cómo elegir el código, y la
factura quedaba en error aunque el portal estuviera bien.

**Cómo se comprobó.**
- Con el navegador hasta 100 veces más lento, el robot igual elegía bien el código.
  No era la lentitud del portal.
- Se hizo una prueba que deja el equipo quieto 7 segundos justo después del clic en el
  botón. Con el robot de antes sale el mismo error de la verificación, palabra por
  palabra. La pantalla queda como dice la causa: otra vez el botón y sin la lista.

**El arreglo.** El robot espera los mismos 6 segundos, pero además mira por lo menos 20
veces antes de rendirse. Si el equipo se queda quieto, sigue mirando y elige el código.
Cuando el portal responde normal no cambia nada: el código sale igual de rápido. Si la
opción de verdad no aparece, se rinde casi al mismo tiempo que antes.

**De paso.** La rama trae el mismo arreglo de la prueba de la papelera que trae el
[PR #1523](https://github.com/yesidbadillo820-ship-it/motor-glosas-hus/pull/1523), con
las mismas líneas. Sin él, la verificación sale ROJO desde el 12-12 por la fecha. Cuando
se fusione uno de los dos PR, el otro no choca.

Con esto se cierra el pendiente de Claude que quedó en la nota del 10-12 del robot
COOSALUD: «la prueba inestable del robot de Mutual Ser».

#### PENDIENTE

- **Yesid:** fusionar el PR de este arreglo cuando la verificación salga VERDE.
- **Sin probar en el portal real de Zona Ser.** El cambio solo actúa cuando la opción
  tarda en salir. En la próxima corrida del robot de Mutual Ser se mira que elija el
  código como siempre.
- **Claude:** el robot de Mutual Ser tiene otras 10 esperas que cuentan solo los
  segundos, entre ellas la del código de la subsanación, la del aviso de envío, la de la
  confirmación y la del captcha. Ninguna ha fallado, pero tienen la misma forma. Se
  arregla cada una cuando haya con qué probarla. La copia de la pantalla que usan las
  pruebas no tiene la lista de la subsanación.
- **Claude:** `RADICAR_COOSALUD.cmd` y `RADICAR_COOSALUD_TODO.cmd` dicen en un comentario
  interno, que no sale en pantalla, que el robot «copia» los acuses. Desde la v8 del
  [PR #1523](https://github.com/yesidbadillo820-ship-it/motor-glosas-hus/pull/1523) los
  pasa a su ENV. Se corrige con el próximo cambio del robot COOSALUD, ya fusionado el
  #1523.

#### LO QUE SIGUE

- Ponerle a la copia de la pantalla de las pruebas la lista del código de la
  subsanación, y arreglar esa espera igual que esta.

#### CHANGELOG

- `tools/responder_glosas_mutual_ser.py`, `_elegir_por_boton`: el ciclo que espera la
  opción del código pasa de `while time.time() - t0 < 6` a
  `while miradas < 20 or time.time() - t0 < 6`. Cuenta las miradas, no solo los
  segundos. El comentario y la documentación de la función dicen por qué.
- `tests/test_tools/test_responder_glosas_mutual_ser.py`: prueba nueva
  `test_una_pausa_del_pc_no_le_hace_soltar_el_codigo`, con `_RelojConPausa`, que adelanta
  7 s el `time.time()` del robot en su primera mirada. Sin el arreglo falla con el mismo
  mensaje de la verificación; con el arreglo pasa. El archivo completo: 56 pruebas
  pasan.
- `tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py`: el mismo cambio del
  commit d05b24ea del #1523.
- La copia del 09-12 de la nota «Oro: le falta algo al bot» que seguía sin fusionar en
  `claude/vigilant-archimedes-ksgqj8` ya estaba en `motor-glosas`, en una versión más
  nueva (commit 8f4b3684). No se trajo.
