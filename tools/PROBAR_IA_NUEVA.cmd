@echo off
REM ====================================================================
REM  PROBAR_IA_NUEVA.cmd  -  La bateria NUEVA de prueba de la IA (05-10-2026).
REM
REM  26 casos INVENTADOS (N01 a N26, sin pacientes reales), distintos a los
REM  de la primera bateria, para ver si la IA cae en los mismos errores:
REM  codigos de la casa borrados, el plan de beneficios del ano, varias
REM  unidades con el precio de una, normas derogadas, regimen equivocado,
REM  soportes inventados e instrucciones al auditor dentro del escrito.
REM
REM  Hace lo mismo que PROBAR_IA.cmd -copia de la base, 3 vueltas por caso,
REM  Excel en data\pruebas_ia\<fecha>_b2\- pero con la bateria nueva
REM  (tools\bateria_ia_casos_2.json).
REM
REM  Costo: usa la IA configurada en el motor (hoy Groq, gratis con limite
REM  por minuto). 78 analisis: de 25 a 75 minutos. Se puede cortar con
REM  Ctrl+C: al volver a correrlo el mismo dia sigue donde quedo.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo).
REM  USO:  doble clic                          (toda la bateria nueva)
REM        en PowerShell, con .\ delante:
REM        .\tools\PROBAR_IA_NUEVA.cmd --ensayo       (sin IA: prueba que todo corre)
REM        .\tools\PROBAR_IA_NUEVA.cmd --casos N05,N22 --vueltas 5
REM        .\tools\PROBAR_IA_NUEVA.cmd --listar       (muestra los casos)
REM ====================================================================
call "%~dp0PROBAR_IA.cmd" --bateria 2 %*
exit /b %ERRORLEVEL%
