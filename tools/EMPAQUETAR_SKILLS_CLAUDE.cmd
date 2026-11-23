@echo off
REM ====================================================================
REM  EMPAQUETAR_SKILLS_CLAUDE.cmd - Los zip de las habilidades de claude.ai
REM
REM  Arma tres zip para subir en claude.ai (Configuracion -> Skills):
REM    - oficios-sinac.zip: el membrete de SINAC (Bookman Old Style).
REM    - contexto-cartera-hus.zip: la memoria del trabajo (decisiones,
REM      guias y bitacora de los ultimos 30 dias), para que un chat nuevo
REM      ya sepa de que se habla sin volver a subir nada.
REM    - humanizar-texto.zip: que lo que se envia o se firma no suene
REM      a IA (catalogo de la pagina de Wikipedia, en espanol).
REM  Se vuelve a correr cuando cambien las decisiones, y se reemplaza la
REM  habilidad en claude.ai.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  USO: doble clic. Los zip quedan en Documentos\SKILLS_CLAUDE.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title Empaquetar las habilidades de claude.ai
cd /d "%~dp0\.."

set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE (
  echo No encontre Python en este equipo. El motor lo necesita: avisele a Claude.
  pause
  exit /b 1
)

%PYEXE% tools\empaquetar_skills_claude.py %*
if errorlevel 1 (
  echo.
  echo Algo fallo. Copie esta ventana y pasesela a Claude.
  pause
  exit /b 1
)
start "" explorer "%USERPROFILE%\Documents\SKILLS_CLAUDE"
echo.
pause
