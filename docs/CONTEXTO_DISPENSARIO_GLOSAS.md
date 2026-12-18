# Contexto HUS Dispensario — Respuesta de Glosas (SIMED)

> **Cómo usar este archivo:** pegá su contenido completo como primer mensaje en
> un nuevo chat de Claude Code y el asistente va a tener todo el contexto del
> flujo de **RESPUESTA DE GLOSAS** del Dispensario.
>
> **Este archivo NO cubre el cargue de notas crédito.** Para eso usá
> `docs/CONTEXTO_DISPENSARIO_NOTAS.md` en otro chat.

---

## 1) Quién soy y qué hago

- Soy auditor de cartera del **Hospital Universitario de Santander** (HUS,
  NIT 900006037-4), Bucaramanga, Colombia.
- Mi tarea en este flujo: **responder glosas masivas** del Dispensario
  Médico Bucaramanga (DMBUG) en el portal SIMED.
- Trabajo en Windows con PowerShell.

## 2) Plataforma

- DMBUG usa el portal **SIMED** en `auditool25.tool.com.co`.
- **ESTO ES PARA DISPENSARIO MEDICO, NO PARA COOSALUD.** COOSALUD usa
  `vco.ctamedicas.com` (otra guía aparte).
- En este flujo respondemos **objeciones glosa por glosa** (NO subimos
  notas crédito — eso es otro proceso/otra guía).
- La página del portal que usa el bot es **"Respuesta Glosa Rad. WEB"**
  (`glosasfacturaww.aspx`).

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

## 4b) Desde el 03-12-2026: se radica desde la Bandeja del motor (DS-31)

Yesid, 01-12-2026: «no me mande a subir nada a mano o desde otra parte que no sea en
la bandeja del motor» (G-59). Una glosa del Dispensario ya respondida en el motor se
radica en el SIMED desde su ficha de la Bandeja:

1. «Marcar radicada» → escriba el GI → **🧪 Ensayo sin guardar** la primera vez. El
   robot entra al SIMED, empareja cada objeción con su renglón del motor, llena la
   primera, toma el pantallazo y cierra sin «Confirmar». En el PC deja
   `ENSAYO_SIMED_<factura>_lo_que_va.txt` con el escrito de cada objeción.
2. **🤖 Radicar en SIMED (Dispensario)**. En cada objeción escribe el escrito del motor
   (solo letras y números, como lo pide el SIMED), aceptado 0, sube el PDF radicable
   y confirma. Después oprime el botón verde y espera el «Registro completado». La
   glosa queda radicada con el GI, el pantallazo y su carpeta.
3. Si el motor la dejó **NO LISTO**, «Radicar en SIMED» no la pide y la ventana muestra
   **🤖 Radicar igual en SIMED (Dispensario)**. El robot la radica igual, por decisión
   del gestor (G-79, 17-12-2026, HUS0000582761). La radicación y la auditoría anotan
   que salió NO LISTO y por qué. Lo que no se salta es que la glosa esté respondida y
   que cada renglón tenga su escrito.

Corre en el PC del HUS que tenga abierto el agente de bots (`AGENTE_BOTS.cmd`), con
`SIMED_USER` y `SIMED_PASSWORD` del punto 4. El robot es
`tools/radicar_glosas_simed.py`; también lo lanza «Radicar respuestas» (piloto de 1
factura, después el masivo).

Cómo empareja cada objeción del SIMED con su renglón del motor:
- primero, por el servicio que el SIMED muestra de cada objeción (su código, como 939403
  o 890444 para el 890444H del HUS, o su nombre completo). Cada objeción lleva el escrito
  de su servicio, si la plata de cada servicio cuadra al peso con la del motor. Si el
  mismo servicio tiene dos glosas con escritos distintos (la UCI con una CL0101 y una
  TA0101), desempata el código de la glosa, y si no se ve, el renglón que vale lo mismo.
  Si la grilla no deja ver el servicio, el robot abre la ventana de cada objeción sin
  escribir nada, lo lee ahí y la cierra sin «Confirmar». Si una ventana todavía está
  cargando, la lee otra vez. Si aun así hasta 6 objeciones no dicen su servicio, cada una
  va con el servicio al que le falta justo su plata, solo si hay una sola manera de que
  todos queden al peso (17-12-2026, 13:10: la #1 de la HUS0000582761, $ 1.369.390, era lo
  que le faltaba a la CL0101 de la UCI). (17-12-2026, HUS0000582761: el
  SIMED tenía 96 objeciones y el motor los 36 renglones del DGH; la terapia respiratoria
  eran 47 objeciones de $ 8.549 y 12 renglones de $ 35.951 y $ 6.342. Lo propuso Claude,
  G-75.);
- por el valor objetado («Vl Glosa Inicial»);
- si el Dispensario partió un renglón en varias objeciones y las partes suman
  exactamente su valor, cada parte lleva el escrito de su renglón (16-12-2026,
  HUS0000583503: 16 objeciones en el SIMED para 13 renglones);
- si dos renglones valen lo mismo y tienen escritos distintos, cada objeción va con el
  renglón de su lugar, pero solo si toda la plata cuadra en el orden del motor. Ese orden
  es el del detalle del DGH, que es el del SIMED (lo comprobó el bot de respuestas con la
  HUS557907 el 14-10-2026). Se usa con las partes desde el 17-12-2026 (la #7 y la #8 de la
  HUS0000583503) y con las objeciones uno a uno desde el mismo día. Lo propuso Claude
  (G-75).

No la radica el robot, y queda para una persona con el motivo, cuando:
- una objeción acepta plata: en el SIMED eso pide la nota crédito (DS-23);
- el SIMED y el motor no tienen las mismas objeciones y ni el servicio ni la plata dejan
  ver cuál va en cada una: el Dispensario pudo juntarlas (punto 12 de la sección 10), o
  hay renglones del mismo valor con escritos distintos y la plata no cuadra en el orden
  del motor. El motivo dice por qué no se pudo por el servicio y trae las dos listas con
  su plata. Lo que el robot leyó de cada objeción queda en
  `SIMED_<factura>_lo_que_dice_cada_objecion.txt`, en la carpeta de evidencias;
- una objeción ya está contestada en el SIMED;
- el escrito, limpio, pasa de 4.000 letras;
- la factura no está pendiente en el SIMED.

El camino de abajo (Excel + `responder_glosas_simed.py`) sigue sirviendo para un lote
que no está en el motor.

## 5) Pipeline de respuesta de glosas (2 pasos)

```
PDFs CRRP de Trámite de Objeción (uno por factura)
    │
    ├─ 1. extraer_respuestas_glosa.py
    │       → lee los PDFs y genera Excel con 1 fila por objeción
    │
    └─ 2. responder_glosas_simed.py
            → recorre cada factura, abre cada objeción y carga la respuesta
```

### Paso 1 — `tools/extraer_respuestas_glosa.py`

Lee uno o varios PDFs CRRP de "Trámite de Objeción" del HUS y produce un
Excel con UNA FILA POR OBJECIÓN.

Cada PDF representa una factura con N objeciones. El script extrae:

- N° de factura HUS.
- Para cada objeción: código (TA020, SO070, FA0203, RE9901, etc.), valor
  objetado, valor aceptado, servicio (ej. "734005 - LABORATORIO"), y el
  texto de "Observaciones:" como respuesta del HUS.

Flags:

- `--pdf <archivo>`: un solo PDF.
- `--carpeta <dir>`: carpeta con varios PDFs (uno por factura).
- `--salida <ruta>`: archivo `.xlsx` de salida.

Columnas del Excel generado:

| Columna | Uso |
|---|---|
| `Factura` | HUS0000XXXXXX |
| `# Objeción` | 1, 2, 3, ... |
| `Cód.` | código de la glosa (ej. TA020, FA0203) |
| `Servicio` | descripción del servicio glosado |
| `Valor Objetado` | valor que la EPS objetó. Si está, el robot lo compara con el «Vl Glosa Inicial» del SIMED antes de contestar (ver abajo) |
| `Valor Aceptado` | valor que el HUS acepta (típicamente $0 si rechaza) |
| `Detalle Respuesta` | texto del HUS, sanitizado (sin tildes/ñ) |

Después de generar el Excel, **revisarlo en Excel** y ajustar Aceptado/
Detalle si es necesario antes de pasarlo al responder.

### Paso 2 — `tools/responder_glosas_simed.py`

Bot Playwright que recorre las objeciones una por una en el portal SIMED:

1. **Login** (una sola vez).
2. Por cada factura del Excel:
   - Va a `glosasfacturaww.aspx` (Respuesta Glosa Rad. WEB).
   - Filtra por `# Factura`.
   - Click en el lápiz → abre "Glosas Factura".
   - Para cada objeción 1..N del Excel:
     - Si el Excel trae `Valor Objetado`, lo compara con el «Vl Glosa
       Inicial» de esa fila. Si no es el mismo, **no la contesta** y la
       factura no se envía (OBJECION_NO_CUADRA).
     - Click en el ícono de la fila → abre modal "Respuesta Glosa Ips Web".
     - Tab "Información Glosa": escribe el Aceptado **de una vez y lee lo
       que quedó** (si no es el valor del Excel, no confirma la objeción),
       deja vacío el campo NC del modal, escribe el Detalle Respuesta
       sanitizado **y lee lo que quedó**: si el portal lo cortó, no confirma
       (TEXTO_CORTADO). Un texto de más de 4.000 caracteres tampoco se
       escribe.
     - Tab "Soportes": sube el PDF de soporte + archivos del share. El
       botón «Iniciar subida» se busca por su letrero y, si no lo tiene, por
       su title y por la clase `start`. El 09-11-2026 el SIMED lo mostró sin
       letrero (un cuadrito azul), y el 19-10 el robot había avisado «Sin
       botón 'Iniciar subida' visible». El log dice con cuál lo encontró.
     - Click "Confirmar" del modal. Si la objeción acepta valor, compara el
       "Vl Aceptado" de la grilla con el Excel.
   - Click "Confirmar" del form principal.
   - Click botón verde (Enviar/Finalizar) → espera "Registro completado".
3. Genera reporte CSV con estado por factura.

**Facturas que aceptan valor (desde el 14-10-2026).** Hasta ese día el robot
solo había subido aceptados en 0. El primer lote con aceptaciones mostró dos
cosas:

1. El robot tecleaba el valor dígito por dígito y el campo del portal, que le
   pone los decimales apenas entra el primero, se tragaba el resto: 822.030
   quedó en 82, y 1.072.489 y 115.365 quedaron en 1. Ya no: ver arriba.
2. El portal no deja enviar una factura con valor aceptado sin su nota
   crédito. Al botón verde contesta «El valor reportado por el CUV ante el
   Ministerio de Salud 0.00, no corresponde al valor aceptado …». Esa nota
   **no va en «Facturas Conciliadas»** (no aparece ahí): va en esta misma
   pantalla «Glosas Factura», recuadro **«Nota Credito Rta Glosa»**, con su
   botón **«Soportes NC»**. La carga `cargar_soportes_simed.py --pantalla
   rta-glosa` (ver `CONTEXTO_DISPENSARIO_NOTAS.md`), después de que este robot
   deja las objeciones con el aceptado exacto.

**Los dos controles del 19-10-2026** (lote DISPENSARIO_RTA_16102026).
- *El orden de las objeciones.* El `# Objeción` del Excel sale del orden del
  detalle en el DGH. Que ese orden sea el del SIMED se comprobó una sola vez
  (HUS557907, 14-10). Si no lo fuera, el texto y el aceptado de una objeción
  quedarían en otra, y el portal no se daría cuenta, porque el total aceptado
  seguiría cuadrando con la nota. Por eso se compara el valor objetado.
- *El texto completo.* Hasta el 14-10 el texto más largo subido fue de 1.481
  caracteres; ese lote trae cuatro de 2.359 a 2.609. Si el campo del portal
  tiene un tope, el navegador corta el texto sin avisar.

Flags:

- `--excel <ruta>`: Excel generado por extraer_respuestas_glosa.
- `--soportes-glosa <dir>`: carpeta con `HUS<n>.pdf` (PDF de Trámite que se
  adjunta a cada objeción).
- `--indice <txt>`: TXT con rutas del share por factura (para soportes
  adicionales). Default: `D:\USUARIO CARTERA\Desktop\BUSCADOR_HUS\indice_facturas_HUS.txt`.
- `--solo HUS<n>`: 1 sola factura (piloto).
- `--todas`: todas las facturas del Excel.
- `--rehacer`: re-procesa objeciones marcadas como "ya contestadas".
- `--max-obj N`: piloto rápido — máx N objeciones por factura.
- `--sin-soportes`: solo carga texto + fecha, NO sube PDFs. Mucho más rápido
  y evita que la subida trabe el cierre del modal.
- `--con-cabeza`: browser visible (default headless).
- `--lento`: slow-motion 300ms (debug).
- `--reporte <csv>`: CSV de salida.

### Estados posibles del reporte

| Estado | Significado |
|---|---|
| OK | "Registro completado": enviada, con pantallazo de evidencia |
| NO_CONFIRMADA | se pulsó el botón verde y el portal no mostró mensaje, o dijo «Registro completado» sin que se pudiera confirmar que subieran los soportes de alguna objeción (el detalle dice cuáles). **No es enviada:** mírela en el SIMED antes de volver a correrla. Hasta el 27-11-2026 el primer caso salía `OK_SIN_DIALOGO` y el radicador la daba por radicada |
| SIN_INTENTAR | el lote se cortó (la sesión no volvió) antes de llegar a esta factura: no se envió nada; se puede volver a correr |
| NO_PENDIENTE | "Factura no está en pendientes": ya estaba enviada |
| SIN_PENDIENTES | todas sus objeciones ya estaban contestadas; **no** se pulsó el botón verde |
| PENDIENTES: <texto> | el portal dice que quedan glosas sin contestar |
| FALTA_NC: <texto> | acepta valor y el portal no ve la nota crédito: cargarla con `--pantalla rta-glosa` |
| NC_NO_CUADRA: <texto> | hay nota, pero su valor no es el aceptado de la factura |
| VALOR_ERRADO | una objeción quedó guardada con otro aceptado; no se envió. Corregir a mano o con `--rehacer` |
| OBJECION_NO_CUADRA | una objeción del SIMED tiene otro valor objetado que la del Excel; no se contestó ni se envió. Revisar el orden de las objeciones y si el DGH juntó glosas (punto 12 de la sección 10) |
| TEXTO_CORTADO | el portal cortó el texto de una objeción (o tiene más de 4.000 caracteres); no se confirmó ni se envió. Acortarlo en el Excel |
| PILOTO_PARCIAL | corrida con `--max-obj`: no se envía |
| SIN_SOPORTES | se pidieron soportes y la factura no tiene |
| MENSAJE: <texto> | otro mensaje del portal, tal cual |
| ERROR | excepción no clasificada (ver `debug_screenshots\`) |

## 6) Reglas críticas

- El bot detecta automáticamente si una objeción ya está contestada
  (`span FCTOBJEST == "Contestado"`) y la omite (a menos que pases `--rehacer`).
- El bot escanea **hasta 12 páginas** de la grilla buscando cada objeción
  por su número exacto. Si no la encuentra, marca como "no hallada".
- **El portal del DMBUG puede CONSOLIDAR objeciones**: el PDF de Trámite
  puede traer N objeciones pero el portal solo mostrar M (con M < N) si el
  DMBUG agrupó por servicio. Caso real: HUS513270 traía 17 objeciones (4
  TA010 separadas con valores $615k+$184k+$1107k+$123k) y el portal mostró
  14 con la #14 consolidando esos 4 valores en $2,029,500. Las 3 "no
  halladas" no faltaban — estaban sumadas.
- **Verificación matemática para confirmar consolidación:** sumar las
  objeciones "no halladas" y comparar con el valor de la última objeción
  del portal. Si coincide, está OK.
- El modal "Mensajes" tras Confirmar puede demorar; el bot usa retries de 2
  intentos antes de fallar. Si falla, marca como "modal no cerró" y reintenta.
- Si el portal muestra "esta objeción ya tiene soportes cargados", el bot
  salta la re-subida (idempotente).

## 7) Estado actual del último lote (al cerrar el chat anterior)

**Lote del 22/06/2026** (8 facturas, 24 objeciones totales):

| Factura | Objeciones | Estado |
|---|---|---|
| HUS0000512599 | 1 | ✅ OK (piloto) |
| HUS0000512914 | 1 | ✅ OK |
| HUS0000512938 | 1 | ✅ OK |
| HUS0000513090 | 1 | ✅ OK |
| HUS0000513270 | 17 | ✅ OK (14 respondidas — las 3 últimas TA010 las consolidó el portal en la #14) |
| HUS0000513485 | 1 | ✅ OK |
| HUS0000513998 | 1 | ✅ OK |
| HUS0000514285 | 1 | ✅ OK |

**Tiempo total:** 26.9 minutos. **Resultado:** 7 facturas subidas + 1
NO_PENDIENTE (la del piloto ya estaba cerrada).

**Archivos:**

- PDFs Trámite: `D:\USUARIO CARTERA\Documents\GLOSAS_2026\DISPENSARIO_22-06\SOPORTES\`
- Excel respuestas: `D:\USUARIO CARTERA\Documents\GLOSAS_2026\DISPENSARIO_22-06\respuestas_glosa.xlsx`
- Reporte: `D:\USUARIO CARTERA\Documents\GLOSAS_2026\DISPENSARIO_22-06\rep_glosa.csv`

## 8) Próximos pasos pendientes

No hay tareas en curso. Cuando llegue el próximo lote:

### Receta estándar

```powershell
# Variables del lote
$baseGlo  = "D:\USUARIO CARTERA\Documents\GLOSAS_2026\DISPENSARIO_<fecha>"
$soportes = "$baseGlo\SOPORTES"
$excelResp = "$baseGlo\respuestas_glosa.xlsx"
$indice   = "D:\USUARIO CARTERA\Desktop\BUSCADOR_HUS\indice_facturas_HUS.txt"

# 1. Descomprimir el ZIP con los PDFs (verificar el path real del ZIP en Downloads)
New-Item -Force -ItemType Directory $soportes | Out-Null
Expand-Archive -Path "D:\USUARIO CARTERA\Downloads\<NOMBRE>.zip" -DestinationPath $soportes -Force
Get-ChildItem $soportes   # listar los PDFs HUS<n>.pdf

# 2. Generar Excel desde los PDFs de trámite
cd C:\motor-glosas\repo
py tools\extraer_respuestas_glosa.py --carpeta $soportes --salida $excelResp

# 3. Revisar el Excel y guardar (ajustar Valor Aceptado o Detalle si hace falta)
Start-Process $excelResp

# 4. Piloto con la factura más chica
py tools\responder_glosas_simed.py `
  --excel $excelResp --soportes-glosa $soportes --indice $indice `
  --solo HUS<n> --con-cabeza --reporte "$baseGlo\rep_piloto.csv"

# 5. Si el piloto pasa OK, masivo
py tools\responder_glosas_simed.py `
  --excel $excelResp --soportes-glosa $soportes --indice $indice `
  --todas --reporte "$baseGlo\rep_glosa.csv"
```

### Si el lote es solo texto (sin subir PDFs por objeción)

```powershell
py tools\responder_glosas_simed.py --excel $excelResp --todas --sin-soportes `
  --reporte "$baseGlo\rep_glosa_sin_sop.csv"
```

## 9) Comandos de diagnóstico útiles

### Ver cuántas objeciones detectó por factura el extractor

El log del paso 1 muestra una línea por PDF tipo:

```
HUS512599.pdf → factura HUS0000512599: 1 objeciones, total objetado $38,200
HUS513270.pdf → factura HUS0000513270: 17 objeciones, total objetado $2,171,612
```

Si una factura debería tener N objeciones según el PDF y el script reporta
M ≠ N, hay un bug en la regex o el PDF cambió de formato. Pedir al
asistente que revise `RE_BLOQUE` en el código.

### Ver el reporte por estado

```powershell
$rep = "D:\USUARIO CARTERA\Documents\GLOSAS_2026\DISPENSARIO_<fecha>\rep_glosa.csv"
Import-Csv $rep | Group-Object estado | Format-Table Name, Count -AutoSize
Import-Csv $rep | Where-Object { $_.estado -ne "OK" } | Format-Table factura, estado, detalle -AutoSize
```

### Verificar visualmente qué muestra el portal para una factura

Si el bot reporta "X objeciones no halladas en la grilla del portal":

1. Abrí el portal manualmente.
2. Busca la factura en `glosasfacturaww.aspx`.
3. Click en el lápiz.
4. Mirá cuántas filas tiene la grilla "Respuesta Glosa Ips".
5. Si el portal tiene menos objeciones que el PDF, probablemente las consolidó
   (sumar los valores de las "no halladas" y comparar con el valor de la
   última objeción del portal para confirmar).

### Matar python colgado

```powershell
Stop-Process -Name python, py -Force -ErrorAction SilentlyContinue
```

## 10) Reglas que el asistente NO debe romper

1. **NUNCA confundir SIMED con COOSALUD** o este flujo con el de cargue de
   notas crédito (otra guía).
2. **NUNCA commitear passwords ni usuarios.** Solo en env vars.
3. **NUNCA incluir el identificador del modelo en commits, PRs, código
   pusheado.**
4. **Antes de un masivo, SIEMPRE pasar por un piloto** (`--solo HUS<n>
   --con-cabeza --max-obj 1`) para verificar que el portal acepta el formato
   y los selectores siguen vigentes.
5. **No asumir que "no hallada" es error.** Verificar matemáticamente si el
   portal consolidó objeciones (sumar valores).
6. **No matar procesos** sin confirmar (excepto si el usuario lo pidió o
   están colgados >10 min).
7. **Cuando el usuario diga "SUBE LAS RESPUESTAS",** chequear primero si el
   asistente realmente puede hacerlo (no tiene acceso al portal ni al
   Windows) y, si no, dar el comando para que el usuario lo corra.
8. **El portal del DMBUG NO siempre tiene `RE9901`** como código de respuesta
   válido — depende del tipo de glosa. Si el dropdown rechaza el código del
   Excel, mirar qué códigos ofrece el portal y ajustar el Excel.
9. **Directriz del 03-09-2026 — las CL médicas/mixtas NO las responde el bot.**
   Si la glosa es de tipo Médica o Mixta y el servicio tiene causal `CL`, el
   generador (`gen_lote.py`) la omite del cargue y la aísla en la hoja
   **"PARA GESTION MEDICA"** del mismo Excel: esas quedan a gestión manual del
   equipo médico. La razón: cuando el equipo médico revisa y acepta la glosa,
   debe cruzar una nota crédito — y una respuesta genérica ya cargada por el
   bot impide ese cruce y daña la conciliación. Las objeciones excluidas
   conservan su número de la grilla, así el robot responde las demás sin
   correrse de fila.
10. **Desde el 26-10-2026 `gen_lote.py` no nombra el contrato 440 (DS-09).**
    Las glosas de tarifas defienden la tarifa institucional (Resoluciones HUS
    054 y 124 de 2026) y van sin una sola cifra (DS-08). Si la entidad alega
    que no hay acuerdo de voluntades, va el texto del área, literal
    (`app/services/acuerdo_de_voluntades.py`). Las de factura de compra de un
    dispositivo van con el texto del 17-09 (DS-10, `app/services/factura_de_compra.py`).
    Para un lote con servicios hasta el 30-07-2026 se agrega `--con-contrato`,
    que vuelve a citar el contrato. Ese mismo día se corrigió también a qué
    plantilla va cada glosa, en los dos modos: la liquidación de procedimientos
    por la misma vía, el «no lugar a cobro» por inclusión, el paciente
    remitido y el «además MVC» que se contesta aparte. El Excel trae dos hojas
    más:
    - **PARA CONFIRMAR**: lo que el texto del 17-09 no puede dar por cierto
      (lo objetado no es el precio del Anexo 9, el insumo FMQ sin el acto de
      Costos —P-24—, la observación dice algo más). Por DS-04 sube igual: se
      mira antes de correr el robot. El espacio para el acto de Costos nunca se
      sube; en su lugar va la plantilla del motor, y el texto del 17-09 queda en
      la hoja.
    - **CONTROL**: todas las objeciones del export, con la plantilla y la hoja
      a la que fueron, para cuadrar el lote al peso. En «Aviso» marca las que
      están en PARA CONFIRMAR y las facturas que Cartera tiene como DEVOLUCIÓN
      y el DGH como glosa.

    Cuatro ajustes del 23-11-2026 (lote ENTREGA_GLOSAS_YESID):
    - «CONTRATO VF 440 DE 2025», como lo escribe el Dispensario, ya cuenta
      como valor tomado de otro documento, igual que «CONTRATO 440».
    - Si la entidad paga solo una parte de un dispositivo porque dice que es
      reutilizable, la plantilla de dispositivos contesta eso. No afirma que
      sea de un solo uso, porque nadie lo cotejó.
    - Una glosa FA ya no sale como tarifa por el encabezado que antepone el
      DGH («PRESENTAN DIFERENCIAS CON LAS CANTIDADES…»). En un código que no
      es TA, las palabras de tarifa se buscan en lo que escribió la entidad.
      La glosa que cuestiona el código facturado («NO GUARDA
      CORRESPONDENCIA», «SE SOLICITA ACLARACIÓN DEL PROCEDIMIENTO FACTURADO»)
      tiene su plantilla, que no niega la historia clínica. Queda además en
      la hoja **CONFRONTAR CON LA HC**.
    - El texto del medio de contraste (plantilla INSUMO_MEDICAMENTO) va solo
      cuando la glosa o el servicio son de contraste («CONTRASTE», el
      iobitridol, el iohexol, el gadolinio…). A cualquier otro medicamento le
      va un texto que no lo nombra. Si la entidad alega precio, la glosa es
      de tarifa aunque el encabezado de la FA0701 diga «MEDICAMENTOS…
      CANTIDADES».
11. **Las facturas que las médicas ya trabajaron en el DGH (DS-28).** No van
    en el masivo del Ing., ni las que contestaron completas ni las parciales.
    Las completas suben al SIMED con el texto de la médica (DS-27). Las
    parciales esperan a que se complete el trámite y a la nota crédito.
12. **El DGH junta glosas que el SIMED tiene por separado (23-11-2026).** En
    el lote del 23-11, 5 facturas frenaron en el robot con
    OBJECION_NO_CUADRA: donde el SIMED tiene dos glosas de $11.526, el DGH
    trae un concepto de $23.052, y las demás objeciones quedan corridas un
    número. La observación de ese concepto trae una copia por glosa
    (separadas por `_x000D_`), cada una con su «$valor» al final.
    - Si esos valores suman exacto el del concepto, `gen_lote.py` pone cada
      copia en su propia fila, con su valor, en el orden en que vienen, y las
      siguientes se corren de número, como en la grilla. Las CL de las
      médicas se reparten igual en PARA GESTION MEDICA, porque también ocupan
      su lugar en la grilla. En CONTROL, «Aviso» dice de qué concepto del DGH
      sale cada parte, y el dump lo guarda en `concepto_dgh`.
    - Si no suman exacto, o alguna copia no trae valor, el concepto va entero
      y «Aviso» lo dice. Si en el SIMED son varias, el robot frena la factura
      con OBJECION_NO_CUADRA y se arma su Excel con las fotos de la grilla,
      como el 23-11.
    - El masivo del Ing. no cambia: va por concepto del DGH.

    Con las 5 facturas del 23-11 (HUS0000570851, 570858, 573903, 573876 y
    573454), el Excel sale ahora igual a la grilla del SIMED. Las otras 51
    facturas del lote salen idénticas.
13. **Lo que enseñó el lote DETALLE del 30-11-2026** (25 glosas, 23 facturas):
    - **El export DETALLE trae 9 columnas**, sin la entidad. `gen_lote.py` no
      adivina la entidad (DS-01): para y pide `--todas-del-dispensario`, y el
      resumen deja escrito que se tomaron todas como del Dispensario. El
      ValorObjecion de la objeción ya no hace falta.
    - **«LISTADO DE PRECIOS»** cuenta igual que «LISTA DE PRECIOS». Un insumo
      FMQ con esa glosa sube con la plantilla del motor y queda en PARA
      CONFIRMAR, con el aviso del numeral 2.8.8 de la Res. 1885 de 2024 y del
      acto de Costos (P-24).
    - **La SO61 por la fecha del RIPS** frente a la factura electrónica tiene
      su plantilla (RIPS_FECHA, DS-29). Cita la Res. 948 de 2026 y la 2275 de
      2023 para lo prestado antes del 14-05-2026. No afirma lo que dice el
      RIPS (MG-03): lo ofrece. Cualquier otra SO61 sigue en la de soporte.
    - **«ADICIONAL SE GLOSA MAYOR VALOR»** es un segundo motivo, como «ADEMÁS
      MVC»: se contesta sin cifras.
    - **El levantamiento se pide una sola vez (DS-30).** Las plantillas de
      soporte, pertinencia, procedimiento independiente y medio de contraste
      lo pedían en su último renglón, y el cierre lo volvía a pedir. Queda el
      del cierre.

## El bot RPA del paquete GI (`bot_lote_dispensario.py`, 04-09-2026)

Orquesta el lote completo en un solo comando (pide el GI en pantalla):

    py tools\glosas_dispensario\bot_lote_dispensario.py --excel "D:\...\GLOSAS_X.xlsx"

1. Crea `D:\USUARIO CARTERA\Documents\<GI>\soportes`.
2. Genera las respuestas con `gen_lote.py` (hereda la directriz CL).
3. Recorre **una sola vez** las carpetas de radicación de `Y:` y arma el
   índice de soportes por factura, para copiar el PDF de cada una a
   `soportes`. Las carpetas vienen así:

       Y:\9.SEPTIEMBRE - SOPORTES RADICACION\DISPENSARIO\LILIANA\
           ENV-233972-OK\HUS552002\FEV_900006037_HUS552002.pdf

   o sea, una carpeta por factura con varios soportes adentro. El bot escoge
   el archivo `FEV_...` (la factura electrónica, que es la que trae el detalle
   del cobro) y, si no está, cualquier otro soporte de esa carpeta. Entre
   meses manda el más reciente.
4. Lee cada PDF con la cascada pdfplumber → PyPDF2 → OCR
   (`extraer_factura_pdf.py`) y ancla a la respuesta SOLO lo que se leyó
   (paciente y valor total). Nada leído = nada agregado.
5. Cruza cada glosa de tarifas con el tarifario del contrato 440
   (`tarifario_440.py`: anexo 6.2 de servicios por CUPS/código IPS y anexos
   de medicamentos por CUM) y cita la tarifa pactada exacta; sin
   coincidencia no cita nada.
6. **COTEJO DE COBRO** (ver abajo): compara lo que de verdad se facturó
   contra lo pactado y escribe el veredicto y la respuesta sugerida.
7. Corre el robot del portal (`--piloto HUS...` primero, siempre) y deja las
   evidencias de la corrida en `<GI>\<GI>.pdf`. Desde el 23-11-2026 (G-53) sale
   como el GI-33-5738-2026: una carátula con el GI, cuántos pantallazos trae y la
   fecha, y al pie de cada hoja el GI, la factura y «Página N de M». Antes se
   llamaba `<GI>_EVIDENCIAS.pdf` y no tenía carátula ni pie. Si en la carpeta
   ya había un `<GI>.pdf` (el de `armar_gi_notificacion.py` o el del oficio),
   no se pisa: queda como «`<GI>` (anterior AAAAMMDD HHMMSS).pdf».

Con `--sin-cargue` prepara todo (carpeta, soportes, Excel enriquecido) sin
tocar el portal. **Desde el 26-10-2026 (DS-09), sin `--con-contrato` el bot no
agrega el párrafo tarifario ni el de cada escenario del cotejo**, porque citan
el contrato 440. Sí agrega lo leído en el PDF, menos en los escritos que
defienden la tarifa, que van sin cifras (DS-08), y nunca toca el texto del
17-09. El cotejo queda en la hoja solo como consulta, y `--redactar-aceptacion`
solo se acepta con `--con-contrato`. Con `--con-contrato` (servicios hasta el
30-07-2026) vuelve a citar el contrato. Los tarifarios se pasan con `--tarifario-servicios` y
`--tarifario-medicamentos` (por defecto busca en
`D:\USUARIO CARTERA\Documents\TARIFARIO_440\`).

## El COTEJO DE COBRO (`cotejo_tarifa.py`, 04-09-2026)

Responde la pregunta que importa cuando la EPS glosa por mayor valor cobrado:
**¿de verdad estamos cobrando de más, y de cuánto?** El bot compara el valor
que leyó en el PDF de la factura contra la tarifa pactada en el anexo del
contrato 440 y escribe al lado de cada respuesta siete columnas nuevas:
VALOR FACTURADO (PDF), TARIFA PACTADA (440), DIFERENCIA, ¿SOBRECOBRO?,
VALOR SUGERIDO A ACEPTAR, RESPUESTA SUGERIDA y FUENTE DEL COTEJO. Lo que hay
que decidir queda además en la hoja **"COTEJO DE COBRO"**, que es el paquete
de trabajo del auditor, y en el archivo `cotejo_cobro_<GI>.json`.

Los veredictos:

| Veredicto | Qué significa | Qué sugiere |
|---|---|---|
| `SIN COTEJO` | no se leyó el PDF, el código no está pactado, o la línea trae varios valores y no se sabe cuál es el unitario | nada: revisar a mano |
| `COBRO A TARIFA` | lo facturado es exactamente lo pactado (± $2 de redondeo) | no aceptar, la glosa es infundada |
| `COBRO POR DEBAJO DE LO PACTADO` | se facturó menos que la tarifa | no aceptar |
| `MAYOR VALOR VERIFICADO` | se cobró de más y es un caso aislado | aceptar la diferencia (o lo objetado, lo que sea menor) |
| `MAYOR VALOR POR VIGENCIA` | se cobró de más, pero la misma diferencia porcentual se repite en el lote | no aceptar: sustentar con la resolución de tarifas del año |

Ese último veredicto es el que evita el error caro. En el lote del 04-09-2026,
24 facturas venían al 7% sobre el anexo y 19 al 31,25%: eso no es un error de
cobro, es la actualización de tarifas de la vigencia 2026 que los **parágrafos
3 y 4 del contrato 440** prevén (SOAT 2026 menos 20%, y para las tarifas
propias de la ESE un modificatorio que reconoce el incremento del año). Un
cotejo ingenuo habría sugerido aceptar glosas en todo el lote.

**El bot nunca acepta solo.** El Excel del cargue conserva `Valor Aceptado` en
0 y `RE9901`: la columna es una sugerencia para que el auditor decida y, si
acepta, la escriba él. Aceptar una glosa es decisión del hospital, y además
tiene que poder cruzar la nota crédito (misma razón de la directriz CL).

### La redacción sigue al cotejo

El argumento de cada respuesta lo dicta el veredicto, con **las mismas cifras
que el cotejo verificó** (el texto no recalcula nada, así no puede contradecir
a las columnas):

| Escenario | Cómo queda redactada la respuesta |
|---|---|
| **Cobro a tarifa** | «AL REVISAR EL SOPORTE *archivo*, SE EVIDENCIA LA ATENCION DEL USUARIO *paciente*. EL VALOR FACTURADO DE *valor* POR EL SERVICIO *cups descripción* CORRESPONDE A LA TARIFA PACTADA EXACTA EN EL CONTRATO 440, POR LO QUE LA CAUSAL DE GLOSA ES INFUNDADA.» |
| **Vigencia 2026** | «VERIFICANDO LA FACTURA *archivo* DEL USUARIO *paciente*, EL VALOR COBRADO DE *valor* POR EL SERVICIO *cups descripción* REFLEJA LA ACTUALIZACION DE TARIFAS DE LA VIGENCIA 2026 CONTEMPLADA EN LOS PARAGRAFOS 3 Y 4 DEL CONTRATO 440 (MODIFICATORIO Y RESOLUCION TARIFARIA), DOCUMENTOS QUE SE REMITEN. EL COBRO ES CONTRACTUALMENTE VALIDO.» |
| **Sobrecobro real** | «VALIDADO EL SOPORTE *archivo* DEL USUARIO *paciente*, LA TARIFA PACTADA PARA EL CODIGO *cups* ES DE *tarifa* Y SE FACTURO *valor*. SE ACEPTA LA GLOSA POR EL MAYOR VALOR COBRADO DE *diferencia*, Y SE SOLICITA EL LEVANTAMIENTO DE LOS *resto* RESTANTES.» |

Fuera de esos tres casos (sin cotejo posible, o cobrado por debajo de lo
pactado) manda la redacción prudente de siempre: cita el PDF y el anexo, pero
**no proclama cifras que no se cotejaron** (la lección del caso HUS0000542497).

Lo que se lee del PDF entra tal cual —archivo, paciente, valor— y lo que no se
pudo leer sencillamente no se menciona. El servicio se nombra con el código y
la descripción del export, no con la fila cruda del PDF: esa lleva cantidades
y valores sueltos que dentro de la frase se leen como un error, y queda en la
columna FUENTE DEL COTEJO, que es donde sirve.

**El texto del sobrecobro no se sube solo.** Como acepta una glosa, por
defecto no entra en la respuesta que se carga al portal: queda en la columna
RESPUESTA SUGERIDA y en la hoja de trabajo. Para que sí entre, el auditor
corre el bot con `--redactar-aceptacion`.
