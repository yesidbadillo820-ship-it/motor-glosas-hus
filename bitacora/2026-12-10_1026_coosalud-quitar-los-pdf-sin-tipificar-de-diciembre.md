### coosalud: quitar los PDF sin tipificar de diciembre (10-12)

**Qué pidió Yesid (10-12-2026, 10:08).** En las carpetas de soportes de
radicación de COOSALUD de diciembre, quitar los PDF que solo llevan el número de
factura (por ejemplo `HUS588008.pdf`, en
`\\prime\RADICACION_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION\COOSALUD\LILIANA\ENV-239606-\IMG\HUS588008`).
Deben quedar solo los PDF tipificados, y los demás archivos (XML, JSON…) se
dejan como están. Su frase: «quitarlos solo dejar los que vengan tipificados,
pero solo los pdf los demas archivos dejarlos como estan». Las carpetas son
`KARIN`, `LILIANA`, `SOFIA` y `FACTURAS DEVUELTAS`. Ojo: entre «DICIEMBRE» y
«2026» hay **dos espacios**.

**Qué se le entregó.** Esta sesión trabaja en la nube y no ve `\\prime`, así
que se le dieron tres comandos de PowerShell para pegar en el PC, en sesión
normal y sin administrador. Están completos al final de esta nota.

1. **REVISAR.** No cambia nada. Recorre las 4 carpetas y deja la lista en
   `D:\USUARIO CARTERA\Documents\PDF SIN TIPIFICAR COOSALUD 10-12-2026\REVISION.csv`
   (si esa carpeta de Documents no existe, usa `D:\`). También muestra un
   resumen.
2. **QUITAR.** No borra: saca el PDF de `\\prime` y lo guarda en
   `…\RESPALDO\`, con las mismas carpetas, y anota cada uno en `MOVIDOS.csv`.
   - La primera vez quita **uno solo**, como piloto, y dice qué carpeta mirar.
   - Pegado otra vez, quita los demás.
   - Se puede repetir sin riesgo.
3. **DESHACER.** Devuelve a su carpeta lo que se quitó y lo anota en
   `DEVUELTOS.csv`.

**La regla (la propuso Claude, para no decidir por Yesid lo dudoso).** Solo se
mira cada PDF; los demás archivos ni se abren.

- **Se queda:** el PDF tipificado, `<CÓDIGO>_<NIT>_<factura>`. Los códigos son
  los de `CODIGOS_SOPORTE` en `tools/radicar_facturacion.py`, más TNA, FVS,
  RIPS y FURIPS de `app/services/evidencia_radicacion.py`. Con un código que no
  está en esa lista también se queda, y se marca aparte. Se quedan además las
  constancias de radicación, reconocidas con el mismo patrón del motor
  (`evidencia_radicacion.py`, renglones 78-79).
- **Se quita:** el PDF que se llama solo `HUS<número>` (en mayúsculas o
  minúsculas, `.pdf` o `.PDF`), **y solo si en esa misma carpeta está su FEV
  tipificada** (`FEV_<NIT>_HUS<número>`, aunque tenga ceros a la izquierda).
  Antes de quitarlo se vuelve a comprobar que la FEV siga ahí.
- **Se lista para revisar y no se toca:**
  - el `HUS<número>.pdf` cuya carpeta no tiene su FEV;
  - los nombres que empiezan con el número pero traen algo más, como
    `HUS588011 (1).pdf`;
  - cualquier otro PDF sin tipificar.
- Quitar ese PDF **no cambia** el informe CON/SIN EVIDENCIA del motor: un PDF
  con el número de la factura en el nombre cuenta como parte del paquete, no
  como evidencia (`clase_de_archivo`, en `app/services/evidencia_radicacion.py`).

**Cómo se probó.** Antes de entregarlos, los tres comandos se corrieron con
PowerShell 7.4 sobre una copia de ensayo que imita `\\prime`, con el doble
espacio incluido. La copia tenía:

- el caso de la foto;
- un `.PDF` en mayúscula y uno en minúsculas;
- una FEV con cero a la izquierda;
- una carpeta sin FEV y otra con la FEV de otra factura;
- una copia «(1)»;
- un PDF escaneado sin tipificar, una constancia y un código desconocido;
- XML y JSON;
- una carpeta con corchetes en el nombre;
- `SOFIA` sin crear, para ver el aviso «NO SE ABRE».

Resultado: se quitaron exactamente los 7 PDF que debían salir, y el piloto
quitó uno solo. Ningún otro archivo cambió, y el respaldo es idéntico al
original byte a byte. Repetir el paso 2 no movió nada más. Deshacer dejó todo
igual que al principio, y repetirlo tampoco cambió nada. **No se ha corrido
contra `\\prime`**: eso lo hace Yesid (Mandamiento 12).

**Dos detalles técnicos que se cuidaron.**

- `\\prime` no tiene papelera, y por eso el paso 2 no borra: copia, compara el
  tamaño y solo entonces borra el original.
- Si el servidor no deja borrar, se quita la copia y el PDF queda donde estaba,
  marcado «NO SE QUITO». No se usa `File.Move`, porque entre discos distintos
  Windows puede dar por movido un archivo que no pudo borrar.

**Lo que no cuadra (Mandamiento 8).** En la captura de Yesid, `Z:` es
`radicacion_2026` y `Y:` es `facturación`. En el PC de cartera (G-10), `Y:` es
`radicacion_2026`. Por eso los comandos usan la ruta `\\prime` completa y
ninguna letra.

#### PENDIENTE

- Yesid corre el **PASO 1** y manda el resumen: cuántos se quitan y cuáles
  quedan para revisar.
- Después corre el **PASO 2** dos veces: primero el piloto, mira la carpeta, y
  luego el resto.
- Los que salgan para revisar los decide él; el comando no los toca.
- Cuando confirme que todo quedó bien, puede borrar la carpeta `RESPALDO`.

#### LO QUE SIGUE

- Si el resumen trae nombres que no caen en la regla (por ejemplo, copias
  «(1)» que también quiera quitar), se ajusta y se vuelve a pasar el PASO 1.
- Se le ofreció volverlo un bot de doble clic que sirva para cualquier mes y
  entidad («¿lo implemento?»). No se hace mientras no lo pida.

#### CHANGELOG

- Sin cambios de código. Solo esta nota, en una rama sin PR (CLAUDE.md: una
  nota de bitácora viaja con el siguiente cambio de código).
- Los comandos, tal como se entregaron (Windows PowerShell 5.1, solo ASCII,
  cada uno dentro de `& { … }` para que se pegue de una vez):

**PASO 1 — REVISAR (no cambia nada)**

```powershell
& {
  # PASO 1 de 3 - REVISAR. No mueve ni borra nada: solo arma la lista.
  $raices = @(
    '\\prime\RADICACION_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION\COOSALUD\KARIN',
    '\\prime\RADICACION_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION\COOSALUD\LILIANA',
    '\\prime\RADICACION_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION\COOSALUD\SOFIA',
    '\\prime\RADICACION_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION\COOSALUD\FACTURAS DEVUELTAS'
  )
  $docs = 'D:\USUARIO CARTERA\Documents'
  if (-not (Test-Path -LiteralPath $docs)) { $docs = 'D:\' }
  if (-not (Test-Path -LiteralPath $docs)) { Write-Host 'No encuentro el disco D:.' -ForegroundColor Red; return }
  $salida = [System.IO.Path]::Combine($docs, 'PDF SIN TIPIFICAR COOSALUD 10-12-2026')
  [void][System.IO.Directory]::CreateDirectory($salida)
  $tipos = '^(FEV|FAC|FAT|FVS|RIP|RIPS|CUV|EPI|HEV|HAU|HAO|HAM|OPF|PDX|PDE|DQX|RAN|CRC|TAP|TNA|FMO|LDP|FUR|FURIPS|SER|IPO|CRA|ADM)_'
  $constancia = 'CAPTURA|PANTALLAZO|SCREENSHOT|RADICAD|RADICACION|CONSTANCIA|CARGUE|CARGADA|BANDEJA DE ENTRADA|CORREO|COMPROBANTE_|CERTIFICADO ?RADICAD|CERTIFICADO_CARGA'
  $pdfs = New-Object System.Collections.Generic.List[object]
  $noLeidas = New-Object System.Collections.Generic.List[string]
  foreach ($raiz in $raices) {
    $gestor = [System.IO.Path]::GetFileName($raiz)
    if (-not (Test-Path -LiteralPath $raiz)) { Write-Host "NO SE ABRE: $raiz" -ForegroundColor Red; $noLeidas.Add($raiz); continue }
    $base = (Get-Item -LiteralPath $raiz).FullName.TrimEnd('\', '/')
    Write-Host "Buscando en $gestor ..."
    $n = 0; $antes = $pdfs.Count; $errs = $null
    Get-ChildItem -LiteralPath $raiz -Recurse -File -ErrorAction SilentlyContinue -ErrorVariable errs | ForEach-Object {
      $n++
      if ($n % 2000 -eq 0) { Write-Host "   $gestor : $n archivos revisados..." }
      if ($_.Extension -eq '.pdf') {
        $rel = [System.IO.Path]::Combine($gestor, $_.FullName.Substring($base.Length).TrimStart('\', '/'))
        $pdfs.Add([pscustomobject]@{ Gestor = $gestor; Item = $_; Relativa = $rel })
      }
    }
    foreach ($e in @($errs)) { if ($e) { $noLeidas.Add([string]$e.TargetObject) } }
    Write-Host ('   {0} : {1} archivos, {2} PDF.' -f $gestor, $n, ($pdfs.Count - $antes))
  }
  # La FEV tipificada de cada carpeta, por numero de factura (sin ceros a la izquierda).
  $fevs = @{}
  foreach ($p in $pdfs) {
    if ($p.Item.BaseName -match '^FEV_\d+_HUS0*(\d+)') {
      $clave = $p.Item.DirectoryName + '|' + $Matches[1]
      if (-not $fevs.ContainsKey($clave)) { $fevs[$clave] = $p.Item.Name }
    }
  }
  $filas = @(foreach ($p in $pdfs) {
    $nombre = $p.Item.BaseName; $fev = ''
    if ($nombre -match $tipos) { $que = 'SE QUEDA: tipificado' }
    elseif ($nombre -match '^[A-Za-z]{2,6}_\d{6,12}_') { $que = 'SE QUEDA: tipificado con un codigo que no esta en la lista' }
    elseif ($nombre -match '^HUS0*(\d+)$') {
      $clave = $p.Item.DirectoryName + '|' + $Matches[1]
      if ($fevs.ContainsKey($clave)) { $que = 'SE QUITA'; $fev = $fevs[$clave] }
      else { $que = 'REVISAR: en su carpeta no esta la FEV tipificada' }
    }
    elseif ($nombre -match '^HUS\d+') { $que = 'REVISAR: empieza con el numero de la factura' }
    elseif ($nombre -match $constancia) { $que = 'SE QUEDA: constancia de radicacion' }
    else { $que = 'REVISAR: nombre sin tipificar' }
    [pscustomobject]@{
      Gestor = $p.Gestor; Carpeta = [System.IO.Path]::GetFileName($p.Item.DirectoryName); Archivo = $p.Item.Name
      Que_pasa = $que; FEV_que_queda = $fev; KB = [math]::Round($p.Item.Length / 1KB)
      Modificado = $p.Item.LastWriteTime.ToString('dd/MM/yyyy HH:mm'); Ruta = $p.Item.FullName; Relativa = $p.Relativa
    }
  })
  if ($noLeidas.Count) {
    [System.IO.File]::WriteAllLines([System.IO.Path]::Combine($salida, 'NO_SE_PUDIERON_LEER.txt'), $noLeidas)
    Write-Host "OJO: $($noLeidas.Count) carpetas o archivos no se pudieron leer (NO_SE_PUDIERON_LEER.txt)." -ForegroundColor Yellow
  }
  if ($filas.Count -eq 0) { Write-Host 'No se encontro ningun PDF.' -ForegroundColor Yellow; return }
  $csv = [System.IO.Path]::Combine($salida, 'REVISION.csv')
  $filas | Export-Csv -LiteralPath $csv -NoTypeInformation -Encoding UTF8 -UseCulture
  Write-Host ''
  Write-Host '===== RESUMEN (todavia no se ha movido nada) ====='
  $filas | Group-Object Que_pasa | Sort-Object Name | ForEach-Object { Write-Host ('{0,7}  {1}' -f $_.Count, $_.Name) }
  $quitar = @($filas | Where-Object Que_pasa -eq 'SE QUITA')
  Write-Host ''
  Write-Host ('Se quitarian {0} PDF ({1:N1} MB), por carpeta:' -f $quitar.Count, (($quitar | Measure-Object KB -Sum).Sum / 1024))
  $quitar | Group-Object Gestor | ForEach-Object { Write-Host ('{0,7}  {1}' -f $_.Count, $_.Name) }
  $revisar = @($filas | Where-Object { $_.Que_pasa -like 'REVISAR*' })
  if ($revisar.Count) {
    Write-Host ''
    Write-Host "Para revisar: $($revisar.Count). Estos NO se tocan. Los primeros 15:" -ForegroundColor Yellow
    foreach ($r in @($revisar | Select-Object -First 15)) { Write-Host ('  {0} | {1} | {2} | {3}' -f $r.Gestor, $r.Carpeta, $r.Archivo, $r.Que_pasa) }
  }
  Write-Host "La lista completa quedo en: $csv"
  Write-Host 'Si esta bien, siga con el PASO 2.' -ForegroundColor Green
}
```

**PASO 2 — QUITAR (la primera vez, 1 solo PDF de piloto; la segunda, el resto)**

```powershell
& {
  # PASO 2 de 3 - QUITAR. Saca de \\prime los PDF marcados SE QUITA y los guarda en D:. No borra nada.
  # La primera vez quita uno solo (piloto). Si quedo bien, se pega otra vez y quita los demas.
  $docs = 'D:\USUARIO CARTERA\Documents'
  if (-not (Test-Path -LiteralPath $docs)) { $docs = 'D:\' }
  $salida = [System.IO.Path]::Combine($docs, 'PDF SIN TIPIFICAR COOSALUD 10-12-2026')
  $csv = [System.IO.Path]::Combine($salida, 'REVISION.csv')
  if (-not (Test-Path -LiteralPath $csv)) { Write-Host 'Primero corra el PASO 1.' -ForegroundColor Red; return }
  $respaldo = [System.IO.Path]::Combine($salida, 'RESPALDO')
  $log = [System.IO.Path]::Combine($salida, 'MOVIDOS.csv')
  $filas = @(Import-Csv -LiteralPath $csv -Encoding UTF8 -UseCulture | Where-Object Que_pasa -eq 'SE QUITA')
  $piloto = $true
  if (Test-Path -LiteralPath $log) { $piloto = @(Import-Csv -LiteralPath $log -Encoding UTF8 -UseCulture | Where-Object Estado -eq 'QUITADO').Count -eq 0 }
  if ($piloto) {
    $filas = @($filas | Where-Object { Test-Path -LiteralPath $_.Ruta } | Select-Object -First 1)
    Write-Host 'PILOTO: se quita 1 solo PDF, para probar.' -ForegroundColor Yellow
  }
  else { Write-Host "Se van a quitar $($filas.Count) PDF." }
  $i = 0
  $hechos = @(foreach ($f in $filas) {
    $i++
    if ($i % 200 -eq 0) { Write-Host "   $i de $($filas.Count)..." }
    $origen = $f.Ruta
    $destino = [System.IO.Path]::Combine($respaldo, $f.Relativa)
    $fev = [System.IO.Path]::Combine([System.IO.Path]::GetDirectoryName($origen), $f.FEV_que_queda)
    try {
      if (-not (Test-Path -LiteralPath $origen)) {
        if (Test-Path -LiteralPath $destino) { $estado = 'YA ESTABA QUITADO' } else { $estado = 'NO ESTABA' }
      }
      elseif (-not $f.FEV_que_queda -or -not (Test-Path -LiteralPath $fev -PathType Leaf)) { $estado = 'NO SE QUITO: en la carpeta ya no esta la FEV' }
      elseif (Test-Path -LiteralPath $destino) { $estado = 'NO SE QUITO: ya hay uno con ese nombre en el respaldo' }
      else {
        $tam = (Get-Item -LiteralPath $origen).Length
        [void][System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($destino))
        [System.IO.File]::Copy($origen, $destino, $false)
        if ((Get-Item -LiteralPath $destino).Length -ne $tam) { [System.IO.File]::Delete($destino); $estado = 'NO SE QUITO: la copia no salio completa' }
        else {
          try { [System.IO.File]::Delete($origen); $estado = 'QUITADO' }
          catch { [System.IO.File]::Delete($destino); $estado = 'NO SE QUITO: el servidor no dejo borrarlo. ' + $_.Exception.Message }
        }
      }
    }
    catch { $estado = 'ERROR: ' + $_.Exception.Message }
    [pscustomobject]@{ Fecha = (Get-Date).ToString('dd/MM/yyyy HH:mm:ss'); Usuario = $env:USERNAME; Estado = $estado; Ruta_original = $origen; Ruta_respaldo = $destino }
  })
  if ($hechos.Count) { $hechos | Export-Csv -LiteralPath $log -NoTypeInformation -Encoding UTF8 -UseCulture -Append }
  Write-Host ''
  Write-Host '===== RESULTADO ====='
  $hechos | Group-Object Estado | Sort-Object Name | ForEach-Object { Write-Host ('{0,7}  {1}' -f $_.Count, $_.Name) }
  if ($piloto -and $hechos.Count) {
    Write-Host ''
    Write-Host ('Mire esta carpeta: ' + [System.IO.Path]::GetDirectoryName($hechos[0].Ruta_original))
    Write-Host 'Si quedo bien (sin ese PDF y con todo lo demas), pegue otra vez este PASO 2 y se quitan los demas.' -ForegroundColor Green
  }
  Write-Host "Los PDF quitados quedaron en: $respaldo"
}
```

**PASO 3 — DESHACER (solo si hace falta)**

```powershell
& {
  # PASO 3 - DESHACER (solo si hace falta). Devuelve a \\prime lo que quito el PASO 2.
  $docs = 'D:\USUARIO CARTERA\Documents'
  if (-not (Test-Path -LiteralPath $docs)) { $docs = 'D:\' }
  $salida = [System.IO.Path]::Combine($docs, 'PDF SIN TIPIFICAR COOSALUD 10-12-2026')
  $log = [System.IO.Path]::Combine($salida, 'MOVIDOS.csv')
  if (-not (Test-Path -LiteralPath $log)) { Write-Host 'No hay nada que deshacer: el PASO 2 no ha quitado nada.' -ForegroundColor Red; return }
  $filas = @(Import-Csv -LiteralPath $log -Encoding UTF8 -UseCulture | Where-Object Estado -eq 'QUITADO')
  Write-Host "Se van a devolver $($filas.Count) PDF a su carpeta."
  $i = 0
  $hechos = @(foreach ($f in $filas) {
    $i++
    if ($i % 200 -eq 0) { Write-Host "   $i de $($filas.Count)..." }
    try {
      if (Test-Path -LiteralPath $f.Ruta_original) { $estado = 'YA ESTABA EN SU SITIO' }
      elseif (-not (Test-Path -LiteralPath $f.Ruta_respaldo)) { $estado = 'NO ESTA EN EL RESPALDO' }
      elseif (-not (Test-Path -LiteralPath ([System.IO.Path]::GetDirectoryName($f.Ruta_original)))) { $estado = 'NO SE DEVOLVIO: su carpeta ya no existe' }
      else {
        [System.IO.File]::Copy($f.Ruta_respaldo, $f.Ruta_original, $false)
        if ((Get-Item -LiteralPath $f.Ruta_original).Length -eq (Get-Item -LiteralPath $f.Ruta_respaldo).Length) {
          [System.IO.File]::Delete($f.Ruta_respaldo); $estado = 'DEVUELTO'
        }
        else { $estado = 'REVISAR: la copia devuelta no pesa lo mismo' }
      }
    }
    catch { $estado = 'ERROR: ' + $_.Exception.Message }
    [pscustomobject]@{ Fecha = (Get-Date).ToString('dd/MM/yyyy HH:mm:ss'); Usuario = $env:USERNAME; Estado = $estado; Ruta_original = $f.Ruta_original; Ruta_respaldo = $f.Ruta_respaldo }
  })
  if ($hechos.Count) { $hechos | Export-Csv -LiteralPath ([System.IO.Path]::Combine($salida, 'DEVUELTOS.csv')) -NoTypeInformation -Encoding UTF8 -UseCulture -Append }
  Write-Host ''
  Write-Host '===== RESULTADO ====='
  $hechos | Group-Object Estado | Sort-Object Name | ForEach-Object { Write-Host ('{0,7}  {1}' -f $_.Count, $_.Name) }
}
```
