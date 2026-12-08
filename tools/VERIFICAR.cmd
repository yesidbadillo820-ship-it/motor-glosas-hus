@echo off
REM ====================================================================
REM  VERIFICAR.cmd  -  El Quality Gate local del Motor de Glosas HUS.
REM
REM  Un solo doble clic que corre TODO lo que hay que correr antes de dar
REM  un cambio por bueno:
REM     1. Deja el entorno listo (instala lo que falte, una sola vez).
REM     2. Formato y errores del codigo (ruff).
REM     3. El JUEGO DORADO: los papeles REALES que el motor produjo para
REM        facturas de verdad. Corre SIN llamar a la IA y SIN costo.
REM     4. La bateria completa (mas de 36.000 pruebas).
REM  Termina diciendo VERDE o ROJO. Si dice ROJO, no se radica.
REM
REM  POR QUE EXISTE (21-09-2026, Fase 0). El CI de GitHub esta caido y los
REM  minutos de la cuenta se agotaron. El CI nunca fue el gate real - este si.
REM  CUANTO TARDA (F9, medido el 02-12-2026): la bateria se reparte entre
REM  los nucleos del equipo. Con 4 nucleos, unos 16 minutos. Cada nucleo
REM  que corre pruebas usa cerca de 1,6 GB de memoria.
REM
REM  LA COBERTURA (07-12-2026, Fase 1.3 de la auditoria del motor): el gate
REM  del contenedor (scripts/verificar.sh) mide la cobertura de
REM  app/services/glosa_service.py y la compara con su piso
REM  (tools/piso_de_cobertura.py). Este gate del PC NO la mide: OpenCode
REM  le da 20 minutos y medir alarga la bateria, y en Windows se saltan
REM  otras pruebas, asi que el numero no seria el mismo. Si se quiere
REM  tambien aqui, lo decide Yesid (P-311).
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  USO: doble clic sobre este archivo.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title VERIFICAR - Motor de Glosas HUS
cd /d "%~dp0\.."

echo.
echo ==============================================================
echo   VERIFICAR  -  Motor de Glosas HUS
echo ==============================================================
echo.

REM --- 1) Buscar Python (validando por ejecucion) ---------------------
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE (
  echo [ERROR] No se encuentra Python en este equipo.
  echo         Instalelo desde https://www.python.org/downloads/
  echo         marcando "Add Python to PATH".
  goto fin
)

REM --- 2) Dependencias (una sola vez) ---------------------------------
%PYEXE% -c "import fastapi, sqlalchemy, pytest, pdfplumber" >nul 2>&1 && goto listo
echo [i] Instalando lo que falta por unica vez. Esto tarda unos minutos...
%PYEXE% -m pip install --quiet --upgrade pip setuptools wheel >nul 2>&1
%PYEXE% -m pip install --quiet -r requirements-dev.txt
%PYEXE% -m pip install --quiet "cryptography>=42.0.0" pytest-xdist pdfplumber "ruff==0.16.0"
%PYEXE% -c "import fastapi" >nul 2>&1 || (
  echo [ERROR] No quedaron las dependencias. Revise su conexion e intente de nuevo.
  goto fin
)
echo [OK] Entorno listo.
echo.

:listo
set "FALLOS=0"

REM La version de ruff es la que fija el CI (.github/workflows/ci.yml): con otra,
REM el formato puede salir distinto al del repositorio (paso el 19-11-2026, #1216).
%PYEXE% -m pip install --quiet "ruff==0.16.0" >nul 2>&1 || echo [!] No se pudo poner ruff 0.16.0: el formato puede salir distinto al del repositorio.

echo -- Formato del codigo -----------------------------------------
%PYEXE% -m ruff format --check . >nul 2>&1 || ruff format --check . >nul 2>&1
if errorlevel 1 ( echo    FALLO & set /a FALLOS+=1 ) else ( echo    OK )

echo -- Errores del codigo -----------------------------------------
ruff check . --select F,W6
if errorlevel 1 ( echo    FALLO & set /a FALLOS+=1 ) else ( echo    OK )

echo.
echo -- JUEGO DORADO: los papeles reales (sin llamar a la IA) -------
%PYEXE% -m pytest tests/test_golden_set.py -q --no-header
if errorlevel 1 ( echo    FALLO & set /a FALLOS+=1 ) else ( echo    OK )

echo.
echo -- Bateria completa (esto tarda unos minutos) -----------------
%PYEXE% -m pytest -q -n auto --no-header
if errorlevel 1 ( echo    FALLO & set /a FALLOS+=1 ) else ( echo    OK )

echo.
if "%FALLOS%"=="0" (
  echo ==============================================================
  echo   VERDE  -  el cambio se puede dar por bueno.
  echo ==============================================================
) else (
  echo ==============================================================
  echo   ROJO  -  %FALLOS% comprobacion^(es^) fallaron. NO RADICAR.
  echo ==============================================================
)

:fin
echo.
pause
