### Disco C: del PC del motor: otra vez con poco espacio. Las copias del motor en C: bajan a 3 (20-10)

**Qué pidió Yesid:** «hay 7,37 GB libre ayudame a liberar tambien algo de
espacio». El 08-10, después de reiniciar, C: tenía 14,30 GB libres.

**Cómo se miró:** como dice G-11, primero un comando de PowerShell que solo
mide. Recorrió 711.084 archivos de C: en 104 segundos y dejó el resultado en
`D:\diagnostico_espacio_C_20102026.txt`. Mostró lo que creció desde el 08-10.

**Lo que se comió los ~7 GB:**
- **Las copias del motor de las 3 a.m.** (`C:\motor-glosas\repo\data\backups`):
  creció 2,71 GB, hasta 5,36 GB.
  - El motor conservaba 14 copias, y cada una ya pesa 0,54 GB: la base pasó de
    0,37 GB a 0,55 GB en 12 días.
  - Esas copias ya estaban repetidas: la tarea de las 9:00 pasa cada una a D:,
    donde hoy hay 26 (9,78 GB) y la más nueva es la del 20-10.
- **Chrome:** creció 2,96 GB, y su carpeta llega a 11,29 GB.
  - El perfil Default pesa 2,95 GB, de los que 1,63 GB son de «Service Worker».
  - El modelo de IA de Chrome (`OptGuideOnDeviceModel`) pesa 2,67 GB.
  - Hay 15 perfiles más, de 0,1 a 0,7 GB cada uno, casi todo caché.
- **Programas actualizados:** unos 6 GB en total. Son Edge, Chrome, ESET y
  OneDrive, más Brave, que se instaló el 16-10 y ocupa 1,05 GB.
- **Una copia de la base de PROBAR_IA del 13-10** (0,37 GB), que quedó en C:.
- **Temp:** creció 0,70 GB, hasta 1,86 GB.
- `data\soportes_indice.json` (0,43 GB) es el índice de soportes del motor:
  **no se toca**.

**Qué decidió Yesid:**
- Dejar en C: solo las 3 copias diarias más recientes: «si». Quedó en G-11.
- Brave: «quitarlo». Lo desinstala él desde Configuración → Aplicaciones,
  porque pide permiso de administrador.

**Lo que se hizo:**
- **El motor conserva 3 copias diarias en C:** en vez de 14
  (`app/services/backup_sqlite.py`). Otra instalación puede pedir otro número
  con la variable `BACKUPS_CONSERVAR`.
- **La copia `motorglosas-antes-fusion-20260813-094858.db`** (de
  `tools/fusionar_base_vieja.py`):
  - por cómo se ordenaban los nombres, quedaba primera y se comía uno de los
    cupos;
  - ahora la rotación solo cuenta las diarias (`motorglosas-AAAAMMDD-HHMMSS.db`)
    y nunca borra las demás.
- **Un comando para liberar ya,** sin esperar al motor:
  - mueve a D: la copia de PROBAR_IA;
  - borra de Temp solo los archivos con más de 7 días;
  - deja en C: las 3 copias diarias más nuevas: cada una de las otras se
    borra si ya está igual en D:, y si no, se mueve a D:;
  - pasa la copia «antes-fusion» a `D:\motor-glosas\copias_especiales`.
- **Tropiezo:** el primer comando de liberar falló al pegarlo en la consola.
  - Un `else` en su propio renglón no funciona en la consola: el `if` ya se
    había ejecutado solo.
  - Las mediciones del Chrome y de las copias sí salieron bien.
  - El segundo comando va todo dentro de `& { … }`. Se probó simulando el
    pegado en la consola (`pwsh -Command -`), que sí reproduce el error.

**Lo que pasó en el PC (20-10, tarde): C: pasó de 7,38 GB a 11,51 GB libres
(4,13 GB liberados).**
- Diez copias diarias (de la del 01-10 a la del 14-10, unos 3,6 GB) se
  quitaron de C: después de comprobar que estaban iguales en D:. En C:
  quedaron las del 20-10, el 16-10 y el 15-10.
- La copia «antes-fusion» (0,12 GB) quedó en
  `D:\motor-glosas\copias_especiales`.
- Se pasaron a D: once carpetas de PROBAR_IA: la del 13-10 con la base
  (0,37 GB) y otras casi vacías. Cinco ya estaban en D: desde el 07-10 y se
  dejaron en C:.
- **Temp casi no soltó nada:** borró 25 archivos y rechazó 45.389.
  - El comando los cuenta como «en uso», pero es muy probable que la mayoría
    sean de solo lectura (por ejemplo, los objetos de git de copias
    temporales).
  - Esto no está comprobado, y la carpeta pesa 1,86 GB.

#### PENDIENTE

- Temp: averiguar por qué se negaron 45.389 archivos (¿solo lectura?) antes de
  intentarlo otra vez. Otra opción es «Archivos temporales» de
  Configuración → Sistema → Almacenamiento, sin marcar «Descargas».
- Que diga si se limpia la caché de los 15 perfiles de Chrome (unos 3 GB, sin
  cerrar las sesiones de los portales).
- Que diga si se quita el modelo de IA de Chrome (2,67 GB), pendiente desde el
  07-10.
- Sigue pendiente lo del 07-10: las herramientas de programación (`C:\flutter`
  1,62 GB, `C:\android-sdk` 0,71 GB, `C:\dev` 0,49 GB, `.rustup` 0,54 GB,
  `.docker`, `.gradle`, Google Cloud SDK 0,69 GB). Las decide Yesid.
- `StartWhenAvailable = False` en la tarea de las 9:00, pendiente desde el
  07-10. Con solo 3 copias en C:, importa más: si el PC está apagado a las
  9:00, la copia de ese día no llega a D:.

#### LO QUE SIGUE

- Después de fusionar el PR, actualizar el motor con
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal,
  sin «Ejecutar como administrador», sin bots corriendo). La copia de las
  3 a.m. siguiente ya deja solo 3.

#### CHANGELOG

- `app/services/backup_sqlite.py`:
  - `crear_backup(retener=None)` conserva `CONSERVAR_POR_DEFECTO = 3`, o el
    valor de `BACKUPS_CONSERVAR`, y nunca baja de 1;
  - la rotación solo cuenta los nombres `^motorglosas-\d{8}-\d{6}\.db$`.
- `tests/test_services/test_backup_sqlite.py`: pruebas nuevas.
  - Por defecto quedan 3, y la de hoy nunca se va.
  - La copia «antes-fusion» y los demás archivos no se borran ni ocupan cupo.
  - La variable funciona, incluso con valores malos.
  - `retener=0` no borra la copia recién hecha.
- `docs/SELF_HOSTED_HUS.md` y `docs/MIGRACION_SQLITE.md`: dicen 3 y la
  variable.
- `docs/DECISIONES_DEL_AUDITOR.md`: la decisión de las 3 copias entra en G-11.
