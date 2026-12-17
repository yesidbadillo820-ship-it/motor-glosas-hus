@echo off
REM ====================================================================
REM  RADICACION_DE_COMPARTA_AUDITORIA.cmd  -  auditoria documental (17-12-2026):
REM  la fecha en que Comparta recibio y radico cada factura, segun sus
REM  propias hojas de radicacion.
REM  En lo que se bajo del NAS de Comparta (origen 5) hay hojas con
REM  "NIT | ... IPS | Factura | Fecha Recepcion | Fecha Radicacion |
REM  Consecutivo de Rad": 94 hojas y 1,16 millones de renglones (bloque 3,
REM  16-12-2026). Yesid, el 17-12-2026: "Si, haga el cruce".
REM  SOLO LEE: la base se abre en modo de solo consulta, y los originales
REM  solo se abren para leer (los de adentro de un ZIP, en memoria).
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (seccion 5.12 de docs\DECISIONES_DEL_AUDITOR.md).
REM
REM  Que hace:
REM    1. toma lo que ya leyo QUE_TRAE_EL_ORIGEN (bloque 3) y escoge las
REM       hojas de radicacion, por los titulos de sus columnas;
REM    2. de cada renglon con una factura reclamada, vuelve a leer en el
REM       archivo el NIT, la factura, las dos fechas y el consecutivo;
REM    3. separa los renglones de la Clinica (su NIT) de los de otra IPS
REM       con el mismo numero; los de una hoja sin NIT van aparte;
REM    4. de cada glosada (8.1) dice si Comparta la radico, cuando y con
REM       que consecutivo. Con --conciliacion, si la hoja ESCANER de la
REM       Clinica dice la misma fecha.
REM
REM  Entrega en 08_CRUCE_DEMANDA_FACTURAS_SOPORTES el Excel
REM  RADICACION_DE_COMPARTA_<fecha>.xlsx, y en 00_CONTROL_Y_BITACORA el
REM  RESUMEN_PARA_EL_CHAT_RADICACION_<fecha>.txt, que trae solo cifras.
REM
REM  COMO SE CORRE (antes: QUE_TRAE_EL_ORIGEN_AUDITORIA con el origen):
REM    .\tools\RADICACION_DE_COMPARTA_AUDITORIA.cmd --destino "D:\RESULTADOS"
REM  Con --origen 5 se escoge el origen (por defecto, el ultimo sumado).
REM  Con --conciliacion "<ruta de CONCILIACION GUANE.xlsx>" compara con la
REM  hoja ESCANER de la Clinica.
REM
REM  TIEMPO: unos minutos. Vuelve a abrir solo los archivos que tienen
REM  hojas de radicacion, y de ellos solo los renglones que importan.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title RADICACION DE COMPARTA (AUDITORIA)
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

%PYEXE% tools\auditoria_documental\radicacion_comparta.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
