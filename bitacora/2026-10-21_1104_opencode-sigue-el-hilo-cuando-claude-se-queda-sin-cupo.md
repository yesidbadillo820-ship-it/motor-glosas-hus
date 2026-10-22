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
- **Claude no se usa dentro de OpenCode.** La documentación de OpenCode dice
  que usar ahí la suscripción de claude.ai es algo que «Anthropic explicitly
  prohibits» (opencode.ai/docs/providers). Solo quedaría una llave de API
  pagada aparte, y eso no se propone: está la G-24 y la red del HUS bloquea a
  Anthropic (MP-05).
- **Algunos modelos gratis de OpenCode Zen guardan los datos o entrenan con
  ellos:**
  - Big Pickle, Exo y MiMo pueden usarlos para mejorar el modelo;
  - Nemotron dice que no se le manden datos personales.

  Con datos de pacientes se recomienda uno de los que prometen no guardar:
  GLM-5.3-Flash, DeepSeek V4.1 Flash, MiniMax M3.1 Flash o LongCat 2.5
  (página de Zen, 21-10-2026).
- **No conviene usar en OpenCode la llave de Groq del motor:** se comería el
  cupo por minuto con el que el motor redacta las glosas.
- **Ya había un bot de OpenCode en GitHub** (`.github/workflows/opencode.yml`).
  Se llama comentando `/opencode` u `/oc` en un PR y necesita el secreto
  `OPENCODE_API_KEY`. No se comprobó si correría con el problema de pagos de
  GitHub Actions.
- El 07-10 había una carpeta de OpenCode de 2,27 GB en C:
  (`bitacora/2026-10-07_0937_espacio-en-el-disco-c-y-copias-del-motor-a-d.md`,
  renglón 32). Quedó como opcional borrarla. No se comprobó que siga
  instalado.

**La revisión.** Dos revisores independientes leyeron todo buscando fallas,
uno como si fuera un modelo gratis siguiendo los comandos al pie de la letra y
otro contra las reglas del proyecto. Encontraron 30 puntos y se corrigieron:
- **`/arranque` miraba la carpeta después de correr git.** Si se abría en
  `C:\motor-glosas\repo`, alcanzaba a hacer un «git pull» a mano antes de
  detenerse, y con eso el motor se queda con el código viejo (G-09). Ahora mira
  la carpeta primero.
- **El gate:**
  - OpenCode corta los comandos largos, así que ahora se le da un tiempo
    límite de 20 minutos;
  - `VERIFICAR.cmd` sale siempre con 0 por el `pause` final, así que vale la
    palabra VERDE o ROJO y no el código de salida;
  - se corre a través de PowerShell, para que funcione con cualquier consola.
- **Las claves y los bots.** Con un comando de consola todavía se podían leer
  las claves, y correr un bot de cargue sin preguntar. Ahora:
  - las claves se niegan también en los comandos;
  - Python, `.cmd`, `.bat`, `.ps1`, `Y:`, `Z:` y copiar preguntan antes.
- **Lo que se sube:**
  - en ROJO también se sube, marcado «no fusionar», para que Claude lo vea;
  - una nota de bitácora sola no abre PR;
  - el diff se lee completo antes del commit, archivo por archivo;
  - la rama se sube con su propio nombre.
- **Claude también lee al arrancar las ramas `opencode/…` sin fusionar**
  (renglón nuevo de `CLAUDE.md`).
- **No se le pregunta a Yesid si paga una llave de Claude** (G-24 y MP-05).

**De dónde salió lo de OpenCode.** De su documentación oficial, leída el
21-10-2026: opencode.ai/docs, en las páginas rules, config, permissions,
commands, agents, tui, providers y zen. También de su esquema
`https://opencode.ai/config.json`, contra el que se validó `opencode.json`
(0 errores). Lo de Anthropic sale de la página de proveedores de OpenCode y de
las noticias de enero y febrero de 2026.

**Lo que pasó en el PC (21-10).**
- Yesid creó la copia `D:\motor-glosas\opencode` con el bloque de la guía y
  salió bien: quedó al día con el #992.
- `opencode` no se reconoce en PowerShell. Se le dio un bloque que lo busca
  en los sitios de siempre y, si no está y hay Node, lo instala con npm.
- El PR #993 se fusionó ese mismo día.

**La app de escritorio de Claude (22-10).** Yesid instaló la app de Claude en
el PC y preguntó: «AHORA SI PODRIA EJEMPLO CORRER COMANDOS POR EJEMPLO LOS DEL
SIFFA?».
- Este chat corre en la nube y sigue sin ver el PC.
- Una sesión **local** de Claude Code, abierta desde la app de escritorio, sí
  ve el PC y corre los comandos ella misma, pidiendo permiso antes de cada
  uno.
- Gasta el mismo cupo de la cuenta. Cuando se acaba, el respaldo sigue siendo
  OpenCode.
- `CLAUDE.md` decía sin matices que Claude Code no ve el disco D:, y una
  sesión local habría seguido mandándole bloques para pegar. Ahora distingue
  la nube de la sesión local, y a la local le aplica las secciones 3 y 4 de
  `AGENTS.md`, igual que a OpenCode:
  - no se edita en `C:\motor-glosas\repo`;
  - `Y:` y `Z:` son de solo lectura;
  - los bots de cargue solo corren con piloto y con la orden de Yesid;
  - las claves no se leen.

**Primera prueba de la app de escritorio (22-10, 10:45 a.m.).** Yesid abrió una
sesión local («Esta computadora», carpeta `opencode`, modo «Auto») y salió:
«Unable to start session. Check your internet connection and try again».
- **Causa probable, sin comprobar:** la red del HUS bloquea a Anthropic desde
  el 28-09 (`bitacora/2026-10-07_1352_…:21-24`; MP-05). La sesión local
  necesita hablar con los servidores de Anthropic.
- Se le dio un comando que solo mide, para confirmarlo.
- **Lo que no cuadra:** la app ofrece «Continuar trabajo sin confirmar —
  2,685 archivos». Puede ser que el git que usa la app no convierta los
  finales de línea como el de PowerShell (`core.autocrlf`), y vea como
  cambiados casi todos los archivos de texto del repositorio (son 2.763). Se
  comprueba con el mismo comando. Hasta saberlo, no se acepta ese
  «continuar».
- **Resultado del comando (22-10, 10:50 a.m.):**
  - `api.anthropic.com` da «Recv failure: Connection was reset»: la red del
    HUS **sí bloquea a Anthropic**. Por eso no arranca la sesión local.
  - OpenCode sí funciona porque usa otros servidores (Zen, DeepSeek).
  - `claude.ai` da HTTP 403, que no dice nada: esa página contesta así a lo
    que no es un navegador.
  - `core.autocrlf` es `true` y PowerShell también ve los 2.685 archivos
    cambiados, así que la sospecha del git de la app era falsa. Se le pidió
    ver qué son, sin tocar nada.
- En la pantalla, OpenCode (DeepSeek V4.1 Flash Free) corría el informe de
  seguimientos del SIIFA de Girón, septiembre y octubre. SIIFA no respondía a
  la consulta con filtro de fecha («The read operation timed out»), lo mismo
  que pasó el 24-09.
- **Los 2.685 archivos, resuelto (22-10).** Solo cambiaron los finales de
  línea: `git diff --ignore-cr-at-eol` salió vacío.
  - Son exactamente los archivos de texto del repositorio menos los 80
    `.cmd`, `.bat` y `.ps1` (2.763 − 80).
  - Algo los reescribió con finales de Linux, probablemente OpenCode, y git
    los seguía marcando por el tamaño viejo que tenía guardado.
  - Se arregló en la copia con `core.autocrlf false` y `git add -u`, con un
    control que deshace todo si aparece un cambio de verdad. Quedó
    «Listo: eran solo los finales de linea».
  - La guía (`docs/OPENCODE.md`, sección 1) ahora crea la copia con
    `-c core.autocrlf=false` y trae ese arreglo para otra copia.
- **Cinco archivos nuevos en la copia, sin subir.** `AGENTS claude.md` y
  `BITACORA_OPENCODE\` (`AGENTS.md` y el anexo B, E y F). Yesid se los pidió
  a Claude en el chat normal, no en Code: «se los pedi a claude normal no
  code». Por los nombres («perfil de personas», «índice de chats») pueden
  tener datos personales, así que no se suben sin revisarlos.

#### PENDIENTE

- **Que Claude vea los archivos del PC (22-10).** Yesid: «lo que yo necesito
  es mirar como puedo arreglart el tema de que claude puede mirar mis
  archivos del pc sin tanta vaina».
  - El arreglo de fondo es que Sistemas permita los dominios de Anthropic en
    ese PC. La lista sale de la guía oficial
    (code.claude.com/docs/en/network-config, «Network access requirements»).
  - Se le dio el correo listo para Sistemas, que decide la red del hospital.
  - Cuando lo abran, se comprueba con `curl.exe` contra
    `https://api.anthropic.com/v1/messages`, que debe dar 401 o 405, y se
    abre la sesión local en `D:\motor-glosas\opencode`.
  - Ojo con MP-05: con Anthropic abierto, el motor también vuelve a mandarle
    a Claude los casos complejos, que se pagan.
- **Los 5 archivos que hizo Claude en el chat normal** están sueltos en
  `D:\motor-glosas\opencode`. Hay que decidir si se sacan de la copia (por
  ejemplo, a `D:\motor-glosas\BITACORA_OPENCODE`) o si lo útil, sin datos
  personales, se pasa a `AGENTS.md` o a la bitácora. Decide Yesid.
- **App de escritorio de Claude en el PC:** confirmar si la red del HUS la
  bloquea. Si es así, abrir `api.anthropic.com` y `claude.ai` es cosa de
  Sistemas y de Yesid. Ojo: con eso el motor también vuelve a mandar a Claude
  los casos complejos, que se pagan (MP-05). Y averiguar los 2,685 archivos
  «sin confirmar» de la copia.
- **P-106, para Yesid:**
  - si usa la carpeta `D:\motor-glosas\opencode` u otra;
  - si confirma los modelos de Zen que no guardan datos.
- **Probar en el PC** (mandamiento 12; está en la sección 6 de
  `docs/OPENCODE.md`). Desde la nube no se puede ver:
  - que OpenCode siga instalado y que la red del HUS deje conectar con Zen;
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
  - en los comandos de consola:
    - `ask` para borrar, mover, copiar y sobrescribir;
    - `ask` para `Y:`, `Z:` y `Prime`;
    - `ask` para Python, `.cmd`, `.bat` y `.ps1`, salvo `juntar_bitacora.py` y
      `pytest`;
    - `ask` para `git push`, `pull`, `merge` y `reset --hard`, y para procesos
      y tareas de Windows;
    - `deny` para `push -f/--force` y para las claves.

    Van repetidas bajo `bash` y `shell`, y se comprobaron con una simulación
    de «gana la última regla que coincide».
- `.opencode/commands/arranque.md` y `.opencode/commands/cerrar.md` (nuevos).
- `docs/OPENCODE.md` (nuevo).
- `CLAUDE.md`:
  - renglón «OpenCode comparte esta bitácora», con cómo leer al arrancar las
    ramas `opencode/…` sin fusionar;
  - (22-10) la regla «no tiene acceso al disco D:» vale para la nube; la
    sesión local de la app de escritorio sigue las secciones 3 y 4 de
    `AGENTS.md`.
- `AGENTS.md` y `docs/OPENCODE.md` (22-10): «Claude en la nube» donde decía
  que Claude no ve el PC.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-106 en la sección 7.
- `.gitignore`: lo que OpenCode instala solo en `.opencode/` (`node_modules`,
  `package.json`, `bun.lock`).
