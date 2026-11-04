### verificar.sh deja listos LibreOffice y extract-msg en un contenedor nuevo (04-11, tarde)

**Qué pidió Yesid:** «Haz esta tarea aquí: “Hacer que verificar.sh prepare
LibreOffice y extract-msg”» (04-11-2026). Quedó como **G-41** en
`docs/DECISIONES_DEL_AUDITOR.md`.

**Por qué hacía falta.** `bash scripts/verificar.sh` instalaba las
dependencias de Python, pero no LibreOffice completo ni `extract-msg`. En un
contenedor nuevo faltaban: ese día `extract-msg`, y la noche del 09 al 10-10
LibreOffice a medias (nota `bitacora/2026-10-05_1816_manga-arte-real-con-animagine.md`). La batería salía en ROJO por `test_este_entorno_tiene_las_herramientas`,
sin que el código tuviera nada malo. Había que acordarse de correr antes
`bash scripts/preparar_entorno_pruebas.sh`.

**Lo que hace ahora el gate**, antes de la batería completa:
- **Mira si falta algo**, con la misma regla de esa prueba
  (`tests/test_tools/_entorno.py`).
- **Si falta, lo prepara solo** con `scripts/preparar_entorno_pruebas.sh`, el
  mismo del CI, y con el Python del gate. Sale como un paso más, con su OK o
  su FALLÓ: «Preparando lo que falta para las pruebas: LibreOffice y
  extract-msg (una sola vez)».
- **Si no falta nada**, no escribe ni un renglón de más.

Tres detalles los propuso Claude; están marcados así en G-41, mientras Yesid
no los confirme:
- Con `--rapido` no se toca nada, porque solo la batería completa usa esas
  herramientas.
- Si falta LibreOffice y no se es administrador, ni hay sudo sin clave, el
  gate no se queda esperando una clave. Dice qué correr y sale en ROJO.
  `extract-msg` va con pip y no pide clave.
- En Windows sigue `tools\VERIFICAR.cmd` sin cambios. Es el que usa OpenCode.

**El script de preparación usa ahora el Python que le digan.** Antes llamaba
siempre a `python` y a `pip`. Si el gate corre con `python3` y `pip` es de otro
Python, `extract-msg` podía quedar donde las pruebas no lo buscan. Ahora lee
`PYTHON`. El CI no la pasa y sigue con `python`, el de setup-python.

**De paso, el tope de tiempo del CI pasó de 10 a 60 minutos.** El job que se
creyó «pegado» era una descarga lenta (45 KB por segundo) que terminó bien a
los 43 minutos. Con 10 minutos habría salido en ROJO. El detalle está en la
nota `bitacora/2026-11-04_1517_el-ci-ya-no-se-cae-por-la-fuente-de-microsoft.md`.

**Cómo se probó:**
- **El caso real, en este contenedor.** Se dejó como uno recién creado: sin
  Writer, Calc, Draw ni Impress, y sin `extract-msg`. Después se corrió `bash
  scripts/verificar.sh` sin preparar nada a mano. Salió **VERDE**:
  - el gate vio que faltaban las dos cosas y corrió la preparación: 4 paquetes
    de LibreOffice (24,3 MB en 2 segundos), `extract-msg` 0.58.1, «Todo listo»
    y OK;
  - después pasó todo lo demás: 25.284 pruebas pasan, 71 se saltan y ninguna
    falla, en 14 minutos.
  - Dos retoques se hicieron mientras corría: el comando que sugiere sin
    administrador, que ahora dice `PYTHON=python3`, y un comentario. El caso
    root no ejecuta ese código, y las pruebas lo cubren sobre la versión
    final.
- **Pruebas de pytest: 10 nuevas, 16 en los dos archivos.**
  - 8 en `tests/test_tools/test_verificar_prepara_herramientas.py` (nuevo).
    Corren el gate de verdad sobre un repositorio de mentiras, en segundos y
    sin red.
  - 2 más en `tests/test_tools/test_preparar_entorno_pruebas.py`: con
    `PYTHON` se usa ese Python y ningún otro, y sin ella, el de siempre.
  - Con los scripts de antes fallan 7. Las otras 9 pasan con los dos
    scripts, como debe ser: son los casos en que nada cambió.
- **Formato y errores:** limpios, también con ruff 0.16.0, la versión que fija
  el CI.

#### PENDIENTE

- **Confirmar los tres detalles de G-41 que propuso Claude**: lo de
  `--rapido`, el caso sin administrador y que Windows siga igual. Mientras
  tanto, el gate funciona así.

#### LO QUE SIGUE

- Mirar el CI del PR de este cambio.

#### CHANGELOG

- `scripts/verificar.sh`, paso 1b, solo sin `--rapido`:
  - `herramientas_que_faltan` pregunta a `tests.test_tools._entorno`. Si eso
    falla, da por hecho que falta todo.
  - Si falta algo, y es solo `extract-msg`, o se es root, o `sudo -n true`
    funciona: `paso` con `env PYTHON=python3 bash
    scripts/preparar_entorno_pruebas.sh`.
  - Si no: el comando exacto y `FALLOS+1`.
- `scripts/preparar_entorno_pruebas.sh`: `PY="${PYTHON:-python}"` para mirar y
  para instalar (`"$PY" -m pip`). En el encabezado dice que lo llama
  `verificar.sh`.
- `.github/workflows/ci.yml`: `timeout-minutes` del paso «Preparar herramientas
  de prueba» de 10 a 60, con el comentario corregido.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-41 en la sección 1.4.
- `tests/test_tools/test_verificar_prepara_herramientas.py` (nuevo, 8 pruebas).
- `tests/test_tools/test_preparar_entorno_pruebas.py`:
  - sin el `pip` de mentiras, porque ya no se llama;
  - con `PIP_NO_INDEX=1`;
  - con la clase `TestElPythonQueManda`, que tiene 2 pruebas.
