### OpenCode del PC de cartera: «No se pudo conectar con Servidor local» (20-10)

No es del Motor: OpenCode es el asistente de programación instalado en el PC de
cartera. Queda anotado para que el próximo chat no repita la investigación.

**Qué pasó:** Yesid mandó un pantallazo de OpenCode en negro, con el aviso «No
se pudo conectar con Servidor local · Reintentando automáticamente…», y pidió
«ayudame a levantar a opencode».

**Cómo se miró:**
- Unos agentes leyeron el código de OpenCode (anomalyco/opencode), su
  documentación y sus issues.
- Yesid corrió un comando de PowerShell que solo lee: versiones, accesos
  directos, procesos y los registros de `%APPDATA%\ai.opencode.desktop\logs`.

**La causa, confirmada con sus datos:**
- Hay **dos OpenCode instalados**:
  - el **viejo**: `C:\Users\cartera\AppData\Local\OpenCode` (registrado como
    1.14.29, de la época Tauri, del 28-04-2026, con servidor `opencode-cli.exe`
    1.3.13);
  - el **nuevo**: `C:\Users\cartera\AppData\Local\Programs\OpenCode`, versión
    1.19.3, en Electron.
- El nuevo **funcionó** el 20-10 de 9:00 a 9:28: su registro dice `server
  ready`.
- El acceso directo del menú Inicio abre el nuevo. **El ícono anclado en la
  barra de tareas abre el viejo**, y ese es el que se quedaba «Reintentando».
- Por qué se cae el servidor del viejo no se comprobó. Lo más probable es que
  no pueda leer los datos (`C:\Users\cartera\.local\share\opencode`) que el
  nuevo ya actualizó.
- La pantalla «No se pudo conectar…» solo existe en la versión 1.x. La 2.x
  (2.1.1, del 20-10) ya no la tiene.

**Lo que se le entregó:**
- Un comando que cierra el OpenCode viejo colgado y abre el nuevo. Se corre en
  sesión normal.
- Los pasos para desanclar el ícono viejo y anclar el nuevo.
- La opción de desinstalar el viejo («OpenCode 1.14.29») sin marcar la casilla
  de borrar los datos de la aplicación, porque esa carpeta la comparte con el
  nuevo. Antes se haría una copia a D:.

**Además:** el disco C: se liberó en el mismo chat (ver
`bitacora/2026-10-20_1503_disco-c-…`).

#### PENDIENTE

- Que Yesid confirme que el OpenCode nuevo abrió y que corrigió el ícono de la
  barra de tareas.
- Que Yesid diga si se desinstala el OpenCode viejo (1.14.29). Antes se le da
  el comando que copia a D: sus datos.
- No se ha pasado a la versión 2.x. Para eso habría que reinstalar desde
  opencode.ai/download. Los issues advierten que la v1 y la v2 comparten la
  base de datos y que los plugins de la 1.0 no funcionan en la 2.0. Decide
  Yesid.

#### LO QUE SIGUE

- Nada más mientras OpenCode abra bien.
