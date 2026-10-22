@echo off
REM ====================================================================
REM  VALIDAR_PLANOS_ADRES.cmd  -  Bot de doble clic del Motor Glosas HUS.
REM
REM  Valida los ARCHIVOS PLANOS de la Circular 022/2023 de la ADRES:
REM  FURIPS1, FURIPS2, FURTRAN, FUCTAS y FURCEN. Revisa:
REM   1) La NOMENCLATURA del nombre de cada archivo (prefijo + codigo +
REM      fecha/periodo/hora, con expresion regular).
REM   2) Las REGLAS GENERALES de la Circular: campos separados por coma,
REM      sin comillas, fechas DD/MM/AAAA, numeros sin puntos ni comas,
REM      sin relleno de ceros/espacios, longitudes MAXIMAS.
REM   3) La malla campo a campo de FURIPS 1 (102 campos) y FURIPS 2 (9).
REM  Deja un INFORME EXCEL detallado (RESUMEN con semaforo, HALLAZGOS,
REM  POR CAMPO, AVISOS y LEYENDA): REPORTE_PLANOS_ADRES_<fecha>.xlsx
REM  (con --formato tambien puede salir en CSV o JSON).
REM
REM  USO:
REM   1) Copie este .cmd JUNTO con validar_planos_adres.py y
REM      validar_furips.py a la carpeta donde estan los TXT.
REM   2) Doble clic. Tambien puede ARRASTRAR una carpeta o un TXT
REM      encima del .cmd.
REM
REM  Instala solo openpyxl (para el Excel) si falta; NO modifica los
REM  archivos validados: solo LEE.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title VALIDAR PLANOS ADRES - Motor Glosas HUS

echo.
echo ============================================================
echo   VALIDAR ARCHIVOS PLANOS - Circular 022/2023 ADRES
echo   (FURIPS1, FURIPS2, FURTRAN, FUCTAS, FURCEN)
echo ============================================================
echo.

set "RUTA=%~1"
if not defined RUTA set "RUTA=%~dp0"
if "%RUTA:~-1%"=="\" set "RUTA=%RUTA:~0,-1%"
echo [i] Ruta a validar: "%RUTA%"
echo.

set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE call :redetectar
if not defined PYEXE call :instalarpython
if not defined PYEXE (
    echo [X] No se pudo instalar Python. Instalelo desde https://www.python.org/downloads/
    echo     marcando la casilla "Add python.exe to PATH" y vuelva a dar doble clic.
    pause
    exit /b 1
)

if not exist "%~dp0validar_planos_adres.py" (
    echo [X] No encuentro validar_planos_adres.py junto a este .cmd.
    echo     Copie validar_planos_adres.py y validar_furips.py aqui.
    pause
    exit /b 1
)
if not exist "%~dp0validar_furips.py" (
    echo [X] Falta validar_furips.py junto a este .cmd ^(trae la malla de
    echo     campos de la Circular^). Copielo a esta misma carpeta.
    pause
    exit /b 1
)

%PYEXE% -c "import openpyxl" >nul 2>&1 || (
    echo [i] Instalando el componente de Excel ^(openpyxl^), espere...
    %PYEXE% -m pip install --quiet --user openpyxl
)

%PYEXE% "%~dp0validar_planos_adres.py" --ruta "%RUTA%"
echo.
echo ============================================================
echo   Listo. Revise el Excel REPORTE_PLANOS_ADRES_*.xlsx
echo   que quedo en: "%RUTA%"
echo ============================================================
pause
exit /b 0

REM ==== Python: buscarlo donde lo deja cada instalador, o instalarlo ====
REM  (20-10-2026: en un PC sin Python el bot se detenia; ahora se instala
REM  solo, por usuario y sin administrador, como en AUDITAR_DEV_EPS.cmd.
REM  Tambien se busca en %LOCALAPPDATA%\Python\pythoncore-3*, donde lo deja
REM  el instalador nuevo de python.org, que no siempre lo agrega al PATH.)
:redetectar
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if defined PYEXE goto :eof
python -c "import sys" >nul 2>&1 && set "PYEXE=python"
if defined PYEXE goto :eof
for /d %%D in ("%LOCALAPPDATA%\Python\pythoncore-3*") do if exist "%%D\python.exe" set PYEXE="%%D\python.exe"
if not defined PYEXE for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set PYEXE="%%D\python.exe"
if defined PYEXE %PYEXE% -c "import sys" >nul 2>&1 || set "PYEXE="
goto :eof

:instalarpython
echo [i] No se encontro Python. Instalandolo automaticamente (sin administrador);
echo     puede tardar unos minutos, NO cierre la ventana...
echo.
where winget >nul 2>&1 && winget install -e --id Python.Python.3.12 --silent --disable-interactivity --accept-package-agreements --accept-source-agreements >nul 2>&1
call :redetectar
if defined PYEXE goto :eof
set "PYINST=%TEMP%\python_instalador_hus.exe"
set "PYURL=https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
del "%PYINST%" >nul 2>&1
echo [i] Descargando Python desde python.org - 25 MB aprox., espere...
curl.exe -L -s -o "%PYINST%" "%PYURL%" 2>nul
if not exist "%PYINST%" powershell -NoProfile -Command "Invoke-WebRequest -Uri $env:PYURL -OutFile $env:PYINST" >nul 2>&1
if exist "%PYINST%" "%PYINST%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
del "%PYINST%" >nul 2>&1
call :redetectar
goto :eof
