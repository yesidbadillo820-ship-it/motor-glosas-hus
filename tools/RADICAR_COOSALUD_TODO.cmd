@echo off
REM Robot de radicacion COOSALUD - TODO EN UNO (la opcion 0 del menu), con doble clic.
REM PERMISOS: sesion normal, NO como administrador.
REM Corrige las carpetas, hace el piloto de 1 factura (le pregunta S o N), abre las
REM otras ventanas (usted entra al portal en cada una), copia los acuses a su ENV,
REM deja la lista REVISAR en Excel y un ZIP, y vuelve a leer todo cada 2 a 5 minutos
REM hasta que no quede nada. Se para con Ctrl+C. Detalle: LEEME_radicar_coosalud.txt
call "%~dp0RADICAR_COOSALUD.cmd" TODO
