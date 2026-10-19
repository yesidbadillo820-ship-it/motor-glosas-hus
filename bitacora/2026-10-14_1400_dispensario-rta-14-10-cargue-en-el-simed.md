### Dispensario: cargue en el SIMED del lote DISPENSARIO_RTA_14102026 (14-10)

**Qué es.** El lote que Yesid mandó el 14-10 para subir de una vez: 22
facturas y 44 objeciones ya confirmadas en el DGH ($36.128.174 objetado), con
3 aceptaciones ($2.009.884) y sus 2 notas crédito (NCDGH336132 → HUS557907 y
NCDGH336292 → HUS552402). Lo que llegó, cómo cuadra y lo que se entregó ya
está en `BITACORA.md`, en la entrada «14-10-2026 — Dispensario: 22
respuestas con 2 notas crédito de aceptación». Este archivo sigue el cargue
desde ahí.

**Un error de forma, ya corregido para adelante.** Esa entrada del 14-10 se
escribió a mano en `BITACORA.md` y salió en un PR propio (#959), contra las
dos reglas nuevas de `CLAUDE.md`: no escribir a mano en `BITACORA.md` y no
abrir un PR solo de bitácora. No se movió de ahí, porque moverla ahora es
justo lo que crea conflictos con los otros chats. Desde aquí, todo lo de este
lote va en este archivo y viaja con el siguiente cambio de código.

**Las tres decisiones de Yesid quedaron en el registro**
(`docs/DECISIONES_DEL_AUDITOR.md`, DS-27), con su frase:
- 557404: «Tengo la factura de compra».
- Textos del contrato 440 que chocan con DS-09: «Igual que en el DGH».
- Las 4 CL médicas ya escritas por la médica: «Que las suba el robot».

Si eso vale para todos los lotes que lleguen ya confirmados en el DGH, no lo
dijo él: lo propuso Claude y quedó como pregunta en P-59.

**Cómo salió el cargue (corrido por Yesid entre las 13:46 y las 14:07).**
Ojo: corrió con el robot de antes del arreglo del mensaje (#958): ese PR se
fusionó a las 13:45 y el PC todavía no lo había bajado. Por eso dos facturas
buenas salieron como «MENSAJE: Información».
- **20 de 22 facturas quedaron enviadas:**
  - 18 con «OK» y su pantallazo en `evidencias_glosa\`;
  - la 555832 (el piloto) y la 557404 (las 7 objeciones con la factura de
    compra adjunta) quedaron NO_PENDIENTE en la pasada masiva, o sea ya
    enviadas. Esas dos no tienen pantallazo del robot: para el GI hay que
    capturarlo a mano en el SIMED (DS-19);
  - entre ellas van las dos CL médicas de la 556930 y la 557618.
- **Las 2 facturas con aceptación NO quedaron enviadas:**
  - el robot escribió mal el valor aceptado: 822.030 quedó en 82 y
    1.072.489 quedó en 1 (HUS557907), y 115.365 quedó en 1 (HUS552402).
    Tecleaba dígito por dígito y el campo del portal, que pone los decimales
    apenas entra el primero, se tragó el resto. Lo vio Yesid: «TOMO LAS
    DECIMAS»;
  - el botón verde contestó «El valor reportado por el CUV ante el
    Ministerio de Salud 0.00, no corresponde al valor aceptado 1.00» (y 83.00
    en la 557907): el portal exige la nota crédito antes de enviar.
- **Las 2 notas:** el robot las buscó en «Facturas Conciliadas» y el portal
  dijo «No se encontraron registros». Yesid mostró dónde van: en la misma
  pantalla de la respuesta, «Nota Credito Rta Glosa» con «Soportes NC» —
  «EN ESA MISMA PARTE ES DONDE SE CARGARIAN ESTAS NOTAS CON LOS SOPORTES».
  Quedó en DS-23 del registro.
- El orden de la grilla de la 557907 quedó confirmado con su pantallazo:
  #1 = $822.030 y #2 = $1.072.489, como en el Excel.
- En la 557907 y la 557955 el portal tardó en cerrar algunas ventanas de
  objeción; el reintento lo resolvió en la 557955. En la 557907 no se sabe si
  fue por el valor mal escrito: los pantallazos quedaron en el PC, en
  `C:\motor-glosas\repo\debug_screenshots\` (13:48 a 14:02).

**Lo que se arregló en los robots** (en el PR de este cambio):
- `responder_glosas_simed.py` escribe el valor aceptado de una vez, lee lo
  que quedó en el campo y, si no es el del Excel, no confirma la objeción.
  Después de confirmar, si la objeción acepta valor, lo compara con la
  grilla; si quedó otro, la factura no se envía (VALOR_ERRADO). El mensaje
  del CUV ahora sale como FALTA_NC (o NC_NO_CUADRA si hay nota y no cuadra).
  Y un valor aceptado que no se entiende en el Excel detiene el cargue: antes
  «1.072.489» escrito como texto se leía 0 sin avisar.
- `cargar_soportes_simed.py` tiene `--pantalla rta-glosa`: carga la nota en
  «Nota Credito Rta Glosa». Antes de tocarla compara «Valor Aceptado Resp.
  Glosa» con el valor de la nota (del XML) y, si no son iguales, para sin
  tocar nada (ACEPTADO_NO_CUADRA). Además, si al final el portal dice
  «pendiente», ya no lo cuenta como enviado.
- **Lo que está probado y lo que no.** Las dos cosas se probaron en un
  Chromium de verdad con páginas armadas: un campo que se traga los dígitos
  como el del SIMED (el método viejo falla y el nuevo deja 822.030, 1.072.489
  y 115.365 completos) y el recuadro «Nota Credito Rta Glosa» del pantallazo.
  **Contra el SIMED real todavía no se han corrido.** El modo `rta-glosa` se
  armó sin el código de esa pantalla, solo con el pantallazo.

**El piloto con los robots arreglados (14:42 a 14:54).**
- HUS552402 con `--rehacer`: el valor **quedó en 115.365** (lo muestra el
  portal), pero el robot avisó VALOR_ERRADO porque la grilla, al editar una
  objeción ya contestada, no se refresca y seguía mostrando el 1. Falsa
  alarma, del lado seguro: no envió. Ahora recarga antes de comparar.
- Nota 336292 con `--pantalla rta-glosa`: el aceptado cuadró ($115.365), el
  portal aceptó el número 336292 en «Nota Credito Rta Glosa» y quedaron el
  PDF y el XML. Faltó el CUV: el robot vio el PDF en la lista al segundo y
  confirmó antes de que subiera el CUV. Al botón verde el portal dijo
  «pendiente por cargar soportes obligatorios correspondientes a la NC. CUV
  de nota 336292», y el robot lo reportó RECHAZADA (con el código de antes
  habría dicho OK). Ahora espera a ver los tres en la lista y, al volver a
  correr, sube solo el que falta.
- HUS557907 con `--rehacer`: la #1 se escribió con 822.030 (la grilla otra
  vez sin refrescar). La #2 (1.072.489) no cerró la ventana tras Confirmar,
  igual que en el cargue de la tarde: falta ver el pantallazo
  `145330_modal_no_cierra.png` para saber por qué.

**Segundo intento de la nota 336292 (15:05) y lo que mostró el portal.** El
robot subió solo el CUV y dijo «los 3 en la lista», pero el portal siguió
pidiendo el CUV. El pantallazo de Yesid del modal «Cargar Soportes Rta IPS»
lo explicó: ahí solo están el XML y el PDF, con «Radicación de Factura»,
fecha 14/10/26 14:48 y «Activo». El CUV nunca quedó subido. La lista también
muestra lo que está **en cola**, y el robot tomó el nombre en cola por un
archivo subido. Ahora solo cuenta lo que sale «Activo», pulsa «Iniciar
subida» y, si el portal pone un error junto al archivo, lo dice tal cual.
Todavía no se sabe por qué el CUV no sube en esta pantalla, cuando en
«Facturas Conciliadas» sí subió (acta 858, 21 de 21): el próximo intento lo
dirá.

**La revisión adversarial** (cuatro revisores y cuatro escépticos) confirmó
lo siguiente, y quedó corregido:
- una prueba que fallaba en un equipo sin playwright;
- pruebas que no probaban lo que decían (la pieza que falló el 14-10, el
  ACEPTADO_NO_CUADRA, el «pendiente» como rechazo, el campo por id);
- en el Excel, un texto como «RE9702» o «1.072.489,00,00», o una celda con
  formato de fecha, se volvía un valor aceptado; ahora detiene el cargue;
- los centavos se truncaban sin aviso; ahora detienen el cargue, porque la
  nota tiene que cuadrar al peso;
- la pasada 2 de la nota decía «NC guardada» aunque el portal no hubiera
  vuelto a la grilla.

**Tercer intento de la nota 336292 (15:18).** Sirvió para ver por dentro el
modal «Cargar Soportes Rta IPS»:
- Arriba están los archivos ya subidos, con su tipo, su fecha y «Activo».
- Abajo, después de los botones «Agregar archivos… / Iniciar subida /
  Cancelar subida», queda la cola, que solo muestra nombre y tamaño.
- Lo agregado se queda en cola hasta que se pulsa «Iniciar subida». Al minuto
  los tres seguían ahí, con 80,74 KB, 41,36 KB y 1,42 KB.

El robot no logró pulsar «Iniciar subida». Además leyó mal la lista:
esperaba cada archivo en un solo renglón, no reconoció el PDF y el XML ya
«Activo» y los volvió a poner en cola. Puede haber quedado un PDF y un XML
repetidos. Error de Claude, ya corregido: ahora lee la tabla de arriba y la
cola por separado, y pulsa «Iniciar subida» de tres maneras distintas,
diciendo cuál falló. La prueba usa el texto exacto que mostró el portal.

Sigue sin saberse si esa ventana acepta el CUV (.json). En el primer
intento, al Confirmar, subieron el PDF y el XML pero el CUV no. Se le pidió
a Yesid una prueba de un minuto: agregar solo el CUV, pulsar «Iniciar
subida» y mandar el pantallazo.

**La prueba de Yesid con el CUV (15:22).** Agregó solo el CUV en «Soportes
NC» y pulsó «Iniciar subida». El portal abrió un PDF «RESULTADO DE ERRORES»:
«3690 – El Numero de la NC no corresponde con el reportado ante el
Ministerio – HUS552402».
- El CUV estaba bien; lo que no cuadra es el número escrito en «Nota
  Credito Rta Glosa». El robot escribe 336292 y en el XML de la DIAN la nota
  es NCDGH336292.
- En «Facturas Conciliadas» el número solo sí sirvió (actas 858 y 869),
  pero esta pantalla lo compara con el Ministerio cuando se sube el CUV.
- **Lo propuso Claude, sin confirmar todavía:** en esta pantalla va el
  número completo. Se le pidió a Yesid probarlo a mano con NCDGH336292.
- Se dejó listo en el robot: en rta-glosa escribe el número completo
  sacado del XML. Además, si el portal abre su «RESULTADO DE ERRORES»,
  para con SOPORTE_RECHAZADO en vez de seguir.

**Confirmado (15:28).** Yesid escribió «NCDGH336292» en el campo y subió
los soportes renombrados con ese número (CUV_NCDGH336292_HUS552402.json y
NC_/XML_ igual). Resultado: «Archivos cargados correctamente», los tres en
«Activo». Como cambió las dos cosas a la vez, no se sabe cuál de las dos
hacía falta: el robot hace las dos (número completo del XML y copias con
ese nombre). Además, el robot ahora reconoce una carpeta con los archivos
renombrados así, carga una sola vez la nota que tenga los dos nombres y
guarda el pantallazo de «Registro completado» para el GI
(`--evidencias-dir`). Quedó en DS-23 del registro.

**HUS552402 cerrada por el robot (15:56).** Con el robot ya arreglado
(PR #966), `cargar_soportes_simed.py --solo 336292 --pantalla rta-glosa`
comprobó el aceptado ($115.365 = nota), escribió NCDGH336292, encontró los
tres soportes ya «Activo» y no subió nada. Después guardó la nota, pulsó el
botón verde y el portal dijo «Registro de respuesta a glosa completado». El
pantallazo para el GI quedó en
`evidencias_glosa\HUS552402_20261014_155633.png`. Es la primera nota de
aceptación cargada completa desde «Nota Credito Rta Glosa».

**HUS557907 cerrada por los robots (16:01 a 16:03). Con eso quedan las 22.**
- `responder_glosas_simed.py --solo HUS0000557907 --rehacer` terminó en
  FALTA_NC, y el portal dijo «valor aceptado 1894519.00». Eso es 822.030 +
  1.072.489, así que las dos objeciones quedaron con su valor exacto. Esta
  vez la ventana de la #2 sí cerró. Por qué no cerraba antes quedó sin saberse.
- `cargar_soportes_simed.py --solo 336132 --pantalla rta-glosa` comprobó el
  aceptado ($1.894.519 = nota), escribió NCDGH336132 y subió los tres
  soportes con ese número. Guardó la nota, pulsó el botón verde y el portal
  dijo «Registro de respuesta a glosa completado». El pantallazo quedó en
  `evidencias_glosa\HUS557907_20261014_160319.png`.
- **Lo que no cuadra (sin comprobar todavía):**
  - El robot sí pulsó «Iniciar subida» (16:01:43). Después, en 60 segundos,
    nunca vio los tres archivos «Activo»: siguieron en la cola. Al minuto el
    segundo clic ya no se dejó dar, y aun así el portal dio el registro por
    completado. Lo mismo pasó a las 15:18 con la 552402, y el pantallazo de
    Yesid mostró luego ese PDF y ese XML «Activo» con hora 15:19.
  - Lo más probable, sin comprobar: mientras la ventana sigue abierta, la
    tabla de arriba no se refresca. Si es así, el aviso «No quedaron Activo»
    es una falsa alarma. Antes de tocar el robot hay que ver la ventana
    «Soportes NC» de la 557907.
  - De ahí sale también que en la 552402 quedaron PDF y XML repetidos
    (14:48, 15:19 y 15:28).
- Yesid pidió el PDF con la evidencia de lo cargado. Se le dio el comando
  de `evidencias_a_pdf.py` con la lista de los pantallazos de cierre
  (`HUS<n>_<fecha>_<hora>.png`). El comando, antes de armar el PDF, dice qué
  factura del reporte de la pasada masiva quedó sin pantallazo. Para este
  lote no ha dado el GI (DS-20): sin él, el PDF sale sin carátula ni pie.

#### PENDIENTE

- **El GI de este lote** (DS-20): con él se rehace el PDF con `--gi`, con
  carátula y pie, y queda como `<GI>.pdf` (DS-21).
- **Pantallazos del GI** de la 555832 y la 557404 (NO_PENDIENTE: el robot no
  los tomó). Se capturan a mano y se meten en `evidencias_glosa\` con el
  mismo formato de nombre, para que entren al PDF.
- **Ver la ventana «Soportes NC» de la 557907**, para saber si los tres
  quedaron «Activo» y si el aviso del robot es falsa alarma. Si lo es,
  corregir cómo lee la ventana; si no, cargar lo que falte.
- **PDF y XML repetidos en la 552402:** decidir si se quitan (lo decide
  Yesid).
- **Por qué no cerraba la ventana de la #2 de la 557907** (13:48 a 14:53):
  hoy cerró y no se sabe por qué. Los `*_modal_no_cierra.png` siguen en
  el PC.
- **La 557404, «SUTURAS MENISCALES» ($5.369.500):** confirmar con el cirujano
  que es el anclaje Corkscrew de la factura de compra adjunta.
- **Las pruebas con navegador se saltan en el CI de GitHub** (no tiene
  playwright ni Chromium). Para que corran ahí habría que agregarlos a
  `requirements-dev.txt` y a `scripts/preparar_entorno_pruebas.sh`. Lo
  señaló la revisión y está sin decidir.
- **La clave del SIMED sigue sin cambiarse** (DS-17).

#### LO QUE SIGUE

El PDF de evidencias del lote (con el GI cuando lo dé), los dos pantallazos
a mano y la revisión de la ventana «Soportes NC» de la 557907.

#### CHANGELOG

- `tools/responder_glosas_simed.py`: `escribir_valor_aceptado` (de una vez,
  con lectura de comprobación y cuatro maneras de escribir),
  `verificar_aceptado_guardado` / `aceptado_en_grilla` (estado VALOR_ERRADO),
  `clasificar_mensaje_final` (FALTA_NC, NC_NO_CUADRA), y `leer_excel_respuestas`
  con el lector único `_dinero.a_entero` (para con ValueError si el valor es
  ilegible o negativo).
- `tools/cargar_soportes_simed.py`: `--pantalla conciliadas|rta-glosa`
  (`PANTALLAS`, `campo_nota_de`, `comprobar_valor_aceptado`, `valor_nota_xml`,
  ACEPTADO_NO_CUADRA); «pendiente» en el mensaje final = RECHAZADA; se puede
  importar sin playwright.
- Pruebas: `tests/test_tools/test_simed_valor_aceptado.py` y
  `tests/test_tools/test_simed_nota_rta_glosa.py` (con Chromium real si está;
  si no, se saltan), y las fixtures `navegador_real` / `pagina_real` en
  `tests/test_tools/conftest.py`. Se quitó de `test_un_solo_lector_de_pesos.py`
  la excepción de `leer_excel_respuestas`, que ya usa el lector único.
- Guías: `docs/CONTEXTO_DISPENSARIO_GLOSAS.md` (tabla de estados al día y
  facturas que aceptan valor) y `docs/CONTEXTO_DISPENSARIO_NOTAS.md` (notas
  de aceptación). Registro: DS-23, DS-27 y P-59 en
  `docs/DECISIONES_DEL_AUDITOR.md`.
