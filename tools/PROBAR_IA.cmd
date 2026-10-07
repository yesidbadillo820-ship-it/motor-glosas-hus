@echo off
REM ====================================================================
REM  PROBAR_IA.cmd  -  Bateria de prueba de la IA del Motor de Glosas.
REM
REM  Corre los casos INVENTADOS de tools\bateria_ia_casos.json con el motor
REM  de este PC, 3 veces cada uno, revisa cada escrito y deja un Excel con
REM  lo que falla y cuantas veces (data\pruebas_ia\<fecha>\).
REM
REM  Trabaja sobre una COPIA de la base: las glosas de prueba no quedan en
REM  la base de verdad ni en las cifras del mes. Si no logra apuntar a la
REM  copia, no corre nada.
REM  Al terminar la corrida completa, la copia se borra (pesa lo mismo
REM  que la base); si se corta, se deja para seguir donde quedo.
REM
REM  Costo: usa la IA configurada en el motor (hoy Groq, gratis con limite
REM  por minuto). Toda la bateria: unos 96 analisis, de 30 a 90 minutos.
REM  Se puede cortar con Ctrl+C: al volver a correrlo el mismo dia sigue
REM  donde quedo.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO:  doble clic                     (toda la bateria)
REM        en PowerShell, con .\ delante:
REM        .\tools\PROBAR_IA.cmd --ensayo            (sin IA: prueba que todo corre)
REM        .\tools\PROBAR_IA.cmd --casos B05,B18 --vueltas 5
REM        .\tools\PROBAR_IA.cmd --listar            (muestra los casos)
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title PROBAR IA - Motor de Glosas HUS
cd /d "%~dp0\.."

REM --- La misma configuracion del motor (la IA y la base de donde se copia) ---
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
%PYEXE% -c "import sqlalchemy, openpyxl, fastapi" >nul 2>&1 || (
  echo [ERROR] A este Python le faltan las librerias del motor.
  echo         Corralo en el PC del motor, desde la carpeta del repositorio.
  set "CODIGO=2"
  goto fin
)

%PYEXE% tools\probar_ia.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
