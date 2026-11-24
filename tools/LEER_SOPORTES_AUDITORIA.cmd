@echo off
REM ====================================================================
REM  LEER_SOPORTES_AUDITORIA.cmd  -  etapa 5 de la auditoria documental
REM  (19-11-2026): que trae cada pagina del PDF de cada factura glosada.
REM  SOLO LEE los originales: los abre para leer y nada se descomprime al
REM  disco. Escribe en la base de la auditoria (14_BASE_DE_DATOS) y en la
REM  carpeta de resultados.
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (decisiones GC-01 a GC-08, seccion 5.12 de
REM  docs\DECISIONES_DEL_AUDITOR.md). Lo pidio Yesid el 19-11-2026: de las
REM  facturas glosadas, si el PDF tal trae el soporte en el folio tal.
REM
REM  Que hace: de las facturas con la glosa 8.1 (o de todas, con --todas)
REM  toma el PDF que lleva su numero y lee cada pagina: la que trae texto
REM  digital, con ese texto; la escaneada, con OCR en este PC (PyMuPDF y
REM  el idioma espanol de Tesseract, sin internet y sin IA). Dice que es
REM  cada pagina (factura, historia clinica, autorizacion, orden...) por
REM  sus palabras. Es una clase PRELIMINAR: se revisa a mano.
REM
REM  Entrega en 08_CRUCE_DEMANDA_FACTURAS_SOPORTES el Excel
REM  FOLIOS_POR_FACTURA_<fecha>.xlsx, y en 00_CONTROL_Y_BITACORA el
REM  RESUMEN_PARA_EL_CHAT_FOLIOS_<fecha>.txt, que trae solo cifras.
REM
REM  COMO SE CORRE. Primero el piloto, con 20 PDF:
REM    .\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\RESULTADOS" --bajar-idioma --piloto 20
REM  y despues todo:
REM    .\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\RESULTADOS"
REM  --bajar-idioma baja una sola vez el idioma espanol del OCR (unos
REM  10 MB) del registro publico de npm y comprueba su huella. Es lo unico
REM  que sale a internet, y no lleva nada del caso.
REM
REM  TIEMPO: el piloto dice cuanto tardaria todo en este PC. Se puede
REM  cortar con Ctrl+C: al volver a correrlo sigue donde quedo.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title LECTURA DE LAS PAGINAS DE CADA FACTURA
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

%PYEXE% tools\auditoria_documental\leer_soportes.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
