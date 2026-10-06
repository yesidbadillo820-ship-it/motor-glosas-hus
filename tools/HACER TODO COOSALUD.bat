@echo off
REM ============================================================================
REM  HACER TODO COOSALUD.bat — doble clic y responde las preguntas.
REM  Toda la logica vive en coosalud_todo.py (debe estar en esta misma carpeta
REM  junto a organizar_cargue_masivo_coosalud.py y consolidar_coosalud.py).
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
"%PYEXE%" "%~dp0coosalud_todo.py"
