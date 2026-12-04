@echo off
REM ====================================================================
REM  MEDIR_TIEMPOS_DE_ANALIZAR.cmd  -  En que se va el tiempo de
REM  "Analizar" y de "Analizar todos".
REM
REM  Lee el registro del motor (data\servidor.log) y dice cuanto tardo
REM  cada parte de cada analisis: leer los soportes, el mapa de folios,
REM  escribir el escrito con la IA y guardar. Con eso se sabe que
REM  arreglar para que "Analizar todos" corra mas rapido.
REM
REM  SOLO LEE el registro: no abre la base, no llama a la IA y no cambia
REM  nada. No saca facturas, pacientes ni correos: solo segundos, cuentas
REM  y el numero de la glosa (GL-...) de las mas lentas.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd
REM        Los ultimos 7 dias del registro.
REM    .\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --dias 2
REM        Solo los ultimos 2 dias.
REM    .\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --salida "D:\USUARIO CARTERA\Documents\tiempos.txt"
REM        Lo mismo, y lo deja en ese archivo (fuera del repositorio).
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title EN QUE SE VA EL TIEMPO DE ANALIZAR - Motor de Glosas HUS
cd /d "%~dp0\.."
set "PYTHONIOENCODING=utf-8"

REM --- El mismo Python del motor. Este programa solo usa lo que trae
REM     Python: no necesita las librerias del motor ni instala nada. ------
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

%PYEXE% tools\medir_tiempos_de_analizar.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
