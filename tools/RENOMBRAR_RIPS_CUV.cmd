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
REM     1. Pide la carpeta.
REM     2. Pregunta las DOS OPCIONES: si el CUV lleva el NIT, y si se deja
REM        un ZIP por factura.
REM     3. Hace un SIMULACRO: dice que haria y NO toca ningun archivo.
REM     4. Pregunta si se aplica de verdad. Si se dice NO, no pasa nada.
REM
REM  OJO - DONDE SE CORRE. Los archivos de verdad viven en el sistema de
REM  Facturacion (\\172.16.32.83\factura_electronica_net22). Renombrar ahi
REM  le cambia los nombres a Facturacion, no solo a Cartera. Si es esa la
REM  carpeta, conteste NO y use la opcion de copiar, que deja el original
REM  quieto:
REM     py tools\renombrar_rips_cuv.py "<origen>" --aplicar --copiar-a "<destino>"
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  USO: doble clic sobre este archivo.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title RENOMBRAR RIPS Y CUV - Motor de Glosas HUS
cd /d "%~dp0\.."

echo.
echo ==============================================================
echo   RENOMBRAR EL RIPS Y EL CUV
echo ==============================================================
echo.
echo   Rips_HUS576137.json                     ^-^-^>  HUS576137.json
echo   ResultadosDoker_HUS576137_1410...json   ^-^-^>  CUV_HUS576137.json
echo.

REM --- Python: se busca el lanzador y, si no, el ejecutable ------------
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY (
  echo [ERROR] No se encontro Python en este equipo.
  echo         Instalelo desde https://www.python.org/downloads/windows/
  echo         y marque "Add python.exe to PATH".
  echo.
  pause
  exit /b 2
)

REM --- La carpeta -----------------------------------------------------
set "CARPETA=%~1"
if not defined CARPETA (
  echo Escriba o arrastre aqui la carpeta que hay que recorrer
  echo (se revisan tambien todas sus subcarpetas^):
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
echo                (como los envios que ya se radicaron bien^)
echo        NO  ^-^>  CUV_HUS576137.json
echo.
set "OPNIT="
set /p "OPNIT=El CUV lleva el NIT? (SI / NO, Enter = NO^): "
if /i "%OPNIT%"=="SI" (set "FNIT=si") else (set "FNIT=no")

echo.
echo   2^) EL ZIP POR FACTURA
echo        SI  ^-^>  ademas de los archivos, deja HUS576137.zip con los dos
echo                dentro (una factura, un ZIP^)
echo        NO  ^-^>  solo la carpeta con los archivos sueltos
echo.
set "OPZIP="
set /p "OPZIP=Deja un ZIP por factura? (SI / NO, Enter = NO^): "
if /i "%OPZIP%"=="SI" (set "FZIP=si") else (set "FZIP=no")

set "OPCIONES=--nit %FNIT% --zip %FZIP%"

echo.
echo ==============================================================
echo   PASO 1 de 2 - SIMULACRO (no se toca ningun archivo^)
echo ==============================================================
echo.
%PY% tools\renombrar_rips_cuv.py "%CARPETA%" %OPCIONES%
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
echo   Si la carpeta es del sistema de Facturacion (net22^), conteste NO:
echo   ahi se usa la opcion de copiar, que no toca los originales:
echo     py tools\renombrar_rips_cuv.py "^<origen^>" --aplicar %OPCIONES% --copiar-a "^<destino^>"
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
%PY% tools\renombrar_rips_cuv.py "%CARPETA%" --aplicar %OPCIONES%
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
