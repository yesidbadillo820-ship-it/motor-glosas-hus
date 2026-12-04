@echo off
REM ====================================================================
REM  POR_VENCER.cmd  -  Lo que esta por vencer en el motor, como va su
REM  escrito y por donde se radica cada factura desde la Bandeja.
REM
REM  Salen las que siguen contra el reloj: ni radicadas en la entidad ni
REM  resueltas. La respondida que falta radicar SI sale. De cada una:
REM    - los dias habiles que le quedan. MANDA LA CUENTA DEL MOTOR (15
REM      desde la recepcion del DGH). El VENCE del libro de Cartera sale
REM      como margen: es la fecha para radicar (P-293);
REM    - como va su escrito: sin escrito, LISTO, NO LISTO, sin calificar;
REM    - por donde sale desde "Marcar radicada": correo del motor, robot,
REM      archivo de Salud Total, o a mano en el portal.
REM  Lo vencido se cuenta todo, por entidad. En detalle salen las de los
REM  ultimos 10 dias habiles; la entidad que tiene muchas va en un renglon.
REM
REM  SOLO LEE: la base se abre en solo lectura y no cambia nada. No saca
REM  el nombre del paciente ni su documento.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en la carpeta donde corre el motor (C:\motor-glosas\repo).
REM  USO (en PowerShell, con .\ delante):
REM    .\tools\POR_VENCER.cmd --gestor YESID
REM        Las de ese gestor: lo que vence en 10 dias habiles o menos y
REM        lo que vencio en los ultimos 10. Dice a quienes incluyo.
REM    .\tools\POR_VENCER.cmd --gestor YESID --dias 5 --atras 3
REM        Hasta 5 dias habiles adelante y 3 atras.
REM    .\tools\POR_VENCER.cmd --gestor YESID --entidad COOSALUD
REM        Solo las de esa entidad, una por una.
REM    .\tools\POR_VENCER.cmd --gestor YESID --hoy 2026-12-09
REM        Como se veria ese dia.
REM    .\tools\POR_VENCER.cmd
REM        Las de todos los gestores.
REM    .\tools\POR_VENCER.cmd --gestor YESID --salida "D:\USUARIO CARTERA\Documents\POR VENCER.txt"
REM        Lo mismo, y lo deja en ese archivo (fuera del repositorio).
REM    .\tools\POR_VENCER.cmd --factura HUS0000570942 HUS0000573099
REM        Como esta en el motor cada una de esas facturas, aunque ya no
REM        corra: contra el reloj, radicada (cuando, con que GI y por
REM        donde), cerrada de otra manera, o que no esta en el motor.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title POR VENCER - Motor de Glosas HUS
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

%PYEXE% tools\por_vencer.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
