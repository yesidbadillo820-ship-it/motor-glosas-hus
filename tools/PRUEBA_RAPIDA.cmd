@echo off
REM ====================================================================
REM  PRUEBA_RAPIDA.cmd  -  Las pruebas que en menos de 3 minutos dicen si
REM  algo se rompio (D1 del plan del fin de semana, 27-11-2026).
REM
REM  Corre dos cosas: la lista fija de tests\prueba_rapida.txt (el juego
REM  dorado, las guardias, las rutas y los botones de la pagina, los
REM  robots, el NO LISTO del dictamen y el arranque) y las pruebas que
REM  nombran lo que la rama cambio frente a motor-glosas, con un tope.
REM  Dice la hora de inicio y la de fin, y termina en VERDE o ROJO.
REM
REM  NO reemplaza al gate: antes de fusionar, tools\VERIFICAR.cmd, que
REM  corre la bateria entera.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  USO: doble clic sobre este archivo.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title PRUEBA RAPIDA - Motor de Glosas HUS
cd /d "%~dp0\.."

echo.
echo ==============================================================
echo   PRUEBA RAPIDA  -  Motor de Glosas HUS
echo ==============================================================
echo.

REM --- 1) Buscar Python (validando por ejecucion) ---------------------
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE (
  echo [ERROR] No se encuentra Python en este equipo.
  echo         Instalelo desde https://www.python.org/downloads/
  echo         marcando "Add Python to PATH".
  goto fin
)

REM --- 2) Dependencias (una sola vez) ---------------------------------
%PYEXE% -c "import fastapi, sqlalchemy, pytest, pdfplumber, xdist" >nul 2>&1 && goto listo
echo [i] Instalando lo que falta por unica vez. Esto tarda unos minutos...
%PYEXE% -m pip install --quiet --upgrade pip setuptools wheel >nul 2>&1
%PYEXE% -m pip install --quiet -r requirements-dev.txt
%PYEXE% -m pip install --quiet "cryptography>=42.0.0" pytest-xdist pdfplumber
%PYEXE% -c "import fastapi, xdist" >nul 2>&1 || (
  echo [ERROR] No quedaron las dependencias. Revise su conexion e intente de nuevo.
  goto fin
)
echo [OK] Entorno listo.
echo.

:listo
REM La hora de inicio, la de fin y el VERDE o ROJO los dice tools\prueba_rapida.py.
%PYEXE% tools\prueba_rapida.py

:fin
echo.
pause
