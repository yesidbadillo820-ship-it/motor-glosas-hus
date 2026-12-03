@echo off
REM ====================================================================
REM  CAUSA_RAIZ_GLOSAS.cmd  -  Las tres causas que mas plata cuestan,
REM  mes a mes, con el area que debe corregirlas (F4 del plan unico).
REM
REM  Lee las glosas de la linea base (el mismo rango y las mismas que
REM  cuentan), reparte la plata de cada glosa por la causa de sus items y
REM  dice, por mes, las tres con mas plata y "Las demas". La suma da
REM  exacto el total: con --linea-base se compara con el CSV congelado.
REM  La base se abre en SOLO LECTURA. Sin nombres, cedulas ni facturas.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\CAUSA_RAIZ_GLOSAS.cmd --linea-base data\linea_base\linea_base_glosas_2026-01-01_a_2026-12-02.csv
REM        El informe del rango de la linea base, con lo cargado hasta su
REM        corte, cuadrado con su total. No guarda.
REM    .\tools\CAUSA_RAIZ_GLOSAS.cmd --desde 2026-12-01 --hasta 2026-12-31 --guardar --salida "D:\...\CAUSA RAIZ"
REM        El informe de un mes: deja el CSV y el JSON en esa carpeta.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title CAUSA RAIZ DE LAS GLOSAS - Motor de Glosas HUS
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

%PYEXE% tools\causa_raiz_glosas.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
