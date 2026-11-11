@echo off
REM ====================================================================
REM  PROBAR_IA_500.cmd  -  La bateria MASIVA de la IA (10-11-2026).
REM
REM  500 glosas INVENTADAS (M001 a M500, sin pacientes reales) de las 22
REM  entidades: tarifas, soportes, facturacion, autorizaciones, cobertura,
REM  pertinencia, acuerdos, varias causales, terminos, fechas al reves,
REM  ordenes escondidas para la IA, articulos que no existen, normas
REM  derogadas, ratificaciones, numeros escritos distinto y tablas pegadas.
REM  La arma tools\generar_bateria_ia_masiva.py en tools\bateria_ia_casos_4.json:
REM  los codigos salen del catalogo del motor y los CUPS, con su nombre y su
REM  valor, del catalogo de tarifas propias del HUS.
REM
REM  Hace lo mismo que PROBAR_IA.cmd -copia de la base, Excel en
REM  data\pruebas_ia\<corrida>_b4\- pero con esta bateria.
REM
REM  COSTO Y TIEMPO: usa la IA configurada en el motor (hoy Groq, gratis con
REM  limite por minuto). Cada analisis tarda de 20 segundos a 1 minuto:
REM    una tanda de 100 casos con 1 vuelta: de 35 minutos a 1 hora y 40;
REM    los 500 con 1 vuelta: de 3 a 8 horas;
REM    los 500 con 3 vueltas: de 9 a 25 horas (no se recomienda).
REM  Mejor por tandas de 100 y con 1 vuelta. Mientras corre, el motor de los
REM  demas puede ir mas lento: comparten el limite de Groq.
REM  Se puede cortar con Ctrl+C: al volver a correrlo con la misma --corrida
REM  sigue donde quedo.
REM
REM  PERMISOS: sesion normal. NO hace falta "ejecutar como administrador".
REM  DONDE: en el PC del motor (C:\motor-glosas\repo).
REM  USO, en PowerShell, con .\ delante:
REM    .\tools\PROBAR_IA_500.cmd --ensayo --casos M001-M010   (sin IA: prueba que todo corre)
REM    .\tools\PROBAR_IA_500.cmd --casos M001-M100 --vueltas 1 --corrida masiva   (tanda 1)
REM    .\tools\PROBAR_IA_500.cmd --casos M101-M200 --vueltas 1 --corrida masiva   (tanda 2)
REM    ... y asi hasta M401-M500. Al final, el Excel con todas:
REM    .\tools\PROBAR_IA_500.cmd --vueltas 1 --corrida masiva
REM    .\tools\PROBAR_IA_500.cmd --listar                     (muestra los casos)
REM ====================================================================
call "%~dp0PROBAR_IA.cmd" --bateria 4 %*
exit /b %ERRORLEVEL%
