# =====================================================================
#  estado_motor.ps1 - el estado del sistema en una pantalla.
#
#  Lo llama tools\ESTADO_MOTOR.cmd (doble clic). Nacio el 04-08-2026:
#  para saber si la pagina estaba bien habia que pegar cinco ordenes
#  distintas en PowerShell y saber interpretarlas. Aca sale todo junto y
#  en cristiano: quien atiende, con que clave, si el tunel publica, si el
#  arranque automatico esta puesto y que falta.
#
#  Solo mira. No cierra ni arranca nada.
#  Todo lo que imprime va en ASCII: Windows PowerShell lee este archivo
#  como ANSI y las tildes salen rotas.
# =====================================================================
param(
    [string]$Repo = "C:\motor-glosas\repo"
)

$ErrorActionPreference = "SilentlyContinue"
$avisos = @()

function Motores {
    @(Get-CimInstance Win32_Process | Where-Object {
            $_.CommandLine -and $_.CommandLine -match 'uvicorn' -and $_.CommandLine -match 'app\.main'
        })
}

function Puerto-De($proc) {
    if ($proc.CommandLine -match '--port[=\s]+(\d+)') { return $matches[1] }
    return '8000'
}

$todos = Motores
$pids = @($todos | ForEach-Object { $_.ProcessId })
$raices = @($todos | Where-Object { $pids -notcontains $_.ParentProcessId })

Write-Host ""
Write-Host " ============================================================"
Write-Host "   ESTADO DEL MOTOR DE GLOSAS"
Write-Host " ============================================================"
Write-Host ""

# --- La pagina por internet (puerto 8080) ----------------------------
Write-Host " PAGINA POR INTERNET (puerto 8080)"
$publico = @($raices | Where-Object { (Puerto-De $_) -eq '8080' })
if ($publico.Count -eq 1) {
    Write-Host ("   [OK] servidor atendiendo - PID " + $publico[0].ProcessId)
}
elseif ($publico.Count -eq 0) {
    Write-Host "   [FALTA] no hay servidor de la pagina publica"
    $avisos += "La pagina por internet NO esta arriba. Doble clic en C:\motor-glosas\arrancar_motor_glosas.cmd"
}
else {
    Write-Host ("   [OJO] hay " + $publico.Count + " servidores en el mismo puerto")
    $avisos += "Hay mas de un servidor en el puerto 8080: uno sobra."
}

$dueno = Get-NetTCPConnection -LocalPort 8080 -State Listen | Select-Object -ExpandProperty OwningProcess -Unique
if ($dueno) { Write-Host ("   [OK] el puerto 8080 lo atiende el proceso " + ($dueno -join ", ")) }
else {
    Write-Host "   [FALTA] nadie esta escuchando el puerto 8080"
    $avisos += "Nadie escucha el puerto 8080: la pagina no responde."
}

# La clave de IA que cargo el servidor al arrancar, del propio registro.
$log = Join-Path $Repo "data\servidor.log"
if (Test-Path $log) {
    $linea = Select-String -Path $log -Pattern 'IA-PROVIDERS' | Select-Object -Last 1
    if ($linea -and $linea.Line -match 'groq=OK (\S+)\.\.\.') {
        Write-Host ("   [OK] clave de IA en uso: " + $matches[1] + "...")
    }
    elseif ($linea -and $linea.Line -match 'groq=AUSENTE') {
        Write-Host "   [FALTA] el servidor arranco SIN clave de Groq"
        $avisos += "El servidor de la pagina no tiene clave de Groq: ningun analisis va a funcionar."
    }
}

$vigilantes = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'servidor_motor_local' })
if ($vigilantes.Count -ge 1) {
    Write-Host ("   [OK] vigilante encendido (" + $vigilantes.Count + ")")
}
else {
    Write-Host "   [FALTA] no hay vigilante: si el servidor se cae, no vuelve solo"
    $avisos += "Sin vigilante del servidor. Doble clic en C:\motor-glosas\arrancar_motor_glosas.cmd"
}

$cf = @(Get-Process cloudflared)
if ($cf.Count -ge 1) { Write-Host ("   [OK] tunel de Cloudflare publicando - PID " + $cf[0].Id) }
else {
    Write-Host "   [FALTA] el tunel de Cloudflare no esta corriendo"
    $avisos += "Sin tunel: la direccion de internet no responde aunque el servidor este bien."
}

# --- El motor de pruebas (puerto 8000) -------------------------------
Write-Host ""
Write-Host " MOTOR DE PRUEBAS (puerto 8000)"
$pruebas = @($raices | Where-Object { (Puerto-De $_) -eq '8000' })
if ($pruebas.Count -ge 1) {
    Write-Host ("   [OK] encendido - PID " + $pruebas[0].ProcessId + " (es normal; no lo cierres si lo estas usando)")
}
else {
    Write-Host "   [--] apagado (normal si hoy no lo usaste)"
}

# --- Automatismos ----------------------------------------------------
Write-Host ""
Write-Host " AUTOMATISMOS"
$inicio = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\MotorGlosas.cmd"
if (Test-Path $inicio) { Write-Host "   [OK] arranca solo al iniciar sesion" }
else {
    Write-Host "   [FALTA] no arranca solo al iniciar sesion"
    $avisos += "Si el PC se reinicia, la pagina no vuelve sola: falta el arranque automatico."
}

# Que una tarea exista NO basta: si Windows la dejo en "solo cuando el
# usuario haya iniciado sesion", al prender el PC sin que nadie entre esa
# tarea duerme. Paso el 21-08-2026 con el autodespliegue: su red de
# seguridad, que es la que levanta el motor cuando no vuelve solo, no se
# entero de que el portal estaba caido. Por eso aca se mira tambien COMO
# corre, no solo si esta.
#
# COMO SE ARREGLA CADA TAREA (10-12-2026). Hasta ese dia este tablero decia
# "Doble clic en tools\ARRANQUE_AUTOMATICO_MOTOR.cmd" para las tres tareas,
# y eso estaba mal dos veces:
#  - ese bot EXIGE "Ejecutar como administrador": sin eso, schtasks contesta
#    "Acceso denegado". Y en la ventana elevada la cuenta que se escribe es
#    la del motor, no la del administrador;
#  - ese bot crea MotorGlosas_Arranque y MotorGlosas_Autodeploy, pero NO toca
#    MotorGlosas_Backup. Esa la crea MONTAR_SERVIDOR_MOTOR_GLOSAS.cmd sin
#    cuenta, y por eso queda "solo con sesion".
# Al backup se le pone la cuenta del motor con schtasks. La cuenta se toma
# de la tarea del autodespliegue, que la tiene puesta.
# OJO: sin sesion iniciada Windows no ve las letras de red (Y:, Z:) ni la de
# Google Drive. Si la copia va a una de esas, el bot del backup no encuentra
# el destino y termina "bien" sin copiar nada (solo lo anota en
# autodeploy.log). Por eso el aviso dice a donde va la copia.
$porArranque = "Clic derecho en tools\ARRANQUE_AUTOMATICO_MOTOR.cmd > Ejecutar como administrador. La cuenta que pide es la del motor, NO la del administrador."
$cuentaMotor = (Get-ScheduledTask -TaskName "MotorGlosas_Autodeploy").Principal.UserId
if (-not $cuentaMotor) { $cuentaMotor = "[cuenta del motor]" }
$destinoBackup = Get-Content -LiteralPath (Join-Path $Repo "data\destino_backup.txt") -TotalCount 1
if (-not $destinoBackup) { $destinoBackup = "[falta data\destino_backup.txt]" }
$porBackup = "La copia va a: " + $destinoBackup + ". Sin sesion iniciada Windows no ve las letras de red (Y:, Z:) ni la de Google Drive: si es una de esas, primero cambie la carpeta en data\destino_backup.txt por una ruta \\servidor\carpeta o por una de D:. Luego, en PowerShell abierto como administrador: schtasks /Change /TN MotorGlosas_Backup /RU `"" + $cuentaMotor + "`" /RP *   (pide la clave de esa cuenta: la del motor, NO la del administrador)."

foreach ($t in @("MotorGlosas_Arranque", "MotorGlosas_Autodeploy", "MotorGlosas_Backup")) {
    $tarea = Get-ScheduledTask -TaskName $t
    if (-not $tarea) {
        Write-Host ("   [FALTA] tarea " + $t)
        if ($t -eq "MotorGlosas_Arranque") {
            $avisos += ("El motor NO arranca solo al prender el PC. " + $porArranque)
        }
        elseif ($t -eq "MotorGlosas_Autodeploy") {
            $avisos += ("Falta la tarea programada " + $t + ". " + $porArranque)
        }
        else {
            $avisos += ("Falta la tarea programada " + $t)
        }
        continue
    }

    $tipo = $tarea.Principal.LogonType
    $sinSesion = ($tipo -eq "Password" -or $tipo -eq "S4U")
    if ($sinSesion) {
        Write-Host ("   [OK] tarea " + $t + ": " + $tarea.State + " - trabaja aunque nadie inicie sesion")
    }
    else {
        Write-Host ("   [OJO] tarea " + $t + ": " + $tarea.State + " - SOLO con sesion iniciada")
        $comoSeArregla = $porArranque
        if ($t -eq "MotorGlosas_Backup") { $comoSeArregla = $porBackup }
        $avisos += ("La tarea " + $t + " solo corre si alguien inicio sesion: si el PC se reinicia de noche, no trabaja. " + $comoSeArregla)
    }

    # Como le fue la ultima vez. 0 = bien; 267009 = corriendo ahora mismo.
    #
    # OJO CON EL 267009. Una tarea ATASCADA se ve igual que una sana: dice
    # "corriendo" y ya. Fue justo lo que escondio el problema del 21-08-2026:
    # el autodespliegue arrancaba el motor de una forma que no soltaba la
    # salida de la tarea, Windows no la daba nunca por terminada, y como esta
    # puesta en no abrir dos a la vez, dejo de correr durante horas. Todo se
    # veia bien. Por eso, si dice "corriendo" pero arranco hace rato, se
    # avisa: una tarea de 5 minutos no puede llevar media hora corriendo.
    $info = Get-ScheduledTaskInfo -TaskName $t
    if ($info) {
        $r = $info.LastTaskResult
        $minutos = $null
        if ($info.LastRunTime -and $info.LastRunTime.Year -gt 2000) {
            $minutos = [int]((Get-Date) - $info.LastRunTime).TotalMinutes
        }
        if ($r -eq 267009 -and $null -ne $minutos -and $minutos -gt 20) {
            Write-Host ("        ultima vez: " + $info.LastRunTime + " - LLEVA " + $minutos + " MINUTOS CORRIENDO: esta atascada")
            $avisos += ("La tarea " + $t + " lleva " + $minutos + " minutos sin terminar: esta atascada y mientras tanto NO vuelve a correr. Cierrela desde el Programador de tareas de Windows.")
        }
        elseif ($r -eq 0 -or $r -eq 267009) {
            Write-Host ("        ultima vez: " + $info.LastRunTime + " (bien)")
        }
        elseif ($null -eq $info.LastRunTime -or $info.LastRunTime.Year -lt 2000) {
            Write-Host "        ultima vez: nunca se ha ejecutado"
            $avisos += ("La tarea " + $t + " existe pero nunca ha corrido.")
        }
        else {
            # 3221225786 = 0xC000013A: Windows cerro el programa porque se
            # cerro su ventana, se oprimio Ctrl+C o se cerro la sesion. Paso
            # con el backup de las 9:00 a. m. del 10-12-2026, y el numero
            # solo no le dice nada a nadie.
            $porQue = ""
            if ($r -eq 3221225786) { $porQue = ": se cerro su ventana, se oprimio Ctrl+C o se cerro la sesion antes de que terminara" }
            Write-Host ("        ultima vez: " + $info.LastRunTime + " - TERMINO CON ERROR (codigo " + $r + $porQue + ")")
            $avisos += ("La tarea " + $t + " fallo la ultima vez (codigo " + $r + $porQue + ").")
        }
    }
}

# --- El codigo que esta corriendo ------------------------------------
#
# La pregunta que estuvo horas sin respuesta el 21-08-2026: "estoy
# corriendo el codigo de hoy?". Todo se veia bien y el PC llevaba horas
# con una version vieja, porque el autodespliegue fallaba en silencio.
#
# No se pide nada por internet: se compara con lo ULTIMO que el
# autodespliegue alcanzo a consultar. Si eso ya esta viejo, la fecha de
# la ultima consulta lo delata igual.
Write-Host ""
Write-Host " EL CODIGO QUE ESTA CORRIENDO"
Push-Location $Repo
$aqui = (git rev-parse --short HEAD 2>$null)
$alla = (git rev-parse --short origin/motor-glosas 2>$null)
Pop-Location
if (-not $aqui) {
    Write-Host "   [OJO] no se pudo leer la version: git no responde en esta carpeta"
    $avisos += "No se pudo saber que version esta corriendo. Sin git, el autodespliegue tampoco puede bajar codigo nuevo."
}
elseif (-not $alla -or $aqui -eq $alla) {
    Write-Host ("   [OK] version " + $aqui + " - al dia con lo ultimo que se consulto")
}
else {
    Write-Host ("   [OJO] aqui hay " + $aqui + " y lo publicado es " + $alla + ": falta aplicar codigo nuevo")
    $avisos += "El PC tiene codigo viejo: hay una version mas nueva ya consultada y sin aplicar."
}

# --- Y lo que de verdad importa: que codigo cargo el motor que ATIENDE ---
#
# 16-09-2026. Todo lo de arriba mira LA CARPETA. El motor del 8080 lee el
# codigo UNA VEZ, cuando arranca, y se queda con el: el autodespliegue puede
# bajar diez versiones nuevas y ese proceso sigue contestando con la que cargo.
#
# Ese dia el diagnostico decia "version 179c73b7 - al dia" y el motor llevaba
# dos horas sirviendo codigo anterior al ultimo commit (proceso de las 12:16,
# commit de las 14:12). Es la causa de que salieran dictamenes con defectos ya
# corregidos, y de haber perdido una tarde buscando el problema en el codigo
# cuando el codigo estaba bien.
if ($aqui) {
    Push-Location $Repo
    $fechaCommit = (git log -1 --format=%cI 2>$null)
    Pop-Location
    $pidPublico = $null
    try {
        $pidPublico = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction Stop |
            Select-Object -ExpandProperty OwningProcess -Unique | Select-Object -First 1
    } catch { $pidPublico = $null }
    if ($pidPublico -and $fechaCommit) {
        $arranque = $null
        try { $arranque = (Get-Process -Id $pidPublico -ErrorAction Stop).StartTime } catch { $arranque = $null }
        if ($arranque) {
            $commit = [datetime]::Parse($fechaCommit)
            if ($arranque -lt $commit) {
                $horas = [math]::Round(($commit - $arranque).TotalHours, 1)
                Write-Host ("   [OJO] el motor que atiende la pagina arranco " + $arranque.ToString("dd/MM HH:mm") + " y el ultimo codigo es de " + $commit.ToString("dd/MM HH:mm"))
                Write-Host ("         esta contestando con codigo de " + $horas + " horas antes: los arreglos nuevos NO estan puestos")
                # Casi siempre la causa no es una falla: el autodespliegue
                # aplaza el reinicio mientras haya gente trabajando (hasta una
                # hora). Es correcto, pero hasta hoy no se veia por ningun lado.
                $espera = Join-Path $Repo "data\deploy_aplazado.txt"
                if (Test-Path $espera) {
                    $desde = (Get-Content $espera -TotalCount 1).Trim()
                    Write-Host ("         motivo: el autodespliegue lo aplazo porque habia gente trabajando (desde " + $desde + ")")
                    $avisos += "El motor de la pagina esta sirviendo CODIGO VIEJO. No es una falla: el autodespliegue aplaza el reinicio mientras haya gente trabajando. Para aplicarlo YA, en una ventana de comandos: tools\autodeploy_motor_local.cmd YA  (avisele antes a las gestoras: la pagina parpadea unos segundos)."
                }
                else {
                    $avisos += "El motor de la pagina esta sirviendo CODIGO VIEJO: arranco antes del ultimo commit. Para aplicarlo, en una ventana de comandos: tools\autodeploy_motor_local.cmd YA  (la pagina parpadea unos segundos; avisele antes a las gestoras)."
                }
            }
            else {
                Write-Host ("   [OK] el motor que atiende la pagina arranco " + $arranque.ToString("dd/MM HH:mm") + ": ya tiene el codigo de " + $commit.ToString("dd/MM HH:mm"))
            }
        }
    }
}

# Lo ultimo que dijo el autodespliegue de si mismo. Sus lineas empiezan
# con [fecha hora]; el resto del archivo puede traer otras cosas.
$adlog = Join-Path $Repo "data\autodeploy.log"
if (Test-Path $adlog) {
    $ultima = Select-String -Path $adlog -Pattern '^\[' | Select-Object -Last 1
    if ($ultima) {
        Write-Host ("   ultimo aviso del autodespliegue: " + $ultima.Line.Trim())
        if ($ultima.Line -match 'NO SE ENCUENTRA GIT') {
            $avisos += "El autodespliegue NO encuentra git: el PC nunca va a recibir codigo nuevo. Instale Git o agreguelo al PATH del sistema."
        }
        elseif ($ultima.Line -match 'NO SE PUDO CONSULTAR GITHUB') {
            $avisos += "El autodespliegue no logra consultar GitHub: revise la conexion o el proxy del hospital."
        }
    }
    else {
        Write-Host "   [OJO] el autodespliegue no ha dejado ni un aviso propio"
        $avisos += "El autodespliegue no ha escrito nada suyo en su registro: puede que no este corriendo."
    }
}

# El candado trabado: la falla que no se veia (24-08-2026). Si una pasada
# se cuelga y no suelta el candado, TODAS las siguientes se saltan y el PC
# se queda con la version vieja mientras el registro solo repite "otra
# pasada sigue trabajando". Una pasada normal no dura ni dos minutos.
$candado = Join-Path $Repo "data\autodeploy.lock"
if (Test-Path $candado) {
    $edad = [int]((Get-Date) - (Get-Item $candado).LastWriteTime).TotalMinutes
    if ($edad -ge 10) {
        Write-Host ("   [OJO] el autodespliegue lleva " + $edad + " min con el candado puesto: esta trabado")
        $avisos += "El autodespliegue esta trabado (candado de $edad min): el PC no recibe codigo nuevo. Corra tools\ACTUALIZAR_PAGINA.cmd."
    }
}

# --- Resumen ---------------------------------------------------------
Write-Host ""
Write-Host " AVISOS"
if ($avisos.Count -eq 0) {
    Write-Host "   Ninguno. Todo lo que tiene que estar prendido, esta prendido."
}
else {
    foreach ($a in $avisos) { Write-Host ("   - " + $a) }
}
Write-Host ""
