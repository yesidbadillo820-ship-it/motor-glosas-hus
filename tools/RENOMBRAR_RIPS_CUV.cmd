@echo off
REM ====================================================================
REM  RENOMBRAR_RIPS_CUV.cmd  -  Deja el RIPS y el CUV con el nombre corto.
REM
REM  Recorre una carpeta y todas sus subcarpetas y renombra, de cada
REM  factura, estos dos archivos:
REM
REM     ResultadosDoker_HUS576137_141026084742091.json -> CUV_HUS576137.json
REM     Rips_HUS576137.json                            -> HUS576137.json
REM
REM  El numero de la factura se conserva. Lo que se quita es el pegote de
REM  fecha y hora del final, y el prefijo "Rips_".
REM
REM  COMO FUNCIONA ESTE BOT
REM     1. Instala Python si el equipo no lo tiene (ver abajo).
REM     2. Pregunta la carpeta.
REM     3. Pregunta las DOS OPCIONES: si el CUV lleva el NIT, y si se deja
REM        un ZIP por factura.
REM     4. Hace un SIMULACRO: dice que haria y NO toca ningun archivo.
REM     5. Pregunta si se aplica de verdad. Si se dice NO, no pasa nada.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador",
REM  tampoco para instalar Python: se instala SOLO PARA ESTE USUARIO
REM  (InstallAllUsers=0), que es la forma que no pide elevacion. Si en el
REM  hospital la red bloquea la descarga, el bot lo dice y abre la pagina
REM  de Python para instalarlo a mano. El bot no necesita ningun paquete
REM  de pip: es Python de la libreria estandar.
REM
REM  OJO - DONDE SE CORRE. Los archivos de verdad viven en el sistema de
REM  Facturacion (\\172.16.32.83\factura_electronica_net22). Renombrar ahi
REM  le cambia los nombres a Facturacion, no solo a Cartera. Si es esa la
REM  carpeta, conteste NO cuando pregunte si aplica, y use la opcion de
REM  copiar, que deja el original quieto.
REM
REM  USO: doble clic sobre este archivo. Funciona tanto dentro del
REM  repositorio (tools\) como en una carpeta suelta junto al .py.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title RENOMBRAR RIPS Y CUV - Motor de Glosas HUS

REM --- El .py: al lado de este .cmd, o en tools\ del repositorio -------
set "BOT=%~dp0renombrar_rips_cuv.py"
if not exist "%BOT%" set "BOT=%~dp0tools\renombrar_rips_cuv.py"
if not exist "%BOT%" set "BOT=%~dp0..\tools\renombrar_rips_cuv.py"
if not exist "%BOT%" (
  echo [ERROR] No encuentro renombrar_rips_cuv.py
  echo         Tiene que estar en la misma carpeta que este archivo.
  echo.
  pause
  exit /b 2
)

echo.
echo ==============================================================
echo   RENOMBRAR EL RIPS Y EL CUV
echo ==============================================================
echo.
echo   Rips_HUS576137.json                     ^-^-^>  HUS576137.json
echo   ResultadosDoker_HUS576137_1410...json   ^-^-^>  CUV_HUS576137.json
echo.

REM --- Python: se busca, y si no esta, se instala ----------------------
call :BUSCAR_PYTHON
if defined PY goto :TENGO_PYTHON

echo ── Este equipo no tiene Python. Lo instalo ahora.
echo    Se instala solo para su usuario: NO pide permisos de administrador.
echo    Tarda unos minutos. No cierre esta ventana.
echo.

REM  1) winget, que es lo que trae Windows 10 y 11 al dia.
where winget >nul 2>&1
if not errorlevel 1 (
  echo    Probando con winget...
  winget install -e --id Python.Python.3.12 --scope user --silent ^
    --accept-package-agreements --accept-source-agreements
  call :BUSCAR_PYTHON
  if defined PY goto :INSTALADO
)

REM  2) El instalador de python.org, en modo "solo para mi".
echo    Probando con el instalador de python.org...
set "DESCARGA=%TEMP%\python-instalador.exe"
set "URLPY=https://www.python.org/ftp/python/3.12.7/python-3.12.7-amd64.exe"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "try { Invoke-WebRequest -Uri '%URLPY%' -OutFile '%DESCARGA%' -UseBasicParsing; exit 0 } catch { exit 1 }"
if exist "%DESCARGA%" (
  echo    Instalando... ^(no pide administrador^)
  "%DESCARGA%" /passive InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_test=0
  del "%DESCARGA%" >nul 2>&1
  call :BUSCAR_PYTHON
  if defined PY goto :INSTALADO
)

REM  3) No se pudo: se dice por que y se abre la pagina.
echo.
echo ==============================================================
echo   NO SE PUDO INSTALAR PYTHON SOLO
echo ==============================================================
echo.
echo   Lo mas probable es que la red del hospital bloquee la descarga.
echo   Le abro la pagina de Python para que lo instale a mano:
echo.
echo     1. Baje "Windows installer ^(64-bit^)".
echo     2. Al instalar, marque "Add python.exe to PATH".
echo     3. Vuelva a dar doble clic a este archivo.
echo.
start "" "https://www.python.org/downloads/windows/"
pause
exit /b 2

:INSTALADO
echo.
echo    Python quedo instalado.
echo    OJO: si el bot no lo encuentra en el siguiente paso, cierre esta
echo         ventana y vuelva a dar doble clic. Windows necesita una
echo         ventana nueva para ver el PATH recien cambiado.
echo.

:TENGO_PYTHON
for /f "tokens=*" %%v in ('%PY% --version 2^>^&1') do set "VERPY=%%v"
echo ── Python: %VERPY%
echo.

REM --- La carpeta -----------------------------------------------------
set "CARPETA=%~1"
if not defined CARPETA (
  echo Escriba o arrastre aqui la carpeta que hay que recorrer.
  echo Se revisan tambien todas sus subcarpetas.
  echo.
  set /p "CARPETA=Carpeta: "
)
if not defined CARPETA (
  echo [ERROR] No se indico ninguna carpeta.
  pause
  exit /b 2
)
REM Quita las comillas si se arrastro la carpeta a la ventana.
set "CARPETA=%CARPETA:"=%"
if not exist "%CARPETA%\" (
  echo [ERROR] No existe la carpeta: %CARPETA%
  pause
  exit /b 2
)

REM --- Las dos opciones que se marcan ---------------------------------
echo.
echo ==============================================================
echo   LAS DOS OPCIONES
echo ==============================================================
echo.
echo   1^) EL NIT EN EL CUV
echo        SI  ^-^>  CUV_900006037_HUS576137.json
echo                ^(como los envios que ya se radicaron bien^)
echo        NO  ^-^>  CUV_HUS576137.json
echo.
set "OPNIT="
set /p "OPNIT=El CUV lleva el NIT? (SI / NO, Enter = NO): "
if /i "%OPNIT%"=="SI" (set "FNIT=si") else (set "FNIT=no")

echo.
echo   2^) EL ZIP POR FACTURA
echo        SI  ^-^>  ademas de los archivos, deja HUS576137.zip con los
echo                dos dentro ^(una factura, un ZIP^)
echo        NO  ^-^>  solo la carpeta con los archivos sueltos
echo.
set "OPZIP="
set /p "OPZIP=Deja un ZIP por factura? (SI / NO, Enter = NO): "
if /i "%OPZIP%"=="SI" (set "FZIP=si") else (set "FZIP=no")

set "OPCIONES=--nit %FNIT% --zip %FZIP%"

echo.
echo ==============================================================
echo   PASO 1 de 2 - SIMULACRO. No se toca ningun archivo.
echo ==============================================================
echo.
%PY% "%BOT%" "%CARPETA%" %OPCIONES%
if errorlevel 2 (
  echo.
  echo [ERROR] El simulacro no pudo correr. No se aplico nada.
  pause
  exit /b 2
)

echo.
echo ==============================================================
echo   PASO 2 de 2
echo ==============================================================
echo.
echo   Arriba esta lo que se haria. Revise el resumen y el informe.
echo.
echo   Si la carpeta es del sistema de Facturacion ^(net22^), conteste NO.
echo   Ahi se usa la opcion de copiar, que no toca los originales:
echo.
echo     %PY% "%BOT%" "%CARPETA%" --aplicar %OPCIONES% --copiar-a "D:\USUARIO CARTERA\Documents\RIPS RENOMBRADOS"
echo.
set "APLICAR="
set /p "APLICAR=Renombrar de verdad, en el sitio? (escriba SI y Enter): "
if /i not "%APLICAR%"=="SI" (
  echo.
  echo No se aplico nada. Los archivos quedaron como estaban.
  echo.
  pause
  exit /b 0
)

echo.
%PY% "%BOT%" "%CARPETA%" --aplicar %OPCIONES%
set "CODIGO=%ERRORLEVEL%"
echo.
if "%CODIGO%"=="0" (
  echo ==============================================================
  echo   LISTO - todo quedo renombrado.
  echo ==============================================================
) else (
  echo ==============================================================
  echo   TERMINO, PERO HAY RENGLONES QUE REVISAR.
  echo   Abra el informe .csv y mire los que dicen CHOCA o ERROR.
  echo ==============================================================
)
echo.
pause
exit /b %CODIGO%

REM ── Busca Python y deja el lanzador en %PY%, o %PY% vacio ───────────
:BUSCAR_PYTHON
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY (
  where python >nul 2>&1 && python --version >nul 2>&1 && set "PY=python"
)
if not defined PY (
  if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
  )
)
goto :eof
