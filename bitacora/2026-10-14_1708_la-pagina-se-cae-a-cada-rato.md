### La página se cae a cada rato: el motor trabado se repone solo y deja dicho dónde se trabó (14-10)

**Lo que reportó Yesid (14-10, 4:57 p. m.):** la página daba «Puerta de enlace
incorrecta, 502» de Cloudflare, y «ACTUALIZAR_PAGINA» decía «No se pudo
consultar GitHub». Después: «ES LO QUE DIGO QUE LA PAGINA SE ME ESTA CAYENDO A
CADA RATO. Y NECESITO HACER ALGO AL RESPECTO».

**Lo que mostró el PC** (comandos de solo lectura que corrió Yesid):

- El túnel de Cloudflare estaba bien, corriendo desde el 13-10 a las 7:40 a. m.
- El motor tenía el puerto 8080 abierto pero no aceptaba ni una conexión: ni
  /health contestaba («No es posible conectar con el servidor remoto»). Usaba
  3 MB de memoria, cuando un motor que trabaja usa cientos. El bucle que
  atiende todas las peticiones estaba parado.
- Ese motor había arrancado a las 3:54 p. m., con el autodespliegue «YA» que
  trajo el #966 (robots del SIMED, sin cambios en el motor). El código del
  motor es el mismo que corrió la batería de la IA de ese día sin caerse.
- El vigilante del PC solo revive al motor cuando el proceso se cierra, no
  cuando se traba. Por eso la página quedó caída hasta que se cerró el motor a
  mano.
- «ACTUALIZAR_PAGINA», cuando GitHub no contesta, se despedía sin mirar el
  motor: justo el bot que debía revivir la página no hacía nada.
- El autodespliegue de las 4:54 y las 4:59 tampoco pudo consultar GitHub, y
  falló al instante (no a los 3 minutos), aunque el PC sí llega a github.com.
  Se pidió el error exacto de `git fetch`.

**Lo que quedó:**

- **Vigía del bucle** (`app/services/vigia_del_bucle.py`). Cada 5 s el motor se
  reporta. Si pasa 90 s sin reportarse:
  - escribe en `data\bucle_trabado.log` el renglón del código donde estaba
    parado cada hilo;
  - se cierra, y el vigilante lo levanta en 5 s.

  Lo hace aunque el motor esté atascado en una expresión regular o en una
  lectura de red: lo hace Python mismo (`faulthandler`), no el código del
  motor. Al arrancar, si quedó el registro de una trabada, lo guarda con la
  hora en el nombre (`bucle_trabado_AAAAMMDD_HHMMSS.log`) y lo anuncia en
  `servidor.log`. Así la próxima caída dura un par de minutos y dice su causa,
  en vez de quedarse caída hasta que alguien la note. No corre en las pruebas,
  en los arneses ni en la batería (DISABLE_SCHEDULERS).
- **«ACTUALIZAR_PAGINA» revisa el motor aunque GitHub no conteste.** Si el motor
  no contesta, lo reinicia con la versión que ya tiene el PC, y al final dice
  «La página volvió, con la versión que ya tenía el PC» (no «la versión
  nueva»). Todo lo nuevo va debajo del `git reset`, por la regla del byte: el
  bot que corre hoy en el PC (2b9e4688) retoma bien en el archivo nuevo.

#### PENDIENTE

- **La causa de la trabada no está confirmada.** Se pidió a Yesid lo último de
  `data\servidor.log`, el error de `git fetch`, el disco libre y la memoria
  libre. Con el vigía, la próxima trabada queda escrita en
  `data\bucle_trabado_*.log`: ese archivo dice la causa.
- Por qué el `git fetch` del PC falla al instante (¿un candado `.lock`
  olvidado en `.git`?).
- El repositorio del PC está en la rama `claude/kind-volta-ce0hgq` y no en
  `motor-glosas`. El código es el correcto, porque el autodespliegue lo deja
  igual a `motor-glosas`, pero el nombre de la rama no cuadra.
- Si el PC se suspende, al despertar el vigía puede contar ese tiempo como
  trabada y reiniciar el motor una vez. No hace daño, pero queda anotado.

#### LO QUE SIGUE

- Después de fusionar: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal). Si GitHub sigue sin contestar desde el PC, primero hay que
  arreglar eso: el arreglo no llega al PC sin GitHub.
- Cuando vuelva a caerse, mandar `data\bucle_trabado_*.log`: ahí está el
  renglón que la trabó.

#### CHANGELOG

- `app/services/vigia_del_bucle.py` (nuevo): `arrancar`, `detener`, `activo`,
  `guardar_la_trabada_anterior`; `faulthandler.dump_traceback_later(90,
  exit=True)` que se reinicia cada 5 s desde el bucle.
- `app/main.py`: el arranque enciende el vigía, justo antes del `yield`, y el
  cierre lo apaga.
- `tools/ACTUALIZAR_PAGINA.cmd`: sin GitHub va a `:nogit`, que revisa
  `/health` y reinicia si no contesta. Lo de arriba del reset mide lo mismo
  (5970 bytes).
- Pruebas nuevas:
  - `tests/test_services/test_el_motor_trabado_se_levanta_solo.py`: un motor
    de mentira trabado con `time.sleep` y con una expresión regular. Se cierra
    solo y el registro nombra la función. Uno que atiende no se cierra.
  - `tests/test_tools/test_actualizar_pagina.py::TestSinGitHubIgualRevisaElMotor`.
