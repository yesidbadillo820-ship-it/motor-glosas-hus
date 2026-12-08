@echo off
REM ====================================================================
REM  COMPARAR_LA_BASE.cmd  -  La base del motor contra el modelo
REM  (Fase 4.1 de la auditoria, 08-12-2026).
REM
REM  Desde el 08-12-2026 la estructura de la base la lleva Alembic. Al
REM  arrancar, el motor sella la base en la migracion base: anota que ya
REM  tiene todo lo del modelo. Esto lo comprueba con la base de verdad:
REM  tabla por tabla, columna por columna e indice por indice.
REM  Dice lo que FALTA (eso importa), lo que SOBRA (columnas viejas, no
REM  estorban) y si Alembic ya la sello.
REM  No cambia nada. La base se abre en SOLO LECTURA.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\COMPARAR_LA_BASE.cmd
REM        La base del motor.
REM    .\tools\COMPARAR_LA_BASE.cmd --base "D:\ruta\copia.db"
REM        Otra base (una copia de respaldo, por ejemplo).
REM  Sale con 0 si no falta nada, 1 si falta algo y 2 si no pudo leerla.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title COMPARAR LA BASE CON EL MODELO - Motor de Glosas HUS
cd /d "%~dp0\.."

REM --- La misma base que usa el motor: se carga el .env igual que el
REM     servidor, para leer la base de verdad y no otra. -------------------
if exist ".env" (
  for /f "usebackq eol=# tokens=1* delims==" %%a in (".env") do set "%%a=%%b"
)

REM --- El mismo Python del motor (el venv que arma servidor_motor_local) ---
set "PYEXE="
if exist "venv\Scripts\python.exe" set "PYEXE=venv\Scripts\python.exe"
if not defined PYEXE ( py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3" )
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE (
  echo [ERROR] No se encuentra Python en este equipo.
  echo         Este programa se corre en el PC del motor, donde esta el venv.
  set "CODIGO=2"
  goto fin
)
%PYEXE% -c "import sqlalchemy, alembic" >nul 2>&1 || (
  echo [ERROR] A este Python le faltan las librerias del motor.
  echo         Corralo en el PC del motor, desde la carpeta del repositorio.
  set "CODIGO=2"
  goto fin
)

%PYEXE% tools\comparar_la_base_con_el_modelo.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
