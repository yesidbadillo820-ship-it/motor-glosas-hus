@echo off
REM ====================================================================
REM  CONTAR_GLOSAS_POR_FAMILIA.cmd  -  Cuenta las glosas del motor por
REM  familia (TA, SO, CL...), por entidad y por quien escribio el escrito
REM  (una IA o el motor solo), con el valor objetado de cada grupo.
REM
REM  Es la fase 0 del plan docs\PLAN_MOTOR_SIN_IA_DE_PAGO.md: dice por que
REM  familia empezar a armar el escrito sin IA.
REM
REM  Solo cuenta y suma: no muestra ni guarda ningun dato del paciente.
REM  Deja un CSV con las mismas cifras en data\conteos\.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo): la
REM  base que cuenta es la de esa carpeta. Desde otra copia no sirve.
REM  USO: doble clic (ultimos 90 dias). Para otro periodo, en PowerShell
REM       (con .\ delante):  .\tools\CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 30
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title CONTAR GLOSAS POR FAMILIA - Motor de Glosas HUS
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

%PYEXE% tools\contar_glosas_por_familia.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
