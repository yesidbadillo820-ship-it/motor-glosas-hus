@echo off
REM ====================================================================
REM  AUTORIZAR_CORREO_GLOSAS.cmd  -  El permiso, una sola vez, para que el
REM  motor envie la respuesta de glosa desde glosasydevoluciones@hus.gov.co.
REM
REM  Por que (PN-86, 26-11-2026): Yesid escogio no activar la verificacion
REM  en dos pasos del buzon ("B. No activarla"). Sin ella Google no da
REM  contrasena de aplicacion: el motor entra con la autorizacion de Google,
REM  con el permiso de SOLO ENVIAR. No puede leer el buzon.
REM
REM  Necesita el archivo .json del "ID de cliente de OAuth" (tipo "App de
REM  escritorio") que se baja de Google Cloud. La guia esta en
REM  docs\ENVIO_DEL_CORREO_DESDE_EL_BUZON.md.
REM
REM  USO: doble clic, con la sesion normal (sin administrador). Arrastre el
REM  .json a la ventana cuando lo pida. Se abre el navegador: escoja
REM  glosasydevoluciones@hus.gov.co y pulse "Permitir".
REM  La autorizacion queda en C:\motor-glosas\gmail_glosas.json, fuera del
REM  repositorio. No muestra ninguna clave en pantalla.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions
title MOTOR GLOSAS HUS - Permiso para enviar desde el buzon
cd /d "%~dp0.."

set "PY="
if exist "%CD%\venv\Scripts\python.exe" set "PY=%CD%\venv\Scripts\python.exe"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo [X] Python no esta instalado.
  echo     Descarguelo de https://www.python.org/downloads/
  pause
  exit /b 1
)

"%PY%" -c "import httpx" >nul 2>nul
if errorlevel 1 (
  echo Instalando lo que falta ^(requiere internet^)...
  "%PY%" -m pip install --quiet "httpx>=0.27,<0.29"
)

"%PY%" tools\autorizar_correo_glosas.py %*
echo.
pause
