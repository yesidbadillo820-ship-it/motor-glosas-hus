### ESTADO_MOTOR: los consejos de las tareas, como administrador, y el del backup (10-12)

**Qué pidió Yesid.** Después de la caída de la página del 10-12 (ver
`bitacora/2026-12-10_1558_la-pagina-caida-del-10-12-502-y-por-que-no-se-levanto-sola.md`),
pidió hacer en el mismo chat la tarea «Corregir los consejos de ESTADO_MOTOR
sobre tareas».

**Lo que estaba mal.** La pantalla de estado (`tools\ESTADO_MOTOR.cmd`, que
llama a `tools\estado_motor.ps1`) le dio a Yesid dos consejos que no servían:

- **La tarea de arranque.** Para `MotorGlosas_Arranque` decía «Doble clic en
  tools\ARRANQUE_AUTOMATICO_MOTOR.cmd». Ese bot exige «Ejecutar como
  administrador»; con doble clic, Windows contesta «Acceso denegado».
- **La copia de seguridad.** Para `MotorGlosas_Backup`, que corre solo con la
  sesión iniciada, mandaba al mismo bot. Pero ese bot no toca esa tarea: solo
  crea `MotorGlosas_Arranque` y `MotorGlosas_Autodeploy`. La del backup la
  crea `MONTAR_SERVIDOR_MOTOR_GLOSAS.cmd`, y la crea sin cuenta, que es por lo
  que queda «solo con sesión».
- **El código de error.** El 3221225786 salía solo, sin decir qué quiere
  decir.

**Lo que dice ahora la pantalla:**

- **Para la tarea de arranque o la del autodespliegue:** clic derecho en
  `tools\ARRANQUE_AUTOMATICO_MOTOR.cmd`, «Ejecutar como administrador». La
  cuenta que pide es la del motor, no la del administrador.
- **Para la copia de seguridad:**
  - primero dice **a qué carpeta va la copia** (la lee de
    `data\destino_backup.txt`);
  - después avisa que, sin sesión iniciada, Windows no ve las letras de red
    (Y:, Z:) ni la de Google Drive. Si la copia va a una de esas, primero hay
    que cambiar la carpeta por una ruta `\\servidor\carpeta` o por una de D:;
  - por último da la orden, en PowerShell como administrador:
    `schtasks /Change /TN MotorGlosas_Backup /RU "<cuenta>" /RP *`.
    La cuenta sale de la tarea del autodespliegue, no se escribe a mano.
- **Para el código 3221225786:** dice que se cerró la ventana, que se oprimió
  Ctrl + C o que se cerró la sesión antes de que terminara.

**Por qué importa el aviso de la carpeta.** El bot de la copia
(`copiar_backup_motor_glosas.cmd`) termina «bien» aunque no encuentre la
carpeta: solo lo anota en `autodeploy.log`. Si se cambia la tarea a «sin
sesión» y la copia va a una letra de red, la copia deja de hacerse y ninguna
pantalla lo muestra. Ese aviso no estaba en el consejo que se le dio a Yesid
por el chat hace un rato. Se le corrigió en la respuesta: antes de correr el
`schtasks /Change`, mirar a dónde va la copia.

**Cómo se probó:**

- La prueba nueva tiene 14 casos. Con el tablero viejo fallan 9; los 5 que
  pasan son las premisas, que miran otros archivos.
- Con el arreglo pasan todos, junto con las demás pruebas del tablero, del
  arranque y de `ACTUALIZAR_PAGINA` (98 en total).
- El archivo sigue en ASCII y con finales de línea de Windows.
- No se pudo correr PowerShell en la nube: no hay PowerShell instalado, y no
  se dejó correr uno descargado. La prueba de verdad es correr
  `ESTADO_MOTOR.cmd` en el PC cuando llegue el arreglo.

#### PENDIENTE

- Que Yesid corra `tools\ESTADO_MOTOR.cmd` en el PC cuando el arreglo esté
  fusionado y desplegado. Así se ve en un caso real que los avisos salen
  completos y bien escritos.
- Ninguna pantalla avisa cuando la copia diaria no encuentra su carpeta: el
  bot termina «bien» y solo lo anota en `autodeploy.log`. Lo propuso Claude:
  que `ESTADO_MOTOR` muestre la última línea «BACKUP:» de ese registro. Falta
  que Yesid diga si lo quiere.

#### LO QUE SIGUE

- Lo de la caída del 10-12: la causa de la trabada (los avisos de 2:00 a
  3:59 p. m.) y la orden de Yesid sobre el autodespliegue (preguntar si el
  motor contesta).

#### CHANGELOG

- `tools/estado_motor.ps1`:
  - `$porArranque` y `$porBackup` son los consejos de cada tarea;
  - `$cuentaMotor` sale de `MotorGlosas_Autodeploy` y
    `$destinoBackup` de `data\destino_backup.txt`;
  - el aviso de «falta la tarea» trae consejo también para
    `MotorGlosas_Autodeploy`;
  - el aviso de «solo con sesión» escoge el consejo según la tarea;
  - el error 3221225786 se explica.

  No cambia lo que se revisa. Sigue sin cerrar ni arrancar nada, y sigue en
  ASCII.
- `tests/test_tools/test_estado_motor_aconseja_lo_que_sirve.py` (nuevo, 14
  pruebas):
  - ningún aviso manda a doble clic en el bot de arranque;
  - el bot se aconseja como administrador;
  - el backup tiene su propio consejo, con la cuenta de la tarea y la carpeta
    de destino;
  - las premisas: ese bot no toca el backup, el backup se crea sin cuenta y
    termina bien sin destino;
  - el 3221225786 se explica;
  - el tablero no corre `schtasks`.
