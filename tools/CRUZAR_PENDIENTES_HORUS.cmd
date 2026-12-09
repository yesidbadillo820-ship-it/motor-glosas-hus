@echo off
REM ====================================================================
REM  CRUZAR_PENDIENTES_HORUS.cmd  -  Las facturas de PENDIENTES en Horus
REM  (FOMAG), cruzadas con el motor (P-262, decision de Yesid 09-12-2026).
REM
REM  Paso 1 (aparte, con el robot, SOLO LEE Horus):
REM    venv\Scripts\python.exe tools\responder_glosas_fomag.py --tab PENDIENTES
REM        --listar --con-cabeza --reporte "D:\...\PENDIENTES_HORUS.csv"
REM  Paso 2 (este programa): cruza ese CSV con la base del motor, en SOLO
REM  LECTURA, y deja CRUCE_PENDIENTES_HORUS_<DDMMAAAA>.xlsx al lado del CSV:
REM  si cada factura esta en el motor, con que glosas, LISTO o NO LISTO,
REM  si se marco radicada, el valor de Horus frente al del motor y que sigue.
REM  No cambia nada en el motor ni en Horus.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\CRUZAR_PENDIENTES_HORUS.cmd "D:\...\PENDIENTES_HORUS.csv"
REM    .\tools\CRUZAR_PENDIENTES_HORUS.cmd "D:\...\PENDIENTES_HORUS.csv" --salida "D:\...\FOMAG"
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title CRUZAR PENDIENTES DE HORUS - Motor de Glosas HUS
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
%PYEXE% -c "import sqlalchemy, openpyxl" >nul 2>&1 || (
  echo [ERROR] A este Python le faltan las librerias del motor.
  echo         Corralo en el PC del motor, desde la carpeta del repositorio.
  set "CODIGO=2"
  goto fin
)
if "%~1"=="" (
  echo Falta el CSV del robot. Uso:
  echo   .\tools\CRUZAR_PENDIENTES_HORUS.cmd "D:\...\PENDIENTES_HORUS.csv"
  set "CODIGO=2"
  goto fin
)

%PYEXE% tools\cruzar_pendientes_horus.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
