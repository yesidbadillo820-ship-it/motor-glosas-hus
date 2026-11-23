@echo off
REM ====================================================================
REM  RESPUESTA TRAMITES DGH ADRES.cmd  -  Bot de doble clic del HUS.
REM  ULTIMO PASO del ciclo ADRES/FURIPS: despues de objetar en DGH y de
REM  radicar la respuesta ante el ADRES, DGH pide registrar la RESPUESTA
REM  del tramite. Este bot toma el export de seguimiento de DGH (hoja
REM  CRRPSEGUIMIENTORECEPCIONOBJECIO) y le llena las cuatro columnas:
REM
REM    FECHA DE CARGUE - CODIGO RESPUESTA - VALOR ACEPTADO - OBSERVACION
REM    (cada una donde diga su encabezado; si la plantilla no trae
REM    FECHA DE CARGUE, no se escribe fecha)
REM
REM  Las llena en TODOS los renglones: no deja ninguno vacio. Lo que no
REM  tiene respuesta renglon por renglon (las glosas del formulario
REM  FURIPS, causales 2102/2103) queda en RE9901 con la observacion que
REM  explica por que no se acepta valor.
REM
REM  Se instala solo pdfplumber si se van a leer los PDF radicados.
REM  USO: doble clic.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title RESPUESTA TRAMITES DGH ADRES - registrar la respuesta del tramite

echo.
echo ============================================================
echo   RESPUESTA DE TRAMITES DGH - ADRES / FURIPS
echo ============================================================
echo.

REM --- 1) Buscar Python (validando por ejecucion) ---------------------
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE goto instalarpython

REM --- 2) Localizar el motor Python -----------------------------------
set "MOTOR=%~dp0respuesta_tramites_dgh_adres.py"
if exist "%MOTOR%" goto pedir
set "MOTOR=%~dp0tools\respuesta_tramites_dgh_adres.py"
if exist "%MOTOR%" goto pedir
echo [ERROR] No encuentro respuesta_tramites_dgh_adres.py junto a este .cmd
echo         ni en la subcarpeta tools\.
echo.
pause
exit /b 3

:pedir
echo   Arrastre aca cada archivo (o pegue la ruta) y pulse Enter.
echo.
set /p "TRAMITE=  1) Export de seguimiento de DGH (la recepcion) : "
set "TRAMITE=%TRAMITE:"=%"
if not exist "%TRAMITE%" (
  echo [ERROR] No existe ese archivo: %TRAMITE%
  echo.
  pause
  exit /b 2
)

set /p "RTAS=  2) Excel del motor (Glosas ADRES ^> Exportar Excel) : "
set "RTAS=%RTAS:"=%"
if not exist "%RTAS%" (
  echo [ERROR] No existe ese archivo: %RTAS%
  echo         Sin el no hay con que responder renglon por renglon.
  echo.
  pause
  exit /b 2
)

set /p "PDFS=  3) Carpeta con los RTA_ADRES_HUS*.pdf (Enter = omitir) : "
set "PDFS=%PDFS:"=%"

set /p "PAQUETE=  4) Numero de paquete (p. ej. 31078) : "
set "PAQUETE=%PAQUETE:"=%"

set /p "FECHA=  5) Fecha de cargue dd/mm/aaaa (Enter = hoy) : "
set "FECHA=%FECHA:"=%"

REM --- 3) Dependencias solo si se van a leer los PDF -------------------
if defined PDFS (
  %PYEXE% -c "import pdfplumber" >nul 2>&1
  if errorlevel 1 (
    echo.
    echo   Instalando pdfplumber ^(solo la primera vez^)...
    %PYEXE% -m pip install --quiet pdfplumber
  )
)

REM --- 4) La salida queda al lado del export de DGH --------------------
for %%A in ("%TRAMITE%") do set "SALIDA=%%~dpA%%~nA_DILIGENCIADO.xlsx"

echo.
echo ------------------------------------------------------------
echo   Generando: %SALIDA%
echo ------------------------------------------------------------
echo.
set "OPC=--revisar"
if defined PAQUETE set "OPC=%OPC% --radicado "%PAQUETE%""
if defined FECHA set "OPC=%OPC% --fecha-cargue "%FECHA%""
if defined PDFS set "OPC=%OPC% --pdfs "%PDFS%""
%PYEXE% "%MOTOR%" "%TRAMITE%" "%RTAS%" "%SALIDA%" %OPC%
if errorlevel 1 (
  echo.
  echo   [ATENCION] Revise los avisos de arriba antes de subir nada a DGH.
  echo.
  pause
  exit /b 1
)

echo.
echo ------------------------------------------------------------
echo   ANTES DE SUBIRLO A DGH
echo ------------------------------------------------------------
echo   1. Abra el archivo y mire las columnas de la respuesta (las que
echo      dice el resumen de arriba): ningun renglon puede quedar vacio.
echo   2. Revise el resumen de arriba: cuanto se acepto en total y de
echo      donde salio cada respuesta.
echo   3. Haga el piloto de UNA factura antes del cargue masivo.
echo.
pause
exit /b 0

:instalarpython
echo [ERROR] No encuentro Python en este equipo.
echo         Instalelo desde https://www.python.org/downloads/ marcando
echo         la casilla "Add Python to PATH" y vuelva a intentar.
echo.
pause
exit /b 4
