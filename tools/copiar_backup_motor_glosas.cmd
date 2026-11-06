@echo off
rem ================================================================
rem  COPIA DE SEGURIDAD diaria del Motor de Glosas hacia otra carpeta
rem  (share del hospital o carpeta sincronizada con Drive/OneDrive),
rem  para que la base y su copia NO vivan en el mismo disco.
rem  La tarea programada la crea MONTAR_SERVIDOR_MOTOR_GLOSAS.cmd y
rem  corre a diario a las 9:00 a.m. El destino queda guardado en
rem  data\destino_backup.txt (se puede editar con el Bloc de notas).
rem
rem  En el destino se conservan las 60 copias mas recientes (unos dos
rem  meses, ~22 GB); las mas viejas se borran despues de copiar bien la
rem  de hoy. Solo se tocan las del motor (motorglosas-AAAAMMDD-HHMMSS.db),
rem  nunca otro archivo de la carpeta, y cada borrado queda en el log.
rem  (07-10-2026: sin limite, la copia crecio 0,37 GB por dia hasta llenar
rem  el disco C: del PC del motor.) Para cambiar cuantas: CONSERVAR abajo.
rem ================================================================
setlocal
set "REPO=C:\motor-glosas\repo"
set "LOG=%REPO%\data\autodeploy.log"
set "CONSERVAR=60"
if not exist "%REPO%\data\destino_backup.txt" (
  echo [%date% %time%] BACKUP: falta data\destino_backup.txt con la carpeta destino >> "%LOG%"
  exit /b 0
)
set /p DESTINO=<"%REPO%\data\destino_backup.txt"
if not exist "%DESTINO%" mkdir "%DESTINO%" >nul 2>&1
if not exist "%DESTINO%" (
  echo [%date% %time%] BACKUP: no se pudo acceder al destino %DESTINO% >> "%LOG%"
  exit /b 0
)

rem  De donde se copia. Por omision, donde las deja el mantenimiento de las
rem  3 a.m. Si el motor tiene BACKUPS_DIR apuntando a otro disco, esa misma
rem  carpeta se escribe en data\origen_backup.txt y esta tarea la lee de ahi.
set "ORIGEN=%REPO%\data\backups"
if exist "%REPO%\data\origen_backup.txt" set /p ORIGEN=<"%REPO%\data\origen_backup.txt"
if not exist "%ORIGEN%" (
  echo [%date% %time%] BACKUP: no existe la carpeta de origen %ORIGEN% >> "%LOG%"
  exit /b 0
)

rem  Origen y destino iguales: no se copia nada sobre si mismo, y sobre todo
rem  NO se corre el borrado de las viejas. Si se corriera, esta tarea
rem  conserva 60 y el motor conserva 3: entre las dos dejarian la carpeta en
rem  3 copias y se perderian los dos meses de historia.
for %%o in ("%ORIGEN%") do set "ORIGEN_FULL=%%~fo"
for %%d in ("%DESTINO%") do set "DESTINO_FULL=%%~fd"
if /i "%ORIGEN_FULL%"=="%DESTINO_FULL%" (
  echo [%date% %time%] BACKUP: origen y destino son la misma carpeta ^(%ORIGEN_FULL%^): no se copia ni se borra nada >> "%LOG%"
  exit /b 0
)

rem La copia mas reciente que dejo el mantenimiento interno de las 3 a.m.
set "ULTIMO="
for /f "delims=" %%f in ('dir /b /o-d "%ORIGEN%\*.db" 2^>nul') do (
  if not defined ULTIMO set "ULTIMO=%%f"
)
if not defined ULTIMO (
  echo [%date% %time%] BACKUP: aun no hay copias en %ORIGEN% >> "%LOG%"
  exit /b 0
)
copy /y "%ORIGEN%\%ULTIMO%" "%DESTINO%\" >nul
if errorlevel 1 (
  echo [%date% %time%] BACKUP: fallo copiando %ULTIMO% a %DESTINO% >> "%LOG%"
) else (
  echo [%date% %time%] BACKUP: %ULTIMO% copiado a %DESTINO% >> "%LOG%"
  call :borrar_las_viejas
)
exit /b 0

rem Las copias del motor llevan la fecha en el nombre: en orden de nombre,
rem de la mas nueva a la mas vieja, se saltan las CONSERVAR primeras y se
rem borra el resto. Solo corre despues de copiar bien la de hoy.
:borrar_las_viejas
for /f "skip=%CONSERVAR% delims=" %%f in ('dir /b /a-d /o-n "%DESTINO%\motorglosas-*.db" 2^>nul') do (
  del /q "%DESTINO%\%%f" >nul 2>&1
  if exist "%DESTINO%\%%f" (
    echo [%date% %time%] BACKUP: no se pudo borrar la copia vieja %%f >> "%LOG%"
  ) else (
    echo [%date% %time%] BACKUP: copia vieja %%f borrada ^(se conservan las %CONSERVAR% mas recientes^) >> "%LOG%"
  )
)
exit /b 0
