# Prepara el lote de notas credito del ACTA 869 (Dispensario/SIMED)
#
# Que hace, en orden:
#   A) Ubica el ZIP "NC ACTA N 869..." (Downloads) y lo descomprime.
#   B) Arma las carpetas del lote: NOTAS\<NE>\NC_<NE>_HUS<n>.pdf
#      OJO: la NE es la del CONTENIDO del CRRP (verificada una a una),
#      NO la del nombre del archivo (el nombre trae el consecutivo
#      contable NCxxxxxx, que es otro numero).
#   C) Busca cada NE en el share de facturacion electronica y copia
#      XML_<NE>_HUS<n>.xml (ad*.xml) y CUV_<NE>_HUS<n>.json (el
#      ResultadosDoker_*.json MAS RECIENTE).
#   D) Lee cada CUV y dice si la nota esta LISTA PARA CARGAR o BLOQUEADA
#      (rechazo MinSalud / validador caido / sin archivo).
#   Genera: lista_acta869.csv (para el robot de cargue) y
#           verificacion_cuv_acta869.csv (reporte de este chequeo).
#
# NO carga nada al SIMED: eso se decide viendo el reporte (piloto primero).
#
# Uso:
#   cd C:\motor-glosas\repo
#   powershell -ExecutionPolicy Bypass -File tools\lotes\preparar_acta869.ps1
#   (opcional: -Zip "C:\ruta\al\archivo.zip" si no esta en Downloads)

param(
  [string]$Zip = ""
)

$ErrorActionPreference = "Stop"

$baseLote  = "D:\USUARIO CARTERA\Documents\NOTAS ANTIGUAS\LOTE_ACTA869_2026-09"
$destNotas = Join-Path $baseLote "NOTAS"
$share     = "\\172.16.32.83\factura_electronica_net22"

# Las 7 notas del acta 869. NE = Nota Electronica LEIDA DEL CONTENIDO del CRRP.
# NC_archivo = consecutivo del nombre del PDF (solo para localizarlo).
# ValorNC = valor aceptado en conciliacion segun la grilla del SIMED (referencia).
$notas = @(
  [PSCustomObject]@{ NE="310538"; HUS="471130"; NC_archivo="252372"; ValorNC="5.952.142" }
  [PSCustomObject]@{ NE="332799"; HUS="436861"; NC_archivo="273940"; ValorNC="2.098.910" }
  [PSCustomObject]@{ NE="332803"; HUS="442517"; NC_archivo="273943"; ValorNC="1.740.260" }
  [PSCustomObject]@{ NE="332841"; HUS="441161"; NC_archivo="273962"; ValorNC="2.400" }
  [PSCustomObject]@{ NE="335508"; HUS="420099"; NC_archivo="275368"; ValorNC="79.407" }
  [PSCustomObject]@{ NE="335511"; HUS="443566"; NC_archivo="275369"; ValorNC="751.162" }
  [PSCustomObject]@{ NE="335512"; HUS="486894"; NC_archivo="275370"; ValorNC="391.180" }
)

Write-Host ""
Write-Host "=== PREPARAR LOTE ACTA 869 - 7 NOTAS CREDITO (DISPENSARIO) ===" -ForegroundColor Cyan
Write-Host "Lote: $baseLote"
Write-Host ""

# ---------- A) Ubicar y descomprimir el ZIP ----------
if (-not $Zip) {
  $candidatos = @()
  foreach ($dir in @("$env:USERPROFILE\Downloads", "D:\USUARIO CARTERA\Downloads")) {
    if (Test-Path $dir) {
      $candidatos += Get-ChildItem $dir -Filter "*869*.zip" -File -ErrorAction SilentlyContinue
    }
  }
  $candidatos = @($candidatos | Sort-Object LastWriteTime -Descending)
  if ($candidatos.Count -eq 0) {
    Write-Error "No encontre el ZIP del acta 869 en Downloads. Corre de nuevo con: -Zip 'C:\ruta\al\archivo.zip'"
    exit 1
  }
  $Zip = $candidatos[0].FullName
}
Write-Host "ZIP: $Zip"

$tmpZip = Join-Path $baseLote "_zip_acta869"
New-Item -Force -ItemType Directory $tmpZip | Out-Null
Expand-Archive -Path $Zip -DestinationPath $tmpZip -Force
$pdfs = @(Get-ChildItem $tmpZip -Recurse -Filter "*.pdf" -File)
Write-Host ("PDFs en el ZIP: {0}" -f $pdfs.Count)
Write-Host ""

# ---------- B) Carpetas del lote con el PDF renombrado ----------
New-Item -Force -ItemType Directory $destNotas | Out-Null
foreach ($n in $notas) {
  $carpeta = Join-Path $destNotas $n.NE
  New-Item -Force -ItemType Directory $carpeta | Out-Null
  $pdf = $pdfs | Where-Object { $_.Name -like ("*FRA" + $n.HUS + "*") } | Select-Object -First 1
  if ($pdf) {
    Copy-Item $pdf.FullName (Join-Path $carpeta ("NC_" + $n.NE + "_HUS" + $n.HUS + ".pdf")) -Force
    Write-Host ("[HUS{0}] NE {1}: PDF del CRRP copiado ({2})" -f $n.HUS, $n.NE, $pdf.Name) -ForegroundColor Green
  } else {
    Write-Host ("[HUS{0}] NE {1}: NO aparecio el PDF en el ZIP" -f $n.HUS, $n.NE) -ForegroundColor Yellow
  }
}
Write-Host ""

# ---------- C) XML y CUV desde el share ----------
Write-Host "Buscando cada NE en el share (puede tardar un poco)..." -ForegroundColor Cyan
$periodos = @()
try {
  $periodos = @(Get-ChildItem $share -Directory -ErrorAction Stop |
    Where-Object { $_.Name -match '^\d{6}$' } | Sort-Object Name -Descending)
} catch {
  Write-Warning "No pude listar el share $share - se omite la copia de XML/CUV. Verifica la red y corre de nuevo."
}

foreach ($n in $notas) {
  $carpeta = Join-Path $destNotas $n.NE
  $hallada = $null
  foreach ($p in $periodos) {
    $ruta = "$share\$($p.Name)\FACTURAS_NOTA\$($n.NE)"
    if (Test-Path $ruta) { $hallada = $ruta; break }
  }
  if (-not $hallada) {
    Write-Host ("[HUS{0}] NE {1}: no aparece en ningun periodo del share" -f $n.HUS, $n.NE) -ForegroundColor Yellow
    continue
  }
  $xml = Get-ChildItem $hallada -Filter "ad*.xml" -File -ErrorAction SilentlyContinue | Select-Object -First 1
  $json = @(Get-ChildItem (Join-Path $hallada "RIPS") -Filter "ResultadosDoker_*.json" -File -ErrorAction SilentlyContinue) +
          @(Get-ChildItem $hallada -Filter "ResultadosDoker_*.json" -File -ErrorAction SilentlyContinue)
  $json = @($json | Sort-Object Name -Descending) | Select-Object -First 1
  if ($xml)  { Copy-Item $xml.FullName  (Join-Path $carpeta ("XML_" + $n.NE + "_HUS" + $n.HUS + ".xml"))  -Force }
  if ($json) { Copy-Item $json.FullName (Join-Path $carpeta ("CUV_" + $n.NE + "_HUS" + $n.HUS + ".json")) -Force }
  Write-Host ("[HUS{0}] NE {1}: share={2}  XML={3}  CUV={4}" -f $n.HUS, $n.NE, ($hallada -split '\\')[-3], [bool]$xml, [bool]$json) -ForegroundColor Gray
}
Write-Host ""

# ---------- D) Verificacion del CUV ----------
$resultados = @()
foreach ($n in $notas) {
  $carpeta = Join-Path $destNotas $n.NE
  $pdfOk = Test-Path (Join-Path $carpeta ("NC_" + $n.NE + "_HUS" + $n.HUS + ".pdf"))
  $xmlOk = Test-Path (Join-Path $carpeta ("XML_" + $n.NE + "_HUS" + $n.HUS + ".xml"))
  $cuvPath = Join-Path $carpeta ("CUV_" + $n.NE + "_HUS" + $n.HUS + ".json")
  $estado = "SIN_CUV"; $codigo = ""; $obs = ""
  if (Test-Path $cuvPath) {
    $raw = Get-Content $cuvPath -Raw -Encoding UTF8
    if ($raw -match "Se ha generado un error en el consumo" -or $raw -match "dockerrips\.hus\.gov\.co" -or
        $raw -match "No connection could be made" -or $raw -match "A connection attempt failed") {
      $estado = "CUV_INVALIDO_VALIDADOR_CAIDO"; $codigo = "DOCKERRIPS"
    } else {
      try {
        $j = $raw | ConvertFrom-Json
        if ($j.ResultState) { $estado = "CUV_OK" }
        else {
          $estado = "CUV_RECHAZADO"
          $rz = @($j.ResultadosValidacion | Where-Object { $_.Clase -and $_.Clase.ToUpper() -eq "RECHAZADO" })
          if ($rz.Count -gt 0) {
            $codigo = [string]$rz[0].Codigo
            $obs = ([string]$rz[0].Observaciones).Trim()
            if ($obs.Length -gt 160) { $obs = $obs.Substring(0,160) + "..." }
          }
        }
      } catch { $estado = "CUV_JSON_ILEGIBLE" }
    }
  }
  $lista = ($pdfOk -and $xmlOk -and $estado -eq "CUV_OK")
  $veredicto = if ($lista) { "LISTA_PARA_CARGAR" }
               elseif (-not $pdfOk -or -not $xmlOk) { "INCOMPLETA" }
               else { "BLOQUEADA" }
  $color = switch ($veredicto) { "LISTA_PARA_CARGAR" {"Green"} "BLOQUEADA" {"Red"} default {"Yellow"} }
  Write-Host ("[HUS{0}] NE {1}  {2}  {3} {4}" -f $n.HUS, $n.NE, $veredicto, $estado, $codigo) -ForegroundColor $color
  if ($obs) { Write-Host ("    {0}" -f $obs) -ForegroundColor DarkRed }
  $resultados += [PSCustomObject]@{
    Factura = "HUS" + $n.HUS; NE = $n.NE; NC_consecutivo_archivo = $n.NC_archivo
    Valor_NC = $n.ValorNC; PDF = $pdfOk; XML = $xmlOk
    Estado_CUV = $estado; Codigo = $codigo; Observacion = $obs; Veredicto = $veredicto
  }
}

# ---------- Salidas ----------
# La lista del robot lleva SOLO las notas con CUV aprobado: cargar una nota
# con CUV rechazado al SIMED la deja mal radicada (regla del repo).
$listas = @($resultados | Where-Object { $_.Veredicto -eq "LISTA_PARA_CARGAR" })
$listaCsv = Join-Path $baseLote "lista_acta869.csv"
if ($listas.Count -gt 0) {
  $listas | ForEach-Object { [PSCustomObject]@{ "NOTA CREDITO" = $_.NE; "FACTURA HUS" = $_.Factura } } |
    Export-Csv $listaCsv -NoTypeInformation -Encoding UTF8
} elseif (Test-Path $listaCsv) {
  # No dejar una lista vieja que incluya notas hoy bloqueadas.
  Remove-Item $listaCsv -Force
}
$repCsv = Join-Path $baseLote "verificacion_cuv_acta869.csv"
$resultados | Export-Csv $repCsv -NoTypeInformation -Encoding UTF8

Write-Host ""
if ($listas.Count -gt 0) {
  Write-Host "Lista para el robot : $listaCsv  (SOLO las $($listas.Count) aprobadas)" -ForegroundColor Cyan
}
Write-Host "Reporte del chequeo : $repCsv" -ForegroundColor Cyan
Write-Host ""
Write-Host ("VEREDICTO: {0} de {1} notas LISTAS PARA CARGAR." -f $listas.Count, $notas.Count) -ForegroundColor Cyan
if ($listas.Count -gt 0) {
  Write-Host ""
  Write-Host "Siguiente paso (PILOTO con 1 nota, browser visible):" -ForegroundColor Cyan
  Write-Host ("  py tools\cargar_soportes_simed.py --destino `"$destNotas`" --solo " + $listas[0].NE + " --con-cabeza --reporte `"$baseLote\rep_piloto.csv`"")
  Write-Host "Si el piloto sale OK, el masivo:" -ForegroundColor Cyan
  Write-Host ("  py tools\cargar_soportes_simed.py --destino `"$destNotas`" --lista `"$listaCsv`" --reporte `"$baseLote\rep_acta869.csv`"")
}
if (@($resultados | Where-Object { $_.Veredicto -ne "LISTA_PARA_CARGAR" }).Count -gt 0) {
  Write-Host ""
  Write-Host "Las que NO quedaron listas: pegar la salida de este script en el chat para decidir." -ForegroundColor Yellow
}
