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

**Lo que pasó en el PC (07-10, 9:59 a.m.):**
- Yesid corrió el comando: **C: pasó de 0,81 GB a 9,08 GB libres.**
- Las copias quedaron en `D:\motor-glosas\copias`, y la prueba de la copia
  diaria escribió en D:.
- Las cinco copias de PROBAR_IA (1,82 GB) quedaron en `D:\motor-glosas\pruebas_ia`.
- El caché de pip no soltó nada (0 archivos). Esa carpeta (0,66 GB) se puede
  borrar a mano: son solo descargas.
- Yesid lo corrió en una ventana de administrador (la ventana arrancó en
  `C:\WINDOWS\system32`). La copia de mañana la hace la tarea, con la sesión
  normal: hay que mirar que también le escriba a D:.

**Los tres arreglos de la causa, aprobados por Yesid («SI» a los tres):**
- **MONTAR y los dos REVIVIR** proponen `D:\motor-glosas\copias` cuando el
  PC tiene D:. Si no lo tiene, siguen proponiendo `C:\motor-glosas\copias`.
- **La copia diaria conserva las 60 más recientes** en el destino, unos dos
  meses y ~22 GB.
  - Borra las más viejas solo después de copiar bien la del día.
  - Solo toca las copias del motor (`motorglosas-*.db`), nunca otro archivo.
  - Cada borrado queda en `data\autodeploy.log`.
  - Hoy hay unas 20 en D:, así que el primer borrado será en unos 40 días.
- **PROBAR_IA borra su copia de la base** cuando la corrida termina completa,
  porque el Excel trae cada escrito. Si se corta, la deja para seguir donde
  quedó. Si Windows no la deja borrar, lo dice y no se cae.

**Comprobado:**
- 11 pruebas nuevas de los bots y 6 de PROBAR_IA, incluida una corrida
  completa y una cortada con un motor falso.
- Acá no hay Windows, así que los .cmd se revisaron por su texto. La prueba de
  verdad es el log del PC.

**Después: C: volvió a bajar a 6 GB libres (07-10, 10:20 a.m.).** Se midió
otra vez, solo leyendo.
- **Fue la paginación de Windows (`C:\pagefile.sys`):** pasó de 7,25 GB a
  11,54 GB a las 10:04 a.m. Con C: lleno no tenía dónde crecer, y tomó el
  espacio apenas se liberó.
- No fue el motor: su base creció 0,15 GB, que es normal. Tampoco las
  actualizaciones de Windows ni los puntos de restauración, que están en 0.
- **La causa de fondo es la memoria:**
  - el PC tiene 15,8 GB de RAM y quedaban 2,1 GB libres;
  - Chrome sola usaba 6,7 GB;
  - lo máximo que Windows ha usado de la paginación es 3,1 GB.
- C: es un SSD de 112 GB y D: es un disco mecánico de 932 GB.

**Lo que decidió Yesid:** «pasar la paginación a D». Se hizo así:
- C: queda con 4 GB fijos, que no crecen. Alcanzan para lo que Windows de
  verdad usa y quedan en el disco rápido.
- D: queda con la paginación que maneja Windows, para cuando haga falta más.
- La alternativa de dejar C: en cero se le explicó: todo iría al disco
  mecánico, más lento.
- Yesid corrió el comando y la configuración quedó como se esperaba:
  `c:\pagefile.sys` 4096/4096 y `D:\pagefile.sys` 0/0.
- **Después de reiniciar (comprobado por Yesid):**
  - `C:\pagefile.sys` mide 4,0 GB y `D:\pagefile.sys` mide 4,8 GB;
  - **C: quedó con 14,30 GB libres**, frente a 0,81 GB esta mañana.
  - el motor arrancó solo y abrió normal («el motor abrió normal»).

**La copia diaria ya va sola a D: (comprobado el 08-10).** La tarea de las 9:00
dejó en `data\autodeploy.log` la línea «[jue 08/10/2026 9:00:03,14] BACKUP:
motorglosas-20261008-030003.db copiado a D:\motor-glosas\copias». Corre con
la sesión normal («cartera», Interactive) y puede escribir en D:. Este frente
queda cerrado.

#### PENDIENTE

- **Decisión de Yesid (no es urgente):** la tarea `MotorGlosas_Backup` tiene
  `StartWhenAvailable = False`. Si a las 9:00 el PC está apagado o sin la
  sesión de «cartera», la copia de ese día no se hace; las de las 3 a.m.
  siguen en C: por 14 días. Se le pasó el renglón de PowerShell que la activa
  (sesión normal); falta que diga si lo corre.
- Lo opcional del disco C:, que decide Yesid:
  - la limpieza de Windows y el caché de Chrome;
  - el modelo de IA de Chrome (2,67 GB);
  - opencode (2,27 GB);
  - las herramientas de programación (~3,6 GB).

#### LO QUE SIGUE

- Dentro de unos 40 días, cuando D: llegue a 61 copias, mirar en el log la
  primera línea «copia vieja … borrada». Será la primera vez que se vea
  funcionar en Windows el límite de 60.

#### CHANGELOG

## Sesión 07-oct-2026 — La copia diaria no llena el disco

- **`tools/copiar_backup_motor_glosas.cmd`:**
  - `CONSERVAR=60`;
  - rutina `:borrar_las_viejas`, llamada solo en el `else` del `copy`;
  - `dir /b /a-d /o-n "%DESTINO%\motorglosas-*.db"` con `skip=%CONSERVAR%`;
  - una línea de log por cada copia borrada o que no se pudo borrar.
- **MONTAR y los dos REVIVIR:** `PROPUESTO` se fija antes del bloque, con
  `if exist "D:\"`, y se usa en la pregunta y en el valor de Enter.
- **`tools/probar_ia.py`:**
  - `corrida_completa(casos, vueltas, filas)`;
  - `borrar_la_copia(carpeta, soltar)`, que borra la copia con su `-wal` y su
    `-shm`;
  - `_soltar_el_motor()`, que hace `engine.dispose()` porque en Windows no se
    borra un archivo abierto;
  - `main` borra al final de una corrida completa y avisa si queda a medias.
- **`tools/PROBAR_IA.cmd`:** la cabecera lo explica.
- **Pruebas:**
  - `tests/test_tools/test_la_copia_diaria_no_llena_el_disco.py` (nueva);
  - 6 casos nuevos en `tests/test_tools/test_probar_ia.py`.
- **Documentación:** `docs/MIGRACION_PC_HOSPITAL.md`, en la parte de la copia
  de seguridad.
