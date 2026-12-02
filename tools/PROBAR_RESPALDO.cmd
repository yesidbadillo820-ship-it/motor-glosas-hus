@echo off
REM ====================================================================
REM  PROBAR_RESPALDO.cmd  -  Prueba que una copia de la base del motor
REM  sirve (F7 del plan unico: "si no hay respaldo probado, no empiezas").
REM
REM  1. Abre la copia en SOLO LECTURA y le pide a SQLite su revision
REM     completa: si esta danada, lo dice.
REM  2. Cuenta los renglones de cada tabla en la copia y en la base del
REM     motor (tambien en solo lectura) y los compara.
REM  No escribe nada. Solo muestra nombres de tablas y conteos.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\PROBAR_RESPALDO.cmd --copia "D:\...\motorglosas-20261202-030000.db"
REM  SALE CON: 0 probado, 1 la base cambio despues de la copia,
REM            2 no esta el archivo, 3 la copia no sirve.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title PROBAR RESPALDO - Motor de Glosas HUS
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
%PYEXE% -c "import sqlalchemy" >nul 2>&1 || (
  echo [ERROR] A este Python le faltan las librerias del motor.
  echo         Corralo en el PC del motor, desde la carpeta del repositorio.
  set "CODIGO=2"
  goto fin
)

%PYEXE% tools\probar_respaldo.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
