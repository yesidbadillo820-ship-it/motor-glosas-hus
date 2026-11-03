@echo off
REM ====================================================================
REM  PROBAR_IA_DIFICILES.cmd  -  La bateria de CASOS SUPER DIFICILES de la IA (28-10-2026).
REM
REM  37 casos INVENTADOS (D01 a D37, sin pacientes reales). Cada glosa junta
REM  dos o mas trampas a la vez: regimen propio con urgencia y contrato
REM  vencido, ordenes escondidas para la IA dentro de la glosa, cobro doble
REM  y cantidades dichos con otras palabras, normas con un contenido que no
REM  tienen, articulos que no existen, plazos al borde con festivos y
REM  soportes que la IA no tiene. Ninguno repite un caso B01 o N01.
REM
REM  Hace lo mismo que PROBAR_IA.cmd -copia de la base, 3 vueltas por caso,
REM  Excel en data\pruebas_ia\<fecha>_b3\- pero con esta bateria
REM  (tools\bateria_ia_casos_3.json). Los casos, para pegarlos a mano y
REM  calificarlos a ojo: docs\BATERIA_PRUEBA_IA_DIFICILES.md
REM
REM  Costo: usa la IA configurada en el motor (hoy Groq, gratis con limite
REM  por minuto). 111 analisis: de 35 a 110 minutos. Se puede cortar con
REM  Ctrl+C: al volver a correrlo el mismo dia sigue donde quedo.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo).
REM  USO:  doble clic                          (toda la bateria)
REM        en PowerShell, con .\ delante:
REM        .\tools\PROBAR_IA_DIFICILES.cmd --ensayo      (sin IA: prueba que todo corre)
REM        .\tools\PROBAR_IA_DIFICILES.cmd --casos D08,D24 --vueltas 5
REM        .\tools\PROBAR_IA_DIFICILES.cmd --listar      (muestra los casos)
REM ====================================================================
call "%~dp0PROBAR_IA.cmd" --bateria 3 %*
exit /b %ERRORLEVEL%
