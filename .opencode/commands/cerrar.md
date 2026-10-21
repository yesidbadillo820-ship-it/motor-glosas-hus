---
description: Cierra el tema (gate en VERDE, bitácora, commit y push de la rama)
---
Cierra el tema de esta sesión según la sección 5 de `AGENTS.md` y las reglas de
`CLAUDE.md`. Tema (puede venir vacío; si viene vacío, ponle tú un nombre corto
a lo que se hizo): $ARGUMENTS

1. **La rama.** Si estás en `motor-glosas`, crea la rama del tema:
   `git switch -c opencode/<tema-corto>` (minúsculas, con guiones). Nunca se
   sube nada directo a `motor-glosas` y nunca se usa `push --force`.
2. **El gate.** Si cambió algo que no sea `.md` ni `docs/`, corre
   `cmd /c "tools\VERIFICAR.cmd < NUL"` (sesión normal; el `< NUL` evita que
   se quede esperando una tecla al final) y dale tiempo, porque tarda unos
   minutos. Tiene que terminar en **VERDE**. Si sale ROJO, no sigas: muestra
   qué falló y arréglalo, o déjalo anotado como pendiente sin hacer commit
   del código roto.
3. **La bitácora**, en tu propio archivo:
   `python tools/juntar_bitacora.py --nueva "<tema corto>"` (si `python` no
   responde en el PC, usa `py -3` en su lugar). Llénalo como
   dice `bitacora/README.md`, en español claro para el área de Cartera:
   - el título con la fecha y **«(OpenCode)»**, por ejemplo
     `### Validador FURIPS: informe del oficio 01655 (21-10, OpenCode)`;
   - lo que se hizo, con los números y de qué archivo salió cada uno;
   - `#### PENDIENTE`, `#### LO QUE SIGUE` y, si hubo código,
     `#### CHANGELOG`.
   Si ya creaste un archivo para este mismo tema en esta sesión, agrega ahí en
   vez de crear otro. No escribas en `BITACORA.md`, ni en `CHANGELOG.md`, ni en
   el archivo de otro chat.
4. **Decisiones de Yesid.** Si en la sesión decidió algo permanente (un valor,
   un formato, una ruta, algo que no quiere que se le vuelva a preguntar),
   anótalo en `docs/DECISIONES_DEL_AUDITOR.md`, en su frente, con **su frase
   textual y la fecha**. Lo que propusiste tú va marcado «lo propuso
   OpenCode».
5. **Revisa antes del commit** con `git status` y `git diff --stat` que no
   vaya nada con datos de pacientes, ni claves, ni archivos de salida de los
   bots (Excel, PDF o ZIP con datos reales).
6. **Commit y push.** Un mensaje claro en español, sin el nombre del modelo.
   Luego `git push -u origin opencode/<tema-corto>`.
7. **La respuesta a Yesid** en pocas líneas: qué quedó hecho, el resultado del
   gate, el nombre de la rama y el enlace para abrir el pull request que
   mostró git al subir. Termina con lo que queda pendiente.
