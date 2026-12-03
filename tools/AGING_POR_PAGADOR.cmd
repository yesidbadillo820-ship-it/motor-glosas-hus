@echo off
REM ====================================================================
REM  AGING_POR_PAGADOR.cmd  -  Cuanta plata de cada pagador hay en cada
REM  tramo de dias: 0-30, 31-60, 61-90 y mas de 90 (F10 del plan unico).
REM
REM  Las glosas de la linea base (el mismo dia de llegada y las mismas que
REM  cuentan), por pagador, por tramo y por etapa: sin contestar,
REM  contestada esperando a la entidad, y con decision o cerrada.
REM  El pendiente de pago: lo objetado menos lo que el HUS acepto.
REM  Los dias hasta el pago salen de la relacion de pagos de la Suite
REM  Cartera (boton de correos de pagos) con --pagos; sin ella, "sin fecha".
REM  La base se abre en SOLO LECTURA. Sin nombres, cedulas ni facturas.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\AGING_POR_PAGADOR.cmd
REM        El aging con corte a hoy. No guarda.
REM    .\tools\AGING_POR_PAGADOR.cmd --corte 2026-12-31 --guardar --salida "D:\...\AGING"
REM        Con otro corte, y deja el CSV y el JSON en esa carpeta.
REM    .\tools\AGING_POR_PAGADOR.cmd --pagos "D:\...\CONSOLIDADO_PAGOS.xlsx"
REM        Con los dias hasta el pago, desde la relacion de pagos.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title AGING POR PAGADOR - Motor de Glosas HUS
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

%PYEXE% tools\aging_por_pagador.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
