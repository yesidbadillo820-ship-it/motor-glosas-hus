@echo off
rem ================================================================
rem  AUTODEPLOY del Motor de Glosas en modo SIN DOCKER.
rem  Corre cada 5 minutos por tarea programada (la crea el instalador
rem  REVIVIR_EXPRESS_SIN_DOCKER.cmd). Si hay codigo nuevo fusionado en
rem  la rama motor-glosas: lo baja, actualiza dependencias y reinicia
rem  el servidor (su vigilante lo revive solo con el codigo nuevo).
rem  Registro en data\autodeploy.log
rem
rem  SE PUEDE PEDIR A MANO CON:  autodeploy_motor_local.cmd YA
rem  Eso salta la espera de "hay gente trabajando" y aplica de una.
rem  Ver la explicacion completa mas abajo, junto a esa espera.
rem ================================================================
setlocal
rem  Orden expresa del auditor: aplicar sin esperar hueco.
set "FORZADO="
if /i "%~1"=="YA" set "FORZADO=1"
if /i "%~1"=="/YA" set "FORZADO=1"
if /i "%~1"=="--YA" set "FORZADO=1"
if /i "%~1"=="FORZAR" set "FORZADO=1"
set "BASE=C:\motor-glosas"
set "REPO=%BASE%\repo"
if not exist "%REPO%\.git" exit /b 0
cd /d "%REPO%"
set "LOG=%REPO%\data\autodeploy.log"
rem Si el registro pasa de ~5 MB se reinicia, para no llenar el disco.
if exist "%LOG%" for %%s in ("%LOG%") do if %%~zs GTR 5000000 del "%LOG%" >nul 2>&1

rem ---------------------------------------------------------------
rem  UNA SOLA PASADA A LA VEZ (24-08-2026).
rem
rem  El registro del PC de cartera mostro 'codigo nuevo detectado'
rem  DOS VECES con medio segundo de diferencia: dos pasadas corriendo
rem  al tiempo. Eso es grave, porque cada una apaga el motor contando
rem  con revivirlo, y entre las dos lo dejan caido: una lo levanta y
rem  la otra lo vuelve a matar.
rem
rem  Se usa un archivo como candado y NO una cuenta de procesos: eso
rem  ultimo ya se intento en el vigilante y salio mal -la orden que
rem  contaba se contaba a si misma y dejo el hospital sin portal-.
rem
rem  Caduca a los 30 minutos: si una pasada muere sin borrarlo, el
rem  autodespliegue no puede quedarse bloqueado esperando a un muerto.
rem ---------------------------------------------------------------
set "CANDADO=%REPO%\data\autodeploy.lock"
if not exist "%CANDADO%" goto :tomar_candado
call :candado_caducado
if not errorlevel 1 goto :tomar_candado
echo [%date% %time%] otra pasada sigue trabajando: esta se salta >> "%LOG%"
exit /b 0
:tomar_candado
echo %date% %time% > "%CANDADO%"

rem ---------------------------------------------------------------
rem  ENCONTRAR GIT (22-08-2026).
rem
rem  Una tarea programada NO hereda el camino de busqueda del
rem  usuario: arranca con un entorno minimo. Si git se instalo solo
rem  para el usuario, o el camino se puso despues de crear la tarea,
rem  aqui adentro `git` sencillamente NO EXISTE.
rem
rem  Lo grave no es que falle: es que fallaba EN SILENCIO. El bot
rem  anotaba una linea de 'sin internet' y seguia de largo, asi que
rem  el PC se quedaba con la version vieja para siempre y todo se
rem  veia bien. Paso el 21-08: cuatro correcciones ya publicadas no
rem  llegaron al hospital y nadie se entero hasta que alguien miro.
rem ---------------------------------------------------------------
rem  Se AGREGA la carpeta de git al camino de busqueda, en vez de
rem  guardar la ruta completa: una ruta con espacios -Program Files-
rem  metida dentro de un `for /f` es un sitio clasico de errores en
rem  los .cmd de Windows. Asi las ordenes de abajo quedan igual que
rem  siempre y no hay comillas que se puedan partir mal.
where git >nul 2>&1 && goto :hay_git
if exist "%ProgramFiles%\Git\cmd\git.exe" set "PATH=%PATH%;%ProgramFiles%\Git\cmd"
if exist "%ProgramFiles(x86)%\Git\cmd\git.exe" set "PATH=%PATH%;%ProgramFiles(x86)%\Git\cmd"
if exist "%LOCALAPPDATA%\Programs\Git\cmd\git.exe" set "PATH=%PATH%;%LOCALAPPDATA%\Programs\Git\cmd"
where git >nul 2>&1 && goto :hay_git
echo [%date% %time%] NO SE ENCUENTRA GIT: el PC se va a quedar con la version vieja. Instale Git o agreguelo al PATH del sistema. >> "%LOG%"
goto :asegurar
:hay_git

echo [%date% %time%] revisando si hay codigo nuevo... >> "%LOG%"
rem ---------------------------------------------------------------
rem  GIT NO SE PUEDE QUEDAR COLGADO (24-08-2026).
rem
rem  `git fetch` a secas se queda esperando PARA SIEMPRE en dos casos
rem  normales: si GitHub pide usuario y clave -aqui no hay nadie que
rem  los escriba- o si la red del hospital deja la conexion a medias.
rem  Y como esta pasada ya tomo el candado, ninguna de las siguientes
rem  puede trabajar: el PC se queda con la version vieja y en pantalla
rem  no se ve nada raro. Paso el 24-08: el registro se lleno de "otra
rem  pasada sigue trabajando" durante horas.
rem
rem  Ahora: git tiene prohibido preguntar, y si en 3 minutos no ha
rem  terminado se le corta y se anota el motivo.
rem ---------------------------------------------------------------
set "GIT_TERMINAL_PROMPT=0"
powershell -NoProfile -Command "$p=Start-Process -FilePath 'git' -ArgumentList 'fetch','origin','motor-glosas' -WorkingDirectory '%REPO%' -PassThru -WindowStyle Hidden; if(-not $p.WaitForExit(180000)){ try{ $p.Kill() }catch{}; exit 1 }; exit $p.ExitCode"
if errorlevel 1 (
  echo [%date% %time%] NO SE PUDO CONSULTAR GITHUB ^(sin internet, o tardo mas de 3 minutos^): el PC se queda con la version que tiene. Se reintenta en 5 min. >> "%LOG%"
  goto :asegurar
)

for /f %%a in ('git rev-parse HEAD') do set "LOCAL=%%a"
for /f %%a in ('git rev-parse origin/motor-glosas') do set "REMOTO=%%a"
if "%LOCAL%"=="%REMOTO%" goto :asegurar

rem ---------------------------------------------------------------
rem  NO TUMBARLE LA PAGINA A LAS GESTORAS (24-08-2026).
rem
rem  Pedido de Yesid, textual: «necesito que cada vez que hagamos
rem  cambios y demas no se les este cayendo la pagina a los gestores
rem  a cada rato».
rem
rem  Aplicar el codigo nuevo obliga a apagar el motor y volverlo a
rem  levantar: entre 15 y 30 segundos de pagina caida, y lo que
rem  estuviera a medio hacer se pierde -un dictamen que la IA estaba
rem  redactando se va con el motor-.
rem
rem  Entonces se pregunta primero. Si hay alguien trabajando, no se
rem  toca NADA -ni siquiera se baja el codigo, porque dejar el motor
rem  viejo con los archivos de pantalla nuevos rompe cosas- y se
rem  reintenta en 5 minutos. En una oficina de tres personas siempre
rem  aparece un hueco.
rem
rem  DOS SALIDAS PARA QUE NUNCA SE QUEDE ATASCADO:
rem   - Si el motor no contesta, se aplica de una: no hay a quien
rem     interrumpir.
rem   - Si lleva mas de una hora esperando, se aplica igual. Una
rem     correccion urgente no puede quedarse fuera todo el dia.
rem ---------------------------------------------------------------
set "ESPERA=%REPO%\data\deploy_aplazado.txt"
set "OCUPADO="
for /f "usebackq delims=" %%O in (`powershell -NoProfile -Command "try{$r=Invoke-RestMethod -Uri 'http://127.0.0.1:8080/sistema/ocupacion' -TimeoutSec 5; if($r.hay_gente_trabajando){'SI'}else{'NO'}}catch{'SINMOTOR'}"`) do set "OCUPADO=%%O"
call :bateria_cuenta_ocupado

rem
rem  LA ORDEN DEL AUDITOR LE GANA A LA ESPERA (25-08-2026).
rem
rem  Aparecio corriendo esto: el motor del hospital se quedo con codigo
rem  de la vispera porque el auditor estaba usando el sistema, y al
rem  correr este bot a mano para forzarlo... se aplazo igual. El
rem  guardia no distinguia entre el ciclo automatico de cada 5 minutos
rem  y una orden expresa de una persona, asi que la unica salida era
rem  esperar la hora. Con una correccion urgente adentro, eso es mucho.
rem
rem  Ahora, llamandolo con YA, se aplica de una. La espera automatica
rem  sigue igual de intacta: quien la salta es una persona que sabe lo
rem  que hace y que puede avisarle a las gestoras antes.
rem
if defined FORZADO if "%OCUPADO%"=="SI" (
  echo [%date% %time%] hay gente trabajando, pero se pidio YA: se aplica igual >> "%LOG%"
)
if not defined FORZADO if "%OCUPADO%"=="SI" (
  if not exist "%ESPERA%" echo %date% %time% > "%ESPERA%"
  call :aplazar_o_seguir
  if errorlevel 1 goto :asegurar
)
if exist "%ESPERA%" del "%ESPERA%" >nul 2>&1

rem ---------------------------------------------------------------
rem  NO BAJAR CODIGO QUE LA REVISION AUTOMATICA DEJO EN ROJO
rem  (27-08-2026).
rem
rem  El 26 de agosto entraron TRES defectos al PC de cartera antes de
rem  que nadie supiera que estaban mal. Ninguno paso desapercibido:
rem  la revision automatica de GitHub los cazo a los tres. El problema
rem  es que este bot no la esperaba -se bajaba el codigo apenas
rem  quedaba fusionado- asi que llegaban aca primero.
rem
rem  Uno de esos defectos dejaba muerta una direccion de la pagina.
rem  Otro hacia que una factura mixta se le cargara al ADRES marcada
rem  como administrativa. Es el tipo de cosa que nadie nota mirando
rem  la pantalla.
rem
rem  QUE HACE AHORA, en orden:
rem    revision EN VERDE     -> se aplica, como siempre.
rem    revision EN ROJO      -> NO se aplica. Se anota por que y se
rem                             reintenta en 5 minutos. Cuando alguien
rem                             suba el arreglo, la revision pasa a
rem                             verde y entra sola.
rem    revision CORRIENDO    -> se espera. Tarda unos 9 minutos.
rem    NO SE PUDO PREGUNTAR  -> se aplica igual, como hasta hoy, pero
rem                             queda anotado en el registro. No saber
rem                             no es lo mismo que saber que esta mal,
rem                             y dejar el hospital sin desplegar por
rem                             una consulta que falla seria peor.
rem
rem  (Siguen notas despues del git reset: ver LA REGLA DEL BYTE.)
rem ---------------------------------------------------------------
set "REVISION="
for /f "usebackq delims=" %%R in (`powershell -NoProfile -ExecutionPolicy Bypass -File "%REPO%\tools\estado_revision.ps1" -Sha "%REMOTO%" -Repo "%REPO%"`) do set "REVISION=%%R"
if not defined REVISION set "REVISION=NOSESABE"

if "%REVISION%"=="ROJO" (
  if defined FORZADO (
    echo [%date% %time%] *** LA REVISION AUTOMATICA ESTA EN ROJO Y SE PIDIO YA: SE APLICA IGUAL, BAJO RESPONSABILIDAD DE QUIEN LO PIDIO *** >> "%LOG%"
  ) else (
    echo [%date% %time%] la revision automatica de %REMOTO:~0,7% esta EN ROJO: NO se aplica. Se reintenta en 5 min; cuando suban el arreglo entra sola. Para aplicarlo igual: autodeploy_motor_local.cmd YA >> "%LOG%"
    goto :asegurar
  )
)
if "%REVISION%"=="CORRIENDO" (
  if defined FORZADO (
    echo [%date% %time%] la revision aun corre, pero se pidio YA: se aplica igual >> "%LOG%"
  ) else (
    echo [%date% %time%] la revision automatica de %REMOTO:~0,7% todavia esta corriendo ^(tarda unos 9 min^): se espera y se reintenta en 5 min >> "%LOG%"
    goto :asegurar
  )
)
if "%REVISION%"=="NOSESABE" (
  echo [%date% %time%] no se pudo preguntar por la revision automatica ^(sin internet, sin llave, o GitHub no contesto^): se aplica igual, como hasta hoy. Si esto sale siempre, revise data\github_token.txt >> "%LOG%"
)
if "%REVISION%"=="NOCORRIO" (
  echo [%date% %time%] GitHub no corrio la revision de %REMOTO:~0,7% ^(sin minutos: ninguna maquina la tomo^). Se aplica igual: el control real es el gate local >> "%LOG%"
)


call :esperar_el_analisis_en_curso
rem  RELLENO DE LA REGLA DEL BYTE (ver la explicacion despues del git
rem  reset): si se agrega texto arriba, se quita de aqui, y al reves.
rem ------------------------------------
echo [%date% %time%] codigo nuevo detectado: %REMOTO:~0,7% — aplicando... >> "%LOG%"
git reset --hard origin/motor-glosas >> "%LOG%" 2>&1
rem ---------------------------------------------------------------
rem  LA REGLA DEL BYTE (24-09-2026). LEER ANTES DE TOCAR LO DE ARRIBA.
rem
rem  Windows no carga un .cmd en memoria: lo relee del disco renglon por
rem  renglon, siguiendo por la posicion en BYTES donde iba. El git reset
rem  de arriba REEMPLAZA este mismo archivo mientras corre. Si el archivo
rem  nuevo mide un solo byte de mas o de menos antes de este punto, el
rem  que va corriendo retoma a mitad de otro renglon y se salta el
rem  reinicio del motor: el disco queda nuevo, el motor sigue con el
rem  codigo viejo en memoria, y el registro no dice nada.
rem
rem  Por eso lo de arriba de este punto mide SIEMPRE 11675 bytes (con
rem  finales de linea CRLF). Lo cuida tests/test_tools/
rem  test_la_regla_del_byte.py. Lo nuevo se escribe aqui abajo. Si hay
rem  que cambiar algo de arriba, se compensa en el renglon de relleno
rem  que esta justo antes de "codigo nuevo detectado".
rem ---------------------------------------------------------------
rem  Notas de la puerta de arriba, traidas aqui por esa regla:
rem
rem  GITHUB NO LA CORRIO -> se aplica, y queda anotado (24-09-2026).
rem  Desde el 15-09 la cuenta no tiene minutos de Actions: GitHub marca
rem  "fallo" en tres segundos sin prestar maquina. Un rojo de verdad
rem  -una revision que SI corrio y fallo- sigue frenando. Lo decidio
rem  Yesid. El dato que lo distingue esta en tools\estado_revision.ps1.
rem
rem  LA ORDEN DEL AUDITOR SIGUE MANDANDO: llamando al bot con YA se
rem  aplica aunque este en rojo. Se anota en mayusculas para que
rem  quede el rastro. Asi esto nunca puede dejar el hospital atascado:
rem  si la revision se queda roja por algo ajeno, hay salida.
rem
rem  LA LLAVE DE GITHUB, si el repositorio es privado: se pone en
rem  data\github_token.txt (ese archivo NO se sube al repositorio) o en
rem  la variable GITHUB_TOKEN. Sin llave, y si el repositorio es
rem  publico, la consulta funciona igual.
rem
rem  LA BATERIA DE PRUEBA DE LA IA CUENTA COMO GENTE TRABAJANDO
rem  (14-10-2026): es el renglon "call :bateria_cuenta_ocupado", justo
rem  despues de preguntarle al servidor. La explicacion esta en la
rem  subrutina, al final de este archivo.
rem ---------------------------------------------------------------
rem ---------------------------------------------------------------
rem  SOLO DOCUMENTACION: LOS ARCHIVOS SE BAJAN, EL MOTOR NO SE APAGA
rem  (05-10-2026).
rem
rem  El cambio #864 era solo la bitacora y reinicio el motor en pleno
rem  "Analizar todos" de la factura HUS0000549506: 20 de 22 conceptos
rem  quedaron sin dictamen. Si todo lo que cambio son .md, docs\ o
rem  tests\ -nada que el motor lea al correr-, el git reset de arriba
rem  ya dejo los archivos al dia y no hay nada que reiniciar.
rem  Si la pregunta a git falla, se reinicia como siempre.
rem ---------------------------------------------------------------
set "SOLO_DOCS=NO"
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "$f=@(git -C '%REPO%' diff --name-only %LOCAL% %REMOTO% -- . ':(exclude)*.md' ':(exclude)docs' ':(exclude)tests'); if($LASTEXITCODE -ne 0){'NO'}elseif($f.Count -eq 0){'SI'}else{'NO'}"`) do set "SOLO_DOCS=%%D"
if "%SOLO_DOCS%"=="SI" (
  echo [%date% %time%] solo cambio documentacion o pruebas: los archivos quedan al dia y el motor sigue corriendo sin reiniciarse >> "%LOG%"
  goto :asegurar
)
rem psycopg2 es solo para PostgreSQL: aca la base es SQLite, se salta
findstr /v /i "psycopg2" "%REPO%\requirements.txt" > "%REPO%\data\requirements_local.txt"
"%REPO%\venv\Scripts\python.exe" -m pip install -r "%REPO%\data\requirements_local.txt" -q >> "%LOG%" 2>&1
rem Reiniciar el servidor: se apaga y su vigilante lo revive renovado.
rem SOLO el de produccion (--port 8080). Antes cerraba cualquier uvicorn
rem de la aplicacion y, como esta tarea corre cada 5 minutos, le mataba
rem el motor de pruebas al auditor sin que entendiera por que se le
rem apagaba solo (revision del 04-08-2026).
rem  Se le pide al motor que se cierre, y solo si no hace caso en 8
rem  segundos se le fuerza. Asi lo que estuviera contestando en ese
rem  momento alcanza a terminar en vez de cortarse a la mitad.
powershell -NoProfile -Command "$ps=Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object {$_.CommandLine -match 'uvicorn app.main:app' -and $_.CommandLine -match '--port\s+8080'}; foreach($p in $ps){ Stop-Process -Id $p.ProcessId -ErrorAction SilentlyContinue }; Start-Sleep -Seconds 8; foreach($p in $ps){ if(Get-Process -Id $p.ProcessId -ErrorAction SilentlyContinue){ Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue } }" >> "%LOG%" 2>&1
echo [%date% %time%] deploy aplicado; se comprueba que vuelva a subir >> "%LOG%"

:asegurar
rem Pase lo que pase, garantizar que servidor y tunel esten corriendo
if exist "%BASE%\arrancar_motor_glosas.cmd" call "%BASE%\arrancar_motor_glosas.cmd"

rem ---------------------------------------------------------------
rem  RED DE SEGURIDAD (20-08-2026).
rem
rem  Esta tarea MATA el motor para aplicar el codigo nuevo, contando
rem  con que el vigilante lo resucite. El vigilante es una ventana de
rem  consola: si alguien la cierra, o la sesion de Windows se cierra,
rem  no queda nadie que lo levante y el hospital se queda SIN PORTAL
rem  hasta que una persona lo note y lo arranque a mano.
rem
rem  Paso tres veces el 20-08 y cada vez fue Yesid quien lo levanto.
rem  Aca se comprueba que de verdad volvio; si no, se arranca directo
rem  sin depender del vigilante.
rem ---------------------------------------------------------------
rem  ESPERAS CON PING, NO CON TIMEOUT (21-08-2026). Estos bots ahora
rem  corren tambien SIN sesion iniciada (tarea de arranque del PC), y
rem  ahi `timeout` no siempre tiene una consola de verdad: contesta
rem  "Input redirection is not supported" y sigue de largo sin esperar,
rem  con lo que el bucle se vuelve loco. `ping` a uno mismo espera
rem  igual y funciona en todos los casos. ping -n 6 = 5 segundos.
rem ---------------------------------------------------------------
rem  ESPERAR PREGUNTANDO, NO UN TIEMPO FIJO (24-08-2026).
rem
rem  Antes se esperaban 12 segundos y se preguntaba UNA vez. El motor
rem  del hospital carga una base de 133 MB y tarda mas que eso, asi
rem  que se daba por muerto estando vivo... y se arrancaba un SEGUNDO
rem  motor encima del que estaba subiendo. Los dos peleaban por el
rem  mismo puerto y el registro decia 'ALERTA: el motor sigue caido'
rem  con el portal funcionando. Paso el 24-08 a las 9:22.
rem
rem  Ahora se pregunta cada 3 segundos hasta 90. Si sube en 10, se
rem  sigue en 10: no se pierde tiempo. Y si de verdad no sube, se
rem  entera despues de un plazo que si le alcanza.
rem ---------------------------------------------------------------
set /a INTENTOS=0
:esperar_que_suba
powershell -NoProfile -Command "$p=Get-CimInstance Win32_Process | Where-Object {$_.Name -like 'python*' -and $_.CommandLine -match 'uvicorn app.main:app' -and $_.CommandLine -match '--port\s+8080'}; if($p){exit 0}else{exit 1}"
if not errorlevel 1 goto :fin
set /a INTENTOS+=1
if %INTENTOS% GEQ 30 goto :no_subio_solo
ping -n 4 127.0.0.1 >nul
goto :esperar_que_suba

:no_subio_solo

echo [%date% %time%] el motor NO volvio solo: se arranca directo >> "%LOG%"
cd /d "%REPO%"
rem  SE SUELTA EL PROCESO A PROPOSITO (21-08-2026, noche). Antes era
rem  `start /b ... >> %LOG%`, y eso trajo dos desastres encadenados:
rem
rem   1. `/b` no abre ventana nueva, asi que el motor HEREDA la salida
rem      de esta tarea. Windows da la tarea por terminada solo cuando
rem      nadie mas tiene esa salida abierta... y el motor no la suelta
rem      nunca. La tarea se quedaba 'corriendo' para siempre, Windows
rem      terminaba matandola (resultado 255) y, como esta puesta en no
rem      abrir dos a la vez, SALTABA TODAS LAS PASADAS SIGUIENTES. El
rem      autodespliegue dejo de bajar codigo durante horas sin avisar.
rem   2. Como heredaba la salida, el registro del autodespliegue se
rem      llenaba de las lineas de cada visita a la pagina, tapando los
rem      mensajes propios. Justo el archivo donde habia que mirar para
rem      entender por que no bajaba nada.
rem
rem  Ahora se abre en su propia ventana (`cmd /s /c`, que ademas es la
rem  forma segura de pasar comillas dentro de comillas) y lo del
rem  servidor sigue yendo a servidor.log — desde el 03-09-2026 lo
rem  escribe el propio arranque oficial, no esta linea. Esta tarea
rem  termina enseguida y la siguiente pasada corre normal.
rem
rem  ARRANQUE UNIFICADO (03-09-2026). Aqui se lanzaba uvicorn CRUDO, y
rem  eso dejaba un motor A MEDIO CONFIGURAR: sin SOPORTES_ROOT (la
rem  pantalla de Diagnostico mostraba «/data/soportes» en rojo, como si
rem  se hubiera perdido la carpeta del servidor de radicacion), sin
rem  AUTO_PILOT_ENABLED y sin releer el .env del dia. Y encima ese motor
rem  ocupaba el puerto 8080, con lo que el vigilante de verdad se quedaba
rem  PARQUEADO esperando su turno: el motor a medias se quedaba arriba
rem  indefinidamente. Paso el 03-09 y costo media tarde entenderlo.
rem
rem  Ahora el rescate entra por la PUERTA OFICIAL (servidor_motor_local),
rem  que prepara el entorno completo y ademas queda de vigilante. Si ya
rem  habia uno, el nuevo se cierra solo (su propio guardian lo cuida).
start "MotorGlosasServidor" /min cmd /s /c ""%REPO%\tools\servidor_motor_local.cmd""
rem  Misma espera con preguntas: un arranque en frio puede tardar.
set /a INTENTOS=0
:esperar_al_rescate
powershell -NoProfile -Command "$p=Get-CimInstance Win32_Process | Where-Object {$_.Name -like 'python*' -and $_.CommandLine -match 'uvicorn app.main:app' -and $_.CommandLine -match '--port\s+8080'}; if($p){exit 0}else{exit 1}"
if not errorlevel 1 goto :rescate_ok
set /a INTENTOS+=1
if %INTENTOS% LSS 30 (
  ping -n 4 127.0.0.1 >nul
  goto :esperar_al_rescate
)
:rescate_ok
powershell -NoProfile -Command "$p=Get-CimInstance Win32_Process | Where-Object {$_.Name -like 'python*' -and $_.CommandLine -match 'uvicorn app.main:app' -and $_.CommandLine -match '--port\s+8080'}; if($p){exit 0}else{exit 1}"
if errorlevel 1 (
  echo [%date% %time%] ALERTA: el motor sigue caido tras arrancarlo directo >> "%LOG%"
) else (
  echo [%date% %time%] motor levantado por la red de seguridad >> "%LOG%"
)

:fin
del "%CANDADO%" >nul 2>&1
exit /b 0

rem ---------------------------------------------------------------
rem  ¿Sigo esperando a que quede libre, o ya fue demasiado?
rem  Devuelve 1 = seguir esperando · 0 = aplicar igual.
rem  Una hora es el techo: una correccion urgente no puede quedarse
rem  fuera todo el dia porque siempre hay alguien conectado.
rem ---------------------------------------------------------------
rem ---------------------------------------------------------------
rem  ¿El candado es de una pasada viva o de una que murio?
rem  Devuelve 0 = caducado, se puede tomar · 1 = hay otra trabajando.
rem ---------------------------------------------------------------
:candado_caducado
set "EDAD=999"
for /f "usebackq delims=" %%E in (`powershell -NoProfile -Command "try{$t=(Get-Item '%CANDADO%').LastWriteTime; [int]((Get-Date)-$t).TotalMinutes}catch{999}"`) do set "EDAD=%%E"
if "%EDAD%"=="" set "EDAD=999"
if %EDAD% GEQ 30 (
  echo [%date% %time%] habia un candado de %EDAD% min sin soltar: se ignora >> "%LOG%"
  exit /b 0
)
exit /b 1

:aplazar_o_seguir
rem  Arranca en 0 a proposito: si PowerShell no contesta, la cuenta
rem  queda vacia y `if  GEQ 60` seria un error de sintaxis que deja
rem  el bot a medias sin decir nada.
set "MINUTOS=0"
for /f "usebackq delims=" %%M in (`powershell -NoProfile -Command "try{$t=(Get-Item '%ESPERA%').LastWriteTime; [int]((Get-Date)-$t).TotalMinutes}catch{0}"`) do set "MINUTOS=%%M"
if not defined MINUTOS set "MINUTOS=0"
if "%MINUTOS%"=="" set "MINUTOS=0"
rem  LA HORA NO CORTA UN ANALISIS A MEDIAS (05-10-2026). Asi se perdio
rem  el "Analizar todos" de la HUS0000549506: cumplida la hora, se
rem  reinicio el motor con un concepto corriendo. Ahora, si hay un
rem  analisis en curso, se espera a que termine; el techo de verdad
rem  queda en 3 horas, para que nada se quede fuera todo el dia.
if %MINUTOS% GEQ 60 if %MINUTOS% LSS 180 (
  call :hay_un_analisis_corriendo
  if not errorlevel 1 (
    echo [%date% %time%] llevaba %MINUTOS% minutos esperando, pero hay un analisis corriendo: se espera a que termine >> "%LOG%"
    exit /b 1
  )
)
if %MINUTOS% GEQ 60 (
  echo [%date% %time%] llevaba %MINUTOS% minutos esperando un hueco: se aplica igual >> "%LOG%"
  exit /b 0
)
echo [%date% %time%] hay gente trabajando: el cambio espera un hueco ^(%MINUTOS% min^) >> "%LOG%"
exit /b 1

rem ---------------------------------------------------------------
rem  ¿El motor esta corriendo un analisis ahora mismo? (05-10-2026)
rem  Devuelve 0 = si, hay uno · 1 = no, o el motor no contesta.
rem  Un motor viejo no trae el dato: cuenta como cero.
rem  La bateria de prueba de la IA cuenta como un analisis corriendo
rem  (14-10-2026, ver :bateria_corriendo): asi, cumplida la hora de
rem  espera, se le sigue esperando hasta el techo de 3 horas.
rem ---------------------------------------------------------------
:hay_un_analisis_corriendo
call :bateria_corriendo
if not errorlevel 1 exit /b 0
set "CORRIENDO=0"
for /f "usebackq delims=" %%C in (`powershell -NoProfile -Command "try{$r=Invoke-RestMethod -Uri 'http://127.0.0.1:8080/sistema/ocupacion' -TimeoutSec 5; [int]$r.analisis_en_curso}catch{0}"`) do set "CORRIENDO=%%C"
if not defined CORRIENDO set "CORRIENDO=0"
if "%CORRIENDO%"=="" set "CORRIENDO=0"
if %CORRIENDO% GTR 0 exit /b 0
exit /b 1

rem ---------------------------------------------------------------
rem  ANTES DE APLICAR, QUE TERMINE LO QUE ESTA CORRIENDO (05-10-2026).
rem  Se llama justo antes del git reset (ver el renglon de relleno).
rem
rem  El registro del PC de cartera: a las 14:52:57 se pidio el
rem  despliegue con YA, 29 segundos despues de fusionar el #864, y a
rem  las 14:53 se apago el motor. En esos minutos corria un «Analizar
rem  todos» de 22 conceptos de la HUS0000549506: salieron 2. Con YA no
rem  se espera hueco -lo pide una persona-, pero un analisis a medias
rem  se pierde igual, con lo que ya se gasto en la IA.
rem
rem  Se espera ANTES del git reset, no despues: con el codigo nuevo ya
rem  en el disco, el analisis que sigue corriendo en el motor viejo
rem  cargaria del disco los modulos nuevos que aun no tenia, y una
rem  version mezclada falla en silencio (lo encontro la revision del
rem  05-10). Hasta 3 minutos, con YA o sin el. Si el motor no contesta
rem  o es uno viejo sin el dato, no hay nada que esperar.
rem ---------------------------------------------------------------
:esperar_el_analisis_en_curso
set /a ESPERAS=0
:esperar_el_analisis_otra_vez
call :hay_un_analisis_corriendo
if errorlevel 1 exit /b 0
if %ESPERAS% EQU 0 echo [%date% %time%] hay un analisis corriendo: se espera hasta 3 minutos a que termine antes de aplicar el codigo nuevo >> "%LOG%"
set /a ESPERAS+=1
if %ESPERAS% GEQ 36 (
  echo [%date% %time%] el analisis sigue corriendo a los 3 minutos: se aplica igual >> "%LOG%"
  exit /b 0
)
ping -n 6 127.0.0.1 >nul
goto :esperar_el_analisis_otra_vez

rem ---------------------------------------------------------------
rem  LA BATERIA DE PRUEBA DE LA IA (14-10-2026, bateria b5dd0fd1).
rem
rem  tools\probar_ia.py corre en su propio proceso sobre este mismo
rem  repositorio, y el servidor no la ve: la pregunta de arriba
rem  decia OCUPADO=NO, el git reset le cambiaba el codigo debajo y
rem  la bateria paraba a medias para no mezclar dos codigos. La
rem  b5dd0fd1 paro a los 44 de 78 analisis, con lo ya pagado a la IA.
rem
rem  Mientras corre, la bateria deja data\pruebas_ia\EN_CURSO_*.txt y
rem  lo renueva cada minuto. Si alguno se renovo hace menos de 15
rem  minutos, la bateria esta corriendo y cuenta como gente
rem  trabajando: se aplaza con la misma espera de siempre, el techo
rem  de 3 horas y la salida con YA. El de una bateria que se murio
rem  sin borrarlo deja de contar solo, a los 15 minutos.
rem
rem  :bateria_corriendo devuelve 0 = si esta corriendo · 1 = no, o
rem  no se pudo saber. :bateria_cuenta_ocupado pone OCUPADO=SI si
rem  esta corriendo, y lo anota.
rem ---------------------------------------------------------------
:bateria_corriendo
set "BATERIA=NO"
for /f "usebackq delims=" %%B in (`powershell -NoProfile -Command "$n=0; try{foreach($f in @(Get-ChildItem -Path '%REPO%\data\pruebas_ia' -Filter 'EN_CURSO_*' -ErrorAction Stop)){if(((Get-Date)-$f.LastWriteTime).TotalMinutes -lt 15){$n++}}}catch{}; if($n -gt 0){'SI'}else{'NO'}"`) do set "BATERIA=%%B"
if "%BATERIA%"=="SI" exit /b 0
exit /b 1

:bateria_cuenta_ocupado
call :bateria_corriendo
if errorlevel 1 exit /b 0
echo [%date% %time%] la bateria de prueba de la IA esta corriendo: cuenta como gente trabajando >> "%LOG%"
set "OCUPADO=SI"
exit /b 0
