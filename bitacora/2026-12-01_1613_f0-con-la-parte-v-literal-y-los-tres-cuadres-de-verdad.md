### F0 con la Parte V y las respuestas de Yesid: listo para congelar en el PC (01-12)

**01-12-2026, 16:13 a 17:00.** En dos mensajes Yesid mandó:
- la Parte V del plan, literal: las cinco consultas A a E, las definiciones, dos
  correcciones y dos arreglos;
- las respuestas a las preguntas que salieron al comparar el plan con el motor de hoy
  (P-283 a P-287).

Todo quedó en el registro, de PU-17 a PU-29, y su texto tal cual en
`docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`.

**Lo que se encontró por el camino.**
- **El #1364 se fusionó a las 16:02**, con la primera versión de F0: las cifras que había
  propuesto Claude y los cuadres viejos. **Esa versión no se usa para congelar**: se le
  avisó a Yesid y quedó una nota en el PR. La corrección va en un PR nuevo, desde la misma
  rama, que se sube sin forzar porque ya estaba fusionada.
- **El #1365 de otra sesión** trae P-277 y P-278 para su plan de normativa (MG-36). Son
  los mismos números que esta tarde tuvieron las preguntas del plan único, ya decididas.
  Las entradas del plan único dejaron de nombrarlos, y quedó una nota de numeración en
  PU-12.
- **Revisión contra el motor de hoy (arreglo b):**
  - todos los nombres existen igual: `historial`, `conceptos_glosa` (con `glosa_id`),
    `quality_gate_runs`, `es_devolucion`, `fecha_vencimiento`, `dictamen_generado_en`,
    `decision_eps`, `workflow_state` y `radicado_en`;
  - una diferencia: la E del plan contaba `estado='rechazado'`, y el motor guarda
    «RECHAZADO_PRE» y «RECHAZADO_POST» (`app/services/quality_gate/orchestrator.py:64`).
    Yesid la corrigió con su consulta.

**Cómo quedaron las consultas** (`tools/linea_base_glosas.py`, y en el JSON el SQL tal como
se corrió):
- **El día de llegada** es el del informe de Gestión: la fecha de recepción tal cual y, sin
  ella, `date(creado_en,'-5 hours')`. «Hoy» es `date('now','-5 hours')` (PU-24).
- **Las anuladas y las copias ocultas quedan fuera de todo**, con `informe_gestion.cuentan()`
  escrita en SQL de SQLite: la condición del motor, no una escrita a mano (PU-23). En la E,
  la condición va sobre la glosa de cada corrida, y las corridas sobre ocultas o anuladas
  van aparte (PU-27).
- **La C** tiene cinco montones y el total, y el dictamen se mira en hora de Bogotá
  (PU-25).
- **La B** cuenta como «respondida» la regla completa del motor (PU-26): estado o flujo en
  `informe_gestion._CONTESTADAS`, o `radicado_en` con valor.
- **La D: diferencia con el plan.** El plan decía `COALESCE(es_devolucion,0)`.
  - Primero, con el arreglo (a), quedó con '1', 'S' o 'Y', como compara el motor en
    `app/api/routers/glosas_stats.py:2249`: `(g.es_devolucion or "").strip() in ("1", "S",
    "Y")`.
  - Después Yesid lo cambió por P-227 (la «S» no vuelve devolución una glosa): la cifra 6
    cuenta solo '1', la hoja DEVOLUCIONES (PU-28).
  - Las marcadas S o Y van en un renglón aparte, y la causal DE en otro, como control
    cruzado.

**Probado.**
- **41 pruebas** en `tests/test_tools/test_linea_base_glosas.py`, con una base de juguete
  que trae los casos que pidió Yesid: copia oculta, anulada, glosa sin dictamen aún en
  plazo y cargas después de las 7 p. m. sin fecha de recepción. Trae además:
  - un dictamen a las 10 p. m. del último día, que en hora universal ya es otro día y
    sigue en plazo;
  - «respondida» por el flujo y por `radicado_en`;
  - las marcas '1', 'S', 'Y' y 'N', y la causal DE;
  - corridas del gate sobre una copia oculta y una anulada.
- **Lo que da la base de juguete:**
  - el cuadre 1 coincide con Gestión (14 glosas, $437.846);
  - el cuadre 2 da sus dos listas (1 que no cuadra, 11 sin ítems);
  - el cuadre 3 cierra con sus cinco montones;
  - congelada, `sha256sum -c` da OK con el CSV y el JSON.
- La guardia de «un solo lector de pesos» sigue pasando.
- La batería completa (`bash scripts/verificar.sh`, Python 3.11.18), sobre cd9b2c6e (base
  21252f56), salió VERDE: 35.350 pruebas pasan, 59 saltadas y 0 fallas, más las 347 del
  juego dorado. Una corrida anterior se dañó porque dos baterías viejas, mal paradas,
  seguían vivas y se acabó la memoria. Se pararon todas y se volvió a correr sola.
- No se ha corrido contra la base real (mandamiento 12). Eso se hace en el PC: la base no
  se ve desde la nube.

**Falla previa, reproducida sola, no relacionada.** Sigue igual:
`tests/test_api/test_la_clave_inicial_no_sirve_para_todo.py`, corrida sola, falla con
«no such table: usuarios». No se tocó (PU-15).

#### PENDIENTE
- **Yesid:** fusionar este PR y correr
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (PowerShell normal, sin
  administrador, sin bots corriendo). No congelar con la versión del #1364.
- **En el PC, el caso real:**
  - el ensayo;
  - CONTAR con `--dias 365`;
  - si todo cuadra, congelar una sola vez con `--salida` fuera del repositorio y subir los
    tres archivos al chat.
- **Claude:** revisar los tres archivos y dejarlos en `data/linea_base/`. En el reporte van
  las siete cifras, los tres cuadres, lo que quedó por fuera, las marcadas S/Y, la causal
  DE y las dos listas del cuadre 2.

#### LO QUE SIGUE
- Cuando Yesid despliegue y confirme que el motor arranca: F1 (el reloj de los cinco
  hitos) y F3 (la ficha del pagador, con los cinco servicios que ya existen).

#### CHANGELOG
- `tools/linea_base_glosas.py`:
  - las cinco consultas con las decisiones de PU-23 a PU-28;
  - las condiciones del motor (`informe_gestion.cuentan()` y `_CONTESTADAS`), escritas en
    SQL;
  - los tres cuadres de PU-20, con las dos listas del cuadre 2;
  - solo SQLite.
- `tests/test_tools/test_linea_base_glosas.py`: 41 pruebas.
- `data/linea_base/LEAME.md`, al día.
- `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`: la Parte V literal y las respuestas.
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - PU-17 a PU-29;
  - las correcciones en PU-03, PU-12, PU-13, PU-18 y PU-21;
  - la nota de numeración.

  P-283 a P-287 salieron de la sección 7.
- `PROYECTO.md`: el estado de F0.
