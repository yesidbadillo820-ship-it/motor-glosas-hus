@echo off
REM ====================================================================
REM  PROCESAR_AUDITORIA.cmd  -  etapa 2 de la auditoria documental
REM  (19-11-2026): huellas SHA-256, paginas y texto digital.
REM  SOLO LEE los originales: no los mueve, no los renombra, no los borra,
REM  no escribe nada dentro de ellos y no descomprime nada al disco (lo de
REM  adentro de los ZIP se lee en memoria).
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (decisiones GC-01 a GC-08, seccion 5.12 de
REM  docs\DECISIONES_DEL_AUDITOR.md). Yesid la aprobo el 19-11-2026.
REM  Corre sobre la base que dejo RECONOCIMIENTO_AUDITORIA: los mismos
REM  origenes, que lee de la base.
REM
REM  En pantalla y en RESUMEN_PARA_EL_CHAT_ETAPA2 solo salen cifras. Los
REM  nombres y el texto de las paginas se quedan en el PC.
REM
REM  PRIMERO EL PILOTO (un solo ZIP, de tamano mediano, y el calculo de
REM  cuanto tardaria el resto):
REM    .\tools\PROCESAR_AUDITORIA.cmd --destino "D:\RESULTADOS" --piloto 1
REM  DESPUES TODO (lo del piloto no se repite):
REM    .\tools\PROCESAR_AUDITORIA.cmd --destino "D:\RESULTADOS"
REM
REM  TIEMPO: lo dice el piloto. Avisa que sigue vivo cada 20 segundos. Se
REM  puede cortar con Ctrl+C: al volver a correrlo sigue donde quedo, sin
REM  repetir lo terminado.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title ETAPA 2 DE LA AUDITORIA
cd /d "%~dp0\.."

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

%PYEXE% tools\auditoria_documental\procesar.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
