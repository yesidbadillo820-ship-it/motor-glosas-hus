@echo off
REM ====================================================================
REM  MATRICES_AUDITORIA.cmd  -  auditoria documental (18-12-2026)
REM  Las cinco matrices de GC-05 y el Excel de factura por factura, con
REM  lo que ya dejaron las demas herramientas en sus Excel:
REM    04_BASE_MAESTRA_FACTURAS\MATRIZ_MAESTRA_FACTURAS_<fecha>.xlsx
REM    05_AUDITORIA_CLINICA\AUDITORIA_SERVICIOS_Y_SOPORTES_<fecha>.xlsx
REM    06_AUDITORIA_ECONOMICA\AUDITORIA_ECONOMICA_<fecha>.xlsx
REM    07_AUDITORIA_JURIDICA\MATRIZ_DEMANDA_Y_PRUEBAS_<fecha>.xlsx
REM    09_HALLAZGOS_E_INCONSISTENCIAS\MATRIZ_HALLAZGOS_<fecha>.xlsx
REM    10_INFORMES_POR_FACTURA\EVIDENCIA_FACTURA_POR_FACTURA_<fecha>.xlsx
REM    10_INFORMES_POR_FACTURA\SUBSANAR_FACTURA_POR_FACTURA_<fecha>.xlsx
REM      (desde el 18-12-2026: lo que se puede subsanar de las 4.395
REM      reclamadas, con portada, semaforo y el nombre del archivo de
REM      cada prueba; Yesid: "Meterlo al motor").
REM  Yesid, el 17-12-2026: "tambien quiero un excel con la factura por
REM  factura de lo que se evidencio de cada una como este excel".
REM
REM  NO LEE LOS ORIGENES NI LOS TOCA (GC-02): junta, factura por factura,
REM  los Excel de RELACIONAR, GLOSADAS_SOPORTES, RADICACION_DE_COMPARTA,
REM  SELLOS_RADICACION, QUE_TRAE_EL_ORIGEN y CARPETAS_DE_EVIDENCIA. De cada
REM  uno toma el mas nuevo; del indice de las carpetas, el mas completo.
REM  Si falta uno, sigue y lo dice en el resumen.
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (seccion 5.12 de docs\DECISIONES_DEL_AUDITOR.md).
REM
REM  COMO SE CORRE (despues de las demas herramientas):
REM    .\tools\MATRICES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --copia-en "E:\NAS_COMPARTA\SOPORTES"
REM  Con --copia-en deja tambien los dos Excel de factura por factura
REM  junto a las carpetas de evidencia (GC-12), comprobados por su
REM  huella, y el enlace "Abrir carpeta" apunta alla.
REM
REM  Deja tambien, en 00_CONTROL_Y_BITACORA, el
REM  RESUMEN_PARA_EL_CHAT_MATRICES_<fecha>.txt, que trae solo cifras.
REM
REM  TIEMPO: un par de minutos.
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title MATRICES DE LA AUDITORIA (GC-05)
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

%PYEXE% tools\auditoria_documental\matrices_de_la_auditoria.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
