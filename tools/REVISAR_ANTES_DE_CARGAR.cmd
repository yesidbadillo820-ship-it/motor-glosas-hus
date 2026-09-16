@echo off
REM ====================================================================
REM  REVISAR_ANTES_DE_CARGAR.cmd  -  Bot de doble clic del Motor Glosas HUS.
REM  Lee el archivo de respuestas COMO LO LEERIA LA EPS, antes de cargarlo
REM  al portal, y dice renglon por renglon cual se va a perder y por que.
REM
REM  Pon este .cmd junto al Excel de respuestas (el export del DGH, o el
REM  que sea que lleve la columna con la respuesta del motor) y dale
REM  doble clic. Si hay varios Excel te pregunta cual.
REM
REM  Deja al lado un archivo AUDITORIA_<nombre>.xlsx con el veredicto, el
REM  motivo y la plata en juego, mas una hoja Resumen.
REM
REM  POR QUE EXISTE: el cargue del 16-09-2026 llevaba 3.607 renglones
REM  ($288 millones) que la EPS ratifica sin discutir, y el mismo defecto
REM  ya estaba en el archivo del 20 de agosto. Un minuto de este bot lo
REM  habria mostrado.
REM
REM  Se instala solo Python y openpyxl si faltan.
REM  USO: doble clic. NO necesita "Ejecutar como administrador".
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title REVISAR ANTES DE CARGAR - Motor Glosas HUS

echo.
echo ============================================================
echo   REVISAR ANTES DE CARGAR  -  se lee como lo leeria la EPS
echo ============================================================
echo.

set "AQUI=%~dp0"
set "REPO=%AQUI%.."

REM --- Python: el del entorno del motor si existe, si no el del sistema ---
set "PY=%REPO%\venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" --version >nul 2>&1
if errorlevel 1 (
  echo   [ERROR] No encuentro Python. Instalalo desde python.org y vuelve a
  echo           darle doble clic a este archivo.
  echo.
  pause
  exit /b 1
)

"%PY%" -c "import openpyxl" >nul 2>&1
if errorlevel 1 (
  echo   Instalando lo que falta ^(openpyxl^)...
  "%PY%" -m pip install --quiet openpyxl
)

REM --- Que archivo revisar ---
set "ARCHIVO=%~1"
if not "%ARCHIVO%"=="" goto :revisar

REM  El listado se arma con una subrutina y no con un bloque anidado: dentro
REM  de un ( ... ) de CMD, un `echo` con parentesis sin escapar mata el bot
REM  entero al leerlo, aunque esa rama no se ejecute. Lo aprendio el repo el
REM  16-09-2026 con UNIR_SOPORTES_ADRES.cmd, y una prueba lo vigila.
set /a N=0
for %%F in ("%AQUI%*.xlsx") do call :ofrecer "%%~fF" "%%~nxF"
if %N%==0 (
  echo   No hay ningun Excel junto a este archivo.
  echo   Copia aca el Excel de respuestas y vuelve a darle doble clic.
  echo.
  pause
  exit /b 1
)
if %N%==1 (
  call set "ARCHIVO=%%OPCION_1%%"
  goto :revisar
)
echo.
set /p "ELEGIDO=  Cual reviso? (numero) "
call set "ARCHIVO=%%OPCION_%ELEGIDO%%%"
if "%ARCHIVO%"=="" (
  echo   Esa opcion no existe.
  echo.
  pause
  exit /b 1
)

:revisar
echo.
echo   Revisando: %ARCHIVO%
"%PY%" "%REPO%\tools\auditar_respuestas_antes_de_cargar.py" "%ARCHIVO%"
if errorlevel 1 (
  echo.
  echo   No se pudo revisar el archivo. Mira el mensaje de arriba.
)
echo.
pause
exit /b 0

REM --- Ofrece un Excel, saltandose los que ya son una auditoria ------------
:ofrecer
echo.%~2 | findstr /b /i "AUDITORIA_ ~$" >nul && goto :eof
set /a N+=1
call set "OPCION_%%N%%=%~1"
call echo    [%%N%%] %~2
goto :eof
