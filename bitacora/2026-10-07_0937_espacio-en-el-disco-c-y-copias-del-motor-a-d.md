### El disco C: del PC del motor, lleno: las copias del motor van a D: (07-10)

**Qué pidió Yesid:** con una captura (C: con 836 MB libres, D: con 750 GB):
«ayúdame a mirar qué ocupa tanto espacio y liberar espacio sin borrar cosas
importantes». Y después: «pueden ser llevados al disco D».

**Cómo se miró:** Claude Code no entra al PC. Se le dio a Yesid un comando de
PowerShell que solo mide; no borra ni mueve nada. Recorrió 757.414 archivos y
dejó el resultado en `D:\diagnostico_espacio_C.txt`.

**Lo que se encontró:**
- **La causa principal es del motor.** La copia diaria de las 9:00 a.m.
  (`tools\copiar_backup_motor_glosas.cmd`, tarea `MotorGlosas_Backup`) dejaba
  la copia en `C:\motor-glosas\copias`.
  - Esa carpeta pesa 7,07 GB y crece 0,37 GB cada día: el bot copia y nunca
    borra.
  - Con 0,81 GB libres, C: se llenaba del todo en unos dos días, y el motor ya
    no habría podido guardar en la base.
  - Además va contra la idea del propio bot, que dice «para que la base y su
    copia NO vivan en el mismo disco». `C:\motor-glosas\copias` es lo que
    proponen por defecto MONTAR y los dos REVIVIR cuando se pulsa Enter.
- **La batería PROBAR_IA** deja una copia entera de la base (0,37 GB) en cada
  corrida: hay cinco en `data\pruebas_ia`, 1,83 GB, y ninguna se borra.
- Las 14 copias propias del motor (`data\backups`, unos 5 GB) están bien:
  son las de las 3 a.m., y el motor borra solo las de más de 14 días.
- Lo demás no es del motor:
  - Chrome, 11,6 GB, de ellos 2,67 GB del modelo de IA que Chrome descarga
    solo;
  - el archivo de paginación de Windows, 7,25 GB;
  - el índice de búsqueda de Windows, 3,3 GB;
  - la carpeta Temp, 1,36 GB;
  - opencode, 2,27 GB;
  - Flutter, Android, Java y Rust, unos 3,6 GB.

**Lo que se le entregó a Yesid:**
- **Un comando que mueve a D:** las copias diarias y las copias de PROBAR_IA, y
  vacía el caché de pip.
  - Pone `D:\motor-glosas\copias` en `data\destino_backup.txt`.
  - Prueba en el momento que la copia diaria ya escribe en D:.
  - Si el destino no era el esperado, no mueve nada.
  - Se corre en una sesión normal, porque la tarea de la copia corre con ese
    mismo usuario.
- **Los pasos de Windows y de Chrome**, sin comandos:
  - archivos temporales y limpieza de Windows Update, sin marcar «Descargas»;
  - el caché de Chrome sin tocar las cookies, para no cerrar las sesiones de
    los portales.
- Lo demás (paginación, opencode, herramientas de programación) quedó como
  opción, para que decida Yesid.

#### PENDIENTE

- Que Yesid corra el comando y mande la pantalla. Se espera que libere unos
  9,5 GB.
- **Decisiones de Yesid, para arreglar la causa en el motor:**
  - que MONTAR y REVIVIR propongan `D:\motor-glosas\copias` cuando el PC
    tenga D:;
  - cuántas copias diarias guardar en el destino (hoy no hay límite);
  - si PROBAR_IA borra su copia de la base al terminar una corrida completa.

#### LO QUE SIGUE

- Con la pantalla de Yesid: confirmar en `data\autodeploy.log` que la copia
  de mañana a las 9:00 llegó a D:.
