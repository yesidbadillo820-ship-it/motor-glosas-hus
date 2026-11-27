@echo off
chcp 65001 >nul
setlocal
title Chrome del robot de GENESIS (PROTEGER)
rem ======================================================================
rem  ABRIR_CHROME_GENESIS.cmd - abre un Chrome aparte para el robot de GENESIS.
rem
rem  Por que (24-11-2026, G-59): «el motor debe tener ese robot porque la idea
rem  es que todo absolutamente todo se radique desde hay sin entrar a otras
rem  paginas». Usted entra a GENESIS a mano en ESTA ventana, y el robot se
rem  engancha a ella por el puerto 9224: nunca ve ni escribe la clave.
rem
rem  Es un Chrome aparte, con su propio perfil en D:. Los demas Chrome que
rem  tenga abiertos NO se cierran.
rem
rem  Permisos: doble clic, con la sesion normal (sin administrador).
rem ======================================================================
set "PERFIL=D:\USUARIO CARTERA\Documents\GENESIS CHROME"
set "PORTAL=https://genesis.protegereps.com"
set "PUERTO=9224"
set "CHROME="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "CHROME=%LocalAppData%\Google\Chrome\Application\chrome.exe"
if not defined CHROME (
  echo No encontre Google Chrome en este equipo.
  pause
  exit /b 1
)
start "" "%CHROME%" --remote-debugging-port=%PUERTO% --user-data-dir="%PERFIL%" "%PORTAL%"
echo  Abriendo Chrome...
timeout /t 5 /nobreak >nul
powershell -NoProfile -Command "try { $v = Invoke-RestMethod -TimeoutSec 5 http://127.0.0.1:9224/json/version; Write-Host ('  Listo: el robot ve este Chrome, ' + $v.Browser + '.') } catch { Write-Host '  OJO: ningun Chrome contesta en el puerto 9224. Cierre la ventana de GENESIS y corra este bot otra vez.'; exit 1 }"
echo.
echo  Ahora, EN ESA VENTANA de Chrome:
echo    1. Entre a GENESIS con su usuario y su clave, como siempre.
echo    2. Deje esa ventana abierta y corra el robot (sesion normal):
echo         cd C:\motor-glosas\repo
echo         venv\Scripts\python.exe tools\responder_glosas_genesis.py --explorar
echo.
pause
