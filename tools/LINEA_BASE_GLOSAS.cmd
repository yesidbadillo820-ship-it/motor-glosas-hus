@echo off
REM ====================================================================
REM  LINEA_BASE_GLOSAS.cmd  -  La foto del "antes" de las glosas (F0 del
REM  plan unico, 01-12-2026): las siete cifras del plan (Parte V,
REM  seccion 17) para todo el hospital, del 01-01-2026 a hoy, con los
REM  tres cuadres del plan y dos comprobaciones.
REM
REM  Solo cuenta y suma: no muestra ni guarda ningun dato del paciente.
REM  La base se abre en SOLO LECTURA: no se escribe nada en ella.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo): la
REM  base que cuenta es la de esa carpeta. Desde otra copia no sirve.
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\LINEA_BASE_GLOSAS.cmd
REM        ENSAYO: muestra las cifras y los cuadres. No guarda nada.
REM    .\tools\LINEA_BASE_GLOSAS.cmd --congelar --salida "D:\...\LINEA BASE GLOSAS"
REM        CONGELA: deja el CSV, el JSON y el .sha256. Una sola vez.
REM    .\tools\LINEA_BASE_GLOSAS.cmd --intermedia --salida "D:\...\LINEA BASE GLOSAS"
REM        MEDICION INTERMEDIA: otro nombre; no es la linea base.
REM  Otro rango: --desde 2026-01-01 --hasta 2026-12-01
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title LINEA BASE DE LAS GLOSAS - Motor de Glosas HUS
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

%PYEXE% tools\linea_base_glosas.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
