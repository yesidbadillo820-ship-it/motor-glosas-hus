@echo off
REM ====================================================================
REM  BUSCAR_PENDIENTES_AUDITORIA.cmd  -  etapa 4 de la auditoria
REM  documental, segunda parte (20-11-2026): buscar por otros caminos las
REM  facturas glosadas que no tienen un PDF con su numero en la descarga de
REM  la acreencia (las 609 "pendientes" del informe del 19-11).
REM  SOLO LEE: la base se abre en modo de solo consulta y los originales no
REM  se abren. Todo sale de lo que ya guardaron las etapas 1, 2 y 5.
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (seccion 5.12 de docs\DECISIONES_DEL_AUDITOR.md). Lo pidio Yesid
REM  el 20-11-2026 sobre las partes D07_804006936_SOPORTES.1 a .5 y el PDF
REM  suelto de SoportesDetalle: "si de esas 609 que quedaron pendientes se
REM  puede encontrar algo cualquier archivo y con nombre de su pdf nos sirve".
REM
REM  Que hace: busca el numero de cada factura pendiente en el NOMBRE de
REM  cada archivo de los origenes (suelto, en un ZIP o en un ZIP de adentro,
REM  con cualquier forma de nombre) y en el TEXTO de las paginas que ya se
REM  leyeron. Anota los nombres parecidos (posible error de digitacion) y el
REM  inventario de cada archivo de la descarga de la acreencia.
REM
REM  Entrega en 08_CRUCE_DEMANDA_FACTURAS_SOPORTES el Excel
REM  PENDIENTES_BUSQUEDA_<fecha>.xlsx, y en 00_CONTROL_Y_BITACORA el
REM  RESUMEN_PARA_EL_CHAT_PENDIENTES_<fecha>.txt, que trae solo cifras.
REM
REM  COMO SE CORRE:
REM    .\tools\BUSCAR_PENDIENTES_AUDITORIA.cmd --destino "D:\RESULTADOS"
REM  Para buscar todas las facturas sin PDF, no solo las de la glosa 8.1:
REM    ... --todas
REM
REM  TIEMPO: un par de minutos. No abre los ZIP: lo lee todo de la base.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title BUSQUEDA DE LAS FACTURAS PENDIENTES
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

%PYEXE% tools\auditoria_documental\buscar_pendientes.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
