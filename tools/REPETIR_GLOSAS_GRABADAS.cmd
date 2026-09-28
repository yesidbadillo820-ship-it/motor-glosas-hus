@echo off
REM ====================================================================
REM  REPETIR_GLOSAS_GRABADAS.cmd  -  Repite las glosas grabadas con el
REM  codigo de hoy, SIN llamar a la IA y sin costo.
REM
REM  Desde el 28-09-2026 el motor graba cada glosa que analiza: lo que
REM  recibio, lo que le pregunto a la IA, lo que la IA contesto y el
REM  escrito que salio. Esto las vuelve a pasar por el codigo que hay hoy
REM  en el PC y dice cuales salieron iguales, cuales cambiaron y cuales
REM  salieron PEORES (un bloqueo o un aviso de citas que antes no tenian).
REM
REM  El resumen queda en data\repeticiones\. Se le quita el nombre del
REM  paciente y los numeros de documento; aun asi, leerlo antes de pegarlo
REM  en el chat.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  USO: doble clic (todas las grabadas). Para una sola factura, desde
REM  la consola:  tools\REPETIR_GLOSAS_GRABADAS.cmd --factura HUS0000538275
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title REPETIR GLOSAS GRABADAS - Motor de Glosas HUS
cd /d "%~dp0\.."

REM --- La misma configuracion del motor: servidor_motor_local.cmd carga el
REM     .env entero como variables de entorno, y aca se hace igual. Si no,
REM     un GLOSA_GRABACIONES_DB o un interruptor puesto en el .env dejaria a
REM     la repeticion leyendo otro archivo o por otro camino. ---------------
if exist ".env" (
  for /f "usebackq eol=# tokens=1* delims==" %%a in (".env") do set "%%a=%%b"
)

REM --- El mismo Python del motor (el venv que arma servidor_motor_local) ---
set "PYEXE="
if exist "venv\Scripts\python.exe" set "PYEXE=venv\Scripts\python.exe"
if not defined PYEXE ( py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3" )
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE (
  echo [ERROR] No se encuentra Python en este equipo.
  echo         Este programa se corre en el PC del motor, donde esta el venv.
  set "CODIGO=2"
  goto fin
)
%PYEXE% -c "import fastapi, sqlalchemy" >nul 2>&1 || (
  echo [ERROR] A este Python le faltan las librerias del motor.
  echo         Corralo en el PC del motor, desde la carpeta del repositorio.
  set "CODIGO=2"
  goto fin
)

%PYEXE% tools\repetir_glosas_grabadas.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
