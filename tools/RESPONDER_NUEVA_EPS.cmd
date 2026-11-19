@echo off
REM ====================================================================
REM  RESPONDER_NUEVA_EPS.cmd - Robot de NUEVA EPS, portal FACTRAMED.
REM  PERMISOS: sesion normal (doble clic; NO "Ejecutar como administrador").
REM
REM  La primera vez instala solo lo que falte, sin administrador:
REM    - Python 3.12 (winget o python.org, unos 25 MB),
REM    - los paquetes playwright y openpyxl (unos 40 MB),
REM    - el navegador Chromium del robot (unos 170 MB).
REM  Despues muestra el menu:
REM    1 reconocer y 2 simulacro: NO guardan nada en el portal;
REM    3 piloto: SI GUARDA, 3 items de 1 factura, y lo comprueba al recargar;
REM    4 masivo: SI GUARDA la lista entera; solo arranca si ese dia hubo
REM      un piloto bien (G-31);
REM    5 masivo en varias ventanas: igual que el 4, pero cada ventana
REM      contesta su pedazo de la lista al mismo tiempo (version D).
REM
REM  Tienen que estar en la misma carpeta que este archivo:
REM    responder_glosas_nueva_eps.py y textos_respuesta_nueva_eps.json.
REM  El paso a paso esta en LEEME_robot_nueva_eps.txt.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title ROBOT NUEVA EPS - FACTRAMED
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
set "ROBOT=%~dp0responder_glosas_nueva_eps.py"

echo.
echo ============================================================
echo   ROBOT NUEVA EPS - PORTAL FACTRAMED - E.S.E. HUS
echo   PERMISOS: sesion normal, sin administrador.
echo ============================================================
echo.
if not exist "%ROBOT%" goto sinrobot
if not exist "%~dp0textos_respuesta_nueva_eps.json" goto sintextos

REM --- 1) Buscar Python (validando que de verdad corra) ---------------
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE goto instalarpython

:deps
REM --- 2) Los paquetes del robot -------------------------------------
%PYEXE% -c "import playwright, openpyxl" >nul 2>&1 && goto navegador
echo [i] Instalando playwright y openpyxl - unos 40 MB, solo la primera vez...
%PYEXE% -m pip install --user --upgrade playwright openpyxl
%PYEXE% -c "import playwright, openpyxl" >nul 2>&1 && goto navegador
echo.
echo [ERROR] No quedaron instalados playwright y openpyxl.
echo         Revise el internet del equipo. Si sale por un proxy, mire el
echo         Paso 2 de LEEME_robot_nueva_eps.txt.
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
echo     [1] Reconocer el portal - abre una factura y toma nota de la
echo         pantalla. NO guarda nada. Es lo primero que se corre.
echo     [2] Simulacro con la lista de facturas - lee cada factura y arma
echo         el Excel del plan. NO guarda nada.
echo     [3] PILOTO - SI GUARDA: contesta 3 items de 1 factura y los comprueba.
echo     [4] MASIVO - SI GUARDA: contesta toda la lista. Solo despues de un
echo         piloto bien ese mismo dia.
echo     [5] MASIVO EN VARIAS VENTANAS - SI GUARDA: cada ventana contesta su
echo         pedazo de la lista al mismo tiempo. Mas rapido.
echo     [6] Salir
echo.
set "OPC="
set /p "OPC=  Numero: "
if not defined OPC goto menu
if "%OPC%"=="1" goto reconocer
if "%OPC%"=="2" goto simulacro
if "%OPC%"=="3" goto piloto
if "%OPC%"=="4" goto masivo
if "%OPC%"=="5" goto partes
if "%OPC%"=="6" goto fin
goto menu

:reconocer
call :como_entrar
%PYEXE% "%ROBOT%" --reconocer --con-cabeza --entrar-a-mano
set "RC=%ERRORLEVEL%"
goto despues

:simulacro
echo.
echo   Arrastre aqui el archivo de la lista (Excel .xlsx o .txt con los
echo   numeros HUS) y oprima Enter:
set "LISTA="
set /p "LISTA=  Lista: "
if not defined LISTA goto menu
set "LISTA=%LISTA:"=%"
REM Sin bloques ( ): un nombre como "lista (1).xlsx" los romperia.
if exist "%LISTA%" goto simulacro_correr
echo [ERROR] No encuentro ese archivo: "%LISTA%"
goto simulacro
:simulacro_correr
call :como_entrar
%PYEXE% "%ROBOT%" --simulacro --lista "%LISTA%" --con-cabeza --entrar-a-mano
set "RC=%ERRORLEVEL%"
goto despues

:piloto
echo.
echo   Numero de la factura del piloto (por ejemplo HUS564579) y Enter:
set "FAC="
set /p "FAC=  Factura: "
if not defined FAC goto menu
set "FAC=%FAC:"=%"
call :como_entrar
%PYEXE% "%ROBOT%" --piloto --solo "%FAC%" --con-cabeza --entrar-a-mano
set "RC=%ERRORLEVEL%"
echo.
echo   Revise en el portal la factura del piloto: el item tiene que decir
echo   "Respuesta a glosa: 999" con el texto completo. Si esta bien, siga
echo   con la opcion 4 (una ventana) o la 5 (varias ventanas).
goto despues

:masivo
echo.
echo   OJO: el masivo SI GUARDA en el portal todas las facturas de la lista.
echo   Arrastre aqui el archivo de la lista (Excel .xlsx o .txt con los
echo   numeros HUS) y oprima Enter. Enter sin nada vuelve al menu:
set "LISTA="
set /p "LISTA=  Lista: "
if not defined LISTA goto menu
set "LISTA=%LISTA:"=%"
if exist "%LISTA%" goto masivo_correr
echo [ERROR] No encuentro ese archivo: "%LISTA%"
goto masivo
:masivo_correr
call :como_entrar
%PYEXE% "%ROBOT%" --masivo --lista "%LISTA%" --con-cabeza --entrar-a-mano
set "RC=%ERRORLEVEL%"
goto despues

:partes
echo.
echo   MASIVO EN VARIAS VENTANAS - SI GUARDA en el portal. Cada ventana
echo   contesta su pedazo de la lista, al mismo tiempo que las otras.
echo   Abra este archivo una vez por ventana (2 o 3 ventanas), escoja en
echo   cada una esta opcion con la MISMA lista y un numero distinto.
echo   Cada ventana pide entrar al portal a mano.
echo.
echo   Arrastre aqui el archivo de la lista y oprima Enter. Enter sin nada
echo   vuelve al menu:
set "LISTA="
set /p "LISTA=  Lista: "
if not defined LISTA goto menu
set "LISTA=%LISTA:"=%"
if exist "%LISTA%" goto partes_cuantas
echo [ERROR] No encuentro ese archivo: "%LISTA%"
goto partes
:partes_cuantas
set "NPART="
set /p "NPART=  En cuantas ventanas lo va a correr (2 a 4): "
if not defined NPART goto menu
set "KPART="
set /p "KPART=  Que numero es ESTA ventana (1 a %NPART%): "
if not defined KPART goto menu
call :como_entrar
%PYEXE% "%ROBOT%" --masivo --lista "%LISTA%" --parte "%KPART%/%NPART%" --con-cabeza --entrar-a-mano
set "RC=%ERRORLEVEL%"
goto despues

:despues
echo.
if "%RC%"=="0" (
  echo [OK] Termino. Lo que produjo esta en la carpeta que dice arriba.
) else (
  echo [!] El robot termino con un aviso o un error. Lea lo de arriba: ahi
  echo     dice que paso y que hacer. Lo ya hecho quedo guardado.
)
echo.
pause
goto menu

:como_entrar
echo.
echo   Se abre una ventana del navegador en la pagina de entrada del portal.
echo   Escriba AHI su usuario y su clave (puede pegarlos) y oprima Ingresar.
echo   El robot lo espera hasta 5 minutos y despues sigue solo: desde ese
echo   momento no toque la ventana mientras trabaja.
echo.
goto :eof

:sinrobot
echo [ERROR] No encuentro responder_glosas_nueva_eps.py al lado de este archivo.
echo         Copie los tres archivos del robot en la misma carpeta.
goto finerror

:sintextos
echo [ERROR] No encuentro textos_respuesta_nueva_eps.json al lado de este archivo.
echo         Copie los tres archivos del robot en la misma carpeta.
goto finerror

:sinnavegador
echo.
echo [ERROR] No se pudo descargar el navegador del robot.
echo         Revise el internet del equipo. Si sale por un proxy, mire el
echo         Paso 2 de LEEME_robot_nueva_eps.txt.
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

REM ==== Instalacion automatica de Python (igual que CARGAR_SIIFA.cmd) ==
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
