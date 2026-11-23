@echo off
REM ====================================================================
REM  RECONOCIMIENTO_AUDITORIA.cmd  -  primera etapa de una auditoria
REM  documental (18-11-2026). SOLO LEE los originales: no los mueve, no
REM  los renombra, no los borra y no escribe nada dentro de ellos.
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (decisiones GC-01 a GC-08, seccion 5.12 de
REM  docs\DECISIONES_DEL_AUDITOR.md). Es la primera etapa: verifica el
REM  entorno, crea las 15 carpetas del destino y hace el inventario
REM  inicial (SQLite y Excel). La segunda es PROCESAR_AUDITORIA.cmd,
REM  que Yesid aprobo el 19-11-2026.
REM
REM  En pantalla y en RESUMEN_PARA_EL_CHAT solo salen cifras: ni nombres
REM  de archivo ni rutas internas. Lo detallado se queda en el PC.
REM
REM  TIEMPO: de 10 minutos a una hora, segun cuantos archivos sean y el
REM  disco. Avisa que sigue vivo cada 20 segundos. Se puede cortar con
REM  Ctrl+C: al volver a correrlo con los mismos datos sigue donde quedo.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo).
REM  USO, en PowerShell, con .\ delante:
REM    .\tools\RECONOCIMIENTO_AUDITORIA.cmd --origen "D:\carpeta 1" --origen "D:\carpeta 2" --destino "D:\RESULTADOS"
REM  Opcional: --buscar "*patron*"  (lista en el resumen los nombres que coinciden)
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title RECONOCIMIENTO DE LA AUDITORIA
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

%PYEXE% tools\auditoria_documental\reconocimiento.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
