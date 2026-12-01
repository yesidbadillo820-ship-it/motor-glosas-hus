### F0 con la Parte V literal y los tres cuadres de verdad (01-12)

**01-12-2026, 16:13.** Yesid mandó la Parte V del plan, literal: las cinco consultas (A,
B, C, D y E), las definiciones que el plan no traía, dos correcciones a su mensaje
anterior y dos arreglos antes de congelar. Pidió que no se congelara nada hasta hacerlos.

**Lo que se encontró al empezar.**
- **El #1364 (la primera versión de F0) ya estaba fusionado:** lo fusionó Yesid a las
  16:02, con las cifras que había propuesto Claude y los cuadres viejos. Esa versión no
  se usa para congelar: se le avisó. La corrección va en un PR nuevo, desde la misma
  rama, que se sube sin forzar porque ya estaba fusionada.
- **Otra sesión fusionó el #1365**, que trae P-277 y P-278 para su plan de normativa
  (MG-36). Son los mismos números que esta tarde tuvieron las preguntas del plan único,
  ya decididas. Las entradas del plan único dejaron de nombrarlos, y quedó una nota de
  numeración en PU-12.

**Lo que se hizo.**
- **Las cinco consultas van literales** en `tools/linea_base_glosas.py`, y en el JSON va
  el SQL tal como se corrió. Hay cinco diferencias con el plan, cada una con su razón:
  1. **El rango:** `--desde` y `--hasta` en vez de «date('now','-12 months')». Lo pidió
     Yesid.
  2. **La D:** `COALESCE(es_devolucion,0)` pasó a `CASE WHEN UPPER(TRIM(COALESCE(
     es_devolucion,''))) IN ('1','S','Y') THEN 'SI' ELSE 'NO' END`. La línea del código
     que lo respalda es `app/api/routers/glosas_stats.py:2249`:
     `(g.es_devolucion or "").strip() in ("1", "S", "Y")`.
  3. **La E:** el plan cuenta `estado='rechazado'`, pero el motor de hoy guarda
     «RECHAZADO_PRE» y «RECHAZADO_POST» (`app/services/quality_gate/orchestrator.py:64`).
     Se cuenta lo que empieza por RECHAZADO. Salió del arreglo (b), la revisión contra
     el motor de hoy, y Yesid dijo que en ese caso «manda el código de hoy».
  4. **Las anuladas («fuera de todo»):** se sacan corriendo la misma consulta solo con
     ellas y restando, así la consulta no se toca. Lo propuso Claude.
  5. **El pagador:** los grupos se juntan en mayúsculas y sin espacios, como dice la
     definición. Los totales no cambian.
- **Los demás nombres de tabla y columna existen hoy igual:** `historial`,
  `conceptos_glosa`, `quality_gate_runs`, `es_devolucion`, `fecha_vencimiento`,
  `dictamen_generado_en` y `decision_eps`.
- **Las siete cifras salen de esas consultas.** La 3 es el cero de la consulta E sobre los
  ítems (las filas de `conceptos_glosa`). La 7 va rotulada «pendiente del informe de
  causa raíz (F4)», no en cero.
- **Los tres cuadres de Yesid:**
  1. contra el informe de Gestión: si no coincide, dice de dónde sale la diferencia
     (copias ocultas o la hora de la carga) y no se guarda nada;
  2. por glosa, sus ítems contra su valor: se informa, con el número de cada glosa que no
     cuadra, y no frena;
  3. los plazos cierran, con el número de cada glosa sin `fecha_vencimiento`.
- Siguen las dos comprobaciones de F0 (SELECT COUNT(*) y CONTAR con `--dias 365`), la
  medición intermedia y el congelar una sola vez.
- **Lo que se le preguntó a Yesid (PU-14), en el registro de P-284 a P-287:**
  - las copias ocultas, que el plan cuenta y Gestión no;
  - la hora de la carga, que el plan lee en hora universal y Gestión en hora de Bogotá;
  - el montón «sin dictamen, todavía en plazo», sin el cual el cuadre 3 no cierra;
  - qué es «respondidas» en la tasa de ratificación.

  Hasta que conteste, no se congela.
- P-283 salió de la sección 7: la contestó la Parte V. Su texto se le mandó tal cual, como
  lo pidió.

**Probado.**
- 35 pruebas en `tests/test_tools/test_linea_base_glosas.py`, con dos bases de juguete:
  - una que cuadra con Gestión, que se congela con la huella buena;
  - otra con una copia oculta y una glosa cargada de madrugada, en la que el cuadre 1 no
    coincide (12 contra 10) y no se guarda nada.
- La guardia de «un solo lector de pesos» y las pruebas de `_dinero` siguen pasando.
- La batería completa: CIFRAS_DE_LA_BATERIA.
- No se ha corrido contra la base real (mandamiento 12). Eso se hace en el PC.

**Falla previa, reproducida sola, no relacionada.** Sigue igual que en la primera parte:
`tests/test_api/test_la_clave_inicial_no_sirve_para_todo.py`, corrida sola, falla con
«no such table: usuarios». No se tocó (PU-15).

#### PENDIENTE
- **Yesid:** contestar P-284 a P-287.
- **Yesid:** no correr `--congelar` con la versión del #1364. Fusionar este PR y correr
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (PowerShell normal, sin
  administrador, sin bots corriendo).
- **En el PC, el caso real:** el ensayo y CONTAR con `--dias 365`, para ver los tres
  cuadres con la base de verdad. Con P-284 a P-287 resueltas, congelar con `--salida`
  fuera del repositorio y subir los tres archivos al chat.
- **Claude:** revisar los tres archivos y dejarlos en `data/linea_base/`.

#### LO QUE SIGUE
- Cuando Yesid despliegue y confirme que el motor arranca: F1 (el reloj de los cinco
  hitos) y F3 (la ficha del pagador, con los cinco servicios que ya existen).

#### CHANGELOG
- `tools/linea_base_glosas.py`: las cinco consultas literales (`CONSULTA_A` a
  `CONSULTA_E`), las anuladas restadas, los tres cuadres de PU-20, solo SQLite, y en el
  JSON `consultas_sql`, `diferencias_con_el_plan`, `resultados` y `avisos`.
- `tests/test_tools/test_linea_base_glosas.py`: 35 pruebas.
- `data/linea_base/LEAME.md`, al día.
- `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`: la Parte V literal y lo demás del mensaje.
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - PU-17 a PU-22;
  - las correcciones en PU-03, PU-12 y PU-13;
  - la nota de numeración;
  - P-284 a P-287. P-283 salió de la sección 7.
- `PROYECTO.md`: lo que espera a Yesid y el estado de F0.
