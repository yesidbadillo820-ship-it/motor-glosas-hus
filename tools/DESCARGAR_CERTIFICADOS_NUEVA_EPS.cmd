@echo off
REM ====================================================================
REM  DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd - certificados de radicacion
REM  de NUEVA EPS (portal FACTRAMED), uno por lote, y su consolidado.
REM  PERMISOS: sesion normal (doble clic; NO "Ejecutar como administrador").
REM
REM  La primera vez instala solo lo que falte, sin administrador:
REM    - Python 3.12 (winget o python.org, unos 25 MB),
REM    - los paquetes playwright, openpyxl y pdfplumber (unos 50 MB),
REM    - el navegador Chromium del robot (unos 170 MB).
REM  Despues muestra el menu:
REM    1 piloto: baja el certificado de UN lote, el mas reciente;
REM    2 todos: baja los certificados de todos los lotes desde el
REM      01-01-2025 hasta hoy. Si se corta, sigue donde iba;
REM    3 unos lotes: los numeros que usted escriba;
REM    4 consolidado: arma el Excel con lo ya bajado (lote, radicado,
REM      factura y valor radicado).
REM  El robot NO GUARDA NADA en el portal: solo consulta y descarga.
REM
REM  Tienen que estar en la misma carpeta que este archivo:
REM    descargar_certificados_nueva_eps.py, consolidar_certificados_nueva_eps.py,
REM    responder_glosas_nueva_eps.py y _dinero.py.
REM  El paso a paso esta en LEEME_certificados_nueva_eps.txt.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title CERTIFICADOS NUEVA EPS - FACTRAMED
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
set "ROBOT=%~dp0descargar_certificados_nueva_eps.py"

echo.
echo ============================================================
echo   CERTIFICADOS DE RADICACION - NUEVA EPS (FACTRAMED) - E.S.E. HUS
echo   PERMISOS: sesion normal, sin administrador.
echo ============================================================
echo.
if not exist "%ROBOT%" goto sinrobot
if not exist "%~dp0consolidar_certificados_nueva_eps.py" goto sinrobot
if not exist "%~dp0responder_glosas_nueva_eps.py" goto sinrobot
if not exist "%~dp0_dinero.py" goto sinrobot

REM --- 1) Buscar Python (validando que de verdad corra) ---------------
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE goto instalarpython

:deps
REM --- 2) Los paquetes del robot -------------------------------------
%PYEXE% -c "import playwright, openpyxl, pdfplumber" >nul 2>&1 && goto navegador
echo [i] Instalando playwright, openpyxl y pdfplumber - unos 50 MB, solo la primera vez...
%PYEXE% -m pip install --user --upgrade playwright openpyxl pdfplumber
%PYEXE% -c "import playwright, openpyxl, pdfplumber" >nul 2>&1 && goto navegador
echo.
echo [ERROR] No quedaron instalados playwright, openpyxl y pdfplumber.
echo         Revise el internet del equipo. Si sale por un proxy, mire
echo         "Si algo falla" en LEEME_certificados_nueva_eps.txt.
goto finerror

:navegador
REM --- 3) El navegador del robot. Si ya esta, termina enseguida. -----
echo [i] Revisando el navegador del robot. La primera vez lo descarga:
echo     unos 170 MB, puede tardar varios minutos. No cierre la ventana.
%PYEXE% -m playwright install chromium
if errorlevel 1 goto sinnavegador
echo [OK] Todo instalado.

:menu
echo.
echo   Que quiere hacer?
echo.
echo     [1] PILOTO - baja el certificado de UN lote, el mas reciente.
echo         Es lo primero que se corre, con cada cuenta.
echo     [2] TODOS - baja los certificados de todos los lotes desde el
echo         01-01-2025 hasta hoy. Si se corta, sigue donde iba.
echo     [3] UNOS LOTES - solo los numeros de lote que usted escriba.
echo     [4] CONSOLIDADO - arma el Excel con lo ya bajado: lote, numero
echo         de radicado, numero de factura y valor radicado.
echo     [5] LOTES VACIOS, PILOTO - lee en el portal que facturas tenia
echo         UNO de los lotes que traen el certificado vacio. Va antes
echo         del 6.
echo     [6] LOTES VACIOS, TODOS - lo mismo con todos los lotes vacios de
echo         la cuenta con la que usted entre. Si se corta, sigue donde
echo         iba. Se corre una vez con cada cuenta.
echo     [7] Salir
echo.
echo   Para hacer las tres cuentas a la vez, abra este archivo tres veces
echo   y entre con una cuenta distinta en cada ventana.
echo.
set "OPC="
set /p "OPC=  Numero: "
if not defined OPC goto menu
if "%OPC%"=="1" goto piloto
if "%OPC%"=="2" goto todos
if "%OPC%"=="3" goto lotes
if "%OPC%"=="4" goto consolidado
if "%OPC%"=="5" goto vacios_piloto
if "%OPC%"=="6" goto vacios
if "%OPC%"=="7" goto fin
goto menu

:piloto
call :como_entrar
%PYEXE% "%ROBOT%" --piloto
set "RC=%ERRORLEVEL%"
goto despues

:todos
call :como_entrar
%PYEXE% "%ROBOT%" --todos
set "RC=%ERRORLEVEL%"
goto despues

:lotes
echo.
echo   Escriba los numeros de lote separados por coma (por ejemplo
echo   657906,657921) y oprima Enter. Enter sin nada vuelve al menu:
set "LOTES="
set /p "LOTES=  Lotes: "
if not defined LOTES goto menu
set "LOTES=%LOTES:"=%"
call :como_entrar
%PYEXE% "%ROBOT%" --lotes "%LOTES%"
set "RC=%ERRORLEVEL%"
goto despues

:consolidado
%PYEXE% "%ROBOT%" --consolidar
set "RC=%ERRORLEVEL%"
goto despues

:vacios_piloto
call :como_entrar
%PYEXE% "%ROBOT%" --vacios --max-lotes 1
set "RC=%ERRORLEVEL%"
goto despues

:vacios
call :como_entrar
%PYEXE% "%ROBOT%" --vacios
set "RC=%ERRORLEVEL%"
goto despues

:despues
echo.
if "%RC%"=="0" (
  echo [OK] Termino. Lo que produjo esta en la carpeta que dice arriba.
) else (
  echo [!] El robot termino con un aviso o un error. Lea lo de arriba: ahi
  echo     dice que paso y que hacer. Lo ya bajado quedo guardado.
)
echo.
pause
goto menu

:como_entrar
echo.
echo   Se abre una ventana del navegador en la pagina de entrada del portal.
echo   Escriba AHI el usuario y la clave de una de las tres cuentas de
echo   radicacion (puede pegarlos) y oprima Ingresar. El robot lo espera
echo   hasta 5 minutos y despues sigue solo: desde ese momento no toque la
echo   ventana mientras trabaja. El robot no guarda usuarios ni claves.
echo.
goto :eof

:sinrobot
echo [ERROR] Faltan archivos del robot al lado de este archivo. Tienen que
echo         estar juntos: descargar_certificados_nueva_eps.py,
echo         consolidar_certificados_nueva_eps.py, responder_glosas_nueva_eps.py
echo         y _dinero.py.
goto finerror

:sinnavegador
echo.
echo [ERROR] No se pudo descargar el navegador del robot.
echo         Revise el internet del equipo. Si sale por un proxy, mire
echo         "Si algo falla" en LEEME_certificados_nueva_eps.txt.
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
