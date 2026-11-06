@echo off
chcp 65001 >nul
setlocal
title Chrome del robot de MUTUAL SER (Zona Ser)
rem ======================================================================
rem  ABRIR_CHROME_ZONASER.cmd - abre UN solo Chrome para el robot de MUTUAL SER.
rem
rem  Por que (06-11-2026): la pagina de error de Zona Ser, la del «Codigo del
rem  Evento 20000051», la pone el cortafuegos FortiWeb de MUTUAL SER: en la
rem  documentacion de Fortinet, el 20000051 es «Known Bots Detection», es decir,
rem  el cortafuegos marco esa sesion como robot. El 05-11 el robot quedo pegado a
rem  un Chrome viejo, con la sesion ya bloqueada, mientras el auditor miraba la
rem  factura en otro Chrome. Este bot cierra todos los Chrome y abre uno solo,
rem  con el puerto 9222 (el que usa el robot) y un perfil limpio en D:.
rem
rem  Permisos: doble clic, con la sesion normal (sin administrador).
rem ======================================================================
set "PERFIL=D:\USUARIO CARTERA\Documents\ZONASER CHROME"
set "PORTAL=https://portalzonaser.mutualser.com/auth/login"
set "CHROME="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "CHROME=%LocalAppData%\Google\Chrome\Application\chrome.exe"
if not defined CHROME (
  echo No encontre Google Chrome en este equipo.
  pause
  exit /b 1
)
echo.
echo  Se van a cerrar TODAS las ventanas de Chrome de este equipo.
echo  Guarde lo que tenga abierto en Chrome y presione una tecla para seguir.
pause >nul
taskkill /IM chrome.exe /F >nul 2>&1
timeout /t 3 /nobreak >nul
start "" "%CHROME%" --remote-debugging-port=9222 --user-data-dir="%PERFIL%" "%PORTAL%"
echo  Abriendo Chrome...
timeout /t 5 /nobreak >nul
powershell -NoProfile -Command "try { $v = Invoke-RestMethod -TimeoutSec 5 http://127.0.0.1:9222/json/version; Write-Host ('  Listo: el robot ve este Chrome, ' + $v.Browser + '.') } catch { Write-Host '  OJO: ningun Chrome contesta en el puerto 9222. Cierre Chrome y corra este bot otra vez.'; exit 1 }"
echo.
echo  Ahora, EN ESA VENTANA de Chrome:
echo    1. Entre a Zona Ser y resuelva el captcha.
echo    2. Abra la lista POR EL MENU: Auditoria de cuentas medicas, Gestion de respuestas.
echo    3. Use solo esa ventana para Zona Ser, y no recargue la lista con F5.
echo    4. En el motor, en el robot de MUTUAL SER, deje http://127.0.0.1:9222
echo.
pause
