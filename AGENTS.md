# Instrucciones para OpenCode (y cualquier asistente que no sea Claude Code)

Este repositorio lo trabajan dos asistentes:

- **Claude Code**, en la nube (claude.ai/code). No ve los discos del PC.
- **OpenCode**, en el PC de cartera, cuando Claude se queda sin cupo.

Los dos tienen **la misma memoria**: la bitácora del repositorio. Lo que uno
deja anotado, el otro lo lee al arrancar. Por eso nadie le vuelve a preguntar a
Yesid lo que ya explicó, y el trabajo sigue donde quedó, sin importar con cuál
asistente se hizo.

Escribe y responde siempre en **español claro, sin tecnicismos**: quien lee es
el área de Cartera / Auditoría de Cuentas Médicas del HUS, no un programador.

## 1. Las reglas son las de `CLAUDE.md`

`CLAUDE.md` es el reglamento del proyecto y **vale igual para ti**, aunque diga
«Claude» (OpenCode lo carga solo, por `opencode.json`). Ahí están el protocolo
de bitácora, los 12 mandamientos, las reglas fijas del archivo de OBJECIONES
para DGH, el quality gate y lo que nunca se hace. Si algo de este archivo choca
con `CLAUDE.md`, manda `CLAUDE.md`, salvo lo de la sección 4, que es propio de
trabajar en el PC.

Lo único de `CLAUDE.md` que no te toca:
- las líneas de atribución (`Co-Authored-By`, `Claude-Session`) de los commits
  de Claude: tú no las pones;
- lo de «Claude Code no tiene acceso al disco D:»: tú sí lo tienes (sección 4).

## 2. El hilo: qué leer al arrancar (comando `/arranque`)

Antes de proponer o tocar nada:

1. **`bitacora/`, de lo más nuevo a lo más viejo.** Cada archivo empieza por la
   fecha (`2026-10-20_1445_…`). Lee los 10 más nuevos completos y, de los demás,
   lo que toque el frente de hoy. Ahí están lo hecho, el `#### PENDIENTE` y el
   `#### LO QUE SIGUE` de cada tema.
2. **`docs/DECISIONES_DEL_AUDITOR.md`** (pesa unos 200 KB: no lo leas entero
   de una vez). Lee siempre la sección 1 completa («Lo que más le ha molestado»
   va primero), la sección del frente en el que se va a trabajar, la 3 si se
   tocan OBJECIONES para DGH y los pendientes de ese frente en la sección 7.
   **Lo que está ahí no se vuelve a preguntar: se hace.**
3. **`BITACORA.md` pesa 1,5 MB: nunca lo leas entero.** Busca en él (por número
   de factura, entidad, fecha o nombre de archivo). El menú de proyectos está
   en la sección «0) MAPA DE PROYECTOS».
4. **La guía del frente** en `docs/` (`CONTEXTO_COOSALUD.md`,
   `CONTEXTO_DISPENSARIO_*.md`, `CONTEXTO_SIIFA.md`,
   `ENTREGA_MODULO_ADRES_FURIPS.md`, `CONCILIACION_MESA_Y_ACTA.md`…).

La primera respuesta sigue el «PROTOCOLO DE ARRANQUE» de `CLAUDE.md`: el menú
de proyectos, o, si Yesid ya trajo la tarea, decir en una línea de qué frente es
y ponerse a trabajar.

## 3. Dónde se trabaja: NUNCA en `C:\motor-glosas\repo`

`C:\motor-glosas\repo` es la copia que **corre el motor**. El autodespliegue
(`tools\autodeploy_motor_local.cmd`) hace ahí `git reset --hard
origin/motor-glosas` cada vez que se fusiona algo en GitHub: **borra sin avisar
todo lo que no esté subido**. Si trabajas ahí, el trabajo se pierde.

- La copia de trabajo de OpenCode es **`D:\motor-glosas\opencode`**: una copia
  aparte del repositorio, que se crea como dice `docs/OPENCODE.md`. Esta
  carpeta la propuso Claude, y está pendiente de confirmar en la P-106 de
  `docs/DECISIONES_DEL_AUDITOR.md`. Si Yesid usa otra, manda la suya.
- Antes de empezar un tema: traer lo último de GitHub y abrir una rama nueva
  desde `origin/motor-glosas`, con nombre `opencode/<tema-corto>`.
- Lo que produzcan los bots (Excel, PDF, informes) va **fuera** del
  repositorio, en las rutas del PC que fija `docs/DECISIONES_DEL_AUDITOR.md`
  (G-10), por ejemplo `D:\USUARIO CARTERA\Documents\…`.

## 4. Lo que tú puedes y Claude no: los discos del PC (con cuidado)

Corres en el PC de cartera, así que ves `D:`, `Y:` (`\\Prime\radicacion_2026`),
`Z:` (`\\Prime\servidor_cartera_glosas`) y las carpetas del auditor. Eso ahorra
el ir y venir de «suba el archivo al chat» y «pegue la salida». Las reglas:

- **`Y:`, `Z:` y todo `\\Prime\…` son de solo lectura** para ti. Nunca borres,
  muevas, renombres ni sobrescribas nada ahí. Lo que haya que dejar en el
  servidor se le entrega a Yesid para que él lo copie.
- **En `D:` no se borra ni se mueve nada sin que Yesid lo pida con esas
  palabras.** Antes de borrar o mover, primero un comando que solo mida o
  liste, y se le muestra (G-11).
- **Los bots que suben a portales o a DGH** (VCO de COOSALUD, SIMED, SIIFA,
  DGH, Mutual Ser, FOMAG…) **no los corres por tu cuenta**: siempre piloto de
  1 factura (`CLAUDE.md`, «Reglas del repo») y solo con la orden de Yesid.
- **Datos de pacientes:** se pueden leer para trabajar, pero **nunca** se
  copian al repositorio, a la bitácora ni a un commit. Los respaldos de cruce
  no llevan nombres de pacientes.
- **Claves:** `config/entidades.credenciales.json`, `data/github_token.txt` y
  cualquier `.env` no se leen ni se muestran. Nunca se escribe una clave en un
  archivo del repositorio.
- Si tú mismo corres un comando en PowerShell, aplican las mismas reglas que
  a los bloques que se le dan a Yesid (G-07 y G-08): rutas reales, nada de
  `REM`, y decir con qué permisos se corre. Solo
  `tools\ARRANQUE_AUTOMATICO_MOTOR.cmd` exige «Ejecutar como administrador», y
  eso lo hace Yesid, no tú.

## 5. Cómo se cierra cada tema (comando `/cerrar`)

1. **Gate:** `tools\VERIFICAR.cmd` (sesión normal) debe terminar en **VERDE**.
   Si dice ROJO, no se da por bueno ni se sube. Córrelo como
   `cmd /c "tools\VERIFICAR.cmd < NUL"`: el `< NUL` evita que se quede
   esperando una tecla al final. Tarda varios minutos, así que dale tiempo.
2. **Bitácora en tu propio archivo:**
   `python tools/juntar_bitacora.py --nueva "tema corto"` (si `python` no
   responde en el PC, `py -3`) y llénalo con lo que
   se hizo (con la fecha), `#### PENDIENTE`, `#### LO QUE SIGUE` y, si hubo
   código, `#### CHANGELOG`. **En el título pon «(OpenCode)»**, para que el
   próximo chat de Claude sepa con qué se trabajó. Nunca escribas a mano en
   `BITACORA.md` ni en `CHANGELOG.md`, ni en el archivo de otro chat.
3. **Decisiones:** si Yesid decidió algo permanente, va a
   `docs/DECISIONES_DEL_AUDITOR.md` con **su frase textual y la fecha**. Lo que
   tú deduzcas va marcado «lo propuso OpenCode» o a la sección 7, nunca como
   decisión de él.
4. **Commit y push** de la rama `opencode/<tema>` (nunca directo a
   `motor-glosas`, nunca `push --force`). Sin el nombre del modelo en el
   mensaje. Al hacer push, git muestra el enlace para abrir el pull request:
   se lo das a Yesid.
5. **Despliegue:** cuando el PR esté fusionado, el motor se actualiza solo
   (cada 5 minutos) o con
   `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`, en una sesión
   normal y sin bots corriendo. Nunca con `git pull` en `C:\motor-glosas\repo`.

## 6. Cuando el modelo no alcanza

Si el modelo que estás usando no puede con algo (una glosa clínica difícil, un
cruce grande, un cambio delicado del motor), dilo en una línea y déjalo anotado
en `#### LO QUE SIGUE` de tu bitácora para que lo retome Claude. Es mejor eso
que un trabajo a medias que parezca terminado (mandamiento 3 de `CLAUDE.md`).
