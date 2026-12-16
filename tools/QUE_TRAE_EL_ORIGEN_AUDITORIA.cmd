@echo off
REM ====================================================================
REM  QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd  -  auditoria documental (16-12-2026):
REM  lo que trae UN origen de la auditoria, mirado aparte de los demas.
REM  Se hizo para la carpeta que Yesid bajo del NAS de Comparta
REM  (E:\NAS_COMPARTA\ENLACE_01, 6.515 archivos y 99 GB), que entra como
REM  origen 5.
REM  SOLO LEE: la base se abre en modo de solo consulta, y los originales
REM  solo se abren para leer (los de adentro de un ZIP, en memoria).
REM
REM  Proyecto: auditoria de la demanda de Clinica Guane contra Comparta
REM  EPS (seccion 5.12 de docs\DECISIONES_DEL_AUDITOR.md). Lo pidio Yesid
REM  el 16-12-2026: "informacion que nos ayude a verificar lo que sea un
REM  docuemnto lo que sea que nos ayude como prueba".
REM
REM  Que hace, del origen:
REM    1. que trae: archivos, tipos, GB, y las descargas que Chrome dejo
REM       sin confirmar (.crdownload): la que abre completa se lee como
REM       cualquier Excel; la que no abre se dice, para volver a bajarla;
REM    2. cuanto es copia de lo que ya estaba (por la huella SHA-256);
REM    3. en cuales de las 1.741 glosadas (8.1) aparece algo: por el
REM       nombre, por el texto de las paginas y dentro de los Excel, TXT,
REM       CSV, Word y correos; con el grupo que tenian sin el origen y la
REM       plata en juego;
REM    4. que traen sus PDF de esas glosadas (si ya los leyo la etapa 5);
REM    5. las clases de hoja de sus Excel y sus correos.
REM
REM  Entrega en 08_CRUCE_DEMANDA_FACTURAS_SOPORTES el Excel
REM  QUE_TRAE_EL_ORIGEN_<n>_<fecha>.xlsx, y en 00_CONTROL_Y_BITACORA el
REM  RESUMEN_PARA_EL_CHAT_ORIGEN_<n>_<fecha>.txt, que trae solo cifras.
REM
REM  COMO SE CORRE (antes: RECONOCIMIENTO y PROCESAR con el origen nuevo):
REM    .\tools\QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd --destino "D:\RESULTADOS"
REM  Con --origen 5 se escoge el origen (por defecto, el ultimo sumado).
REM  Con --minutos 30 lee Excel durante 30 minutos y saca el informe con
REM  lo que lleve; al volver a correrlo sigue con los que faltan.
REM
REM  TIEMPO: lo que mas pesa son los Excel. Lee varios a la vez, y uno de
REM  12 MB tarda de 1 a 1,5 segundos. Avisa cada tanto cuanto le falta.
REM  Se puede cortar con Ctrl+C: lo leido queda anotado y no se repite.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo), en PowerShell, con .\
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title LO QUE TRAE UN ORIGEN DE LA AUDITORIA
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

%PYEXE% tools\auditoria_documental\que_trae_el_origen.py %*
set "CODIGO=%ERRORLEVEL%"

:fin
echo.
pause
exit /b %CODIGO%
