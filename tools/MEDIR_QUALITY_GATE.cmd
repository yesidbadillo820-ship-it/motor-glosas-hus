@echo off
REM ====================================================================
REM  MEDIR_QUALITY_GATE.cmd  -  Lo que cuesta y lo que hace el quality
REM  gate: la semana con la bandera frente a la de antes (F6 del plan).
REM
REM  Pone lado a lado dos tramos de dias: el costo de la IA, las corridas
REM  del quality gate (aprobadas, no aprobadas, puntaje, lo que mas falla)
REM  y los analisis grabados (cuantos con la bandera, cuantos NO LISTO y
REM  cuantos por el quality gate). No decide nada: decide Yesid (P-295).
REM  La base se abre en SOLO LECTURA. Sin nombres ni cedulas. Desde el
REM  09-12-2026 (P-295) dice la factura, el codigo y la entidad de las
REM  glosas donde el gate freno cada cita, para poder revisarlas.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\MEDIR_QUALITY_GATE.cmd --desde 2026-12-03 --hasta 2026-12-09
REM        La semana con la bandera frente a los 7 dias de antes. No guarda.
REM    .\tools\MEDIR_QUALITY_GATE.cmd --desde 2026-12-03 --hasta 2026-12-09 --guardar --salida "D:\...\QUALITY GATE"
REM        Lo mismo, y deja el CSV y el JSON en esa carpeta.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title MEDIR EL QUALITY GATE - Motor de Glosas HUS
cd /d "%~dp0\.."

REM --- La misma base que usa el motor: se carga el .env igual que el
REM     servidor, para leer la base de verdad y no otra. -------------------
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
%PYEXE% -c "import sqlalchemy" >nul 2>&1 || (
  echo [ERROR] A este Python le faltan las librerias del motor.
  echo         Corralo en el PC del motor, desde la carpeta del repositorio.
  set "CODIGO=2"
  goto fin
)

%PYEXE% tools\medir_quality_gate.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
