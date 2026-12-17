---
description: Cierra el tema (bitácora, gate en VERDE, commit y push de la rama)
---
Cierra el tema de esta sesión según la sección 5 de `AGENTS.md` y las reglas de
`CLAUDE.md`. El tema puede venir vacío; si viene vacío, ponle tú un nombre
corto a lo que se hizo. Tema: $ARGUMENTS

1. **La rama.** Mira `git status -sb`.
   - Si estás en `motor-glosas`, crea la rama del tema:
     `git switch -c opencode/<tema-corto>` (minúsculas, con guiones).
   - Si estás en una rama `opencode/…` de **otro** tema ya subido, no metas
     este tema ahí. Corre `git stash`, luego
     `git switch -c opencode/<tema-corto> origin/motor-glosas` y luego
     `git stash pop`.
   - Si estás en la rama de este mismo tema, sigue en ella.
2. **La bitácora**, en tu propio archivo. Se crea con
   `python tools/juntar_bitacora.py --nueva "<tema corto>"`; si `python` no
   responde en el PC, usa `py -3` en su lugar. Llénalo como dice
   `bitacora/README.md`, en español claro para el área de Cartera:
   - el título con la fecha y **«(OpenCode)»**, por ejemplo
     `### Validador FURIPS: informe del oficio 01655 (21-10, OpenCode)`;
   - lo que se hizo, con los números y el archivo de donde salió cada uno;
   - `#### PENDIENTE`, `#### LO QUE SIGUE` y, si hubo código,
     `#### CHANGELOG`.

   Si en esta sesión ya creaste un archivo para este mismo tema, escribe en
   ese, debajo de los rótulos que ya tiene, sin repetirlos. No escribas en
   `BITACORA.md`, ni en `CHANGELOG.md`, ni en el archivo de otro chat.
3. **Decisiones de Yesid.** Si en la sesión decidió algo permanente (un valor,
   un formato, una ruta, algo que no quiere que se le vuelva a preguntar),
   anótalo en `docs/DECISIONES_DEL_AUDITOR.md`, en su frente, con **su frase
   textual y la fecha**. Lo que propusiste tú va marcado «lo propuso
   OpenCode».
4. **El gate.**
   - **Si cambió algo que no sea `.md` ni `docs/`,** corre exactamente:
     `powershell -NoProfile -Command "cmd /c 'tools\VERIFICAR.cmd < NUL'"`.
     Dale a la herramienta de consola un tiempo límite de 1200000 ms (20
     minutos); sin eso, OpenCode lo corta a los pocos minutos. El `< NUL`
     evita que se quede esperando una tecla al final.
   - **El resultado es la palabra VERDE o ROJO del final.** El código de
     salida no sirve: el .cmd termina en `pause` y sale siempre con 0. Si el
     comando se cortó o no aparece ninguna de las dos palabras, **no es
     VERDE**: córrelo otra vez con más tiempo.
   - **Si solo cambiaron `.md` o `docs/`,** corre por lo menos
     `python -m pytest tests/test_tools/test_la_bitacora_no_choca.py -q` (o
     con `py -3`). Revisa la forma de tu archivo de bitácora y tiene que pasar.
   - **Si sale ROJO,** muestra qué falló y trata de arreglarlo. Si no puedes,
     no lo des por bueno, pero tampoco lo dejes solo en el PC, donde Claude no
     lo ve. Sigue los pasos 5 y 6 con el mensaje
     «EN ROJO — no fusionar: <qué falla>». En `#### LO QUE SIGUE` de la
     bitácora pon qué prueba falla y por qué.
5. **Revisa antes del commit.**
   - Agrega archivo por archivo con `git add <ruta>`; nunca `git add -A` ni
     `git add .`.
   - Nunca se agregan Excel, PDF, ZIP ni CSV con datos reales.
   - Corre `git diff --cached --stat` y `git diff --cached`, el completo y no
     solo el resumen. Léelo buscando nombres de pacientes, cédulas, números de
     historia, claves o tokens. Si aparece alguno, sácalo con
     `git restore --staged <ruta>` y corrígelo.
6. **Commit y push.**
   - Un mensaje claro en español, sin el nombre del modelo. Luego
     `git push -u origin HEAD`, que sube la rama en la que estás, con su
     nombre. Nunca `--force`.
   - Si git contesta «Author identity unknown» o «Please tell me who you are»,
     no inventes nombre ni correo. Pídeselos a Yesid y ponlos solo en esta
     copia con `git config user.name "…"` y `git config user.email "…"`, sin
     `--global`.
7. **El pull request y la respuesta a Yesid**, en pocas líneas.
   - **Si hay código, el gate dio VERDE y todo está listo para fusionar** (G-77: al
     100 %, nunca antes): abre el PR en borrador hacia `motor-glosas`:
     - si `gh` está instalado y con sesión, con
       `gh pr create --draft --base motor-glosas`;
     - si no, dale el enlace que mostró git al subir y dile que lo cree con
       «Create draft pull request».
   - **Si solo se subió bitácora o `docs/`:** no lleva PR propio
     (`CLAUDE.md`, «Una nota de bitácora no justifica un PR propio»). Dile el
     nombre de la rama: Claude la lee al arrancar.
   - **Si quedó en ROJO:** no le des enlace de PR. Dile el nombre de la rama y
     qué falla.

   Termina con lo que queda pendiente.
