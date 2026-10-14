@echo off
rem ================================================================
rem  REVIVIR EXPRES el Motor de Glosas en este PC — SIN el rescate
rem
rem  Para cuando la VM de Google esta bloqueada y todavia no se puede
rem  sacar el paquete de rescate: levanta el sistema YA, con una base
rem  de datos NUEVA provisional, para que el equipo siga trabajando.
rem  Cuando Google entregue el disco, se restaura la base historica
rem  avisando primero al chat. Guia completa y como sacar el token
rem  del tunel: docs/MIGRACION_PC_HOSPITAL.md, seccion
rem  "Arranque expres SIN rescate".
rem
rem  Necesita, YA instalados en el PC:
rem   - Docker Desktop  www.docker.com/products/docker-desktop
rem   - Git             git-scm.com/download/win
rem  Y el TOKEN del tunel de Cloudflare — una tira larga que empieza
rem  por eyJ — que se saca en 5 minutos siguiendo la guia.
rem
rem  Se puede ejecutar las veces que sea: no borra ni dana nada.
rem ================================================================
setlocal EnableDelayedExpansion
chcp 65001 >nul
title Revivir expres Motor de Glosas
set "BASE=C:\motor-glosas"
set "REPO=%BASE%\repo"
set "REPO_URL=https://github.com/yesidbadillo820-ship-it/motor-glosas-hus.git"

echo ==============================================================
echo   REVIVIR EXPRES EL MOTOR DE GLOSAS EN ESTE PC — sin rescate
echo ==============================================================
echo.

rem ---------- 1) Verificar requisitos --------------------------------
echo [1/6] Verificando requisitos...
git --version >nul 2>&1
if errorlevel 1 (
  echo.
  echo   FALTA GIT. Instalelo de: https://git-scm.com/download/win
  echo   ^(todo con "Siguiente"^) y vuelva a dar doble clic aqui.
  pause & exit /b 1
)
docker --version >nul 2>&1
if errorlevel 1 (
  echo.
  echo   FALTA DOCKER DESKTOP. Instalelo de:
  echo   https://www.docker.com/products/docker-desktop/
  echo   ^(acepte WSL 2 si lo pregunta; puede pedir reiniciar^).
  echo   Luego abralo, espere la ballena verde, y vuelva aca.
  pause & exit /b 1
)
docker info >nul 2>&1
if errorlevel 1 (
  echo.
  echo   Docker Desktop esta instalado pero NO esta corriendo.
  echo   Abralo desde el menu Inicio, espere la ballena verde de la
  echo   bandeja, y vuelva a dar doble clic aqui.
  pause & exit /b 1
)
echo    Git y Docker listos.

rem ---------- 2) Traer el repositorio --------------------------------
echo [2/6] Trayendo el codigo del repositorio...
if not exist "%BASE%" mkdir "%BASE%"
if exist "%REPO%\.git" (
  cd /d "%REPO%"
  git fetch origin motor-glosas
  git checkout motor-glosas >nul 2>&1
  git reset --hard origin/motor-glosas
) else (
  git clone -b motor-glosas "%REPO_URL%" "%REPO%"
  if errorlevel 1 (
    echo   ERROR clonando el repositorio. ^¿Hay internet? Reintente.
    pause & exit /b 1
  )
)
cd /d "%REPO%"
if not exist "%REPO%\data" mkdir "%REPO%\data"

rem ---------- 3) Crear las llaves del sistema (.env) -----------------
if exist "%REPO%\.env" (
  echo [3/6] Ya existe el archivo .env de una corrida anterior: se conserva.
  goto :tunel
)
echo [3/6] Creando las llaves del sistema...
echo.
set "PWADMIN="
set /p "PWADMIN=   Invente la contrasena del usuario admin ^(admin@hus.gov.co^): "
if "!PWADMIN!"=="" (
  echo   La contrasena no puede quedar vacia. Vuelva a correr el instalador.
  pause & exit /b 1
)
rem Llaves internas aleatorias (no hay que recordarlas)
set "SK="
for /f %%a in ('powershell -NoProfile -Command "[guid]::NewGuid().ToString('N')+[guid]::NewGuid().ToString('N')"') do set "SK=%%a"
set "ALT="
for /f %%a in ('powershell -NoProfile -Command "[guid]::NewGuid().ToString('N')"') do set "ALT=%%a"
if "!SK!"=="" (
  echo   No se pudo generar la llave interna. Reintente.
  pause & exit /b 1
)
echo.
echo   Llaves de la IA — opcionales, Enter para saltar y ponerlas luego.
echo   La de Groq es GRATIS y se saca en 2 min: https://console.groq.com/keys
set "GROQKEY="
set /p "GROQKEY=   GROQ_API_KEY  [Enter = saltar]: "
set "ANTKEY="
set /p "ANTKEY=   ANTHROPIC_API_KEY  [Enter = saltar]: "
set "GEMKEY="
set /p "GEMKEY=   GEMINI_API_KEY  [Enter = saltar]: "
(
  echo # Generado por REVIVIR_EXPRESS_SIN_RESCATE.cmd — no compartir.
  echo SECRET_KEY=!SK!
  echo ADMIN_PASSWORD=!PWADMIN!
  echo AGENTE_LOTES_TOKEN=!ALT!
  echo GROQ_API_KEY=!GROQKEY!
  echo ANTHROPIC_API_KEY=!ANTKEY!
  echo GEMINI_API_KEY=!GEMKEY!
)>"%REPO%\.env"
echo    Archivo .env creado.

:tunel
rem ---------- 4) Tunel de Cloudflare ---------------------------------
echo [4/6] Configurando el tunel que publica la pagina...
if exist "%REPO%\deploy\cloudflared\config.yml" (
  echo    Hay llave clasica del tunel restaurada del rescate: se usa esa.
  if exist "%REPO%\docker-compose.override.yml" del "%REPO%\docker-compose.override.yml"
  goto :levantar
)
if exist "%REPO%\docker-compose.override.yml" (
  echo    El tunel por token ya quedo configurado en una corrida anterior.
  goto :levantar
)
findstr /b "TUNNEL_TOKEN=" "%REPO%\.env" >nul 2>&1
if not errorlevel 1 goto :escribiroverride
echo.
echo   Pegue aqui el TOKEN del tunel de Cloudflare. Sirve pegar el
echo   comando completo que muestra Cloudflare: de ahi se saca solo.
set "ENTRADA="
set /p "ENTRADA=   Token o comando: "
if "!ENTRADA!"=="" (
  echo   Sin token no se puede publicar la pagina. Siga la guia
  echo   docs/MIGRACION_PC_HOSPITAL.md — "Arranque expres" — y reintente.
  pause & exit /b 1
)
set "TOKEN="
for %%t in (!ENTRADA!) do set "TOKEN=%%t"
if not "!TOKEN:~0,3!"=="eyJ" (
  echo   Eso no parece un token: deberia ser una tira larga que empieza
  echo   por eyJ. Revise la guia y reintente.
  pause & exit /b 1
)
>>"%REPO%\.env" echo TUNNEL_TOKEN=!TOKEN!

:escribiroverride
(
  echo # Tunel Cloudflare en modo TOKEN — arranque expres sin rescate.
  echo # Si algun dia se restaura la llave clasica del rescate en
  echo # deploy\cloudflared\config.yml, borre este archivo y corra:
  echo #   docker compose up -d
  echo services:
  echo   cloudflared:
  echo     command: tunnel --no-autoupdate run --token ${TUNNEL_TOKEN}
)>"%REPO%\docker-compose.override.yml"
echo    Tunel por token configurado.

:levantar
rem ---------- 5) Construir y levantar --------------------------------
echo [5/6] Construyendo y levantando el sistema ^(la primera vez tarda
echo        varios minutos: descarga y compila todo^)...
docker compose up -d --build
if errorlevel 1 (
  echo   ERROR levantando los contenedores. Copie lo de arriba y pidale
  echo   ayuda al chat.
  pause & exit /b 1
)

rem ---------- 6) Tareas programadas y estado -------------------------
echo [6/6] Programando el deploy automatico y la copia de seguridad...
schtasks /Create /F /TN "MotorGlosas_Autodeploy" /SC MINUTE /MO 5 ^
  /TR "\"%REPO%\tools\autodeploy_motor_glosas.cmd\"" >nul
if errorlevel 1 (
  echo   No se pudo crear la tarea de autodeploy ^(permisos^). El sistema
  echo   funciona igual; los cambios nuevos se aplican corriendo a mano
  echo   tools\autodeploy_motor_glosas.cmd
) else (
  echo    Autodeploy cada 5 minutos: listo.
)
rem La copia diaria debe quedar en OTRO disco que la base: si el PC tiene
rem D:, se propone D: (07-10-2026: en C: se lleno el disco del motor).
set "PROPUESTO=C:\motor-glosas\copias"
if exist "D:\" set "PROPUESTO=D:\motor-glosas\copias"
if not exist "%REPO%\data\destino_backup.txt" (
  echo.
  echo   ^¿A que carpeta copiar la copia de seguridad diaria?
  echo   Ideal: el share del hospital o una carpeta de Drive/OneDrive.
  set "DESTINO="
  set /p "DESTINO=   Carpeta destino [Enter = %PROPUESTO%]: "
  if "!DESTINO!"=="" set "DESTINO=%PROPUESTO%"
  >"%REPO%\data\destino_backup.txt" echo !DESTINO!
)
schtasks /Create /F /TN "MotorGlosas_Backup" /SC DAILY /ST 09:00 ^
  /TR "\"%REPO%\tools\copiar_backup_motor_glosas.cmd\"" >nul
if errorlevel 1 (
  echo   No se pudo crear la tarea de backup; correr a mano
  echo   tools\copiar_backup_motor_glosas.cmd cuando se quiera.
) else (
  echo    Copia de seguridad diaria 9:00 a.m.: lista.
)
echo.
echo Estado de los contenedores:
docker compose ps
echo.
echo ==============================================================
echo   LISTO. En 1-2 minutos abra:  https://iaglosassinac.help
echo.
echo   COMO ENTRA EL EQUIPO ^(base nueva provisional^):
echo    - Administrador: admin@hus.gov.co con la contrasena que
echo      acaba de inventar.
echo    - Cada auditor: su correo de siempre, y de contrasena la
echo      parte del correo antes del arroba ^(ej. glosashus04^).
echo      El sistema les pide cambiarla al entrar.
echo.
echo   OJO: esta base arranca VACIA. La historia ^(oficios, envios,
echo   dictamenes^) vuelve cuando Google entregue el disco de la VM:
echo   ese dia avise al chat ANTES de restaurar nada.
echo.
echo   Este PC debe quedar SIEMPRE encendido, sesion iniciada
echo   ^(bloqueada esta bien^) y Docker Desktop con "Start when you
echo   sign in" activado.
echo ==============================================================
pause
