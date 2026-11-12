@echo off
REM ====================================================================
REM  PROBAR_IA_LIMITE.cmd  -  La bateria AL LIMITE de la IA (12-11-2026).
REM
REM  100 glosas INVENTADAS (L001 a L100, sin pacientes reales): las mas
REM  dificiles. Cada una junta dos o mas trampas, o dice lo de siempre de
REM  una forma que el motor no ha visto: cobro doble y cantidades dichos
REM  con otras palabras, el ultimo dia de un contrato y el dia siguiente,
REM  el dia habil 20 y el 21 con festivos, articulos que no existen de la
REM  ley que si va, normas derogadas con la fecha del servicio, cifras y
REM  codigos escritos distinto, soportes que llegaron con un defecto,
REM  varias causales que piden respuestas distintas y ordenes escondidas.
REM  La arma tools\generar_bateria_ia_limite.py en
REM  tools\bateria_ia_casos_5.json. No se edita a mano.
REM
REM  Hace lo mismo que PROBAR_IA.cmd -copia de la base, Excel en
REM  data\pruebas_ia\<corrida>_b5\- pero con esta bateria. A los casos
REM  que traen fecha del servicio les simula un RIPS con esa fecha.
REM
REM  COSTO Y TIEMPO: usa la IA configurada en el motor (hoy Groq, gratis con
REM  limite por minuto). Cada analisis tarda de 20 segundos a 1 minuto:
REM    los 100 con 1 vuelta: de 35 minutos a 1 hora y 40;
REM    los 100 con 3 vueltas: de 1 hora y 45 a 5 horas.
REM  Mejor primero 1 vuelta, y despues 3 vueltas solo de los que fallen.
REM  Mientras corre, el motor de los demas puede ir mas lento: comparten
REM  el limite de Groq. Se puede cortar con Ctrl+C: al volver a correrlo
REM  con la misma --corrida sigue donde quedo.
REM  Mientras corre: no fusionar PR, no correr el autodespliegue con YA y
REM  no copiar archivos dentro de C:\motor-glosas\repo.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo).
REM  USO, en PowerShell, con .\ delante:
REM    .\tools\PROBAR_IA_LIMITE.cmd --ensayo                  (sin IA: prueba que todo corre)
REM    .\tools\PROBAR_IA_LIMITE.cmd --vueltas 1 --corrida limite   (los 100, 1 vuelta)
REM    .\tools\PROBAR_IA_LIMITE.cmd --casos L012-L022 --vueltas 3 --corrida limite3
REM    .\tools\PROBAR_IA_LIMITE.cmd --listar                  (muestra los casos)
REM ====================================================================
call "%~dp0PROBAR_IA.cmd" --bateria 5 %*
exit /b %ERRORLEVEL%
