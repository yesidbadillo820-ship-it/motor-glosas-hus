### Graphify: lo del video, instalado y medido con el código del motor (23-11)

**Qué pidió Yesid (23-11).** Subió un video de 55 segundos («Esta herramienta gratis hace que
Claude gaste hasta 70 veces menos») y escribió: «mira este video e instala las dependencias
correspondientes».

**Lo que dice el video.** Claude lo vio en cuadros y pasó el audio a texto en el contenedor, sin
servicios externos.
- Graphify lee la carpeta una vez y arma un mapa de qué va con qué. Claude consulta el mapa en
  vez de leerse todo.
- En las pruebas del autor, con 52 archivos, cada pregunta gastó 71 veces menos. Con una carpeta
  pequeña se ahorra poco.
- Para instalarlo: pegarle a Claude Code el enlace `github.com/Graphify-Labs/graphify` y decirle
  «instálamelo».
- Termina con publicidad de un curso con descuento de Black Friday.

**Lo que se comprobó antes de instalar:**
- **El paquete oficial es `graphifyy`, con doble «y».** Lo dice el README, y en PyPI apunta al
  mismo repositorio. Los otros `graphify…` de PyPI no son de ellos.
- **Licencia Apache-2.0.** El README dice que no tiene telemetría y que el código se lee en el
  equipo, sin IA.
- **Sacan una versión casi a diario.** La de hoy (0.9.118) salió hora y media antes. Se instaló la
  0.9.104, con todo lo que trae tal como estaba el 09-11, dos semanas atrás.

**Lo que se instaló:**
- En el contenedor de esta sesión:
  - el programa, con `uv tool install graphifyy==0.9.104`;
  - la habilidad `/graphify`, con `graphify install`. Quedó en el usuario, con un `CLAUDE.md` de
    usuario.

  Nada se escribió dentro del repositorio.
- **En el entorno «glosas» de la nube, con la aprobación de Yesid,** quedó una línea de arranque
  que instala solo el programa, en la misma versión, en cada sesión nueva. Si PyPI no responde,
  la sesión arranca igual.
  - La habilidad no va en el arranque, por lo que se explica abajo.
  - No está probado hasta que arranque una sesión nueva en ese entorno.

**La medición con el código del motor (caso real, sin IA y sin agentes).**
- **El mapa:** 2.502 archivos de código, 71.646 piezas y 169.168 relaciones, en unos 4 minutos.
  Quedó en la carpeta temporal del chat, fuera del repositorio.
- **Su propia prueba dice «2.910 veces menos».** Pero compara contra leerse el repositorio entero
  (unos 4,8 millones de tokens) en cada pregunta, cosa que nunca se hace. Con esa misma cuenta
  salen los «71 veces» del video.
- **Contra lo que se hace de verdad,** que es buscar con grep:
  - **¿Quién usa `verificar_reglas`?** Graphify contestó en 2,1 KB: la definición y los 16 bots
    de OBJECIONES que la llaman, cada uno con su renglón (la misma lista que da el código). Con
    grep fueron 7,3 KB.
  - **¿Quién usa el `en_juego` de `relacionar.py`?** Graphify contestó en 0,7 KB, con los 4
    llamados exactos. Además separó las dos funciones que tienen ese nombre. Con grep fueron 4 KB,
    con las dos mezcladas.
  - **La misma pregunta en palabras salió con ruido:** 6,8 KB, cortada en 50 de 299 piezas y con
    cosas de otras carpetas.
- **Lo que concluyó Claude:** ahorra de 3 a 5 veces en las preguntas de «quién llama a qué», que
  son una parte chica del cupo. No 70 veces.

**Lo que no cuadra (mandamiento 8):**
- **La habilidad `/graphify .` sobre todo el repositorio manda agentes** a leer los documentos (las
  662 notas `.md`, con la bitácora). Eso choca con la G-38 y gastaría mucho cupo. Además, cada vez
  que se invoca carga 50 KB de instrucciones, unos 13.000 tokens.
- **Si en el equipo está `GEMINI_API_KEY`, Graphify manda los documentos a Gemini.** Por eso se
  corre siempre con `--code-only` y con `GRAPHIFY_BACKEND=none`.
- **Nunca sobre carpetas con datos de pacientes** (regla 7 de Guane).
- **No en `C:\motor-glosas\repo`:** `graphify claude install`, `--project` y `hook install`
  escriben dentro del proyecto (en `CLAUDE.md`, en los ganchos y en `.git`).
- **Graphify Cloud y su MCP en línea suben el código** a sus servidores: no se usan.

**En el PC ya funciona (23-11, más tarde).** Yesid corrió los comandos en el PC de cartera:
- el programa quedó aparte, en `D:\USUARIO CARTERA\Documents\GRAPHIFY\venv`;
- el mapa del motor está en `D:\USUARIO CARTERA\Documents\GRAPHIFY\MAPA_MOTOR`;
- `explain "verificar_reglas"` dio allá lo mismo que en la nube.

Después preguntó: «esto tambien se puede usar en el chat de claude?». Se le contestó que sí,
de tres formas:
- **En el chat de Claude Code en la nube:** ya está, y desde la próxima sesión se instala solo.
- **En cualquier chat:** se corre el comando en PowerShell y se pega el resultado.
- **En el chat de la app de escritorio de Claude en ese PC,** conectado como servidor MCP local.
  No sirve en el navegador ni en el celular.
  - Se instala la parte MCP (`graphifyy[mcp]==0.9.104`) en la misma carpeta del programa.
  - Un pequeño programa en Python, que se pega en PowerShell, agrega `graphify-motor` a la
    configuración de la app (`%APPDATA%\Claude\claude_desktop_config.json`, la ruta de la guía
    oficial de MCP). También la agrega en la copia de la versión de la tienda, si existe.
  - Antes de escribir guarda un respaldo con fecha. Lo demás de la configuración no se toca, y
    si el archivo está dañado no lo modifica.

**Lo que se probó aquí, antes de dárselo:**
- El servidor MCP arranca en 5 segundos, ocupa unos 260 MB de memoria y trae 10 herramientas.
  `get_node` y `get_neighbors` contestaron bien sobre `verificar_reglas`.
- El programa de la configuración se probó en cuatro casos y en los cuatro hizo lo debido:
  - sin archivo: lo crea;
  - con preferencias y otro servidor: los conserva y le quita la marca BOM, que la app no lee;
  - con la copia de la tienda: arregla las dos;
  - con el archivo dañado: no lo toca.
- Rehacer el mapa con el código igual tardó 54 segundos, contra 164 la primera vez, porque solo
  vuelve a leer lo que cambió.

**Costos que se le dijeron:**
- Mientras esté conectado, cada chat de la app carga la lista de sus herramientas, unos 1.500
  tokens, aunque no la use.
- El mapa no se pone al día solo: hay que volver a correr el comando del mapa.

**El paso 2 en el PC (23-11).** Por el pantallazo de Yesid, el programa de la configuración dijo
`LISTO` en `C:\Users\cartera\AppData\Roaming\Claude\claude_desktop_config.json`, una sola vez: es
la versión normal de la app, no la de la tienda.
- La app de escritorio sí abre en el PC de cartera. Tenía varias terminales corriendo, con el bot
  del SIIFA, y una sesión local de Claude Code trabajando, en «Máx» y con «Ultracode».
- Lo que se anotó el 29-10, que la red del HUS no dejaba arrancar las sesiones locales, ya no es
  así.
- No se reinició la app porque eso cortaba lo que estaba corriendo.

#### PENDIENTE

- **Reiniciar la app de escritorio cuando terminen sus terminales,** y ver que `graphify-motor`
  aparezca en Configuración → Desarrollador.
- **Lo que más cupo ahorraría sigue sin decidir:** que el arranque lea solo el «0) MAPA» y la
  carpeta `bitacora/`, y no los 27.217 renglones de `BITACORA.md`. Es la propuesta del 29-10.

#### LO QUE SIGUE

- **Cuando un cambio toque varios bots,** armar el mapa con
  `graphify extract <repo> --code-only --out <carpeta temporal>` y `GRAPHIFY_BACKEND=none`. Después,
  preguntar con `graphify explain` o `graphify affected` en vez de leer archivos enteros.
