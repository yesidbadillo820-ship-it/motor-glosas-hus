---
description: Retoma el hilo del proyecto (lee la bitácora y dice dónde quedó todo)
---
Haz el arranque de `AGENTS.md` (sección 2) y el «PROTOCOLO DE ARRANQUE» de
`CLAUDE.md`. Tarea o frente de hoy (puede venir vacío): $ARGUMENTS

1. **Estado de la copia.** Corre `git status --short --branch` y luego
   `git fetch origin`.
   - Si hay cambios sin subir o una rama `opencode/…` sin cerrar, no toques
     nada: dile a Yesid qué archivos son y en qué rama, y pregúntale si se
     cierran con `/cerrar` antes de seguir.
   - Si la copia está limpia, ponla al día:
     `git switch motor-glosas` y `git merge --ff-only origin/motor-glosas`.
   - Si la carpeta es `C:\motor-glosas\repo`, para de una vez y dile que ahí
     no se trabaja (sección 3 de `AGENTS.md`).
2. **La bitácora.** Lista `bitacora/` ordenado por nombre (empieza por la
   fecha) y lee completos los 10 archivos más nuevos.
3. **Lo que otros chats dejaron sin fusionar.** Mira las 8 ramas más
   recientes sin fusionar:
   `git branch -r --no-merged origin/motor-glosas --sort=-committerdate`.
   De cada una, los archivos nuevos de la bitácora
   (`git diff --name-only origin/motor-glosas...<rama> -- bitacora/`), y
   léelos con `git show <rama>:<archivo>`. Así ves lo que Claude dejó a medias
   aunque su PR no se haya fusionado. Dilo si encuentras alguno.
4. **Las decisiones.** Lee la sección 1 de `docs/DECISIONES_DEL_AUDITOR.md`.
5. **La respuesta:**
   - Si arriba vino una tarea o un frente: di en una línea de qué frente es
     (por ejemplo «esto es del frente ADRES/FURIPS»). Lee la sección de ese
     frente en `docs/DECISIONES_DEL_AUDITOR.md`, sus pendientes en la sección
     7 y su guía en `docs/`. Luego resume en 3 a 5 líneas qué quedó pendiente,
     diciendo de qué archivo de la bitácora sale cada cosa. Si la tarea es
     concreta, ponte a trabajar; si no, pregunta por cuál pendiente empezar.
   - Si vino vacío: saluda y pregunta «¿Sobre qué proyecto vamos a trabajar
     hoy?» con el menú de «0) MAPA DE PROYECTOS» de `BITACORA.md` (número,
     nombre y una línea; busca esa sección, no leas el archivo entero). Debajo,
     «Lo último que se trabajó»: los 5 temas más nuevos de la bitácora, cada
     uno con su pendiente principal.

No inventes pendientes ni decisiones: cada cosa que digas debe salir de un
archivo que puedas nombrar.
