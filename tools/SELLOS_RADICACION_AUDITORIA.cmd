@echo off
REM ====================================================================
REM  SELLOS_RADICACION_AUDITORIA.cmd  -  auditoria documental (10-12-2026):
REM  el sello de recibido de Comparta en el PDF de cada factura, para saber
REM  cuales quedaron radicadas y con que fecha.
REM  SOLO LEE: la base se abre en modo de solo consulta y los originales no
REM  se abren. No repite el OCR: usa el texto que ya guardo la etapa 5.
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (seccion 5.12 de docs\DECISIONES_DEL_AUDITOR.md). Lo propuso
REM  Claude el 10-12-2026 y Yesid contesto: "si hazlo".
REM
REM  Que hace: en el texto de cada pagina del PDF de la acreencia y del
REM  PDF del archivo de la Clinica busca una palabra de recibido (RECIBIDO,
REM  RADICADO, RADICACION, RECEPCION, VENTANILLA) con una fecha cerca:
REM    - con el nombre de Comparta cerca: SELLO DE COMPARTA;
REM    - sin el nombre, o con NO antes: POSIBLE SELLO, para mirarlo;
REM    - el recibido del paciente y el texto clinico no cuentan.
REM  Avisa la devolucion o el rechazo cerca, y el sello en una pagina
REM  de la atencion, donde la palabra puede ser texto clinico.
REM  De cada factura dice la fecha del sello, en que PDF y pagina, que es
REM  esa pagina y la frase donde lo vio. Es PRELIMINAR: un sello que el
REM  OCR no leyo no aparece, y "sin sello" no prueba que no se radico.
REM
REM  Entrega en 08_CRUCE_DEMANDA_FACTURAS_SOPORTES el Excel
REM  SELLOS_DE_RADICACION_<fecha>.xlsx, y en 00_CONTROL_Y_BITACORA el
REM  RESUMEN_PARA_EL_CHAT_SELLOS_<fecha>.txt, que trae solo cifras.
REM
REM  Con --conciliacion "<ruta de CONCILIACION_GUANE.xlsx>" (version
REM  2026-12-10.2) cruza la fecha del sello con la de radicacion que anoto
REM  la Clinica en la hoja ESCANER, y arma la tabla por lote: una fila por
REM  cada fecha de radicacion. De esa hoja solo lee NRO FACTURA, FECHA
REM  RADICACION y OBSERVACION: la columna del paciente no se toca.
REM
REM  COMO SE CORRE:
REM    .\tools\SELLOS_RADICACION_AUDITORIA.cmd --destino "D:\RESULTADOS"
REM  y con el cruce, en el mismo renglon, al final:
REM    --conciliacion "D:\...\CONCILIACION_GUANE.xlsx"
REM
REM  TIEMPO: un par de minutos. No abre los ZIP: lo lee todo de la base.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title EL SELLO DE RECIBIDO DE COMPARTA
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

%PYEXE% tools\auditoria_documental\sellos_radicacion.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
