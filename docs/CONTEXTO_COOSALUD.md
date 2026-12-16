# Contexto HUS COOSALUD — Guía para iniciar un nuevo chat

> **Cómo usar este archivo:** pegá su contenido completo como primer mensaje en
> un nuevo chat de Claude Code y el asistente va a tener todo el contexto del
> proyecto para retomar el trabajo de COOSALUD desde donde quedó.

---

## 1) Quién soy y qué hago

- Soy auditor de cartera del **Hospital Universitario de Santander** (HUS,
  NIT 900006037-4), Bucaramanga, Colombia.
- Mi tarea acá: **responder glosas masivas** que la EPS COOSALUD impone a las
  facturas del HUS.
- Trabajo en Windows con PowerShell.

## 2) Plataforma

- COOSALUD usa el portal **vco.ctamedicas.com**.
- **NO es lo mismo que SIMED.** SIMED es para Dispensario Médico Bucaramanga
  (otra plataforma, otra guía). Si en alguna respuesta mezclás COOSALUD con
  SIMED es un error: pedíme aclaración antes de tipear comandos.

## 3) Repositorio de scripts

- **Path local en Windows:** `C:\motor-glosas\repo` (desde el 15-09-2026; la
  vieja `C:\temp-notas` quedó vacía).
- **Repo:** `motor-glosas-hus`, rama principal `motor-glosas`.
- Para actualizar el PC: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, con ningún bot corriendo). Nunca `git pull` a mano.

## 3.0) DESDE EL 03-12-2026, EL PAQUETE SE HACE EN EL MOTOR («Subir Excel»)

Yesid aprobó que todo esto viva en el motor (CO-32): «lo aprueba y que todo esto no sea
aparte que se integre bien con lo que ya tenemos hoy en el motor». Las reglas de la
sección 3.1 siguen valiendo; ahora las aplica el motor, en la página del paquete, sin
consola:

1. **El paquete.** En «Subir Excel», en la misma casilla del libro de Cartera, se sube el
   ZIP de VCO con la hoja de Cartera del día (CO-04) y la fecha del cargue (G-01). El
   motor organiza en lotes de 300, consolida, arma la planilla de VCO y la revisa contra
   el portal y con el lector del robot. También saca los plazos, las listas, el piloto,
   los SOPORTES, la CALIDAD y el LEEME. Si falta la hoja, la planilla no sale y la página
   lo dice. Con «Volver a armar» se arma de nuevo con la hoja, sin subir otra vez el ZIP.
2. **Contestar en VCO.** «Mandar el piloto a VCO» lo deja en la cola de Lotes y el robot
   del PC lo contesta. Revisado el piloto en el portal, «Mandar el resto» (CO-10).
3. **OBJECIONES para DGH.** «Buscar la base en el PC» (el robot la busca en Descargas,
   el Escritorio y Documentos) o «Subir la base». Sale un OBJECIONES por lote de 300 con
   el verificador, y el de un lote en ROJO no se baja (CO-24). Si DGH devuelve errores,
   se sube su Excel y sale otra vez el archivo completo (DGH-01).
4. **MASIVO para el Ing.** Con el export de SEGUIMIENTO de DGH sale el MASIVO, de a 400
   facturas, y el correo listo para copiar (CO-25 a CO-30).
5. **El GI y su carpeta.** Se escribe el GI, que se usa tal cual (G-19), y se oprime
   «Armar la carpeta del GI en el PC». El robot arma SOPORTES y el PDF en Documentos y le
   cuenta al motor cuáles facturas quedaron sin pantallazo (CO-31). Desde el 09-12-2026
   (G-73):
   - **Nombre corto (P-242).** En SOPORTES cada pantallazo va con el prefijo y el número
     de la factura, `HUS570247.png`, y no con el nombre del robot.
   - **No pisa otro paquete (P-11).** Si la carpeta de ese GI ya es el paquete de otras
     facturas, el robot no la toca, dice de cuáles es y da el comando para armarlo en otra
     carpeta. Así fue el 07-10 con el GI-33-5531-2026 del Dispensario.
   - **La copia a Z: (P-12).** Sigue a mano, en esta ruta:
     `…\2026\RESPUESTA GLOSAS (GI-GR-DEV)\<mes del cierre en VCO>\COOSALUD\RESPUESTA GLOSA INICIAL\<GI>\SOPORTES`
     (como el GI-33-5595-2026). Los bots que entran a esas carpetas lo hacen por la letra
     `Z:\`, o, si no está la letra, por `\\?\UNC\Prime\…`. Escrita `\\Prime\…`, la ruta de
     un pantallazo llega a 261 letras, Windows no pasa de 259 y no lo ve.
6. **Guardar en el PC.** Deja todo junto en `Documents\COOSALUD <fecha del cargue>`
   (CO-02). El motor guarda solo los últimos 30 paquetes: la copia del PC es la que queda.
6.1. **La bandeja del motor (P-300).** «Anotar en la bandeja» le pone a cada concepto del
   MASIVO que está en la bandeja el mismo código y el mismo texto que fueron a VCO. No toca
   lo que ya tiene escrito, ni la calidad a tiempo sin texto (de las médicas). La glosa del
   libro queda RESPONDIDA cuando todos sus conceptos tienen respuesta. Con el GI y el
   pantallazo de cierre de VCO de la factura, queda radicada ante la entidad con esa fecha
   y sale del reloj de Vencimientos. Sin pantallazo no se inventa la fecha.
7. **Lo suelto** está en el Centro de robots: facturas por régimen, «¿Se subió, y en qué
   GI?», el índice de soportes (agregar meses y revisar antes del portal) y el MASIVO de
   facturas sueltas («Trámites masivos en DGH»).

Lo que todavía no hace: no hay «Ajustes» para la carpeta del PC (se cambia en la ficha del
robot), y la copia de la carpeta del GI a Z: sigue a mano (P-12).
Falta el primer paquete real (mandamiento 12). El detalle está en
`bitacora/2026-12-03_0847_coosalud-en-el-motor-el-mapa-y-la-propuesta.md`.

## 3.1) PAQUETE NUEVO: lo que se entrega SIEMPRE, sin volver a preguntar

Fijado el 09-10-2026, a pedido de Yesid: «que lleves una línea de todo el
trabajo… y no tenga que perder el tiempo volviendo a pedir cosas que ya sabe
cómo se hacen». Cuando llega un ZIP del portal («hacerle todo como siempre»):

1. **Organizar y consolidar** con `organizar_cargue_masivo_coosalud.py` (entra
   solo en los zips anidados) y `consolidar_coosalud.py --fecha <día del
   cargue> --glosas-y-devoluciones "<hoja de Cartera del día>"`. La
   extemporaneidad sale de esa hoja (GLOSAS_Y_DEVOLUCIONES, hoja INICIAL): la
   FECHA RADICACION del hospital y los DIAS RADICACION VS RECEPCION, tal cual
   (CO-04, 13-10-2026). Nunca de la radicación del portal VCO, que en las
   facturas viejas o devueltas es la del cargue en VCO: así el paquete del
   09-10 se contestó en VCO con RE9901 cuando las 379 pasaban de 20 días.
   Si una factura no está en esa hoja, se le pide en una línea (CO-04). Con
   el LOTE 03 (19-10-2026) y con el paquete del 09-11-2026 él mandó sacar la
   radicación de la BD de Cartera; se saca con `tools\sacar_de_bd_radicacion.py`.
   El 09-11 escogió contar desde esa radicación hasta la fecha de cada glosa
   («Fecha de cada glosa») y el 11-11 lo cambió a la recepción del paquete.
   **Desde el 09-12-2026 (P-172, G-73): «Siempre hasta la recepción del
   paquete»**, para los paquetes que siguen (el LOTE 03 se deja como salió).
   La factura sin la cuenta de la hoja (no está, o está sin días ni FECHA
   RECEPCION, como la de la BD) se cuenta desde su radicación hasta esa
   recepción. Es `--recepcion-paquete DD/MM/AAAA` en `consolidar_coosalud.py` y
   en `respuesta_tramites_dgh.py`; sin ella, la FECHA RECEPCION que más se
   repite en la hoja para las demás facturas del paquete, y el bot dice cuál
   tomó. El paquete del motor hace lo mismo con los libros de Cartera. La
   decisión está en el registro (P-172), y el detalle está en
   `tools/README_consolidar_coosalud.md`.
2. **Avisar de una vez los plazos** del hospital: 15 días hábiles desde cada
   glosa, con festivos. Agrupar las facturas por su glosa que vence primero:
   vencidas, vencen hoy, vencen en los próximos días.
3. **Planilla única para VCO**: `RESPUESTAS GLOSAS COOSALUD <DD-MM-AAAA>.xlsx`
   (los lotes juntos, hoja BASE). Verificarla glosa por glosa contra los
   archivos del portal y con el lector del bot. Entregarla con:
   - las listas por plazo, para correr 4 ventanas a la vez;
   - el piloto, que es una factura pequeña sin calidad ni soportes;
   - la lista de las facturas con SOPORTES;
   - el Excel de CALIDAD para las médicas.
4. **OBJECIONES de recepción para DGH, con todos los códigos de DGH**:
   - Hace falta la base SERVICIOS FACTURADOS. **No se le pregunta al
     auditor cuál ni dónde está.** Las bases viven en el PC de cartera, y
     los archivos que se suben a un chat no quedan para el siguiente. Se le
     da SIEMPRE este comando, en PowerShell, sesión normal, sin
     administrador. `$d` es la carpeta donde quedó el TXT con las facturas
     del paquete, y se escribe con su ruta real:

     ```
     cd C:\motor-glosas\repo
     py tools\filtrar_base_dgh.py --buscar --lista "$d\FACTURAS_399_PARA_BASE_DGH.txt"
     ```

     El script recorre Descargas, Escritorio y Documentos con sus
     subcarpetas. Cada factura sale de UNA sola base: la del archivo más
     nuevo que la trae completa. Deja `BASE_DGH_<nombre de la lista>.xlsx`
     junto a la lista, con la hoja ORIGEN, que dice de qué base salió cada
     factura y qué otras bases la traen. Si una factura viene distinta en
     dos bases, lo avisa en pantalla y la marca «NO: REVISAR». Eso se le
     pasa al auditor tal cual, porque es decisión suya. Lo único que se le
     pide al auditor es subir ESE archivo.

     Nunca se juntan varias bases a mano en una sola. El 09-10-2026 se
     juntaron el export del 15-09 y el del 22-09, y 54 servicios quedaron
     dos veces: uno con el código viejo del insumo (FMQ0463) y otro con el
     nuevo (FMQ3370-1). 25 renglones del OBJECIONES salieron con el viejo.

     Este comando funciona en el PC cuando el cambio llega a la rama
     principal y se corre `tools\autodeploy_motor_local.cmd YA`. Antes de
     eso, el PC no tiene `--buscar`.

     La memoria de qué factura trae cada base queda en el PC, en
     `%LOCALAPPDATA%\MotorGlosas\catalogo_bases_dgh.json`. La primera vez
     tarda unos minutos por base; después solo lee las nuevas.
     `--ver-catalogo` muestra qué bases hay y qué rango trae cada una. Para
     las facturas que no encuentra, dice por qué faltan y qué rango hay que
     bajar de DGH.
   - Bases que había en el PC el 09-10-2026, como referencia (el comando de
     arriba las halla solo):
     - `D:\USUARIO CARTERA\Downloads\DGReport2025coosalud.xlsx`: facturas
       de 2025, de HUS347108 a HUS364813;
     - `D:\USUARIO CARTERA\Desktop\CARGUE MASIVO COOSALUD\SIN_CLASIFICAR\
       SERVICIOS FACTURADOS COOSALUD DGH.xlsx`: 77 MB, de HUS355610 a
       HUS533273, recortada (1.048.000 filas). De ahí salieron 11 de las 12
       facturas que no estaban en la primera base del paquete del 09-10;
     - `D:\USUARIO CARTERA\Documents\COOSALUD 15-09-2026\CARGUE MASIVO
       COOSALUD 15SEP\DGReport.xlsx`: de HUS520760 a HUS558165;
     - `D:\USUARIO CARTERA\Downloads\DGReport.xlsx`: 86 MB, va de HUS377248
       a HUS558165, recortada.

     HUS356346 no está en ninguna de esas bases. Hay que buscarla en DGH
     por número.
   - Generar con `consolidar_coosalud.py --servicios <la base que dejó el
     buscador>`. Lo que hay que confirmar queda en el REVISAR de cada lote,
     y esos renglones SÍ van en el cargue:
     - COMPLETADOS: la regla 3 completa con un renglón de la misma factura;
     - REUBICADOS: la glosa pasó entera a otro renglón del mismo servicio;
     - VALOR_AJUSTADO: valores bajados por copago o saldo.

     NO_ACEPTADOS_DGH lista los códigos de la base que no se usaron.
   - **Verificar el archivo terminado.** El consolidado lo hace solo al
     final de cada lote, con `tools\verificar_objeciones_dgh.py`, y dice VERDE
     o ROJO. Revisa las reglas 1 a 4, el formato de 16 columnas, el CDCONSEC
     y los topes de DGH. También se puede correr a mano con `--base`,
     `--modelo` (el OBJECIONES.xlsx del auditor) y `--rechazados` (los
     Excel de errores que ya devolvió DGH). No se escribe otro verificador
     suelto. Con ROJO no se entrega.
   - **Si DGH devuelve errores** «la cuenta por cobrar no tiene asociado el
     servicio», se vuelve a correr el consolidado con `--rechazados
     "<el Excel de errores>"`. Esos códigos no se vuelven a escribir en su
     factura, y se entrega otra vez el archivo COMPLETO del lote. Así se
     corrigió el LOTE 01 del 09-10. Los errores salieron de dos causas:
     - la base mezclaba dos exports, y 7 renglones llevaban el FMQ0463 viejo;
     - DGH no reconoce un código con espacio duro (el 37915AV) ni uno que
       recodificó después del export (el FMQ0180).

     Antes de entregar, se compara cada combinación factura-código con lo
     que DGH ya validó y se avisa cuáles son nuevas.
   - **Si DGH devuelve «no se encontraron servicios seleccionables»**, ningún
     código lo arregla: esa factura se digita a mano en DGH (DGH-14). Con
     `--rechazados "<el Excel de errores>"` el consolidado lo avisa y el
     verificador da ROJO. Si Yesid ordena sacarlas (DGH-01), se agrega
     `--sacar-no-seleccionables` y quedan en la hoja `A_MANO_EN_DGH` del
     REVISAR, con lo que se digita. Pasó con las mismas 9 facturas viejas el
     22-09 y en el cargue con fecha 09-10 (`ERRORES_3.xlsx`, 19-10). El 19-10
     Yesid las vio en DGH «SIN SERVICIOS EN DGH» (P-74).
   - **Si DGH devuelve «El VALOR OBJECION no puede ser mayor al valor del
     servicio»** en un renglón completado o reubicado, es que DGH midió contra
     lo que paga la entidad (VR ENT), que es menor que el valor unitario de la
     base. Desde el 13-10 el consolidado ya no pasa de lo que el portal dice
     que se le cobró a la EPS (`valor_total` del DETALLE); se vuelve a correr
     y se entrega el lote COMPLETO. Así se corrigió el documento 59
     (HUS0000362378) del LOTE 01 del 09-10.
   - Nombres: `OBJECIONES COOSALUD <DD-MM-AAAA> LOTE NN.xlsx` y `REVISAR …
     (no se sube).xlsx`.
   - CROFECOBJ = la fecha del cargue (decisión de Yesid, 09-10-2026).
   - Las facturas con SALDO 0 en DGH no admiten objeción: se avisan.
5. **LEEME** de cada entrega: qué es, cifras, comandos con rutas reales y
   sesión normal, y lo que quedó por fuera con su motivo.
6. **Bitácora** del frente en `bitacora/`.

**MASIVO de trámites** (`respuesta_tramites_dgh.py`), con el export de
SEGUIMIENTO de DGH (34 columnas, con `ListadoConceptos.Oid`):

```
py tools\respuesta_tramites_dgh.py --plantilla "<export SEGUIMIENTO>.xlsx" --carpeta "<CARGUE MASIVO COOSALUD del paquete>" --glosas-y-devoluciones "<GLOSAS_Y_DEVOLUCIONES del día>.xlsx" --fecha-cargue <DD/MM/AAAA>
```

- La extemporaneidad, con la hoja de Cartera (CO-04). Ya no usa la
  FechaObjecion de DGH, que es la fecha del cargue.
- La calidad va dentro del lote (CO-29). Si está a tiempo, lleva el texto de
  `--texto-calidad`; sin él queda en blanco y en el REVISAR (P-10).
- Máximo 400 facturas por archivo (CO-27).
- Lo que no es del paquete (otras recepciones, anuladas) va a la hoja
  NO_VAN_EN_EL_MASIVO del REVISAR.
- Así salió el MASIVO del 13-10-2026: 379 facturas y 37.536 ítems, todos
  RE9502.

## 4) Credenciales

Siempre en **variables de entorno**, nunca hardcodeadas en código ni en
historial de comandos:

```cmd
setx COOSALUD_USER <usuario del portal VCO>
setx COOSALUD_PASSWORD <clave del portal VCO>
```

(El usuario y la clave los escribe el auditor en su PC; no van en el
repositorio. Hasta el 09-10-2026 aquí estaba escrito el usuario real.)

Después cerrar y reabrir PowerShell para que las tome.

## 5) Script principal

`tools/responder_glosas_coosalud.py` — bot Playwright que:

1. Lee un Excel con glosas tipificadas (1 fila por glosa).
2. Por cada factura: filtra en la Bolsa o "En Pausa", agrupa por
   código+observación, marca checkboxes, elige código de respuesta del
   dropdown y envía.
3. Captura screenshot de evidencia al Terminar cada factura.
4. Genera reporte CSV con estado por factura.

### Columnas del Excel que el bot lee

| Columna | Uso |
|---|---|
| `numero_factura` | factura HUS (ej. HUS506047) |
| `id_glosa` | id único de cada glosa en el portal |
| `tipo_glosa` | PERTINENCIA / CALIDAD / TARIFAS / FACTURACION / SOPORTES |
| `codigo_glosa` | código de la glosa (ej. TA2901, CL0801) |
| `COD RESPUESTA GLOSA` | código corto + descripción (ej. "RE9901 - El prestador...") |
| `OBSERVACION RTA GLOSA` | texto de respuesta del HUS (sanitizado, sin tildes/ñ) |

### Flags importantes

- `--excel <ruta>`: Excel consolidado.
- `--hoja BASE` o `--hoja CALIDAD`: hoja a procesar.
- `--incluir-calidad`: responde también las glosas tipo CALIDAD con su texto
  del Excel. Sin este flag las CALIDAD se omiten y la factura queda abierta
  para el equipo médico.
- `--indice <txt>`: TXT con rutas del share UNC para hallar el PDX/HAM/PDE
  cuando un grupo es de tipo SOPORTES. Default:
  `D:\USUARIO CARTERA\Desktop\BUSCADOR_HUS\indice_facturas_HUS.txt`.
- `--solo HUS<n>`: 1 sola factura.
- `--facturas "HUS<n>,HUS<n>,..."`: lista por coma.
- `--lista <txt>`: archivo TXT con 1 factura por línea.
- `--todas`: todas las facturas de la hoja.
- `--saltar-csv <csv>`: omite facturas con estado terminal en un reporte
  previo. Acepta el flag repetido para combinar varios CSVs.
  Estados terminales: `OK`, `OK_CALIDAD_ABIERTA`, `SOLO_CALIDAD`,
  `NO_EN_BOLSA`. Desde el 27-11-2026, `NO_CONFIRMADA` (y la vieja
  `TERMINADA_SIN_CARTEL`) no se salta: se vuelve a mirar, y si ya quedó
  cerrada sale `NO_EN_BOLSA` sin tocar nada.
- `--cerrar-residuales`: cuando el portal tiene glosas que el Excel no
  cubría (residuales), responderlas con código `RE9901` y un texto genérico
  de pertinencia y Terminar la factura.
- `--con-cabeza`: browser visible (default es headless).
- `--max-grupos N`: piloto rápido — responde como mucho N grupos por factura
  y NO Termina (deja en estado `PILOTO_PARCIAL`).
- `--reporte <csv>`: CSV de salida (modo write, sobrescribe).

### Estados posibles del reporte

| Estado | Significado |
|---|---|
| OK | factura cerrada, evidencia capturada |
| OK_CALIDAD_ABIERTA | calidad no respondida (sin --incluir-calidad), factura abierta para equipo médico |
| SOLO_CALIDAD | factura solo tenía CALIDAD |
| NO_EN_BOLSA | no está ni en Bolsa ni "En Pausa" (ya cerrada o no existe) |
| PENDIENTES | el Excel no cubría todas las glosas que el portal mostraba |
| PENDIENTE_PDX | un grupo SOPORTES sin PDF en el share |
| NO_CONFIRMADA | se oprimió «Sí, Terminar!» y no salió el cartel «¡Usted ha cerrado una cuenta!». **No es enviada:** mírela en el portal antes de volver a correrla. Hasta el 27-11-2026 salía `TERMINADA_SIN_CARTEL` y el motor la contaba como éxito del lote |
| SIN_INTENTAR | el lote se cortó (la sesión no volvió) antes de llegar a esta factura: no se envió nada; se puede volver a correr |
| PILOTO_PARCIAL | --max-grupos cortó antes de Terminar |
| ERROR | excepción no clasificada (ver debug_screenshots\) |

## 6) Convenciones críticas

- **El bot abre `--reporte` en modo `"w"` — sobrescribe.** Para retomar una
  corrida usar nombres distintos (`reporte_pass2.csv`, `pass3.csv`) y pasar
  los anteriores como `--saltar-csv`.
- **PowerShell pierde variables entre ventanas.** Siempre redefinir `$excel`,
  `$indice` al empezar una sesión.
- **Modal de un solo uso:** el bot recarga la página entre grupos
  automáticamente (ya está en el código).
- **Tandas de ≤200:** facturas con >200 glosas se parten automáticamente.
- **Facturas grandes (1000+ glosas):** si el portal se satura, el bot
  reintenta 2 veces — la cuenta queda "En Pausa" y la siguiente corrida la
  encuentra ahí y continua.
- **`--cerrar-residuales` solo aplica para PENDIENTES**, no para `ERROR`.

## 7) Estado actual del lote 69 (al cerrar el chat anterior)

- **Excel:** `D:\USUARIO CARTERA\Downloads\CONSOLIDADO COOSALUD PERTINENCIA DIA 28 PERTINENCIA.xlsx`
- **Hoja:** `CALIDAD` (69 facturas, 31,515 glosas).
- **Reportes generados:**
  - `D:\USUARIO CARTERA\Documents\COOSALUD\reporte_calidad_full.csv` (pass1, 20 OK).
  - `D:\USUARIO CARTERA\Documents\COOSALUD\reporte_calidad_full_pass2.csv` (pass2, 39 OK).
- **Evidencias:** `D:\USUARIO CARTERA\Documents\COOSALUD\EVIDENCIA\HUS<n>_cierre.png`.

### Conteo combinado

| Estado | Cant. | Detalle |
|---|---|---|
| OK | 57 | cerradas con evidencia |
| NO_EN_BOLSA | 4 | HUS506670, HUS498646, HUS502038, HUS496818 (probablemente ya cerradas) |
| PENDIENTES | 7 | HUS502178, HUS501816, HUS500617, HUS503707, HUS500344, HUS498713, HUS502387 |
| ERROR | 1 | HUS506726 (dropdown no ofrecía RE9901 — ya resuelto en re-corrida con --max-grupos 1) |

## 8) Próximos pasos pendientes

### A) Pass3 — cerrar las 7 PENDIENTES con `--cerrar-residuales`

```powershell
$excel  = "D:\USUARIO CARTERA\Downloads\CONSOLIDADO COOSALUD PERTINENCIA DIA 28 PERTINENCIA.xlsx"
$indice = "D:\USUARIO CARTERA\Desktop\BUSCADOR_HUS\indice_facturas_HUS.txt"

cd C:\motor-glosas\repo

py tools\responder_glosas_coosalud.py `
  --excel $excel `
  --hoja CALIDAD `
  --incluir-calidad `
  --indice $indice `
  --facturas "HUS502178,HUS501816,HUS500617,HUS503707,HUS500344,HUS498713,HUS502387" `
  --cerrar-residuales `
  --reporte "D:\USUARIO CARTERA\Documents\COOSALUD\reporte_residuales_pass3.csv"
```

### B) Cerrar HUS506726 (FACTURACION/TARIFAS, 204 glosas)

Re-correr sin `--max-grupos` para procesar los 3 grupos completos:

```powershell
py tools\responder_glosas_coosalud.py `
  --excel $excel --hoja CALIDAD --incluir-calidad --indice $indice `
  --solo HUS506726 `
  --reporte "D:\USUARIO CARTERA\Documents\COOSALUD\rep_HUS506726_final.csv"
```

### C) Word de evidencias

Una vez cerradas las 7 PENDIENTES, generar el Word con `tools/evidencias_a_word.py`:

```powershell
py tools\evidencias_a_word.py `
  --carpeta "D:\USUARIO CARTERA\Documents\COOSALUD\EVIDENCIA" `
  --salida  "D:\USUARIO CARTERA\Documents\COOSALUD\evidencias_lote69.docx" `
  --patron "*_cierre.png"
```

## 9) Comandos de diagnóstico útiles

### Ver el último comando que corrí

```powershell
Get-History | Where-Object { $_.CommandLine -match "responder_glosas_coosalud" } | Select -Last 3 CommandLine
```

### Filtrar reporte por estado

```powershell
$rep = "D:\USUARIO CARTERA\Documents\COOSALUD\reporte_calidad_full_pass2.csv"
Import-Csv $rep | Where-Object { $_.estado -notin "OK","NO_EN_BOLSA" } |
  Format-Table factura, estado, detalle -AutoSize
```

### Total acumulado de varias corridas

```powershell
$rep1 = "D:\USUARIO CARTERA\Documents\COOSALUD\reporte_calidad_full.csv"
$rep2 = "D:\USUARIO CARTERA\Documents\COOSALUD\reporte_calidad_full_pass2.csv"
$todos = @(Import-Csv $rep1) + @(Import-Csv $rep2)
$todos | Group-Object estado | Sort Count -Descending | Format-Table Name, Count -AutoSize
```

### Matar python colgado

```powershell
Stop-Process -Name python, py -Force -ErrorAction SilentlyContinue
Get-Process python, py -ErrorAction SilentlyContinue   # debe estar vacío
```

## 10) Reglas que el asistente NO debe romper

1. **Nunca confundir COOSALUD con SIMED/Dispensario.** Son plataformas distintas.
2. **Nunca commitear passwords ni usuarios.** Siempre env vars.
3. **Nunca incluir el identificador del modelo en commits, PR titles/bodies,
   o código pusheado.** Solo en chat.
4. **No matar procesos sin avisar** — preguntar antes (excepto cuando el
   usuario lo pidió explícitamente o el proceso está colgado >10 min).
5. **Cuando el usuario diga "ARMAME / RESUELVAME / SUBE",** chequear primero
   si el asistente realmente puede hacerlo (no hay acceso al disco D: ni al
   share UNC del HUS) y si no, dar el comando para que el usuario lo corra.
