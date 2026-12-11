@echo off
REM Robot de radicacion COOSALUD - TODO EN UNO (la opcion 0 del menu), con doble clic.
REM PERMISOS: sesion normal, NO como administrador.
REM Corrige las carpetas, hace el piloto de 1 factura (le pregunta S o N), abre las
REM otras ventanas (usted entra al portal en cada una), copia los acuses a su ENV,
REM deja la lista REVISAR en Excel y un ZIP, y vuelve a leer todo cada 2 a 5 minutos
REM hasta que no quede nada. Se para con Ctrl+C. Detalle: LEEME_radicar_coosalud.txt
REM Al terminar, la espera para leer lo que paso la hace RADICAR_COOSALUD.cmd. Si ese
REM archivo no esta junto a este, se avisa aqui y se espera: la ventana no se cierra
REM sin decir nada.
if exist "%~dp0RADICAR_COOSALUD.cmd" goto correr
echo.
echo  [X] No encuentro RADICAR_COOSALUD.cmd en la misma carpeta de este archivo:
echo      %~dp0
echo      Los dos van juntos, en C:\motor-glosas\repo\tools
echo.
pause
exit /b 1
:correr
call "%~dp0RADICAR_COOSALUD.cmd" TODO
exit /b %ERRORLEVEL%
