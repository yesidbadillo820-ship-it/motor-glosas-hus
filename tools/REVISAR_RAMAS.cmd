@echo off
REM ====================================================================
REM  REVISAR_RAMAS.cmd - Que trabajo quedo en ramas que nadie fusiono
REM
REM  Se corre ANTES de borrar el chat de un trabajo. Dice si la rama de
REM  ese chat todavia tiene notas de bitacora, documentos o codigo que
REM  nunca llegaron a la rama principal.
REM
REM  La regla que lo motiva (04-11-2026): una nota no esta a salvo por
REM  estar escrita, sino por estar fusionada.
REM
REM  Solo LEE: no fusiona, no borra y no cambia nada del repositorio.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  USO: doble clic. Para revisar una sola rama, desde PowerShell:
REM       py tools\revisar_ramas_sin_fusionar.py --rama claude/mi-chat
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title Revisar ramas sin fusionar
cd /d "%~dp0\.."

set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE (
  echo No encontre Python en este equipo. El motor lo necesita: avisele a Claude.
  pause
  exit /b 1
)

%PYEXE% tools\revisar_ramas_sin_fusionar.py --solo-con-contenido %*
if errorlevel 1 (
  echo.
  echo Algo fallo. Copie esta ventana y pasesela a Claude.
  pause
  exit /b 1
)
echo.
echo Mire primero lo que dice LA PRINCIPAL NO LO TIENE: eso no esta en
echo ninguna otra parte. Si aparece algo asi, no borre ese chat todavia.
pause
