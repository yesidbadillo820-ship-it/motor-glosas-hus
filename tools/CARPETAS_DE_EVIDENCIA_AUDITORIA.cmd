@echo off
REM ====================================================================
REM  CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd  -  auditoria documental
REM  (17-12-2026): una carpeta por factura con lo que se encontro de ella
REM  en la acreencia, el recurso y el NAS de Comparta, para refutar la
REM  glosa 8.1 ("NO SE LOGRA EVIDENCIAR SOPORTES...").
REM  Yesid, el 17-12-2026: "todo lo que evidenciamos lo saquemos en
REM  carpetas ... si estan soportes de la factura xxxx entonces se hace una
REM  carpeta con estas para poder refutar lo que llego en la acreencias".
REM
REM  LOS ORIGINALES NO SE TOCAN (GC-02): se copian; nunca se mueven, ni
REM  se cambian, ni se renombran. Lo de adentro de un ZIP se saca a la
REM  carpeta sin tocar el ZIP. Cada corrida va en su propia carpeta.
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (seccion 5.12 de docs\DECISIONES_DEL_AUDITOR.md).
REM
REM  Que hace, de cada glosada (con --todas, de cada reclamada):
REM    1. reune lo que lleva su numero en la acreencia (FUPD), el recurso
REM       (FUPRR) y el NAS: sus PDF, otros archivos con su numero, las
REM       paginas de otros PDF que la nombran y, en el NAS, los renglones
REM       de las hojas de calculo y los correos;
REM    2. le arma una carpeta en 10_INFORMES_POR_FACTURA, dentro de la de
REM       su grupo (A con soportes de la atencion, B, C, D, E, F), con la
REM       copia de cada archivo y 00_FICHA_<factura>.txt: de donde sale
REM       cada archivo (con su huella), que trae cada PDF, lo reclamado y
REM       lo que esta en juego.
REM
REM  Entrega las carpetas, el INDICE_DE_EVIDENCIA_POR_FACTURA_<fecha>.xlsx
REM  en 10_INFORMES_POR_FACTURA y, en 00_CONTROL_Y_BITACORA, el
REM  RESUMEN_PARA_EL_CHAT_EVIDENCIA_<fecha>.txt, que trae solo cifras.
REM
REM  COMO SE CORRE (antes: la etapa 5 y QUE_TRAE_EL_ORIGEN con el NAS):
REM    .\tools\CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd --destino "D:\RESULTADOS"
REM  Con --origen 1 --origen 2 --origen 5 se dicen los origenes (por
REM  defecto, los que traen el FUPD, el FUPRR y el NAS).
REM  Con --solo 139632 arma solo esa (el piloto).
REM  Con --sin-copiar dice cuanto copiaria, sin copiar nada.
REM  Con --todas tambien las reclamadas sin la 8.1.
REM
REM  TIEMPO: unos minutos; copia unos pocos GB. Avisa cada tanto.
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title CARPETAS DE EVIDENCIA POR FACTURA (AUDITORIA)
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

%PYEXE% tools\auditoria_documental\carpetas_de_evidencia.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
