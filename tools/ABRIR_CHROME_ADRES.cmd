@echo off
chcp 65001 >nul
title Chrome para el bot de estado ADRES (SIA)
echo ==============================================================
echo   CHROME PARA EL BOT "ESTADO DE LAS RECLAMACIONES" (SIA ADRES)
echo   Sesion normal, sin administrador.
echo.
echo   Abre Chrome en el portal SIA de la ADRES, listo para que el
echo   bot se enganche (puerto 9222). El bot NO pone la contrasena
echo   ni el captcha: eso lo hace usted.
echo.
echo   1) En ese Chrome inicie sesion en el SIA.
echo   2) Abra "Consulte el estado de su reclamacion".
echo   3) En el motor: Automatizacion, "Estado de las reclamaciones
echo      (SIA ADRES)", Ejecutar. Primero un piloto de 2 paginas.
echo   No cierre ese Chrome mientras el bot trabaja.
echo   Ayuda: tools\README_ESTADO_ADRES.md
echo ==============================================================
set "SIA=https://sia.adres.gov.co/tramites/radicacion-reclamaciones-persona-juridica/portada"
set "PERFIL=%LOCALAPPDATA%\MotorGlosasHUS\chrome-portales"
set "PF86=%ProgramFiles(x86)%"

rem Si ya hay un Chrome para los bots (el de Mutual Ser, por ejemplo), se le
rem abre el SIA en una pestana nueva: dos Chrome no pueden usar el mismo puerto.
curl -s -m 3 http://127.0.0.1:9222/json/version >nul 2>&1
if not errorlevel 1 (
  echo Ya hay un Chrome listo para los bots: le abro el SIA en una pestana nueva.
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
echo Listo. Cuando haya iniciado sesion y abierto la consulta, lance el bot
echo desde el motor. Esta ventana se puede cerrar.
pause
