@echo off
REM ====================================================================
REM  RADIOGRAFIA_DE_CARTERA.cmd  -  Cinco miradas sobre todas las glosas
REM  del motor, en un Excel de varias hojas (04-12-2026):
REM    1. La EPS lee primero: los escritos listos que no han salido, con
REM       el riesgo de que la entidad ratifique y por donde la tumbaria.
REM    2. Plata escondida: extemporaneas aceptadas o sin alegar, plazos
REM       vencidos, dobles glosas, glosas por encima de la factura y notas
REM       credito que no cuadran.
REM    3. Contratos: que dice la malla y que le falta al motor.
REM    4. La mesa, por entidad: que defender, que ya se acepto, que
REM       decide el medico y cuanto se podria recuperar.
REM    5. Los tiempos del HUS y de la entidad, por entidad y por gestor.
REM  La base se abre en SOLO LECTURA. Sin nombres de pacientes.
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\RADIOGRAFIA_DE_CARTERA.cmd
REM        Todas las glosas. El Excel queda en Documentos.
REM    .\tools\RADIOGRAFIA_DE_CARTERA.cmd --desde 2026-01-01
REM        Solo las glosas que llegaron desde esa fecha.
REM    .\tools\RADIOGRAFIA_DE_CARTERA.cmd --salida "D:\...\RADIOGRAFIA"
REM        En otra carpeta.
REM  Tambien se lanza desde la pagina: Centro de robots, "Radiografia de
REM  cartera".
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title RADIOGRAFIA DE CARTERA - Motor de Glosas HUS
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
%PYEXE% -c "import sqlalchemy, openpyxl" >nul 2>&1 || (
  echo [ERROR] A este Python le faltan las librerias del motor.
  echo         Corralo en el PC del motor, desde la carpeta del repositorio.
  set "CODIGO=2"
  goto fin
)

%PYEXE% tools\radiografia_de_cartera.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
