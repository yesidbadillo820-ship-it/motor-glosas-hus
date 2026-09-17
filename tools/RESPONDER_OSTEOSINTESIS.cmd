@echo off
REM ====================================================================
REM  RESPONDER_OSTEOSINTESIS.cmd  -  Bot de doble clic del Motor Glosas HUS.
REM  Convierte el listado de objeciones del Dispensario Medico en las
REM  respuestas de refutacion, una por renglon glosado.
REM
REM  QUE HACE, EN CORTO: separa lo que se puede probar de lo que no.
REM    - Material de osteosintesis que SI esta en el Anexo 09 de la
REM      Resolucion 100 de 2026 -> respuesta completa, con precio, acto
REM      administrativo y la fecha en que se le notifico a la entidad.
REM    - Insumo que NO es osteosintesis (codigos FMQ) -> responde solo con
REM      lo que es cierto y deja marcado que falta el acto de Costos.
REM    - Glosa que no es de factura de compra ni de lista de precios ->
REM      la saca del lote y dice con que se contesta.
REM
REM  POR QUE EXISTE: el 17-09-2026 se iba a contestar un lote de once
REM  renglones diciendo que todos estaban en el Anexo 09. Cuatro no lo
REM  estaban, y la entidad tiene ese anexo desde el 10 de marzo.
REM
REM  Pon este .cmd junto al export del DGH y dale doble clic. Deja al lado
REM  dos archivos: uno .csv para Excel y uno .md para pegar en el correo.
REM
REM  Se instala solo Python y openpyxl si faltan.
REM  USO: doble clic. NO necesita "Ejecutar como administrador".
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title RESPONDER OSTEOSINTESIS - Motor Glosas HUS

echo.
echo ============================================================
echo   RESPUESTAS A LAS GLOSAS DE DISPOSITIVOS  -  Dispensario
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

REM --- Que archivo procesar ---
set "ARCHIVO=%~1"
if not "%ARCHIVO%"=="" goto :procesar

REM  El listado se arma con una subrutina y no con un bloque anidado: dentro
REM  de un ( ... ) de CMD, un `echo` con parentesis sin escapar mata el bot
REM  entero al leerlo, aunque esa rama no se ejecute. Lo aprendio el repo el
REM  16-09-2026 con UNIR_SOPORTES_ADRES.cmd, y una prueba lo vigila.
set /a N=0
for %%F in ("%AQUI%*.xlsx") do call :ofrecer "%%~fF" "%%~nxF"
for %%F in ("%AQUI%*.tsv") do call :ofrecer "%%~fF" "%%~nxF"
for %%F in ("%AQUI%*.txt") do call :ofrecer "%%~fF" "%%~nxF"
if %N%==0 (
  echo   No hay ningun listado junto a este archivo.
  echo   Copia aca el export del DGH ^(.xlsx, .tsv o .txt^) y vuelve a
  echo   darle doble clic.
  echo.
  pause
  exit /b 1
)
if %N%==1 (
  call set "ARCHIVO=%%OPCION_1%%"
  goto :procesar
)
echo.
set /p "ELEGIDO=  Cual proceso? (numero) "
call set "ARCHIVO=%%OPCION_%ELEGIDO%%%"
if "%ARCHIVO%"=="" (
  echo   Esa opcion no existe.
  echo.
  pause
  exit /b 1
)

:procesar
echo.
echo   Procesando: %ARCHIVO%
echo.
"%PY%" "%REPO%\tools\glosas_dispensario\respuestas_osteosintesis.py" "%ARCHIVO%"
if errorlevel 1 (
  echo.
  echo   No se pudo procesar el listado. Mira el mensaje de arriba.
  echo.
  pause
  exit /b 1
)
echo.
echo   REVISA la columna "Verificar antes de radicar" ANTES de subir nada.
echo   Lo que salga marcado no esta listo para el portal.
echo.
pause
exit /b 0

REM --- Ofrece un archivo, saltandose los que ya son una respuesta ----------
:ofrecer
echo.%~2 | findstr /b /i "RESPUESTAS_ AUDITORIA_ ~$" >nul && goto :eof
set /a N+=1
call set "OPCION_%%N%%=%~1"
call echo    [%%N%%] %~2
goto :eof
