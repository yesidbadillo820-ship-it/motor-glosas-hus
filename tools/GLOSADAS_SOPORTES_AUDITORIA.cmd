@echo off
REM ====================================================================
REM  GLOSADAS_SOPORTES_AUDITORIA.cmd  -  auditoria documental (20-11-2026):
REM  las facturas con la glosa 8.1, separadas por lo que trae su PDF, para
REM  buscar las que no tienen soportes.
REM  SOLO LEE: la base se abre en modo de solo consulta y los originales no
REM  se abren. Todo sale de lo que ya guardaron las etapas 1, 2 y 5.
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (seccion 5.12 de docs\DECISIONES_DEL_AUDITOR.md). Lo pidio Yesid
REM  el 20-11-2026: "yo solo necesito las que me glosaron y de esas cuales
REM  tienen y cuales no para buscarlas".
REM
REM  Que hace: pone cada factura glosada en un grupo, por lo que trae su PDF:
REM    A. con soportes de la atencion (historia, epicrisis, ordenes...);
REM    B. solo papeles administrativos (afiliacion, cedula, autorizacion);
REM    C. solo la factura;
REM    D. sin PDF con su numero.
REM  De cada una dice la plata, lo que dijo Comparta, que trae el PDF y en
REM  que pagina, donde esta el PDF y que hacer para buscarla.
REM
REM  Entrega en 08_CRUCE_DEMANDA_FACTURAS_SOPORTES el Excel
REM  GLOSADAS_CON_Y_SIN_SOPORTES_<fecha>.xlsx (una hoja por grupo), y en
REM  00_CONTROL_Y_BITACORA el RESUMEN_PARA_EL_CHAT_GLOSADAS_<fecha>.txt,
REM  que trae solo cifras.
REM
REM  COMO SE CORRE:
REM    .\tools\GLOSADAS_SOPORTES_AUDITORIA.cmd --destino "D:\RESULTADOS"
REM
REM  TIEMPO: un par de minutos. No abre los ZIP: lo lee todo de la base.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title LAS FACTURAS GLOSADAS, CON Y SIN SOPORTES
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

%PYEXE% tools\auditoria_documental\glosadas_soportes.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
