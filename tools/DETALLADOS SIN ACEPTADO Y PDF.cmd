@echo off
REM ====================================================================
REM  DETALLADOS SIN ACEPTADO Y PDF.cmd  -  Bot de doble clic del HUS.
REM
REM  Le quita al detallado de cada factura la plata que el hospital ya
REM  ACEPTO en la macro de respuesta, vuelve a cuadrar el subtotal, el
REM  total de la orden y el total en letras, y deja ademas un PDF por
REM  factura listo para anexar a la reclamacion.
REM
REM  Lo que NO cruza no se adivina: queda en la bitacora CSV.
REM
REM  Se instala solo openpyxl si falta. USO: doble clic.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title DETALLADOS SIN ACEPTADO - quitarle al detallado lo que ya se acepto

echo.
echo ============================================================
echo   DETALLADOS SIN LO ACEPTADO  +  PDF por factura
echo ============================================================
echo.

REM --- 1) Buscar Python (validando por ejecucion) ---------------------
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE goto instalarpython

REM --- 2) Localizar los motores Python --------------------------------
set "BASE=%~dp0"
if not exist "%BASE%descontar_aceptado_detallado.py" set "BASE=%~dp0tools\"
if not exist "%BASE%descontar_aceptado_detallado.py" (
  echo [ERROR] No encuentro descontar_aceptado_detallado.py junto a este .cmd
  echo         ni en la subcarpeta tools\.
  echo.
  pause
  exit /b 3
)

%PYEXE% -c "import openpyxl" >nul 2>&1
if errorlevel 1 (
  echo   Instalando openpyxl ^(solo la primera vez^)...
  %PYEXE% -m pip install --quiet openpyxl
)

REM --- 3) Pedir las dos rutas -----------------------------------------
echo   Arrastre aca cada cosa (o pegue la ruta) y pulse Enter.
echo.
set /p "DET=  1) CARPETA con un Excel por factura : "
set "DET=%DET:"=%"
if "%DET:~-1%"=="\" set "DET=%DET:~0,-1%"
if not exist "%DET%" (
  echo [ERROR] No existe esa carpeta: %DET%
  echo.
  pause
  exit /b 2
)

set /p "MACRO=  2) Excel de respuesta del motor    : "
set "MACRO=%MACRO:"=%"
if not exist "%MACRO%" (
  echo [ERROR] No existe ese archivo: %MACRO%
  echo.
  pause
  exit /b 2
)

REM --- 4) Carpetas de salida, al lado de los detallados ----------------
set "SALIDA=%DET%_SIN_ACEPTADO"
set "PDFS=%DET%_PDF"
set "BITACORA=%DET%_DESCUENTOS.csv"

echo.
echo   Detallados ajustados : %SALIDA%
echo   PDF por factura      : %PDFS%
echo   Bitacora del descuento: %BITACORA%
echo.

REM --- 5) Descontar lo aceptado ---------------------------------------
echo   [1/2] Quitandole a cada factura lo que ya se acepto...
echo.
%PYEXE% "%BASE%descontar_aceptado_detallado.py" --detallados "%DET%" --macro "%MACRO%" --salida "%SALIDA%" --bitacora "%BITACORA%"
if errorlevel 1 (
  echo.
  echo [ERROR] Fallo el descuento. Revise el mensaje de arriba.
  echo.
  pause
  exit /b 4
)

REM --- 6) Pasar a PDF --------------------------------------------------
echo.
echo   [2/2] Pasando los detallados ajustados a PDF...
echo.
%PYEXE% "%BASE%excel_a_pdf.py" --origen "%SALIDA%" --salida "%PDFS%" --reporte-csv "%DET%_PDF.csv"
if errorlevel 1 (
  echo.
  echo [AVISO] Los Excel quedaron bien, pero fallo el paso a PDF.
  echo         Revise que Excel o LibreOffice esten instalados.
  echo.
  pause
  exit /b 5
)

echo.
echo ============================================================
echo   LISTO
echo.
echo   Excel ajustados : %SALIDA%
echo   PDF por factura : %PDFS%
echo   Bitacora        : %BITACORA%
echo.
echo   REVISE LA BITACORA antes de radicar: ahi quedan las
echo   facturas donde lo descontado NO cuadra con la macro.
echo ============================================================
echo.
pause
exit /b 0

:instalarpython
echo [ERROR] No encuentro Python en este equipo.
echo         Instalelo desde https://www.python.org/downloads/
echo         marcando "Add python.exe to PATH".
echo.
pause
exit /b 1
