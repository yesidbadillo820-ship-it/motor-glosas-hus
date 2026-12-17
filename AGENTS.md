# Instrucciones para OpenCode (y cualquier asistente que no sea Claude Code)

Este repositorio lo trabajan dos asistentes:

- **Claude Code**, en la nube (claude.ai/code), que no ve los discos del PC, o
  en la app de escritorio del PC (desde el 22-10-2026), que sí los ve.
- **OpenCode**, en el PC de cartera, cuando Claude se queda sin cupo.

Los dos tienen **la misma memoria**: la bitácora del repositorio. Lo que uno
deja anotado, el otro lo lee al arrancar. Por eso nadie le vuelve a preguntar a
Yesid lo que ya explicó, y el trabajo sigue donde quedó, sin importar con cuál
asistente se hizo.

Escribe y responde siempre en **español claro, sin tecnicismos**: quien lee es
el área de Cartera / Auditoría de Cuentas Médicas del HUS, no un programador.

## 1. Las reglas son las de `CLAUDE.md`

`CLAUDE.md` es el reglamento del proyecto y **vale igual para ti**, aunque diga
«Claude». OpenCode lo carga solo, por `opencode.json`. Ahí están:
- el protocolo de bitácora;
- los 12 mandamientos;
- las reglas fijas del archivo de OBJECIONES para DGH;
- el quality gate;
- lo que nunca se hace.

Si algo de este archivo choca con `CLAUDE.md`, manda `CLAUDE.md`. La excepción
son las secciones 2 a 5 de este archivo, que son propias de trabajar en el PC.

Lo de `CLAUDE.md` que para ti cambia:
- **«Lee primero `BITACORA.md`»:** pesa 1,5 MB, así que no se lee entero. Se
  busca en él (sección 2).
- **«Los comandos arrancan con `cd C:\motor-glosas\repo`» (G-07):** para ti vale
  solo para *correr* un bot ya fusionado sobre datos reales. Ahí no se edita
  nada ni se usa git (sección 3).
- **«Claude Code no tiene acceso al disco D:»:** tú sí lo tienes (sección 4).
- **Las líneas de atribución de los commits de Claude** (`Co-Authored-By`,
  `Claude-Session`): tú no las pones.

## 2. El hilo: qué leer al arrancar (comando `/arranque`)

Antes de proponer o tocar nada:

1. **`bitacora/`, de lo más nuevo a lo más viejo.** Cada archivo empieza por la
   fecha (`2026-10-20_1445_…`). Lee completos los 10 más nuevos y, de los
   demás, lo que toque el frente de hoy. Cada tema trae lo hecho, su
   `#### PENDIENTE` y su `#### LO QUE SIGUE`. Lee también lo de las ramas sin
   fusionar, como dice `/arranque`.
2. **`docs/DECISIONES_DEL_AUDITOR.md`.** Pesa unos 200 KB, así que no lo leas
   entero de una vez. Lee siempre:
   - la sección 1 completa, empezando por «Lo que más le ha molestado»;
   - la sección del frente en el que se va a trabajar;
   - la 3, si se tocan OBJECIONES para DGH;
   - los pendientes de ese frente en la sección 7.

   **Lo que está ahí no se vuelve a preguntar: se hace.**
3. **`BITACORA.md` pesa 1,5 MB: nunca lo leas entero.** Busca en él por número
   de factura, entidad, fecha o nombre de archivo. El menú de proyectos está en
   la sección «0) MAPA DE PROYECTOS».
4. **La guía del frente** en `docs/`: `CONTEXTO_COOSALUD.md`,
   `CONTEXTO_DISPENSARIO_*.md`, `CONTEXTO_SIIFA.md`,
   `ENTREGA_MODULO_ADRES_FURIPS.md`, `CONCILIACION_MESA_Y_ACTA.md`…

La primera respuesta sigue el «PROTOCOLO DE ARRANQUE» de `CLAUDE.md`. O se
muestra el menú de proyectos, o, si Yesid ya trajo la tarea, se dice en una
línea de qué frente es y se pone a trabajar.

## 3. Dónde se trabaja: NUNCA se edita en `C:\motor-glosas\repo`

`C:\motor-glosas\repo` es la copia que **corre el motor**. Cada vez que se
fusiona algo en GitHub, el autodespliegue (`tools\autodeploy_motor_local.cmd`)
hace ahí `git reset --hard origin/motor-glosas` y **borra sin avisar todo lo que
no esté subido**. Además, un `git pull` o un `git merge` hecho a mano ahí deja
el código nuevo en el disco, pero el motor sigue corriendo con el viejo (G-09).

- **En `C:\motor-glosas\repo`** no se edita, no se hace commit y no se corre
  git. Solo se *corren* los bots ya fusionados y desplegados, desde
  `cd C:\motor-glosas\repo` (G-07). Ese repositorio se actualiza únicamente con
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`, que lo corre
  Yesid en una sesión normal y sin bots corriendo.
- **La copia de trabajo de OpenCode es `D:\motor-glosas\opencode`.** Es una
  copia aparte del repositorio y se crea como dice `docs/OPENCODE.md`. La
  propuso Claude y falta que Yesid la confirme (P-106 de
  `docs/DECISIONES_DEL_AUDITOR.md`). Si usa otra, manda la suya.
- **Lo que se programa** se prueba en esa copia. No se usa para una entrega
  real hasta que esté fusionado y desplegado.
- **Cada tema va en su rama**, `opencode/<tema-corto>`, sacada de
  `origin/motor-glosas`. Nunca se sube nada directo a `motor-glosas`.
- **Lo que produzcan los bots** (Excel, PDF, informes) va **fuera** del
  repositorio, en las rutas del PC que fija `docs/DECISIONES_DEL_AUDITOR.md`
  (G-10), por ejemplo `D:\USUARIO CARTERA\Documents\…`.

## 4. Lo que tú puedes y Claude en la nube no: los discos del PC (con cuidado)

Corres en el PC de cartera, así que ves:
- `D:`;
- `Y:` (`\\Prime\radicacion_2026`);
- `Z:` (`\\Prime\servidor_cartera_glosas`);
- las carpetas del auditor.

Eso ahorra el ir y venir de «suba el archivo al chat» y «pegue la salida». Las
reglas:

- **`Y:`, `Z:` y todo `\\Prime\…` son de solo lectura** para ti. Nunca borres,
  muevas, renombres ni sobrescribas nada ahí. Lo que haya que dejar en el
  servidor se le entrega a Yesid para que él lo copie.
- **En `D:` no se borra ni se mueve nada sin que Yesid lo pida con esas
  palabras.** Antes de borrar o mover, primero va un comando que solo mida o
  liste, y se le muestra el resultado (G-11).
- **Los bots que suben a portales o a DGH no los corres por tu cuenta.** Son
  los de VCO de COOSALUD, SIMED, SIIFA, DGH, Mutual Ser, FOMAG… Siempre va
  primero el piloto de 1 factura (`CLAUDE.md`, «Reglas del repo»), y solo con
  la orden de Yesid.
- **Datos de pacientes.** Antes de abrir un archivo con datos de pacientes,
  confirma que el modelo en uso es uno de los que, según la sección 4 de
  `docs/OPENCODE.md`, no guardan los datos ni entrenan con ellos. Si no lo es,
  o no sabes qué modelo eres, no lo abras y díselo a Yesid. Esos datos se
  pueden leer para trabajar, pero **nunca** se copian al repositorio, a la
  bitácora ni a un commit. Los respaldos de cruce no llevan nombres de
  pacientes.
- **Claves.** `config/entidades.credenciales.json`, `data/github_token.txt` y
  cualquier `.env` no se leen ni se muestran, ni con la herramienta de lectura
  ni con un comando. No corras búsquedas de texto en todas las subcarpetas
  (`findstr /s`, `Select-String -Recurse`) fuera de `app/`, `tools/`, `tests/`
  y `docs/`. Nunca se escribe una clave en un archivo del repositorio.
- **Los comandos de PowerShell** que corras tú siguen las mismas reglas que
  los bloques que se le dan a Yesid (G-07 y G-08): rutas reales, nada de
  `REM`, y decir con qué permisos se corre. Solo
  `tools\ARRANQUE_AUTOMATICO_MOTOR.cmd` exige «Ejecutar como administrador», y
  eso lo hace Yesid, no tú.

## 5. Cómo se cierra cada tema (comando `/cerrar`)

`/cerrar` trae el paso a paso. Lo esencial:

1. **Bitácora en tu propio archivo.** Se crea con
   `python tools/juntar_bitacora.py --nueva "tema corto"`; si `python` no
   responde en el PC, con `py -3`. Lleva:
   - lo que se hizo, con la fecha y con «(OpenCode)» en el título;
   - `#### PENDIENTE` y `#### LO QUE SIGUE`;
   - `#### CHANGELOG`, si hubo código.

   Así el próximo chat de Claude sabe con qué se trabajó. Nunca escribas a
   mano en `BITACORA.md` ni en `CHANGELOG.md`, ni en el archivo de otro chat.
2. **Decisiones.** Si Yesid decidió algo permanente, va a
   `docs/DECISIONES_DEL_AUDITOR.md` con **su frase textual y la fecha**. Lo que
   tú deduzcas va marcado «lo propuso OpenCode» o a la sección 7, nunca como
   decisión de él.
3. **Gate.** Se corre `tools\VERIFICAR.cmd` con el comando exacto de
   `/cerrar`, y con un tiempo límite de 20 minutos para la consola. Si no se le
   da ese tiempo, OpenCode lo corta a los pocos minutos. El resultado es la
   palabra **VERDE** o **ROJO** del final. El código de salida no sirve: el
   .cmd termina en `pause` y sale siempre con 0. Si no aparece ninguna de las
   dos palabras, **no es VERDE**.
4. **Commit y push** de la rama del tema:
   - se agrega archivo por archivo y se lee el diff antes del commit;
   - nunca `push --force`;
   - el mensaje no lleva el nombre del modelo.

   Si quedó en ROJO y no lo pudiste arreglar, igual se sube. El mensaje dice
   «EN ROJO — no fusionar», y la bitácora explica qué falla para que Claude lo
   retome desde la rama.
5. **Pull request**, solo si hay código, el gate dio VERDE y todo está listo para
   fusionar (G-77: al 100 %, nunca antes), en borrador hacia `motor-glosas`. Una
   nota de bitácora sola no lleva PR propio (`CLAUDE.md`): se sube la rama y
   Claude la lee al arrancar.
6. **Despliegue.** Cuando el PR esté fusionado, el motor se actualiza solo
   (cada 5 minutos) o con
   `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`, en una sesión
   normal y sin bots corriendo.

## 6. Cuando el modelo no alcanza

Si el modelo que estás usando no puede con algo (una glosa clínica difícil, un
cruce grande, un cambio delicado del motor), dilo en una línea y déjalo anotado
en `#### LO QUE SIGUE` de tu bitácora para que lo retome Claude. Es mejor eso
que un trabajo a medias que parezca terminado (mandamiento 3 de `CLAUDE.md`).
