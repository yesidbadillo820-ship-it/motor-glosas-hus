### OpenCode lee la misma bitácora y sigue el hilo cuando Claude se queda sin cupo (21-10)

**Lo que pidió Yesid:** «como sacar el maximo provecho a OPENCODE y darle como un
promt de todo lo que hemos hecho y que el tenga como un hilo de todo para cuando
tu te agostes en limites yo siga trabajando con open code y el sepa de que va la
cosa».

**Cómo quedó.** No se le escribió a OpenCode un resumen aparte, que se vencería
en una semana. Se le enseñó a leer **la misma memoria que usa Claude**: la
bitácora, el registro de decisiones y las reglas de `CLAUDE.md`. Los dos
asistentes leen y escriben ahí, así que el hilo es uno solo, se trabaje con el
que se trabaje.

- **`AGENTS.md`** (nuevo, en la raíz). Es lo que OpenCode lee solo al abrir el
  proyecto. Le dice:
  - que las reglas son las de `CLAUDE.md`;
  - qué leer al arrancar y en qué orden. `BITACORA.md` pesa 1,5 MB y no se lee
    entero: se busca en él;
  - dónde se trabaja;
  - qué puede hacer en el PC y qué no;
  - cómo cerrar cada tema.
- **`opencode.json`** (nuevo):
  - carga `CLAUDE.md` en cada conversación. Hace falta: con `AGENTS.md` en la
    raíz, OpenCode deja de leer `CLAUDE.md` por su cuenta;
  - apaga el «compartir», que publica la conversación en un enlace público;
  - pide permiso antes de borrar, mover, renombrar, subir a GitHub o salir de
    la carpeta;
  - prohíbe el `push --force` y leer los archivos de claves.
- **Dos comandos de OpenCode:**
  - `/arranque` (`.opencode/commands/arranque.md`) revisa la copia, trae lo
    último y lee los 10 archivos más nuevos de `bitacora/`. También lee las
    ramas de Claude que no se han fusionado y la sección 1 de las decisiones.
    Después muestra el menú o el pendiente del frente;
  - `/cerrar` (`.opencode/commands/cerrar.md`) corre el gate, anota la
    bitácora con «(OpenCode)» en el título y hace el commit y el push de la
    rama `opencode/<tema>`.
- **`docs/OPENCODE.md`** (nuevo): la guía para Yesid. Explica cómo crear la
  copia de trabajo una sola vez, el uso de cada día, cómo pasar de un
  asistente al otro, qué modelo escoger y lo que no se hace.
- **`CLAUDE.md`:** un renglón en el protocolo de bitácora. Dice que OpenCode
  comparte la bitácora y que, si cambia el arranque o el cierre, se revisa
  `AGENTS.md`.

**Lo que se encontró y se avisó:**
- **OpenCode no puede trabajar en `C:\motor-glosas\repo`.** El autodespliegue
  hace ahí `git reset --hard origin/motor-glosas` cada vez que se fusiona algo
  (`tools/autodeploy_motor_local.cmd`, renglón 224). Borraría todo lo que
  OpenCode no haya subido. Por eso la copia aparte en `D:\motor-glosas\opencode`,
  que propuso Claude (P-106).
- **La suscripción de claude.ai no sirve dentro de OpenCode.** Anthropic lo
  prohíbe desde febrero de 2026, y la documentación de OpenCode lo repite.
  Claude ahí solo funciona con una llave de API, que se cobra aparte por uso.
- **Algunos modelos gratis de OpenCode Zen guardan los datos o entrenan con
  ellos:**
  - Big Pickle, Exo y MiMo pueden usarlos para mejorar el modelo;
  - Nemotron dice que no se le manden datos personales.

  Con datos de pacientes se recomienda uno de los que prometen no guardar:
  GLM-5.3-Flash, DeepSeek V4.1 Flash, MiniMax M3.1 Flash o LongCat 2.5
  (página de Zen, 21-10-2026).
- **No conviene usar en OpenCode la llave de Groq del motor:** se comería el
  cupo por minuto con el que el motor redacta las glosas.
- **Ya había un bot de OpenCode en GitHub** (`.github/workflows/opencode.yml`,
  del 28-09, se llama comentando `/opencode` en un PR). No corre mientras siga
  el problema de pagos de GitHub Actions.
- OpenCode ya está instalado en el PC: el 07-10 ocupaba 2,27 GB en C:
  (`bitacora/2026-10-07_0937_…`).

**De dónde salió lo de OpenCode.** De su documentación oficial, leída el
21-10-2026: opencode.ai/docs, en las páginas rules, config, permissions,
commands, agents, tui, providers y zen. También de su esquema
`https://opencode.ai/config.json`, contra el que se validó `opencode.json`
(0 errores). Lo de Anthropic sale de la página de proveedores de OpenCode y de
las noticias de enero y febrero de 2026.

#### PENDIENTE

- **P-106, para Yesid:**
  - si usa la carpeta `D:\motor-glosas\opencode` u otra;
  - si se paga una llave de API de Claude para OpenCode o se trabaja con los
    modelos gratis.
- **Probar en el PC** (mandamiento 12; está en la sección 6 de
  `docs/OPENCODE.md`). Desde la nube no se puede ver:
  - que `/arranque` y `/cerrar` aparezcan;
  - que pregunte antes de borrar;
  - que `VERIFICAR.cmd` no se quede esperando una tecla;
  - que el `git push` funcione desde la copia.
- Las reglas de comandos van dos veces en `opencode.json`, como `bash` y como
  `shell`, porque OpenCode las renombró. No se sabe qué versión tiene el PC. Si
  la versión instalada se queja de `opencode.json` al abrir, se pega la
  pantalla.

#### LO QUE SIGUE

- Fusionar el PR y crear la copia de trabajo con el bloque de la sección 1 de
  `docs/OPENCODE.md` (PowerShell, sesión normal).
- La primera vez, abrir OpenCode en esa copia, escoger el modelo con `/models`
  y escribir `/arranque`. Si muestra el menú y lo último que se trabajó, el
  hilo quedó andando.

#### CHANGELOG

- `AGENTS.md` (nuevo): instrucciones de OpenCode. Remite a `CLAUDE.md` y no
  repite sus reglas.
- `opencode.json` (nuevo):
  - `instructions: ["CLAUDE.md"]` y `share: "disabled"`;
  - en `permission`: `external_directory: ask`;
  - lectura negada a `*credenciales*`, `*github_token*` y `.env`;
  - en los comandos de consola: `ask` para borrar, mover, `git push`,
    `git reset --hard`, procesos y `schtasks`, y `deny` para `push -f/--force`.
    Van repetidas bajo `bash` y `shell`.
- `.opencode/commands/arranque.md` y `.opencode/commands/cerrar.md` (nuevos).
- `docs/OPENCODE.md` (nuevo).
- `CLAUDE.md`: renglón «OpenCode comparte esta bitácora».
- `docs/DECISIONES_DEL_AUDITOR.md`: P-106 en la sección 7.
- `.gitignore`: lo que OpenCode instala solo en `.opencode/` (`node_modules`,
  `package.json`, `bun.lock`).
