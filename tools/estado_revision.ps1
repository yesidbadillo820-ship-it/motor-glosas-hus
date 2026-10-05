<#
  ESTADO DE LA REVISION AUTOMATICA de un commit — 27-08-2026.

  Le pregunta a GitHub como quedo la revision automatica (el "CI") del
  codigo que el autodespliegue esta a punto de bajarle al PC de cartera.

  Escribe UNA sola palabra por pantalla, y nada mas:

    VERDE      la revision termino y paso.  -> se puede aplicar
    ROJO       la revision termino y fallo. -> NO aplicar
    CORRIENDO  todavia esta revisando.      -> esperar
    NOSESABE   no se pudo preguntar.        -> decide quien llama
    NOCORRIO   GitHub dio "fallo" sin haber -> se aplica, y queda
               corrido nada (sin minutos).     anotado por que

  POR QUE "NOSESABE" Y NO "ROJO" CUANDO FALLA LA CONSULTA:
  no saber no es lo mismo que saber que esta mal. Si esto devolviera
  ROJO cada vez que se cae internet, el hospital se quedaria sin
  desplegar por una consulta fallida — peor que el problema que
  resuelve. Quien llama decide, y lo deja anotado en su registro.

  LA LLAVE, si el repositorio es privado: se busca primero en la
  variable GITHUB_TOKEN y despues en data\github_token.txt (ese
  archivo NO va al repositorio). Si el repositorio es publico, no
  hace falta ninguna.

  Para probarlo a mano:
     powershell -ExecutionPolicy Bypass -File tools\estado_revision.ps1 `
        -Sha (git rev-parse origin/motor-glosas) -Repo C:\motor-glosas\repo
#>

param(
  [Parameter(Mandatory=$true)][string]$Sha,
  [string]$Repo = "",
  [string]$Proyecto = "yesidbadillo820-ship-it/motor-glosas-hus",
  [int]$Segundos = 20
)

$ErrorActionPreference = "Stop"

function Responder([string]$palabra) {
  Write-Output $palabra
  exit 0
}

# ── La llave, si hace falta ────────────────────────────────────────
$llave = $env:GITHUB_TOKEN
if ([string]::IsNullOrWhiteSpace($llave) -and $Repo) {
  $archivo = Join-Path $Repo "data\github_token.txt"
  if (Test-Path $archivo) {
    try { $llave = (Get-Content $archivo -Raw).Trim() } catch { $llave = "" }
  }
}

$cabeceras = @{
  "Accept"               = "application/vnd.github+json"
  "User-Agent"           = "motor-glosas-autodeploy"
  "X-GitHub-Api-Version" = "2022-11-28"
}
if (-not [string]::IsNullOrWhiteSpace($llave)) {
  $cabeceras["Authorization"] = "Bearer $llave"
}

# TLS 1.2: los Windows viejos no lo traen puesto y GitHub ya no acepta menos.
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }

# ── Un commit de solo documentos hereda la revision de su base (05-10-2026) ──
#
#  Desde el 05-10 GitHub NO corre las pruebas cuando un cambio solo toca
#  documentos (`paths-ignore` en .github/workflows/ci.yml): cada corrida
#  cuesta unos 24 minutos, y se pagaba dos veces por una nota de bitacora.
#  Ese commit no tiene NINGUNA revision, y sin esto se contestaria CORRIENDO
#  para siempre: el PC lo esperaria eternamente, y con el todo el codigo que
#  hubiera entrado justo antes.
#
#  Un commit de solo documentos no cambia el codigo: su veredicto es el del
#  ultimo commit de codigo que tiene debajo. Se baja por el primer padre (en
#  motor-glosas, la rama tal como estaba antes de la fusion) hasta dar con un
#  commit que si tenga revisiones. Si ese esta en ROJO, no se aplica, igual
#  que antes. Un commit de codigo sin revisiones sigue siendo CORRIENDO.
#
#  $SoloDocs son los MISMOS patrones de `paths-ignore` (`**.md` y `docs/**`;
#  `*` de -clike cruza carpetas como `**`). Si no coincidieran, GitHub se
#  saltaria algo que aqui no se reconoce, y el PC se quedaria esperando: una
#  prueba lo exige (tests/test_tools/test_github_no_corre_por_documentos.py).
#  Lo pidio Yesid el 05-10-2026.
$SoloDocs = @('*.md', 'docs/*')

function ConsultarGit([string[]]$argumentos) {
  # Con "Stop", PowerShell 5.1 convierte en error lo que git escribe por
  # stderr: aqui un git que falla es un "no se sabe", no una caida.
  $antes = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    $salida = @(& git -C $Repo -c core.quotepath=false @argumentos 2>$null)
    if ($LASTEXITCODE -ne 0) { return $null }
    return ,$salida
  } catch {
    return $null
  } finally {
    $ErrorActionPreference = $antes
  }
}

function SoloDocumentos([string]$commit) {
  if (-not $Repo) { return $false }
  $archivos = ConsultarGit @("diff", "--name-only", "$commit^1", $commit)
  if ($null -eq $archivos -or $archivos.Count -eq 0) { return $false }
  foreach ($a in $archivos) {
    $esDocumento = $false
    foreach ($p in $SoloDocs) { if ("$a" -clike $p) { $esDocumento = $true } }
    if (-not $esDocumento) { return $false }
  }
  return $true
}

# ── La consulta ────────────────────────────────────────────────────
$revisar = $Sha
for ($paso = 0; $paso -lt 30; $paso++) {
  $url = "https://api.github.com/repos/$Proyecto/commits/$revisar/check-runs?per_page=50"
  try {
    $r = Invoke-RestMethod -Uri $url -Headers $cabeceras -TimeoutSec $Segundos -Method Get
  } catch {
    Responder "NOSESABE"
  }

  if ($null -eq $r -or $null -eq $r.check_runs) { Responder "NOSESABE" }

  $revisiones = @($r.check_runs)
  if ($revisiones.Count -gt 0) { break }
  if (-not (SoloDocumentos $revisar)) { break }
  $padre = ConsultarGit @("rev-parse", "$revisar^1")
  if ($null -eq $padre -or $padre.Count -eq 0) { break }
  $revisar = "$($padre[0])".Trim()
}

# Ninguna revision registrada todavia: para GitHub el commit acaba de
# llegar. No es verde ni rojo — es que aun no empieza.
if ($revisiones.Count -eq 0) { Responder "CORRIENDO" }

# Una sola en rojo basta para no bajar el codigo.
$malas = @("failure", "timed_out", "startup_failure", "action_required")
$falladas = @($revisiones | Where-Object { $_.status -eq "completed" -and $malas -contains $_.conclusion })

# ── Un "fallo" que nadie corrio no es un rojo (24-09-2026) ─────────
#
#  Desde el 15-09-2026 la cuenta de GitHub no tiene minutos de Actions.
#  Desde entonces CADA commit sale con todas sus revisiones en "failure"
#  sin que ninguna haya corrido: GitHub las da por falladas en tres
#  segundos, sin prestarles una maquina. Contestar ROJO a eso dejaba al
#  hospital sin recibir NINGUN arreglo, mientras el control de verdad ya
#  se hace antes, en local (tools\VERIFICAR.cmd).
#
#  La diferencia se lee en un DATO de GitHub, no en una suposicion. Una
#  revision que de verdad corrio tuvo una maquina (runner_id distinto de
#  0) y pasos ejecutados. Comparado el 24-09 contra el API de GitHub:
#    corrio y paso   (15-09, PR #741): runner_id 1000007746, con pasos
#    nadie la corrio (24-09, PR #809): runner_id 0, sin maquina, sin pasos
#
#  Solo se perdona la que se PUEDE PROBAR que nadie corrio. Una que corrio
#  y fallo sigue siendo ROJO. Y si no se logra averiguar -la consulta de
#  los trabajos falla, o la revision no es de GitHub Actions- tambien es
#  ROJO: aqui ya se sabe que dice "failure", y eso no se perdona a ciegas.
#
#  Lo decidio Yesid el 24-09-2026: mientras no haya minutos, que el
#  autodespliegue no crea en ese rojo.
$trabajos = @{}
$corridas = @($falladas | ForEach-Object {
  if ("$($_.details_url)" -match '/actions/runs/(\d+)') { $Matches[1] }
} | Select-Object -Unique)
foreach ($idCorrida in $corridas) {
  try {
    $t = Invoke-RestMethod -Uri "https://api.github.com/repos/$Proyecto/actions/runs/$idCorrida/jobs?filter=latest&per_page=100" -Headers $cabeceras -TimeoutSec $Segundos -Method Get
    foreach ($j in @($t.jobs)) { $trabajos["$($j.id)"] = $j }
  } catch { }
}

function NadieLaCorrio($revision) {
  $j = $trabajos["$($revision.id)"]
  if ($null -eq $j) { return $false }
  $pasos = @($j.steps | Where-Object { $null -ne $_ })
  return ([int64]$j.runner_id -eq 0) -and [string]::IsNullOrWhiteSpace("$($j.runner_name)") -and ($pasos.Count -eq 0)
}

$sinCorrer = 0
foreach ($c in $falladas) {
  if (NadieLaCorrio $c) { $sinCorrer++ } else { Responder "ROJO" }
}

# Si alguna sigue trabajando, todavia no se sabe como termina.
foreach ($c in $revisiones) {
  if ($c.status -ne "completed") { Responder "CORRIENDO" }
}

# Todas terminaron, ninguna fallo de verdad, pero alguna "fallo" sin que
# nadie la corriera: no hubo veredicto completo. Se dice con su propia
# palabra para que el registro del autodespliegue diga POR QUE se aplico.
if ($sinCorrer -gt 0) { Responder "NOCORRIO" }

# Todas terminaron y ninguna fallo. "cancelled" y "skipped" no son
# fallas: son revisiones que no llegaron a dar veredicto — y fue
# justamente una CANCELADA la que dejo pasar el defecto del ADRES el
# 26 de agosto, asi que tampoco cuentan como verde.
$buenas = @("success", "neutral")
$hayVeredicto = $false
foreach ($c in $revisiones) {
  if ($buenas -contains $c.conclusion) { $hayVeredicto = $true }
}
if (-not $hayVeredicto) { Responder "NOSESABE" }

Responder "VERDE"
