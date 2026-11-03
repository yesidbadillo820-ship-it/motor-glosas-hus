@echo off
REM ====================================================================
REM  UNIR_ACTAS.cmd - Las actas de conciliacion en UN solo Excel
REM
REM  Toma una carpeta con muchas actas (cada una en su subcarpeta, como
REM  vienen del portal) y arma una sola tabla con todas: el encabezado
REM  del acta tal cual, con tres columnas nuevas adelante (RADICADO,
REM  ARCHIVO y FILA_ORIGEN) para saber de que acta salio cada renglon.
REM
REM  No suma, no borra filas y no cambia ningun valor. Lo que no cuadra
REM  (un acta con otras columnas, una formula sin resultado guardado, una
REM  fila de TOTAL) queda listado en la hoja REVISAR.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  USO: arrastre la carpeta de las actas encima de este archivo, o de
REM       doble clic y escriba la ruta cuando se la pida.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title Unir las actas de conciliacion en un solo Excel
cd /d "%~dp0\.."

set "CARPETA=%~1"
if not defined CARPETA (
  echo.
  echo Escriba o arrastre aqui la carpeta con las actas y oprima Enter:
  set /p "CARPETA="
)
if not defined CARPETA (
  echo No se indico ninguna carpeta.
  pause
  exit /b 1
)

set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE (
  echo No encontre Python en este equipo. El motor lo necesita: avisele a Claude.
  pause
  exit /b 1
)

%PYEXE% -c "import openpyxl" >nul 2>&1
if errorlevel 1 (
  echo Instalando el componente que lee Excel ^(openpyxl^). Es solo la primera vez.
  %PYEXE% -m pip install --quiet openpyxl
)

%PYEXE% tools\unir_actas_conciliacion.py "%CARPETA%"
if errorlevel 1 (
  echo.
  echo Algo fallo. Copie esta ventana y pasesela a Claude.
  pause
  exit /b 1
)
echo.
echo El consolidado quedo en la misma carpeta de las actas.
pause
