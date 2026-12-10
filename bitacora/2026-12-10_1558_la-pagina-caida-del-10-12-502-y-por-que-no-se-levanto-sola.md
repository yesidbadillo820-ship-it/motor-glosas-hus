### La página caída del 10-12 (502) y por qué no se levantó sola (10-12)

**Lo que reportó Yesid (10-12, 3:49 p. m.):** la página
`iaglosassinac.help/preauditoria` daba «Bad gateway, Error code 502» de
Cloudflare, con «Host: Error». Pidió: «ayudame a levantar la pagina» y
«rapido».

**Primero se descartó el código.** Desde la nube se arrancó aquí la misma
versión que tenía el PC (7924a77d, el #1501), y contestó «ok» en unos 18
segundos. Ese día no hubo cambios en el arranque ni en la base (`alembic/`,
`app/main.py`, `app/arranque/`, `requirements.txt`). La falla era del PC, no
del código.

**Cómo se levantó.** Yesid corrió en el PC, con la sesión normal:
`cd C:\motor-glosas\repo` y `cmd /c tools\ACTUALIZAR_PAGINA.cmd`.

- El bot encontró el código al día. Le preguntó al motor si contestaba, no
  contestó y lo reinició (`autodeploy.log`, 3:53:34 p. m.).
- El motor nuevo (PID 18164) terminó de arrancar a las 3:53:54 p. m. A las
  3:54 p. m. ya entregó `/preauditoria` con «200 OK» a una conexión de
  internet. La página volvió.

**Lo que mostró el PC** (`ESTADO_MOTOR` y las últimas líneas de los
registros):

- A las 3:39 p. m. el motor ya estaba lento: tres consultas de
  `/sistema/version` tardaron 4,8 s cada una y terminaron en el mismo
  instante.
- De 3:39:36 a 3:53:34 p. m. el motor **no escribió una sola línea** en
  `data\servidor.log`, aunque la página le pregunta la versión todo el tiempo.
  No contestó nada en 14 minutos. El 502 de la pantalla de Yesid (3:48 p. m.)
  cae en ese hueco.
- El túnel de Cloudflare estaba bien (un túnel caído da «Error 1033», no 502).

**Por qué no se levantó sola.** Las tres protecciones automáticas miran otra
cosa:

1. **El vigilante** (`servidor_motor_local.cmd`) revive el motor cuando el
   programa se cierra, y no se cerró.
2. **El vigía del bucle** (14-10) cierra el motor si se congela 90 segundos
   seguidos, y deja escrito dónde. No actuó:
   - `data\bucle_trabado.log` quedó vacío;
   - al arrancar, el motor nuevo no avisó de ninguna trabada anterior, y
     avisa cuando la hay.
3. **El autodespliegue de cada 5 minutos** pasó a las 3:44, 3:48 y 3:49 p. m.
   Su red de seguridad solo revisa que el programa del motor **exista**, no
   que **conteste**. Lo vio vivo y no hizo nada.

Solo `ACTUALIZAR_PAGINA.cmd` le pregunta al motor si contesta, y se corre a
mano. Por eso la página quedó caída hasta que alguien lo notó, como el 14-10.

**Dos cosas más que mostró `ESTADO_MOTOR`:**

- **La copia de seguridad del 10-12 a las 9:00 a. m. no terminó.** El código
  3221225786 (0xC000013A) es el que deja Windows cuando se cierra la ventana o
  se oprime Ctrl + C. La tarea `MotorGlosas_Backup` corre «solo con sesión
  iniciada», así que abre una ventana que se puede cerrar. Lo más probable es
  que la cerraran (no está comprobado).
- **Falta la tarea `MotorGlosas_Arranque`.** Si el PC se reinicia y nadie
  inicia sesión, la página queda caída.

Se le pasó a Yesid el comando para las dos, en PowerShell «como
administrador»:

- `tools\ARRANQUE_AUTOMATICO_MOTOR.cmd`;
- `schtasks /Change /TN "MotorGlosas_Backup" /RU <cuenta de
  MotorGlosas_Autodeploy> /RP *`.

En los dos casos va la cuenta del motor, no la del administrador.

Se le corrigió después: antes del `schtasks /Change`, hay que mirar a dónde va
la copia (`data\destino_backup.txt`). Sin sesión iniciada, Windows no ve las
letras de red ni la de Google Drive, y el bot de la copia termina «bien» sin
copiar nada.

**Lo que no cuadra en `estado_motor.ps1`:**

- Para la falta de `MotorGlosas_Arranque` dice «Doble clic en
  tools\ARRANQUE_AUTOMATICO_MOTOR.cmd». Ese bot exige «Ejecutar como
  administrador» (regla de CLAUDE.md).
- Para el backup «solo con sesión» manda al mismo bot, pero ese bot no crea
  ni cambia `MotorGlosas_Backup`. Solo crea `MotorGlosas_Arranque` y
  `MotorGlosas_Autodeploy`. La tarea del backup la crean
  `MONTAR_SERVIDOR_MOTOR_GLOSAS.cmd` y los `REVIVIR_EXPRESS_*`.

Se corrigió el mismo día, a pedido de Yesid: ver
`bitacora/2026-12-10_1605_estado-motor-los-consejos-de-las-tareas-como-administrador-y.md`.

#### PENDIENTE

- **Por qué se atascó el motor a las 3:39 p. m.: no está confirmado.** Se le
  pidió a Yesid, para leer los avisos de 2:00 a 3:59 p. m. (el registro va en
  hora UTC, 5 horas adelante):

  ```
  Select-String -Path data\servidor.log -Pattern '"2026-12-10T(19|20):' |
    Where-Object { $_.Line -match 'WARNING|ERROR|CRITICAL' } |
    Select-Object -Last 40
  ```

  Ahí deberían salir los avisos `[LENTITUD]`, y los `[CONEXIONES]` si se
  estaban acabando las conexiones a la base.
- La orden de Yesid para que el autodespliegue pregunte si el motor
  **contesta**, y no solo si existe. Sin su orden no se cambia la lógica.
- Que Yesid corra lo del arranque y el backup como administrador, y confirme
  con `ESTADO_MOTOR` que las dos tareas dicen «trabaja aunque nadie inicie
  sesión».

#### LO QUE SIGUE

- Con los avisos de 2:00 a 3:59 p. m., decir qué atascó el motor.
- Si Yesid lo autoriza: en la red de seguridad del autodespliegue
  (`tools/autodeploy_motor_local.cmd`, `:asegurar`), preguntar a `/health` con
  tope de tiempo. Si no contesta dos pasadas seguidas, y el motor lleva más de
  2 minutos arrancado (la base pesa, y arrancar en frío tarda), se reinicia
  como lo hace `ACTUALIZAR_PAGINA`. Con eso, una caída como esta dura unos 10
  minutos y no hasta que alguien la note.
  - Ojo con la regla del byte de los `.cmd` que se están corriendo
    (`tests/test_tools/test_actualizar_pagina.py`).
  - Ojo con no reiniciar un motor que está subiendo.

#### CHANGELOG

- Sin cambios de código. Solo esta nota.
