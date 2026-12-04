@echo off
REM ====================================================================
REM  GLOSAS_SIN_ITEMS.cmd  -  Las glosas sin ningun item, y por donde
REM  entro cada una (F2 del plan unico, 02-12-2026, PU-32 punto 5).
REM
REM  La linea base de F0 conto 1.035 glosas sin ningun renglon en los
REM  conceptos (cuadre 2). Este programa dice, de cada una, por donde
REM  entro, con las senales que trae guardadas. No crea items ni cambia
REM  nada: la base se abre en SOLO LECTURA.
REM
REM  No muestra ni guarda ningun dato del paciente, ni facturas.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo): la
REM  base que cuenta es la de esa carpeta. Desde otra copia no sirve.
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\GLOSAS_SIN_ITEMS.cmd
REM        Muestra el conteo. No guarda nada.
REM    .\tools\GLOSAS_SIN_ITEMS.cmd --guardar --salida "D:\...\GLOSAS SIN ITEMS"
REM        Deja el CSV y el JSON en esa carpeta.
REM  Otro rango: --desde 2026-01-01 --hasta 2026-12-02
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title GLOSAS SIN ITEMS - Motor de Glosas HUS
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

%PYEXE% tools\glosas_sin_items.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
