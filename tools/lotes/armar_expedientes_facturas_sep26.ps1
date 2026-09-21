# Arma el EXPEDIENTE de cada factura radicada: trae del share TODO lo que
# exista de la factura (XML, PDFs, JSON del RIPS enviado, CUV del MinSalud,
# subcarpeta RIPS completa) a una subcarpeta por factura, para preparar las
# notas credito de esas facturas.
#
# Estructura fuente (share de facturacion electronica):
#   \\172.16.32.83\factura_electronica_net22\<AAAAMM>\FACTURAS_SALUD\<HUS...>\ (y su RIPS\)
#
# Destino:
#   D:\USUARIO CARTERA\Documents\NOTAS ANTIGUAS\EXPEDIENTES_PARA_NOTAS_2026-09\
#     HUS0000553003\   <- copia completa de la carpeta del share
#     ...
#     _RESUMEN.csv     <- que se encontro por factura + estado del CUV
#
# De paso VERIFICA por factura: que este el JSON del RIPS enviado
# (Rips_*.json / HUS*.json) y lee el CUV (ResultadosDoker_*.json mas
# reciente): aprobado, rechazado (con codigo) o error del validador.
#
# Uso:
#   cd C:\motor-glosas\repo
#   powershell -ExecutionPolicy Bypass -File tools\lotes\armar_expedientes_facturas_sep26.ps1

$ErrorActionPreference = "Stop"

$share   = "\\172.16.32.83\factura_electronica_net22"
$destino = "D:\USUARIO CARTERA\Documents\NOTAS ANTIGUAS\EXPEDIENTES_PARA_NOTAS_2026-09"

# Las 8 facturas del Excel FACTURAS_RADICADAS.xlsx (radicadas el 10 y 11-09-2026).
$facturas = @(
  [PSCustomObject]@{ Factura="HUS0000553003"; FechaRad="2026-09-11"; Valor="908900" }
  [PSCustomObject]@{ Factura="HUS0000553016"; FechaRad="2026-09-11"; Valor="256200" }
  [PSCustomObject]@{ Factura="HUS0000553306"; FechaRad="2026-09-11"; Valor="1156000" }
  [PSCustomObject]@{ Factura="HUS0000553762"; FechaRad="2026-09-11"; Valor="2311820" }
  [PSCustomObject]@{ Factura="HUS0000554159"; FechaRad="2026-09-11"; Valor="6998550" }
  [PSCustomObject]@{ Factura="HUS0000554912"; FechaRad="2026-09-10"; Valor="2571100" }
  [PSCustomObject]@{ Factura="HUS0000559329"; FechaRad="2026-09-10"; Valor="880800" }
  [PSCustomObject]@{ Factura="HUS0000559335"; FechaRad="2026-09-11"; Valor="34942962" }
)

# Periodos a probar, en orden: el del mes de radicacion y los vecinos.
$periodos = @("202609", "202608", "202610", "202607")

function Nombres-Candidatos($facturaFull) {
  # HUS0000553003 -> tambien HUS553003 (corto, sin ceros)
  $num = ($facturaFull -replace '^HUS0*', '')
  @($facturaFull, "HUS$num") | Select-Object -Unique
}

function Analizar-Cuv($carpetaDestino) {
  # Busca el ResultadosDoker mas reciente ya copiado y lo clasifica.
  $r = [ordered]@{ TieneRips=$false; TieneCuv=$false; Estado="SIN_CUV"; Codigo=""; Obs="" }
  $rips = @(Get-ChildItem $carpetaDestino -Recurse -File -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '^(Rips_|HUS).*\.json$' -and $_.Name -notmatch '^ResultadosDoker' })
  $r.TieneRips = ($rips.Count -gt 0)
  $cuvs = @(Get-ChildItem $carpetaDestino -Recurse -Filter "ResultadosDoker_*.json" -File -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending)
  if ($cuvs.Count -eq 0) { return [PSCustomObject]$r }
  $r.TieneCuv = $true
  $raw = Get-Content $cuvs[0].FullName -Raw -Encoding UTF8
  if ($raw -match "Se ha generado un error en el consumo" -or $raw -match "dockerrips\.hus\.gov\.co" -or
      $raw -match "No connection could be made" -or $raw -match "A connection attempt failed") {
    $r.Estado = "CUV_INVALIDO_VALIDADOR_CAIDO"; $r.Codigo = "DOCKERRIPS"
    return [PSCustomObject]$r
  }
  try {
    $j = $raw | ConvertFrom-Json
    if ($j.ResultState) { $r.Estado = "CUV_OK" }
    else {
      $r.Estado = "CUV_RECHAZADO"
      $rz = @($j.ResultadosValidacion | Where-Object { $_.Clase -and $_.Clase.ToUpper() -eq "RECHAZADO" })
      if ($rz.Count -gt 0) {
        $r.Codigo = [string]$rz[0].Codigo
        $obs = ([string]$rz[0].Observaciones).Trim()
        if ($obs.Length -gt 160) { $obs = $obs.Substring(0,160) + "..." }
        $r.Obs = $obs
      }
    }
  } catch { $r.Estado = "CUV_JSON_ILEGIBLE" }
  return [PSCustomObject]$r
}

Write-Host ""
Write-Host "=== EXPEDIENTES PARA NOTAS - 8 FACTURAS RADICADAS SEP-2026 ===" -ForegroundColor Cyan
Write-Host "Destino: $destino"
Write-Host ""

New-Item -Force -ItemType Directory $destino | Out-Null
$resumen = @()

foreach ($f in $facturas) {
  $carpetaShare = $null
  foreach ($p in $periodos) {
    foreach ($nombre in (Nombres-Candidatos $f.Factura)) {
      $ruta = "$share\$p\FACTURAS_SALUD\$nombre"
      if (Test-Path $ruta) { $carpetaShare = $ruta; break }
    }
    if ($carpetaShare) { break }
  }

  $carpetaDest = Join-Path $destino $f.Factura
  if (-not $carpetaShare) {
    Write-Host ("[{0}] NO ENCONTRADA en FACTURAS_SALUD de {1}" -f $f.Factura, ($periodos -join ", ")) -ForegroundColor Yellow
    $resumen += [PSCustomObject]@{
      Factura=$f.Factura; FechaRadicacion=$f.FechaRad; ValorRadicado=$f.Valor
      RutaShare="NO ENCONTRADA"; Archivos=0; TieneRipsJson=$false; TieneCuv=$false
      EstadoCUV=""; Codigo=""; Observacion=""
    }
    continue
  }

  New-Item -Force -ItemType Directory $carpetaDest | Out-Null
  # TODO el contenido de la carpeta del share, con sus subcarpetas (RIPS\ incluida).
  Copy-Item -Path (Join-Path $carpetaShare "*") -Destination $carpetaDest -Recurse -Force
  $nArchivos = @(Get-ChildItem $carpetaDest -Recurse -File).Count
  $a = Analizar-Cuv $carpetaDest

  $color = switch ($a.Estado) {
    "CUV_OK" { "Green" } "CUV_RECHAZADO" { "Red" }
    "CUV_INVALIDO_VALIDADOR_CAIDO" { "Magenta" } default { "Yellow" }
  }
  $periodoHallado = ($carpetaShare -split '\\')[-3]
  Write-Host ("[{0}] {1} archivos (periodo {2})  RIPS_json={3}  {4} {5}" -f `
    $f.Factura, $nArchivos, $periodoHallado, $a.TieneRips, $a.Estado, $a.Codigo) -ForegroundColor $color
  if ($a.Obs) { Write-Host ("    {0}" -f $a.Obs) -ForegroundColor DarkRed }

  $resumen += [PSCustomObject]@{
    Factura=$f.Factura; FechaRadicacion=$f.FechaRad; ValorRadicado=$f.Valor
    RutaShare=$carpetaShare; Archivos=$nArchivos; TieneRipsJson=$a.TieneRips; TieneCuv=$a.TieneCuv
    EstadoCUV=$a.Estado; Codigo=$a.Codigo; Observacion=$a.Obs
  }
}

$resumenCsv = Join-Path $destino "_RESUMEN.csv"
$resumen | Export-Csv $resumenCsv -NoTypeInformation -Encoding UTF8

Write-Host ""
Write-Host "Resumen: $resumenCsv" -ForegroundColor Cyan
$ok = @($resumen | Where-Object { $_.Archivos -gt 0 })
Write-Host ("Listo: {0} de {1} facturas con expediente armado en {2}" -f $ok.Count, $facturas.Count, $destino) -ForegroundColor Green
if ($ok.Count -lt $facturas.Count) {
  Write-Host "Las NO ENCONTRADAS: pegar esta salida en el chat para buscarlas de otra forma." -ForegroundColor Yellow
}
