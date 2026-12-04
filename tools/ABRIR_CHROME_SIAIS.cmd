@echo off
chcp 65001 >nul
title Chrome para el robot de PPL (SIAIS)
echo ==============================================================
echo   CHROME PARA EL ROBOT DE PPL (SIAIS - FIDUPREVISORA)
echo   Sesion normal, sin administrador.
echo.
echo   Abre Chrome en SIAIS, listo para que el robot se enganche
echo   (puerto 9222). El robot NO pone el usuario ni la clave:
echo   eso lo hace usted.
echo.
echo   1) En ese Chrome inicie sesion en SIAIS.
echo   2) Abra "Respuesta Glosa", "Individual", y escoja la IPS,
echo      el radicado y la factura.
echo   3) En PowerShell: tools\radicar_ppl_siais.py, primero el
echo      ensayo y despues el piloto de 1 renglon.
echo   No cierre ese Chrome mientras el robot trabaja.
echo   Ayuda: el encabezado de tools\radicar_ppl_siais.py
echo ==============================================================
set "SIA=https://siais.fiduprevisora.danteti.co/login"
set "PERFIL=%LOCALAPPDATA%\MotorGlosasHUS\chrome-portales"
set "PF86=%ProgramFiles(x86)%"

rem Si ya hay un Chrome para los bots (el de Mutual Ser, por ejemplo), se le
rem abre SIAIS en una pestana nueva: dos Chrome no pueden usar el mismo puerto.
curl -s -m 3 http://127.0.0.1:9222/json/version >nul 2>&1
if not errorlevel 1 (
  echo Ya hay un Chrome listo para los bots: le abro SIAIS en una pestana nueva.
  curl -s -m 5 -X PUT "http://127.0.0.1:9222/json/new?%SIA%" >nul 2>&1
  goto fin
)

set "CHROME="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%PF86%\Google\Chrome\Application\chrome.exe" set "CHROME=%PF86%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
if not defined CHROME (
  echo No encuentro Google Chrome en este PC. Instalelo y vuelva a intentar.
  pause
  exit /b 1
)

rem Un perfil aparte: Chrome no abre el puerto 9222 con el perfil normal del
rem usuario, y asi el Chrome de todos los dias sigue igual.
start "" "%CHROME%" --remote-debugging-port=9222 --user-data-dir="%PERFIL%" "%SIA%"

:fin
echo.
echo Listo. Cuando haya iniciado sesion y escogido la factura en
echo "Respuesta Glosa - Individual", corra el robot. Esta ventana se puede cerrar.
pause
