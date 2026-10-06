@echo off
REM ============================================================================
REM  RESPUESTA TRAMITES DGH.bat — ultimo paso del ciclo COOSALUD.
REM  Toma el export de tramites de DGH (PARA CARGUE DE TRAMITES COOSALUD.xlsx)
REM  y le agrega FECHA DE CARGUE, CODIGO RESPUESTA (RE9502/RE9901),
REM  VALOR ACEPTADO y OBSERVACION, listo para subirlo a DGH.
REM  Necesita respuesta_tramites_dgh.py y consolidar_coosalud.py juntos.
REM  Permisos: sesion normal (NO necesita "Ejecutar como administrador").
REM ============================================================================
@chcp 65001 >nul
cd /d "%~dp0"
REM Elegir el Python disponible. Sin Python se dice y se espera: antes la
REM ventana se cerraba sola y el auditor no alcanzaba a ver nada.
set "PYEXE="
where py >nul 2>nul && set "PYEXE=py"
if not defined PYEXE ( where python >nul 2>nul && set "PYEXE=python" )
if not defined PYEXE (
  echo.
  echo   [X] No encuentro Python en este equipo.
  echo       Instalelo desde https://www.python.org/downloads/ ^(marque "Add to PATH"^)
  echo       y vuelva a hacer doble clic.
  echo.
  pause
  exit /b 1
)
REM openpyxl se instala sola la primera vez, como en CONSOLIDAR COOSALUD.bat.
"%PYEXE%" -c "import openpyxl" >nul 2>nul || (
  echo   Instalando openpyxl ^(solo la primera vez^)...
  "%PYEXE%" -m pip install --quiet openpyxl
)
"%PYEXE%" "%~dp0respuesta_tramites_dgh.py"
