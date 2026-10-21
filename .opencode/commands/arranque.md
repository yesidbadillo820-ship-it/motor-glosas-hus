---
description: Retoma el hilo del proyecto (lee la bitácora y dice dónde quedó todo)
---
Haz el arranque de `AGENTS.md` (sección 2) y el «PROTOCOLO DE ARRANQUE» de
`CLAUDE.md`. Tarea o frente de hoy (puede venir vacío): $ARGUMENTS

1. **Dónde estás, antes de cualquier comando de git.** Mira la carpeta actual.
   - Si es `C:\motor-glosas\repo`, para de una vez. No corras `git fetch`,
     `git switch`, `git merge` ni `git pull`. Dile a Yesid que ahí no se
     trabaja (sección 3 de `AGENTS.md`), que esa copia solo la actualiza
     `tools\autodeploy_motor_local.cmd YA`, y que abra OpenCode en
     `D:\motor-glosas\opencode`.
   - Si es otra carpeta que no sea `D:\motor-glosas\opencode`, avísalo en una
     línea y sigue. La carpeta todavía está por confirmar (P-106).
2. **Qué modelo eres.** Dilo en una línea. Si no es uno de los que, según la
   sección 4 de `docs/OPENCODE.md`, no guardan los datos ni entrenan con ellos,
   avísale a Yesid que lo cambie con `/models` antes de tocar datos de
   pacientes.
3. **Estado de la copia.** Corre `git status --short --branch` y luego
   `git fetch --prune origin`.
   - **Hay algo sin cerrar** si:
     - `git status --short` muestra archivos;
     - la primera línea dice `ahead`;
     - o la rama `opencode/…` no tiene `...origin/` (nunca se subió).

     En ese caso no toques nada. Dile a Yesid qué archivos son y en qué rama,
     y pregúntale si se cierran con `/cerrar` antes de seguir.
   - **Si está limpia,** aunque esté en una rama `opencode/…` ya subida, ponla
     al día con `git switch motor-glosas` y luego
     `git merge --ff-only origin/motor-glosas`.
4. **La bitácora.** Lista `bitacora/` ordenado por nombre (el nombre empieza
   por la fecha) y lee completos los 10 archivos más nuevos.
5. **Lo que otros chats dejaron sin fusionar.** Mira las 8 ramas más recientes
   sin fusionar con
   `git branch -r --no-merged origin/motor-glosas --sort=-committerdate`.
   - De cada una, saca los archivos de bitácora que agregó:
     `git diff --name-only --diff-filter=A origin/motor-glosas...<rama> -- bitacora/`.
   - Léelos con `git show <rama>:<archivo>`.

   Así ves lo que Claude, u otra sesión de OpenCode, dejó a medias aunque su
   PR no se haya fusionado. Si encuentras algo, dilo.
6. **Las decisiones.** Lee la sección 1 de `docs/DECISIONES_DEL_AUDITOR.md`.
7. **La respuesta.**
   - **Si arriba vino una tarea o un frente:**
     - di en una línea de qué frente es (por ejemplo «esto es del frente
       ADRES/FURIPS»);
     - lee la sección de ese frente en `docs/DECISIONES_DEL_AUDITOR.md`, sus
       pendientes en la sección 7 y su guía en `docs/`;
     - resume en 3 a 5 líneas qué quedó pendiente, diciendo de qué archivo de
       la bitácora sale cada cosa;
     - si la tarea es concreta, ponte a trabajar; si no, pregunta por cuál
       pendiente empezar.
   - **Si vino vacío:**
     - saluda y pregunta «¿Sobre qué proyecto vamos a trabajar hoy?», con el
       menú de «0) MAPA DE PROYECTOS» de `BITACORA.md` (número, nombre y una
       línea). Busca esa sección; no leas el archivo entero;
     - debajo, pon «Lo último que se trabajó»: los 5 temas más nuevos de la
       bitácora, cada uno con su pendiente principal.

No inventes pendientes ni decisiones: cada cosa que digas debe salir de un
archivo que puedas nombrar.
