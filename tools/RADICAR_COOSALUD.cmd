@echo off
REM ====================================================================
REM  RADICAR_COOSALUD.cmd - Robot de radicacion, portal nuevo de COOSALUD
REM  (ctamedicas.coosalud.com). NO es el portal de glosas VCO.
REM  PERMISOS: sesion normal (doble clic; NO "Ejecutar como administrador").
REM
REM  La primera vez instala solo lo que falte, sin administrador:
REM    - Python 3.12 (winget o python.org, unos 25 MB),
REM    - los paquetes playwright (unos 40 MB), pypdf y openpyxl (pocos MB),
REM    - el navegador Chromium del robot (unos 170 MB). Si no se puede
REM      bajar, el robot usa Microsoft Edge.
REM  Despues muestra el menu del robot:
REM    1 revisar carpetas, 2 simulacro, 5 solo acuses y 6 organizar: NO envian;
REM    3 y 4: SI ENVIAN. Primero 1 factura (piloto), y el robot pregunta
REM      antes de seguir con las demas (G-31).
REM  Los acuses se bajan a COOSALUD\DESCARGAS DE ACUSE; la opcion 6 los pasa
REM  a la carpeta de cada ENV, al lado de IMG y RIPS, y salen de DESCARGAS (v8).
REM
REM  Tiene que estar en la misma carpeta que radicar_coosalud_portal.py.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title ROBOT RADICACION COOSALUD
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
set "ROBOT=%~dp0radicar_coosalud_portal.py"

echo.
echo ============================================================
echo   ROBOT DE RADICACION COOSALUD - E.S.E. HUS
echo   PERMISOS: sesion normal, sin administrador.
echo ============================================================
echo.
if not exist "%ROBOT%" goto sinrobot

REM --- 1) Buscar Python (validando que de verdad corra) ---------------
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE goto instalarpython

:deps
REM --- 2) El paquete del robot ----------------------------------------
%PYEXE% -c "import playwright, pypdf, openpyxl" >nul 2>&1 && goto navegador
echo [i] Instalando lo que falte de playwright, pypdf y openpyxl - hasta 45 MB, solo la primera vez...
REM Sin --upgrade: si playwright ya esta, no se cambia de version (eso obligaria a bajar otro navegador).
%PYEXE% -m pip install --user playwright pypdf openpyxl
REM pypdf (huellas del acuse) y openpyxl (Excel de Mis facturas) ayudan, pero sin ellos el robot igual corre.
%PYEXE% -c "import playwright" >nul 2>&1 && goto navegador
echo.
echo [ERROR] No quedo instalado playwright. Revise el internet del equipo.
goto finerror

:navegador
REM --- 3) El navegador del robot. Si ya esta, termina enseguida. -----
echo [i] Revisando el navegador del robot. La primera vez lo descarga:
echo     unos 170 MB, puede tardar varios minutos. No cierre la ventana.
%PYEXE% -m playwright install chromium
if errorlevel 1 echo [!] No se pudo bajar el navegador del robot: se usara Microsoft Edge.
echo [OK] Listo.

:correr
if /i "%~1"=="TODO" goto todo
%PYEXE% "%ROBOT%"
set "RC=%ERRORLEVEL%"
if "%RC%"=="10" goto fin
echo.
if "%RC%"=="0" (
  echo [OK] Termino. El registro y las fotos estan en la carpeta "Salida" que dice arriba.
) else (
  echo [!] El robot termino con un aviso o un error. Lea lo de arriba: ahi
  echo     dice que paso y que hacer. Lo ya hecho quedo anotado.
)
echo.
pause
goto correr

:todo
REM v7 (11-12-2026): RADICAR_COOSALUD_TODO.cmd llega aqui. Una sola corrida, sin menu.
%PYEXE% "%ROBOT%" --modo todo
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
  echo [OK] Termino. La lista REVISAR, el registro y el ZIP estan en la carpeta "Salida" que dice arriba.
) else (
  echo [!] El robot termino con un aviso o un error. Lea lo de arriba: ahi
  echo     dice que paso y que hacer. Lo ya hecho quedo anotado.
)
echo.
pause
exit /b %RC%

:sinrobot
echo [ERROR] No encuentro radicar_coosalud_portal.py al lado de este archivo.
echo         Copie los dos archivos del robot en la misma carpeta.
goto finerror

:finerror
echo.
pause
exit /b 1

:fin
echo.
echo   Hasta luego.
echo.
exit /b 0

REM ==== Instalacion automatica de Python (igual que RESPONDER_NUEVA_EPS.cmd) ==
:instalarpython
echo [i] No se encontro Python. Instalandolo automaticamente, sin administrador.
echo     Puede tardar unos minutos. NO cierre la ventana...
echo.
where winget >nul 2>&1 || goto py_descarga
winget install -e --id Python.Python.3.12 --scope user --silent --disable-interactivity --accept-package-agreements --accept-source-agreements >nul 2>&1
call :redetectar
if defined PYEXE goto pyok
:py_descarga
set "PYINST=%TEMP%\python_instalador_hus.exe"
set "PYURL=https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
del "%PYINST%" >nul 2>&1
echo [i] Descargando Python desde python.org - unos 25 MB, espere...
curl.exe -L -s -o "%PYINST%" "%PYURL%" 2>nul
if not exist "%PYINST%" powershell -NoProfile -Command "Invoke-WebRequest -Uri $env:PYURL -OutFile $env:PYINST" >nul 2>&1
if not exist "%PYINST%" goto sinpython
"%PYINST%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
del "%PYINST%" >nul 2>&1
call :redetectar
if defined PYEXE goto pyok
goto sinpython
:pyok
echo [OK] Python quedo instalado. Sigo...
echo.
goto deps
:redetectar
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if defined PYEXE goto :eof
python -c "import sys" >nul 2>&1 && set "PYEXE=python"
if defined PYEXE goto :eof
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set PYEXE="%%D\python.exe"
if defined PYEXE %PYEXE% -c "import sys" >nul 2>&1 || set "PYEXE="
goto :eof

:sinpython
echo [ERROR] No se pudo instalar Python. Instalelo de https://www.python.org/downloads/
echo         (marque "Add python.exe to PATH") y vuelva a dar doble clic aqui.
echo.
pause
exit /b 1
