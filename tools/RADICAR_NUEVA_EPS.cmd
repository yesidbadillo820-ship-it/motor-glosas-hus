@echo off
REM ====================================================================
REM  RADICAR_NUEVA_EPS.cmd - radica facturas en FACTRAMED (NUEVA EPS),
REM  envio por envio, despues de revisar RIPS, CUV, PDF y autorizaciones.
REM  PERMISOS: sesion normal (doble clic; NO "Ejecutar como administrador").
REM
REM  La primera vez instala solo lo que falte, sin administrador:
REM    - Python 3.12 (winget o python.org, unos 25 MB),
REM    - los paquetes playwright, openpyxl, pdfplumber, pymupdf,
REM      pytesseract y pillow (unos 80 MB),
REM    - el lector de escaneados Tesseract OCR (unos 50 MB),
REM    - el navegador Chromium del robot (unos 170 MB).
REM  Despues muestra el menu:
REM    1 revisar: solo la revision previa y su Excel. No abre el portal.
REM    2 piloto: radica UNA factura lista, en su propio lote. Pregunta
REM      antes de "Guardar" y antes de cerrar el lote.
REM    3 masivo: radica las facturas listas, un lote por envio. Pide el
REM      piloto cerrado HOY.
REM    4 reconocer: guarda como son las pantallas del portal. No sube nada.
REM    5 despues de un corte al guardar: solo si el robot lo pide.
REM    6 verificar glosas: las facturas del Excel NUEVA EPS GLOSAS, con
REM      los 8 puntos de su Hoja2, en \\Prime. Deja una copia de su Excel
REM      con 8 columnas mas, una por punto. Solo lee. No abre el portal.
REM  El robot no escribe, no lee y no guarda usuarios ni claves: usted
REM  entra a mano en la ventana del robot. En la carpeta del envio solo lee.
REM
REM  Tienen que estar en la misma carpeta que este archivo:
REM    radicar_nueva_eps.py, revision_previa_nueva_eps.py,
REM    cruzar_autorizaciones_eps.py, auditar_devoluciones_eps.py,
REM    descargar_certificados_nueva_eps.py, consolidar_certificados_nueva_eps.py,
REM    resumen_certificados_nueva_eps.py, responder_glosas_nueva_eps.py,
REM    verificar_glosas_nueva_eps.py y _dinero.py.
REM  El paso a paso esta en LEEME_radicar_nueva_eps.txt.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title RADICAR NUEVA EPS - FACTRAMED
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
set "ROBOT=%~dp0radicar_nueva_eps.py"
set "CARPETA="

echo.
echo ============================================================
echo   RADICACION NUEVA EPS (FACTRAMED) - E.S.E. HUS
echo   PERMISOS: sesion normal, sin administrador.
echo ============================================================
echo.
if not exist "%ROBOT%" goto sinrobot
if not exist "%~dp0revision_previa_nueva_eps.py" goto sinrobot
if not exist "%~dp0cruzar_autorizaciones_eps.py" goto sinrobot
if not exist "%~dp0auditar_devoluciones_eps.py" goto sinrobot
if not exist "%~dp0descargar_certificados_nueva_eps.py" goto sinrobot
if not exist "%~dp0consolidar_certificados_nueva_eps.py" goto sinrobot
if not exist "%~dp0resumen_certificados_nueva_eps.py" goto sinrobot
if not exist "%~dp0responder_glosas_nueva_eps.py" goto sinrobot
if not exist "%~dp0verificar_glosas_nueva_eps.py" goto sinrobot
if not exist "%~dp0_dinero.py" goto sinrobot
if not exist "%~dp0cups_soat_homologacion.json.gz" goto sinrobot
if not exist "%~dp0tarifas_propias_hus.json.gz" goto sinrobot

REM --- 1) Buscar Python, validando que de verdad corra ---------------
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE goto instalarpython

:deps
REM --- 2) Los paquetes del robot -------------------------------------
%PYEXE% -c "import playwright, openpyxl, pdfplumber, fitz, pytesseract, PIL" >nul 2>&1 && goto ocrbin
echo [i] Instalando playwright, openpyxl, pdfplumber, pymupdf, pytesseract y
echo     pillow - unos 80 MB, solo la primera vez...
%PYEXE% -m pip install --user --upgrade playwright openpyxl pdfplumber pymupdf pytesseract pillow
%PYEXE% -c "import playwright, openpyxl, pdfplumber, fitz, pytesseract, PIL" >nul 2>&1 && goto ocrbin
echo.
echo [ERROR] No quedaron instalados los paquetes del robot.
echo         Revise el internet del equipo. Si sale por un proxy, mire
echo         "Si algo falla" en LEEME_radicar_nueva_eps.txt.
goto finerror

:ocrbin
REM --- 2b) Tesseract OCR, para leer los PDF escaneados ---------------
REM  Igual que AUDITAR_DEV_EPS.cmd. Sin el, lo escaneado sale en amarillo.
where tesseract >nul 2>&1 && goto navegador
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" goto navegador
if exist "%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe" goto navegador
echo [i] Instalando el lector de escaneados Tesseract OCR, solo la primera vez...
where winget >nul 2>&1 && winget install -e --id UB-Mannheim.TesseractOCR --silent --disable-interactivity --accept-package-agreements --accept-source-agreements >nul 2>&1
if exist "%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe" goto navegador
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" goto navegador
where tesseract >nul 2>&1 && goto navegador
REM  winget no sirvio: el instalador oficial, por usuario y sin administrador
set "TESS=%TEMP%\tesseract_hus.exe"
set "TESSURL=https://digi.bib.uni-mannheim.de/tesseract/tesseract-ocr-w64-setup-5.3.3.20231005.exe"
del "%TESS%" >nul 2>&1
echo [i] Descargando Tesseract OCR - unos 50 MB, espere...
curl.exe -L -s -o "%TESS%" "%TESSURL%" 2>nul
if not exist "%TESS%" powershell -NoProfile -Command "Invoke-WebRequest -Uri $env:TESSURL -OutFile $env:TESS" >nul 2>&1
if exist "%TESS%" "%TESS%" /S /D=%LOCALAPPDATA%\Programs\Tesseract-OCR
del "%TESS%" >nul 2>&1
if exist "%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe" goto navegador
echo [ATENCION] No se pudo instalar Tesseract OCR. El robot trabaja igual:
echo            los PDF con texto se leen; los que son solo imagen salen en
echo            amarillo en la revision, para mirarlos a mano. Se puede
echo            instalar despues desde https://github.com/UB-Mannheim/tesseract/wiki

:navegador
REM --- 3) El navegador del robot. Si ya esta, termina enseguida. -----
echo [i] Revisando el navegador del robot. La primera vez lo descarga:
echo     unos 170 MB, puede tardar varios minutos. No cierre la ventana.
%PYEXE% -m playwright install chromium
if errorlevel 1 goto sinnavegador
echo [OK] Todo instalado.

:menu
echo.
echo   Que quiere hacer?
echo.
echo     [1] REVISAR - solo la revision previa: RIPS, CUV, PDF y
echo         autorizaciones de cada factura. Deja el Excel. NO abre el
echo         portal. Es lo primero que se corre con cada envio.
echo     [2] PILOTO - radica UNA factura lista, en su propio lote.
echo         Pregunta antes de "Guardar" y antes de cerrar el lote.
echo     [3] MASIVO - radica las facturas listas, un lote por envio.
echo         Pide el piloto cerrado HOY. Si se corta, sigue donde iba.
echo     [4] RECONOCER - guarda como son las pantallas del portal, sin
echo         subir nada.
echo     [5] DESPUES DE UN CORTE AL GUARDAR - solo si el robot se lo pide.
echo     [6] VERIFICAR GLOSAS - las facturas del Excel NUEVA EPS GLOSAS,
echo         con los 8 puntos de su Hoja2, en las carpetas de \\Prime.
echo         Deja una copia de su Excel con 8 columnas mas, una por
echo         punto. Solo lee: NO abre el portal ni radica.
echo     [7] Salir
echo.
set "OPC="
set /p "OPC=  Numero: "
if not defined OPC goto menu
if "%OPC%"=="1" goto revisar
if "%OPC%"=="2" goto piloto
if "%OPC%"=="3" goto masivo
if "%OPC%"=="4" goto reconocer
if "%OPC%"=="5" goto corte
if "%OPC%"=="6" goto verificar
if "%OPC%"=="7" goto fin
goto menu

:revisar
call :pedir_carpeta
if not defined CARPETA_OK goto menu
%PYEXE% "%ROBOT%" --modo revisar --carpeta "%CARPETA%"
set "RC=%ERRORLEVEL%"
goto despues

:piloto
call :pedir_carpeta
if not defined CARPETA_OK goto menu
call :como_entrar
%PYEXE% "%ROBOT%" --modo piloto --carpeta "%CARPETA%"
set "RC=%ERRORLEVEL%"
goto despues

:masivo
call :pedir_carpeta
if not defined CARPETA_OK goto menu
call :como_entrar
%PYEXE% "%ROBOT%" --modo masivo --carpeta "%CARPETA%"
set "RC=%ERRORLEVEL%"
goto despues

:reconocer
call :como_entrar
%PYEXE% "%ROBOT%" --modo reconocer
set "RC=%ERRORLEVEL%"
goto despues

:corte
echo.
echo   Use esto solo si el robot se lo pidio: se corto justo despues de
echo   "Guardar" y no alcanzo a leer el numero del lote.
echo   Mire en el portal: Radicacion, Mis Radicaciones. Si quedo un lote
echo   abierto - PENDIENTE - con esas facturas, escriba su numero. Si no
echo   quedo ninguno, escriba NO. Enter sin nada vuelve al menu.
set "LOTE="
set /p "LOTE=  Numero del lote, o NO: "
if not defined LOTE goto menu
set "LOTE=%LOTE:"=%"
call :pedir_carpeta
if not defined CARPETA_OK goto menu
call :como_entrar
if /i "%LOTE%"=="NO" goto corte_sin_lote
%PYEXE% "%ROBOT%" --modo piloto --carpeta "%CARPETA%" --lote "%LOTE%"
set "RC=%ERRORLEVEL%"
goto despues
:corte_sin_lote
%PYEXE% "%ROBOT%" --modo piloto --carpeta "%CARPETA%" --olvidar
set "RC=%ERRORLEVEL%"
goto despues

:verificar
echo.
echo   Verifica las facturas de la hoja FACTURAS del Excel NUEVA EPS GLOSAS
echo   con los 8 puntos de su Hoja2, buscandolas en las carpetas de
echo   radicacion de \\Prime. Deja una COPIA de su Excel, con las mismas
echo   facturas y 8 columnas mas, una por punto, con el titulo de la Hoja2.
echo   Solo lee: no cambia nada en \\Prime ni en su Excel, y no abre el
echo   portal.
echo   Escriba o arrastre aqui el Excel y oprima Enter. Enter sin nada: lo
echo   busca solo - NUEVA EPS GLOSAS, con espacios o con _ - en Documentos,
echo   Descargas y el Escritorio.
set "EXCEL="
set /p "EXCEL=  Excel: "
if defined EXCEL set "EXCEL=%EXCEL:"=%"
if not defined EXCEL goto verif_cuantas
if exist "%EXCEL%" goto verif_cuantas
echo [!] No encuentro ese Excel. Revise la ruta y vuelva a escoger.
goto menu
:verif_cuantas_mal
echo [!] Escriba un numero, por ejemplo 3, o solo Enter para todas.
:verif_cuantas
echo.
echo   Cuantas facturas? Para probar primero, escriba 3: revisa las 3
echo   primeras del Excel. Enter sin nada: todas.
echo   Todas, la primera vez: el 17-12-2026 las 205 tardaron unos 15
echo   minutos, porque lee cada PDF por la red; con la red lenta tarda mas.
echo   Si se corta, lo ya leido queda guardado y la siguiente vez sigue
echo   donde iba. Volver a correrla tarda unos minutos.
set "LIMITE="
set /p "LIMITE=  Cuantas: "
set "LIMITE_N=0"
if defined LIMITE set "LIMITE=%LIMITE:"=%"
if defined LIMITE set /a "LIMITE_N=LIMITE" >nul 2>&1
if defined LIMITE if %LIMITE_N% LEQ 0 goto verif_cuantas_mal
set "VERIF=%~dp0verificar_glosas_nueva_eps.py"
if defined EXCEL goto verif_con_excel
if %LIMITE_N% GTR 0 goto verif_limite
%PYEXE% "%VERIF%"
goto verif_fin
:verif_limite
%PYEXE% "%VERIF%" --limite %LIMITE_N%
goto verif_fin
:verif_con_excel
if %LIMITE_N% GTR 0 goto verif_excel_limite
%PYEXE% "%VERIF%" --excel "%EXCEL%"
goto verif_fin
:verif_excel_limite
%PYEXE% "%VERIF%" --excel "%EXCEL%" --limite %LIMITE_N%
:verif_fin
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" goto verif_bien
echo [!] La verificacion no termino bien. Lea lo de arriba: ahi dice que
echo     paso y que archivo alcanzo a dejar. Lo ya leido quedo guardado: si
echo     la vuelve a correr, sigue donde iba.
goto despues_pausa
:verif_bien
echo [OK] Termino. Su Excel con las 8 columnas quedo donde dice arriba,
echo     en el renglon "Su Excel con las 8 columnas de la Hoja2": es una
echo     copia del suyo, con las mismas facturas y 8 columnas mas, una
echo     por punto. Debajo va el detalle: de donde salio cada dato.
goto despues_pausa

:despues
echo.
if "%RC%"=="0" goto despues_bien
echo [!] El robot paro o dejo envios sin radicar. Lea lo de arriba: ahi
echo     dice que paso y que hacer. Lo ya hecho quedo anotado: la misma
echo     opcion sigue donde iba.
goto despues_pausa
:despues_bien
echo [OK] Termino. Lo que dejo esta en la carpeta que dice arriba, en
echo     "Lo que deja el robot": el Excel de la revision de cada envio y
echo     el de la radicacion, con el lote de cada factura.
:despues_pausa
echo.
pause
goto menu

:pedir_carpeta
set "CARPETA_OK="
echo.
echo   La carpeta del envio - ENV-... - o la carpeta que tiene varios
echo   envios. Escribala o peguela y oprima Enter.
if defined CARPETA echo   Enter sin nada usa la de antes: "%CARPETA%"
set "NUEVA="
set /p "NUEVA=  Carpeta: "
if defined NUEVA set "CARPETA=%NUEVA:"=%"
if not defined CARPETA goto :eof
if "%CARPETA:~-1%"=="\" set "CARPETA=%CARPETA:~0,-1%"
if exist "%CARPETA%\" goto carpeta_bien
echo [!] No encuentro esa carpeta. Revise la ruta y vuelva a escoger.
goto :eof
:carpeta_bien
set "CARPETA_OK=1"
goto :eof

:como_entrar
echo.
echo   Se abre una ventana del navegador en la pagina de entrada del portal.
echo   Escriba AHI el usuario y la clave de la cuenta de radicacion (puede
echo   pegarlos) y oprima Ingresar. El robot lo espera hasta 5 minutos y
echo   despues sigue solo: desde ese momento no toque la ventana mientras
echo   trabaja. El robot no guarda usuarios ni claves.
echo   El portal tiene mantenimiento de 12:00 a 12:30 y de 5:00 a 5:30 de
echo   la tarde: en esas horas el robot espera solo y avisa.
echo.
goto :eof

:sinrobot
echo [ERROR] Faltan archivos del robot al lado de este archivo. Tienen que
echo         estar juntos: radicar_nueva_eps.py, revision_previa_nueva_eps.py,
echo         cruzar_autorizaciones_eps.py, auditar_devoluciones_eps.py,
echo         descargar_certificados_nueva_eps.py,
echo         consolidar_certificados_nueva_eps.py,
echo         resumen_certificados_nueva_eps.py, responder_glosas_nueva_eps.py,
echo         verificar_glosas_nueva_eps.py, _dinero.py y el catalogo CUPS:
echo         cups_soat_homologacion.json.gz y tarifas_propias_hus.json.gz.
echo         Descomprima el ZIP completo en una carpeta propia.
goto finerror

:sinnavegador
echo.
echo [ERROR] No se pudo descargar el navegador del robot.
echo         Revise el internet del equipo. Si sale por un proxy, mire
echo         "Si algo falla" en LEEME_radicar_nueva_eps.txt.
goto finerror

:finerror
echo.
pause
exit /b 1

:fin
echo.
echo   Hasta luego.
echo.
exit /b 0

REM ==== Instalacion automatica de Python, igual que RESPONDER_NUEVA_EPS.cmd ==
:instalarpython
echo [i] No se encontro Python. Instalandolo automaticamente, sin administrador.
echo     Puede tardar unos minutos. NO cierre la ventana...
echo.
where winget >nul 2>&1 || goto py_descarga
winget install -e --id Python.Python.3.12 --scope user --silent --disable-interactivity --accept-package-agreements --accept-source-agreements >nul 2>&1
call :redetectar
if defined PYEXE goto pyok
:py_descarga
set "PYINST=%TEMP%\python_instalador_hus.exe"
set "PYURL=https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
del "%PYINST%" >nul 2>&1
echo [i] Descargando Python desde python.org - unos 25 MB, espere...
curl.exe -L -s -o "%PYINST%" "%PYURL%" 2>nul
if not exist "%PYINST%" powershell -NoProfile -Command "Invoke-WebRequest -Uri $env:PYURL -OutFile $env:PYINST" >nul 2>&1
if not exist "%PYINST%" goto sinpython
"%PYINST%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
del "%PYINST%" >nul 2>&1
call :redetectar
if defined PYEXE goto pyok
goto sinpython
:pyok
echo [OK] Python quedo instalado. Sigo...
echo.
goto deps
:redetectar
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if defined PYEXE goto :eof
python -c "import sys" >nul 2>&1 && set "PYEXE=python"
if defined PYEXE goto :eof
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set PYEXE="%%D\python.exe"
if defined PYEXE %PYEXE% -c "import sys" >nul 2>&1 || set "PYEXE="
goto :eof

:sinpython
echo [ERROR] No se pudo instalar Python. Instalelo de https://www.python.org/downloads/
echo         marcando "Add python.exe to PATH", y vuelva a dar doble clic aqui.
echo.
pause
exit /b 1
