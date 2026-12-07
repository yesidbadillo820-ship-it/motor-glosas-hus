# Contexto HUS Dispensario — Cargue de Notas Crédito (SIMED)

> **Cómo usar este archivo:** pegá su contenido completo como primer mensaje en
> un nuevo chat de Claude Code y el asistente va a tener todo el contexto del
> flujo de **CARGUE DE NOTAS CRÉDITO** del Dispensario.
>
> **Este archivo NO cubre la respuesta de glosas.** Para eso usá
> `docs/CONTEXTO_DISPENSARIO_GLOSAS.md` en otro chat.

---

## 1) Quién soy y qué hago

- Soy auditor de cartera del **Hospital Universitario de Santander** (HUS,
  NIT 900006037-4), Bucaramanga, Colombia.
- Mi tarea en este flujo: **armar carpetas de soportes de notas crédito y
  subirlas al portal SIMED** del Dispensario Médico Bucaramanga (DMBUG, del
  Subsistema de Salud FF.MM.).
- Trabajo en Windows con PowerShell.

## 2) Plataforma

- DMBUG usa el portal **SIMED** en `auditool25.tool.com.co`.
- **ESTO ES PARA DISPENSARIO MEDICO, NO PARA COOSALUD.** COOSALUD usa
  `vco.ctamedicas.com` (otra guía aparte).
- **La Armada usa el mismo programa en otro portal**, `armada.tool.com.co`
  (24-11-2026, Hospital Naval de Cartagena). Es el mismo robot con
  `--portal armada`, y su carpeta se arma con `--tercero 901541021`. Lo explica
  `tools/README_cargar_soportes_simed.md`, en «El portal de la Armada».
- En este flujo subimos **notas crédito** (NC) con sus 3 archivos:
  PDF + XML + CUV (JSON del MinSalud).

## 3) Repositorio

- **Path local en Windows:** `C:\motor-glosas\repo` (desde el 15-09-2026; la
  vieja `C:\temp-notas` ya no se usa).
- **Repo:** `motor-glosas-hus`, rama principal `motor-glosas`.
- Para actualizar el PC: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, con ningún bot corriendo). Nunca `git pull` a mano.

## 4) Credenciales (env vars)

```cmd
setx SIMED_USER 900006037
setx SIMED_PASSWORD <password>
```

Cerrar y reabrir PowerShell para que las tome.

## 5) Pipeline completo (5 pasos)

El flujo va del **PDF CRRP del DIAN** al **portal SIMED**:

```
PDFs CRRP (Nueva carpeta)
    │
    ├─ 1. renombrar_y_organizar_notas.py
    │       → crea <NE>\NC_<NE>_HUS<n>.pdf
    │
    ├─ 2. extraer_notas_credito.py
    │       → trae XML + JSON CUV del share UNC
    │
    ├─ 3. consolidar_carpetas_notas.py
    │       → renombra a XML_/CUV_, manda extras a _papelera
    │
    ├─ 4. verificar_cuv_notas.py
    │       → reporta CUV OK / RECHAZADO
    │
    └─ 5. cargar_soportes_simed.py
            → sube las 3 pasadas al portal SIMED
```

### Paso 1 — `tools/renombrar_y_organizar_notas.py`

Lee PDFs CRRP con nombre `HUS<n>.pdf`, extrae el **NE** (Nota Electrónica) y
la factura HUS del contenido con `pdfplumber`, y los renombra a
`NC_<NE>_HUS<n>.pdf` dentro de la carpeta `<NE>\`.

Flags clave:

- `--origen <dir>`: carpeta con los PDFs CRRP.
- `--destino <dir>`: raíz donde se crean las subcarpetas `<NE>\`.
- `--crear-carpetas`: crea `<NE>\` si no existe.
- `--mover`: mueve los PDFs (no copia).
- **`--hus-corto`**: SIDME/SIMED requiere `HUS<n>` sin ceros
  (`HUS0000409621` → `HUS409621`). **SIEMPRE pasar esto.**
- `--mapa <csv>`: si el PDF no trae la factura legible, completar desde un
  CSV NE→factura.
- `--en-sitio`: PDF ya está dentro de `<NE>\` (no usa --origen).

### Paso 2 — `tools/extraer_notas_credito.py`

Indexa el share UNC
`\\172.16.32.83\factura_electronica_net22\<periodo>\FACTURAS_NOTA\<NE>\` y
copia el contenido completo (RIPS/, .zip, XMLs, PDFs) por NE.

Flags:

- `--csv <ruta>` (o `--excel`/`--tsv`): archivo con columna `NOTA CREDITO`
  (acepta también `FACTURA HUS` como opcional).
- `--salida <dir>`: raíz local destino.
- `--no-fallback-recursivo`: no usar `rglob` cuando una nota no está en el
  índice (más rápido si confiás que está en un periodo conocido).

> **⚠️ WORKAROUND DOCUMENTADO**: el script puede colgarse con el `.zip`
> pesado de cada NE sobre red SMB lenta. **En ese caso usar PowerShell
> directo** para copiar SOLO `ad*.xml` y `RIPS\ResultadosDoker_*.json`:
>
> ```powershell
> $share = "\\172.16.32.83\factura_electronica_net22"
> $periodos = "202606","202605","202604","202603"
> foreach ($m in $mapeo) {  # mapeo = lista de @{ne; hus}
>   $destNE = "$destNotas\$($m.ne)"
>   foreach ($p in $periodos) {
>     $orig = "$share\$p\FACTURAS_NOTA\$($m.ne)"
>     if (Test-Path $orig) {
>       $xml = Get-ChildItem $orig -Filter "ad*.xml" -File | Select -First 1
>       $json = Get-ChildItem "$orig\RIPS" -Filter "ResultadosDoker_*.json" -File | Select -First 1
>       if ($xml)  { Copy-Item $xml.FullName  "$destNE\XML_$($m.ne)_HUS$($m.hus).xml"  -Force }
>       if ($json) { Copy-Item $json.FullName "$destNE\CUV_$($m.ne)_HUS$($m.hus).json" -Force }
>       break
>     }
>   }
> }
> ```

### Paso 3 — `tools/consolidar_carpetas_notas.py`

Por cada carpeta `<NE>\` deja solo 3 archivos finales:

- `NC_<NE>_HUS<n>.pdf`
- `XML_<NE>_HUS<n>.xml` (renombrado del `ad*.xml`)
- `CUV_<NE>_HUS<n>.json` (movido desde `RIPS\ResultadosDoker_*.json`)

Lo demás (`ar*.xml`, `nc*.xml` originales, .zip, carpeta RIPS) va a
`_papelera\<NE>\` (reversible).

Flags:

- `--destino <dir>`: raíz con `<NE>\`.
- `--aceptar-sin-json`: también consolida notas sin CUV (estado `OK_SIN_JSON`).
- `--borrar`: elimina extras en vez de mover a papelera.
- `--solo <NE>`: procesar solo esa carpeta.

### Paso 4 — `tools/verificar_cuv_notas.py`

Recorre el share por cada factura HUS y reporta el estado del CUV:

- `OK` — `ResultState:true`, CUV asignado por MinSalud.
- `RECHAZADO` — códigos típicos:
  - `RVC086` — diagnóstico relacionado igual al principal.
  - `RVC063` — medicamento inválido.
  - `TOT003` — timeout API SISPRO.
- `SIN_NOTA` — no aparece en ningún periodo del share.

Flags:

- `--lista <txt>`: TXT con 1 factura HUS por línea.
- `--facturas`: lista separada por comas.
- `--periodos`: YYYYMM por coma (default: todos los del share).
- `--reporte <csv>`: CSV de salida.

### Paso 5 — `tools/cargar_soportes_simed.py`

Bot Playwright que sube las **3 pasadas por factura** al portal SIMED:

1. **Pasada 1**: filtrar → editor (lápiz) → escribir NC → "Soportes NC" →
   subir los 3 archivos → Confirmar (modal de soportes).
2. **Pasada 2**: re-entrar al editor → re-escribir NC → Confirmar (form
   principal) para **PERSISTIR** la NC.
3. **Pasada 3**: click botón verde de la fila → confirmar popup
   "Registro completado".

Las 3 pasadas son necesarias porque GeneXus no persiste la NC junto con los
soportes en una sola pasada (workaround verificado en producción).

Flags:

- `--destino <dir>`: raíz con `<NE>\NC_/XML_/CUV_`.
- `--solo <NE>`: 1 sola nota.
- `--lista <csv>`: CSV con columna `NOTA CREDITO`.
- `--todas`: procesa todas las carpetas encontradas.
- `--con-cabeza`: browser visible (default headless).
- `--reporte <csv>`: salida.
- `--pantalla conciliadas|rta-glosa`: dónde va la nota (por defecto
  `conciliadas`, la de siempre). Ver abajo.

### Notas de aceptación de un trámite de objeción (`--pantalla rta-glosa`)

Las notas de las **actas** de conciliación van en «Facturas Conciliadas».
Las notas de **aceptación** que salen de un trámite de objeción (la médica o
el auditor aceptan una glosa, como en el lote DISPENSARIO_RTA_14102026) **no
aparecen ahí**: el 14-10-2026 el robot las buscó y el portal dijo «No se
encontraron registros». Yesid mostró dónde van: «EN ESA MISMA PARTE ES DONDE
SE CARGARIAN ESTAS NOTAS CON LOS SOPORTES», es decir, en «Respuesta Glosa
Rad. WEB» → lápiz → «Glosas Factura», recuadro **«Nota Credito Rta Glosa»**,
con su botón **«Soportes NC»**.

El orden es:

1. Responder las objeciones con `responder_glosas_simed.py`, con el valor
   aceptado exacto de cada una. El botón verde contestará que falta la nota:
   el reporte lo deja como `FALTA_NC`.
2. Cargar la nota en esa pantalla (piloto de una, con la cabeza):

       py tools\cargar_soportes_simed.py --destino "$d\NOTAS" --solo 336292 --pantalla rta-glosa --con-cabeza --reporte "$d\rep_nc_336292.csv"

   Antes de escribir la nota, el robot compara «Valor Aceptado Resp. Glosa»
   del portal con el valor de la nota (del XML). Si no son iguales, para con
   `ACEPTADO_NO_CUADRA` sin tocar nada: hay que corregir antes las
   respuestas. Después hace las mismas 3 pasadas de siempre.

   Lo que se aprendió el 14-10-2026 con la HUS552402:
   - **El número va completo, como en el XML** («NCDGH336292»). Con
     «336292» el portal rechaza el CUV con su «RESULTADO DE ERRORES»: «3690
     – El Numero de la NC no corresponde con el reportado ante el
     Ministerio». El robot lo toma del XML y sube copias de los soportes
     nombradas igual (`CUV_NCDGH336292_HUS552402.json`…), sin tocar los de la
     carpeta.
   - **El modal «Cargar Soportes Rta IPS»** muestra arriba lo subido (tipo,
     fecha, «Activo») y abajo la cola. Lo agregado no sube hasta pulsar
     «Iniciar subida», y solo cuenta lo que sale «Activo».
   - Con `--evidencias-dir "$d\evidencias_glosa"` guarda el pantallazo de
     «Registro completado» como `HUS<n>_<fecha>_<hora>.png`, para el GI.

Ojo: este modo se armó sin el código de esa pantalla, solo con el pantallazo.
Si en el piloto no halla el campo, deja en `debug_screenshots\` el
pantallazo y la lista de campos visibles (`*_campos_nota_rta_glosa.txt`), que
es lo que se necesita para ajustarlo.

### Notas de un ACTA de conciliación (`tools/notas_acta_dispensario.py`, 30-10-2026)

Cuando el área manda el Excel del acta (hoja ACTA) con el número de la nota
anotado a la derecha de cada factura, y los PDF de las notas (NC277060.pdf…),
un solo comando hace los pasos 1 a 4 (PowerShell, sesión normal; cada
comando en una sola línea):

    cd C:\motor-glosas\repo
    py tools\notas_acta_dispensario.py --acta "<acta.xlsx>" --pdfs "<carpeta PDF_NC>" --destino "<carpeta NOTAS>"

La carpeta `--pdfs` debe tener solo las notas del acta, copiadas allí
(no la de Descargas entera).

- Lee del acta lo que acepta la IPS en cada factura (suma de sus renglones).
- Lee de cada PDF la **Nota Electrónica**, el número interno del CRRP («NOTA
  Crédito N°») y la factura. El número que anota el área (277060) es el
  interno, no la Nota Electrónica (DS-25): se usa solo para comprobar que el
  PDF es el de esa factura.
- Busca la Nota Electrónica en el share, en todos los periodos.
- Deja lista la nota solo si se cumplen tres cosas:
  - el RIPS es de la misma factura;
  - el Ministerio le dio CUV;
  - el valor de la nota (XML) es lo que acepta el acta.
- Para cada nota lista arma `<NOTAS>\<NE>\` con NC_, XML_ (el
  AttachedDocument `ad*.xml`) y CUV_ (HUS corto), y la anota en
  `lista_notas_acta_<N>.csv`. Desde el 23-11-2026 `<NE>` va con el número
  completo, como el Ministerio y la carpeta del share (`NCDGH338192\`,
  `NC_NCDGH338192_HUS456714.pdf`…), como pide DS-23 desde el 10-11. La que no cuadra queda en
  `reporte_notas_acta_<N>.csv` con el porqué y no se copia. Los estados son
  VALOR_NO_CUADRA, CUV_RECHAZADO, SIN_RIPS, NOTA_DISTINTA_AL_ACTA,
  SIN_NOTA_EN_SHARE, PDF_ILEGIBLE, NOTA_SIN_ACEPTADO_EN_EL_ACTA, entre otros;
  la lista completa está en la ayuda del bot.
- Un PDF dañado, un archivo abierto o el share que falla con una factura no
  tumban la corrida: esa queda marcada y sigue con las demás.
- Si el acta dice que lo aceptado ya salió en un trámite anterior (acta 910,
  HUS0000486731, nota 248222 de abril), la nota sale con un «OJO».
- Al final sugiere el piloto: la nota de menor valor sin avisos.

**Sin el Excel del acta (23-11-2026, acta 918).** Yesid no lo tenía y pidió:
«hagalo con el reporte». El bot lee entonces el reporte de notas del DGH
(CRRPNOTA, el Excel que exporta Cartera) en lugar del acta:

    cd C:\motor-glosas\repo
    py tools\notas_acta_dispensario.py --reporte-dgh "<notas_dispensario.xlsx>" --numero-acta 918 --pdfs "<carpeta PDF_NC>" --destino "<carpeta NOTAS>"

- Entran las notas cuya observación nombra el acta («SEGÚN ACTA DE
  CONCILIACION Nº 918»), si están «Confirmado» y son crédito.
- Una que siga «Registrado» no tiene número electrónico ni CUV. Sale con un
  «OJO» y no entra.
- Todo lo demás es igual: el PDF, el share, el RIPS, el CUV y las carpetas.
- La diferencia es una sola, y la salida la dice: sin el acta, el valor de la
  nota (XML) se compara con su valor en el DGH, no con lo que acepta el acta.
- Si falta el archivo (el acta o el reporte) o la carpeta de los PDF, el bot
  lo dice y para. Antes se caía con un error de Python.

**Sin ningún Excel, con los PDF (23-11-2026, acta 918).** Esa noche llegaron
las notas con un Excel propio (`NOTAS.xlsx`), que no tenía ni el formato del
acta ni el del reporte, y hubo que armar a mano un reporte para el bot. Los
PDF CRRPNota ya traen todo lo que el bot usa: el consecutivo, el estado, la
naturaleza, el valor, el tercero, la factura y la observación que nombra el
acta. Yesid lo pidió así: «si hagalo, que lea las notas de los PDF».

    cd C:\motor-glosas\repo
    py tools\notas_acta_dispensario.py --desde-los-pdf --numero-acta 918 --pdfs "<carpeta PDF_NC>" --destino "<carpeta NOTAS>"

- Entran las notas crédito «Confirmado» del Dispensario (tercero 901541137)
  cuya observación nombra el acta. Es la misma regla del reporte del DGH.
- Una del acta que siga «Registrado», que sea débito o de otro tercero sale
  con un «OJO» y no entra. Las que no nombran el acta se cuentan en una línea.
- El valor de la nota (XML) se compara con el valor de su PDF.
- Si la misma nota viene en dos PDF, se usa la primera y se avisa.

**Un PDF con muchas notas.** El CRRPNota.pdf de un rango de fechas trae todas
las notas juntas: el del 23-11 traía 120 notas en 137 hojas, y esa tarde hubo
que partirlo a mano. Desde ese día el bot lo parte solo, en las tres formas
de correrlo:
- Cada hoja del reporte repite el consecutivo de su nota. Así se juntan las
  hojas de una nota de dos o tres hojas.
- A la carpeta de la nota se copian solo sus hojas, sin cambios.
- Con `--desde-los-pdf` basta con poner ese PDF en la carpeta `--pdfs`: el
  bot toma las del acta y cuenta las demás.
- Con el PDF de 137 hojas tarda medio minuto en leerlo.

Se comprobó con los PDF reales del acta 918. Con los 22 PDF sueltos dio
22 facturas por $33.401.492, el total del Excel de Yesid. Con el CRRPNota.pdf
de 137 hojas dio las 17 del paquete de esa tarde, por $26.125.821, y la nota
de prueba quedó con su única hoja. Lo prueban
`tests/test_tools/test_notas_acta_desde_los_pdf.py`.

Después, el robot de siempre en «Facturas Conciliadas»: el piloto con
`--solo <NE> --con-cabeza` y luego `--lista "<NOTAS>\lista_notas_acta_<N>.csv"`
(nunca `--todas`, DS-23). A las dos corridas se les pone
`--reporte "<NOTAS>\reporte_carga_simed_<N>.csv" --evidencias-dir "<carpeta del acta>\EVIDENCIA"`.
Sin `--evidencias-dir` el robot no toma el pantallazo de «Registro completado»,
y entonces `buscar_gi_facturas.py` no tiene cómo mostrar la nota como subida
(DS-19). Sin `--reporte`, el reporte queda dentro de `C:\motor-glosas\repo`.

**Para saber qué está validado y qué está cargado**, sin tocar el portal:
- El CUV: se vuelve a correr `notas_acta_dispensario.py` con el mismo comando,
  que no repite nada. LISTA = validada; CUV_RECHAZADO = sigue rechazada, con
  su código. Para ver todas las causales con su texto completo y la fecha de
  la validación, se lee el último ResultadosDoker de cada nota (con `$d` =
  la carpeta del acta y `910` = su número):

      Import-Csv "$d\NOTAS\reporte_notas_acta_910.csv" | ForEach-Object { $n = $_.nota_electronica; $f = $_.factura; $j = Get-ChildItem $_.carpeta_share -Recurse -Filter "ResultadosDoker_*.json" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1; if (-not $j) { "$f  nota $n  SIN VALIDACION EN EL SHARE" } else { $r = Get-Content $j.FullName -Raw -Encoding UTF8 | ConvertFrom-Json; if ($r.ResultState) { "$f  nota $n  VALIDADA (CUV OK)" } else { "$f  nota $n  RECHAZADA  ($($j.LastWriteTime))"; $r.ResultadosValidacion | Where-Object Clase -eq 'RECHAZADO' | ForEach-Object { "    $($_.Codigo): $($_.Observaciones)" } } } }

  Se probó en el PC el 03-11-2026 con el acta 910.

  **Ojo, 09-11-2026:** se ordena por la fecha del archivo, no por el nombre.
  El nombre lleva la fecha DÍA-MES-AÑO (`…_051126…` es del 05-11-26), y por
  nombre una validación del 30-10 queda «después» de una del 05-11. Así el
  robot siguió leyendo el timeout del 30-10 cuando SISTEMAS ya las había
  revalidado. Los robots ya escogen la más nueva por fecha
  (`verificar_cuv_notas.la_validacion_mas_nueva`).
- El cargue: el `reporte_carga_simed_<N>.csv` y el pantallazo de
  `<carpeta del acta>\EVIDENCIA`. Ojo con `buscar_gi_facturas.py`: el robot
  de respuestas de glosa toma el pantallazo con el mismo nombre
  (`HUS<n>_<fecha>_<hora>.png`). Por eso una factura con la glosa ya
  contestada sale SUBIDA por esa respuesta, no por la nota. Para la nota solo
  cuenta un pantallazo con fecha posterior al acta. Así pasó en el acta 910:
  5 facturas salieron SUBIDA por la respuesta de julio (GI-33-5219-2026).
- No hay un robot que solo consulte el SIMED. A mano, en «Facturas
  Conciliadas» se filtra por la factura en formato corto. Si sale «No se
  encontraron registros», el robot la toma como YA_PROCESADA y no la toca: ya
  se envió, o el acta todavía no está en el portal. Antes de darla así,
  recarga la grilla y filtra otra vez (desde el 23-11-2026, ver «Después de
  una falla»).

### La página nueva de «Facturas Conciliadas» (09-11-2026)

El SIMED cambió la página donde va la nota de un acta. El campo único «Nota
Credito Conciliacion» (nombre interno `FCTNOTCRECONGLO`) ahora es una **tabla**,
«Nota Credito Conciliación Glosa», con una fila por nota:

| Qué | Nombre interno |
|---|---|
| La nota de cada fila | `FCTNCNRO_0001` … `FCTNCNRO_0005` |
| El botón de soportes de esa fila | `vCSOPORTES_0001` … (una imagen) |
| «[Nueva fila]» | `Gridlevel1Container_NewRow` |
| Confirmar / Cancelar de la página | `BTNTRN_ENTER` / `BTNTRN_CANCEL` |

La ventanita de soportes ahora es la misma de la respuesta de glosa, «Cargar
Soportes Rta IPS»: lo agregado se queda en cola hasta «Iniciar subida» (un
cuadrito azul **sin letrero**, el de la clase `start`). Ya subidos, los
archivos bajan a la parte de abajo, pero **todavía no dicen «Activo»**: eso
sale cuando se le da **Confirmar a la ventanita**, y es ahí mismo cuando el
portal revisa el CUV. Si no le cuadra, abre su PDF «RESULTADO DE ERRORES».

**La nota va con el número completo, como la tiene el Ministerio
(`NCDGH337442`), y los tres soportes también** (`NC_NCDGH337442_HUS523897.pdf`,
`XML_…`, `CUV_…`). Es la misma regla de la respuesta de glosa (14-10-2026). Lo
mostró el segundo piloto del acta 910, el 09-11-2026: con `337442` en la fila,
el PDF y el XML quedaron «Activo», pero al Confirmar el portal rechazó el CUV:
«El Numero de la NC no corresponde con el reportado ante el Ministerio -
HUS523897». Comprobado ese mismo día con la 337388 (HUS523847): con
`NCDGH337388` el robot la dejó en «Registro completado». El robot saca el
número completo del XML de la nota (`cbc:ID`); los
archivos de la carpeta no se tocan, se suben copias con ese nombre.

Lo que hace el robot desde ese día:
- escribe la nota en la **primera fila libre**; **nunca encima de otra nota**;
- si la nota **ya está** en una fila, escrita igual (una corrida anterior la
  guardó), no la vuelve a escribir, para no duplicarla;
- si una fila tiene la misma nota escrita **distinto** (`337442` donde va
  `NCDGH337442`), **para** con `NOTA_CON_OTRO_NUMERO`: no la reusa, no escribe
  otra al lado y no la borra. Borrar una fila guardada lo decide quien está en
  el portal (con la X «Eliminar fila» de esa fila, y Confirmar);
- si las cinco filas tienen otras notas, pide «[Nueva fila]»;
- abre los soportes **de esa misma fila**;
- no espera un minuto a un «Activo» que no va a salir: sigue apenas los tres
  quedan subidos, da Confirmar a la ventanita y mira si sale el «RESULTADO DE
  ERRORES»; si sale, para esa nota con `SOPORTE_RECHAZADO` (antes seguía, la
  guardaba sin CUV y el botón verde decía «Pendiente soportes obligatorios»);
- si una factura todavía muestra la página de antes, usa el campo único. Desde
  el 26-11-2026 sube los soportes igual que en la tabla: con «Iniciar subida»,
  esperando los tres «Activo» y mirando el «RESULTADO DE ERRORES» al
  confirmar. Antes confirmaba con los tres en cola, y así salió la nota 338135
  en el portal de la Armada, que todavía tiene esa página;
- **una nota ya guardada no es una casilla** (23-11-2026, HUS456714): el
  SIMED la pinta como texto en su renglón («x NCDGH338198», la x es para
  borrarla) y esconde su casilla. El robot lee también las casillas
  escondidas y el texto de cada renglón, por su botón de soportes
  (`vCSOPORTES_0001`), y así la reconoce y no la escribe otra vez en la fila
  2. Por la misma razón espera a que la tabla esté, no a ver la casilla de
  la fila 1;
- si al filtrar la grilla el portal aplica el filtro solo y cierra el
  buscador, sigue. Antes insistía con Enter sobre la casilla cerrada, y a los
  20 segundos paraba con TIMEOUT, con la grilla ya filtrada (23-11-2026,
  pasada 3 de la HUS456714).

Si una corrida para en la pasada 3, la nota ya quedó guardada (pasada 2), pero
la factura no quedó enviada. Se vuelve a correr el mismo comando: no reescribe
la nota ni duplica los soportes, y pulsa el botón verde.

Los nombres salen del volcado que hizo Yesid en el PC (HUS404136), con un
comando de la consola del navegador que solo lee. Si el SIMED vuelve a cambiar
la página, ese mismo volcado es lo primero que se pide.

### Después de una falla (23-11-2026)

Lo que pasó en el lote del acta 918: la 338297 salió SIN_CONFIRMACION (pulsó
el botón verde y el portal no mostró ningún mensaje) y la 338298 salió TIMEOUT
(«No encontré el input de búsqueda del filtro»). Desde ahí, de la 338299 a la
338303, las cinco salieron YA_PROCESADA: «no aparece en la grilla». Eran
falsas. Una segunda corrida, con el navegador nuevo, las encontró y las envió
con «Registro completado». La sesión había quedado trabada, y el reporte las
contaba como bien.

Lo que hace el robot desde ese día:
- después de cualquier factura que no termine en OK, YA_PROCESADA o
  FALTAN_ARCHIVOS, **cierra esa sesión y vuelve a entrar al portal** antes de
  la siguiente. Es lo mismo que hizo la segunda corrida. Una página nueva en
  la misma sesión no se probó;
- si la grilla dice «No se encontraron registros», **la recarga y filtra otra
  vez** una sola vez antes de dar la factura por YA_PROCESADA;
- las YA_PROCESADA que salen después de una falla, sin ninguna OK en medio,
  llevan en el detalle «Salió después de una falla…», y el RESUMEN FINAL las
  lista con un «OJO». **Esas se confirman en el SIMED** antes de darlas por
  enviadas;
- si no logra volver a entrar al portal, para ahí: las que faltan quedan en
  el reporte como SIN_INTENTAR y se corren otra vez con `--lista`;
- **la ventanita del botón verde se espera aunque llegue tarde.** La 338297
  no fue una falla: su pantallazo de diagnóstico de las 15:36:29
  (`153629_sin_iframe_mensajes_post_verde.png`) muestra «Registro
  completado» con la HUS 452537 en la grilla. La ventanita llegó apenas
  después de los 15 segundos que esperaba el robot, que buscó un Confirmar
  fuera de ella y la dejó en SIN_CONFIRMACION. Ahora, después de ese
  pantallazo, espera otros 15 segundos. Si llega, la lee como siempre: si es
  un rechazo, la marca RECHAZADA; si no, toma el pantallazo de cierre y pulsa
  Confirmar.

Al recargar la página para la 338298, la grilla volvió con el filtro de la
455491 ya puesto, y el buscador quedó cargando, con el círculo girando
(pantallazos `153803_filtro_no_encontrado_455491.png` y
`153811_timeout_NCDGH338298.png`). El portal recuerda el filtro de una carga
de página a otra: por eso se vuelve a entrar con el navegador limpio, y no
basta con otra página.

Lo comprueban `tests/test_tools/test_simed_sin_ya_procesada_falsa.py` y
`tests/test_tools/test_simed_ventanita_tarde.py`, sin navegador. La prueba
de verdad es el próximo lote real.

### Estados posibles del cargue

Son los que escribe `tools/cargar_soportes_simed.py` (revisado contra el
código el 23-11-2026). Solo OK quiere decir «enviada y confirmada».

| Estado | Significado |
|---|---|
| OK | las 3 pasadas se ejecutaron, el mensaje del portal no fue de rechazo (lo normal: «Registro completado») y la ventanita se cerró. En `rta-glosa`, además, el mensaje tiene que ser de éxito |
| YA_PROCESADA | ni con la grilla recargada aparece la factura: ya se envió, o el acta no está en el portal. No se toca. Si el detalle dice «Salió después de una falla», se confirma en el SIMED |
| FALTAN_ARCHIVOS | falta PDF, XML o JSON en la carpeta |
| SIN_CARPETA | la nota está en la `--lista`, pero no hay carpeta con su `NC_*.pdf` |
| OK_NO_EN_GRID | en la pasada 3 la factura ya no estaba en la grilla: se finalizó antes del botón verde. Se confirma en el SIMED |
| OK_SIN_IFRAME | tras el botón verde no salió la ventanita de mensajes; el robot pulsó un «Confirmar» de la página. Se confirma en el SIMED |
| OK_POPUP_ABIERTO | como OK, pero la ventanita del mensaje no se cerró |
| SIN_CONFIRMACION | pulsó el botón verde y el portal no mostró ningún mensaje ni botón en 30 segundos: no se sabe si quedó enviada. Se confirma en el SIMED. Hasta el 23-11 esperaba 15: la 338297 de ese día salió así, y su «Registro completado» llegó apenas después |
| SIN_FILA | en la pasada 3 no encontró la fila de la factura |
| SIN_BOTON_VERDE | no encontró el botón verde de la fila |
| SIN_CONFIRMAR: <mensaje> | (`rta-glosa`) el mensaje del portal no es de éxito; va tal cual |
| RECHAZADA: <motivo> | el portal rechazó la NC (típico: "no corresponde con el CUV"). Desde el 14-10-2026 también si el mensaje del botón verde dice "pendiente": la factura no quedó enviada |
| ACEPTADO_NO_CUADRA | (`rta-glosa`) el aceptado del portal no es el valor de la nota; no se tocó nada |
| SOPORTE_RECHAZADO | el portal abrió su «RESULTADO DE ERRORES» al subir o al Confirmar la ventanita (típico: el número de la nota no es el del Ministerio). La nota no se envió |
| NOTA_CON_OTRO_NUMERO | (tabla nueva) una fila ya tiene la nota escrita distinto (`337442` / `NCDGH337442`). No se tocó nada: se borra a mano esa fila y se vuelve a correr |
| TIMEOUT | algún paso superó el límite |
| ERROR | excepción no clasificada (ver debug_screenshots\) |
| SIN_INTENTAR | el robot paró antes de llegar a ella (no pudo volver a entrar al portal después de una falla). Se corre otra vez con `--lista` |

Hasta el 23-11 esta tabla traía NO_EN_GRILLA y AMBIGUO, que el robot no
escribe: ya no están.

## 6) Reglas críticas

- **HUS CORTO siempre** en `renombrar_y_organizar_notas` (`--hus-corto`).
  El portal rechaza el formato largo HUS0000XXXXXX.
- El bot escribe la NC con `page.keyboard.type()` (NO `fill()`) porque
  GeneXus valida la NC contra el CUV mediante eventos `keyup` reales.
- El modal "Mensajes" del portal con texto **"pendiente por cargar soportes
  obligatorios correspondientes a la NC. CUV, NC, XML,"** es INFORMATIVO
  cuando sale al escribir la NC (antes de subir los soportes) — el bot lo
  cierra automáticamente con Confirmar (fix del commit `1c590b4`). Si sale
  **después del botón verde**, la factura NO quedó enviada: el reporte dice
  RECHAZADA.
- **Validar CUV ANTES de cargar.** Si `ResultState:false`, el portal acepta
  el upload pero la NC queda inválida. Hay que esperar a que SISTEMAS arregle
  el RIPS y MinSalud emita un nuevo CUV con `ResultState:true`.
- **Síntoma «No quedaron «Activo»»** en el log de la pasada 1: los soportes
  no subieron, porque siguen en cola o porque el portal no los aceptó. El log
  copia lo que decía la ventanita. Verificar manualmente o re-correr
  `--solo <NE>` con `--con-cabeza`. Desde el 26-11-2026 las tres páginas solo
  dan por subido lo que sale «Activo», así que «Subida lista: los 3 «Activo»
  (después de 1s)» ya no es sospechoso. El «Subida lista (después de 1s)» de
  antes sí lo era: bastaba ver el nombre, aunque estuviera en cola.

## 7) Estado actual del lote V2 (al cerrar el chat anterior)

**Lote:** `D:\USUARIO CARTERA\Documents\NOTAS ANTIGUAS\LOTE_DISPENSARIO_2026-06_V2\NOTAS\`

| Factura | NE | Estado |
|---|---|---|
| HUS404136 | 311131 | COMPLETA (copiar de `NOTAS_DISP_10\NOTAS\311131`) |
| HUS409574 | 311179 | COMPLETA |
| HUS410675 | 311136 | COMPLETA pero **CUV RECHAZADO RVC086** — no subir |
| HUS410979 | 311181 | COMPLETA |
| HUS411234 | 311147 | COMPLETA (copiar de `NOTAS_DISP_9\NOTAS\311147`) |
| HUS413266 | 311183 | sin PDF — descargar del DIAN |
| HUS416671 | 301906 | COMPLETA (periodo 202602, NE atípico fuera del rango 311xxx) |
| HUS417459 | 311186 | sin PDF — descargar del DIAN |
| HUS420099 | 311188 | ✅ Subida al SIMED |
| HUS421733 | 311190 | ✅ Subida |
| HUS418576 | 311194 | ✅ Subida |
| HUS420160 | 311197 | ✅ Subida |
| HUS422238 | 311199 | ✅ Subida |
| HUS428425 | 311203 | COMPLETA |
| HUS428523 | 311211 | COMPLETA |
| HUS431722 | 311213 | COMPLETA |
| HUS432292 | 311215 | COMPLETA |
| HUS432884 | 311219 | COMPLETA |
| HUS435485 | 311222 | ⚠ NC subió pero soportes pendientes — re-correr |
| HUS437357 | 311224 | COMPLETA |
| HUS437582 | 311228 | COMPLETA |
| HUS440328 | — | sin NE — pedir al área |

## 8) Próximos pasos pendientes

### A) Copiar HUS404136 y HUS411234 al lote V2

```powershell
$destNotas = "D:\USUARIO CARTERA\Documents\NOTAS ANTIGUAS\LOTE_DISPENSARIO_2026-06_V2\NOTAS"
Copy-Item "D:\USUARIO CARTERA\Documents\NOTAS_DISP_10\NOTAS\311131" $destNotas -Recurse -Force
Copy-Item "D:\USUARIO CARTERA\Documents\NOTAS_DISP_9\NOTAS\311147"  $destNotas -Recurse -Force
```

### B) Re-correr HUS435485 + subir las 2 nuevas (HUS404136, HUS411234)

```powershell
$d = "D:\USUARIO CARTERA\Documents\NOTAS ANTIGUAS\LOTE_DISPENSARIO_2026-06_V2"
$lista3 = "$d\notas_3_pendientes.csv"

@(
  [PSCustomObject]@{"NOTA CREDITO"="311222"; "FACTURA HUS"="HUS435485"}
  [PSCustomObject]@{"NOTA CREDITO"="311131"; "FACTURA HUS"="HUS404136"}
  [PSCustomObject]@{"NOTA CREDITO"="311147"; "FACTURA HUS"="HUS411234"}
) | Export-Csv $lista3 -NoTypeInformation -Encoding UTF8

cd C:\motor-glosas\repo

py tools\cargar_soportes_simed.py `
  --destino "$d\NOTAS" `
  --lista $lista3 `
  --reporte "$d\rep_3_extras.csv"
```

### C) Resolver bloqueos pendientes

- **HUS410675 (NE 311136)**: escalar al área de SISTEMAS/RIPS por **RVC086**
  (diagnóstico relacionado igual al principal en el primer procedimiento del
  RIPS, periodo de atención 2025-08-08 a 2025-08-21). Cuando reemitan el
  RIPS y MinSalud lo apruebe, llega un nuevo CUV con `ResultState:true` y
  se puede subir.
- **HUS413266 y HUS417459**: descargar PDF CRRP del DIAN o buscar en otra
  carpeta del disco.
- **HUS440328**: pedir al área de facturación el número de NC asignado para
  esa factura.

## 9) Comandos de diagnóstico útiles

### Listar carpetas del lote y su estado

```powershell
$destNotas = "D:\USUARIO CARTERA\Documents\NOTAS ANTIGUAS\LOTE_DISPENSARIO_2026-06_V2\NOTAS"
Get-ChildItem $destNotas -Directory | Sort-Object Name | ForEach-Object {
  $f = Get-ChildItem $_.FullName -File | Where-Object { $_.Name -match "^(NC|XML|CUV)_" }
  $tiene = ($f.Name | ForEach-Object { ($_ -split "_")[0] } | Sort-Object -Unique) -join "+"
  $estado = if ($tiene -eq "CUV+NC+XML") { "COMPLETA" } else { "FALTA: $tiene" }
  "[$($_.Name)] $estado"
}
```

### Verificar acceso al share

```powershell
Test-Path "\\172.16.32.83\factura_electronica_net22"
Get-ChildItem "\\172.16.32.83\factura_electronica_net22\202606\FACTURAS_NOTA\311136" |
  Select Name -First 5
```

### Buscar archivos de una factura específica en el disco

```powershell
Get-ChildItem "D:\USUARIO CARTERA\Documents" -Recurse -Include "*HUS<n>*" `
  -ErrorAction SilentlyContinue | Select Name, FullName | Format-Table -AutoSize
```

### Matar python colgado (UNC slow)

```powershell
Stop-Process -Name python, py -Force -ErrorAction SilentlyContinue
```

## 10) Reglas que el asistente NO debe romper

1. **NUNCA confundir SIMED con COOSALUD** o mezclar este flujo con el de
   respuesta de glosas (otra guía).
2. **NUNCA commitear passwords ni usuarios.** Solo en env vars.
3. **NUNCA incluir el identificador del modelo en commits, PRs, código
   pusheado.**
4. **Antes de cargar al SIMED, SIEMPRE validar CUV** con
   `verificar_cuv_notas.py`. Una NC con CUV rechazado se acepta en el portal
   pero queda inválida.
5. **No matar procesos** sin confirmar (excepto si el usuario lo pidió o
   están colgados >10 min).
6. **Cuando el usuario diga "ARMAME / SUBE",** chequear primero si el
   asistente realmente puede hacerlo (no tiene acceso al disco D: ni al
   share UNC) y, si no, dar el comando para que el usuario lo corra.
7. **`--hus-corto` siempre** en renombrar_y_organizar_notas.
8. **Modal "Mensajes"** del portal SIMED tras escribir la NC es informativo
   — el bot ya lo cierra automáticamente.
