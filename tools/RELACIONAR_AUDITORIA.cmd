@echo off
REM ====================================================================
REM  RELACIONAR_AUDITORIA.cmd  -  etapa 4 de la auditoria documental,
REM  primera parte (19-11-2026): que PDF hay de cada factura reclamada.
REM  SOLO LEE: los originales se abren para leer y la base del
REM  reconocimiento se abre en modo de solo consulta. Por eso puede correr
REM  mientras la etapa 2 (PROCESAR_AUDITORIA) sigue trabajando.
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (decisiones GC-01 a GC-08, seccion 5.12 de
REM  docs\DECISIONES_DEL_AUDITOR.md). Pregunta central GC-07: de cada
REM  factura, si hay soportes y si se enviaron con la acreencia.
REM
REM  Que hace: toma las facturas del CSV de la acreencia, las sabanas de
REM  Comparta (D07 y R07) y busca en cada origen, y dentro de los ZIP, el
REM  PDF que lleva el numero de cada factura (D07_NIT_..._NUMERO.pdf).
REM  No abre los PDF: no dice si traen los soportes del Anexo 5.
REM
REM  Entrega en 08_CRUCE_DEMANDA_FACTURAS_SOPORTES el Excel
REM  RELACION_FACTURA_SOPORTE_<fecha>.xlsx, y en 00_CONTROL_Y_BITACORA el
REM  RESUMEN_PARA_EL_CHAT_CRUCE_<fecha>.txt, que trae solo cifras.
REM
REM  COMO SE CORRE:
REM    .\tools\RELACIONAR_AUDITORIA.cmd --destino "D:\RESULTADOS"
REM  Si hay dos listas de facturas distintas, se le dice cual usar:
REM    ... --facturas "D:\ruta\de\la\lista.csv"
REM
REM  TIEMPO: un par de minutos. Se puede volver a correr cuando termine la
REM  etapa 2: entonces suma las paginas y la fecha de cada PDF en su ZIP.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title CRUCE DE FACTURAS Y PDF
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

%PYEXE% tools\auditoria_documental\relacionar.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
