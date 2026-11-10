### Los arreglos ya decididos de Inicio y de Subir Excel (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, sigue con el 2». Es el punto 2 del plan del
día: los arreglos que salieron de la prueba y error de Inicio
(`2026-11-09_1451_prueba-y-error-inicio.md`) y de Subir Excel
(`2026-11-09_1524_prueba-y-error-subir-excel.md`), los que ya estaban decididos en el
registro y no hacía falta preguntar. Van en un PR aparte del #1108, que Yesid ya fusionó.

**1. Inicio deja de decir «0 días»** (PN-23).
- **Antes:** en «Lo que vence primero», toda glosa vencida decía «0 días», aunque se
  hubiera vencido hace meses.
- **Ahora:** dice «Vencida hace N días» y «Vence hoy», con las mismas palabras de la
  bandeja (`static/v2/v2-inicio.js`, `plazo`).

**2. Subir Excel cuenta las vencidas con la regla única** (PN-22 y PN-24).
- **Antes:** el mismo libro daba tres cuentas distintas:
  - 66 vencidas en «Libro de Cartera», con el VENCE de Cartera (13 días hábiles);
  - 81 en «Recepción», que contaba como vencida también la que vencía hoy y ponía
    el rojo a «menos de 5 días»;
  - 22 en Vencimientos.
- **Ahora** las dos pestañas cuentan como Vencimientos: 15 días hábiles desde la
  recepción y los mismos niveles.
  - **Libro de Cartera:** vencida, vence hoy o crítica (3 días o menos). Cada caso
    dice desde qué recepción se contó y cuál era el VENCE de Cartera. Si la fila no
    trae fecha de recepción, se cuenta con el VENCE de Cartera, y se dice.
  - **Recepción:** el semáforo es negro si está vencida, rojo con 3 días o menos,
    amarillo de 4 a 10 y verde con más de 10. La leyenda lo explica, y cada glosa
    muestra el VENCE de Cartera con lo que le queda («quedan 5 días hábiles»,
    «vencida hace 2 días hábiles»).
- **Lo que no cambia:** el VENCE de Cartera y los días hasta él se siguen guardando
  como antes, porque varias pantallas los leen. VENCE_FUERA_DE_REGLA sigue avisando
  cuando Cartera se sale de su regla.
- **De paso, un defecto real.** La cuenta de días hábiles
  (`vencimiento_dinamico.dias_restantes_hoy`) fallaba si «hoy» llegaba con hora, que
  es como lo manda la recepción: la fila se perdía. Ahora acepta las dos formas, y
  tiene su prueba.

**3. El contador de pantallas ya no hace esperar al motor.**
- **Antes:** en el PC, «¿Qué está lento?» mostró el aviso de cada pantalla
  (`POST /uso/pantalla`) en 982 ms de promedio y 2,8 s en el peor caso. Era una
  escritura en la base por cada pantalla abierta.
- **Ahora:** suma en memoria, contesta enseguida y escribe a la base por tandas,
  después de contestar: a lo sumo una vez por minuto, o antes si se juntan 50.
- Diagnóstico, al pedir «¿Qué pantallas se usan?», escribe primero lo que estaba en
  memoria, así que siempre ve lo del momento.
- Si la base falla, la cuenta vuelve a la memoria y no se pierde. Si el motor se
  reinicia, se pierde a lo sumo lo del último minuto.

**Cómo se comprobó.**
- **Pruebas nuevas:**
  - Inicio con -120, -1, 0, 1, 5 y sin fecha;
  - Libro de Cartera con las cuatro clases contadas desde la recepción, y sin fecha
    de recepción;
  - el semáforo de Recepción, en la función y en una importación completa: recibida
    hace 40 días con el VENCE de Cartera dentro de un mes sale negra; recibida hoy
    con el VENCE de Cartera ya vencido sale verde;
  - «hoy» con hora;
  - el contador: anotar, escribir, cuándo toca y la falla de la base.
- **Pruebas que cambiaron a propósito:**
  - la de vencimientos de Libro de Cartera ahora cuenta desde la recepción;
  - la del contador espera la tanda en vez de la escritura inmediata.
- **Las de todo lo que toca:** 321 pruebas (recepción, Libro de Cartera, vencimientos,
  contador y pantallas) pasan.

#### PENDIENTE

- **De Yesid, cuando se fusione:**
  - mirar la tabla de Inicio;
  - subir el libro de Cartera más reciente en «Libro de Cartera» y comparar sus
    vencidas con Vencimientos: deben coincidir.
- **Siguen esperando su decisión (notas del 09-11):**
  - Inicio: si las 4.427 respondidas ya se radicaron por fuera del motor, y si se
    separan en «Lo primero de hoy»;
  - Subir Excel: si «Libro de Cartera» y «Recepción» se juntan en un solo «Recibir
    glosas», y qué pasa con «Importación masiva».

#### LO QUE SIGUE

- La batería completa, el PR y, con las respuestas de Yesid, los arreglos que faltan
  de Inicio y de Subir Excel.

#### CHANGELOG

- **Cambian:**
  - `static/v2/v2-inicio.js`: `plazo`;
  - `app/services/entrada_unica.py`: `_dias_del_plazo` (nuevo) y `_vencimientos`;
  - `app/services/recepcion_service.py`: `_semaforo` con `motor_vencimientos.clasificar`,
    el cálculo del semáforo y `dias_plazo` en cada glosa;
  - `static/importar-recepcion.html`: la leyenda del semáforo y `plazoTexto`;
  - `app/services/vencimiento_dinamico.py`: `dias_restantes_hoy` acepta «hoy» con hora;
  - `app/services/uso_pantallas.py`: `anotar`, `toca_volcar` y `volcar` (nuevos), y
    `_sumar`, que comparten con `registrar`;
  - `app/api/routers/uso_pantallas.py`: el aviso anota y escribe por tandas; el
    resumen escribe antes de contar.
- **Pruebas:**
  - `tests/test_frontend/test_las_vencidas_van_aparte.py`;
  - `tests/test_services/test_entrada_unica.py`;
  - `tests/test_services/test_recepcion_service.py`;
  - `tests/test_services/test_vencimiento_dinamico.py`;
  - `tests/test_services/test_uso_pantallas.py`;
  - `tests/test_api/test_uso_pantallas_rutas.py`.
- **Documentos:** el registro de decisiones (PN-23).
