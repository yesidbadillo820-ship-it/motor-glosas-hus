@echo off
chcp 65001 >nul
title Bot del oro - analisis del dia
rem ============================================================
rem  BOT DEL ORO: el informe del dia con datos publicos y gratis.
rem  Se corre con la sesion normal (doble clic). NO necesita
rem  administrador. No instala nada: solo usa Python.
rem  Guia: docs\GUIA_BOT_ORO.md
rem ============================================================
rem Se para en la carpeta del repositorio: sin esto, "python -m mercados.oro"
rem falla con "No module named mercados" si la consola esta en otra carpeta.
cd /d "%~dp0.."

set "PY="
where py >nul 2>nul && set "PY=py"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo [ERROR] No se encontro Python en este computador.
  echo Instalelo desde https://www.python.org/downloads/ y marque
  echo la casilla "Add Python to PATH" durante la instalacion.
  echo.
  pause
  exit /b 1
)

echo ============================================================
echo   BOT DEL ORO - ANALISIS DEL DIA
echo ============================================================
echo.
echo Baja los datos del dia (Yahoo, FRED y la CFTC), los guarda
echo para la proxima vez y arma el informe. Tarda menos de un
echo minuto; cada fuente avisa al terminar.
echo.
echo Si tiene la clave de Groq (gratis) la IA redacta la lectura;
echo si no, la lectura sale armada por reglas. No gasta en IA de pago.
echo.
%PY% -m mercados.oro analizar --abrir %*
if errorlevel 1 (
  echo.
  echo [ERROR] Algo fallo. Copie esta pantalla y peguela en el chat.
  echo.
  pause
  exit /b 1
)
echo.
echo Listo. El informe quedo abierto en el navegador y guardado en
echo la carpeta que se muestra arriba ("Pagina del informe").
echo.
pause
