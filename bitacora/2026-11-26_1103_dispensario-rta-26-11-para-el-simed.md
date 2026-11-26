### Dispensario: lote DISPENSARIO_RTA_26112026 para el SIMED (26-11)

**Qué llegó (26-11-2026).** Yesid subió al chat `Document.xlsx`, el export
CRRPSEGUIMIENTOTRAMITEOBJECION del DGH, y `SOPORTES.zip`, con 43 PDF. Escribió:
«y tenemos estas para subir a dispensario normal». Es el Dispensario de
Bucaramanga, en el SIMED de siempre. Lo de Cartagena va en otro portal y en otro
archivo: `bitacora/2026-11-26_1106_armada-la-clave-de-cartagena-quedo-con-otro-nombre.md`.

**Cómo es el lote.**
- 41 facturas y 50 objeciones del DISPENSARIO MEDICO BUCARAMANGA (901541137).
- Todas son Glosa_Inicial y están «Confirmado» en el DGH por RASJ. Las glosas
  son del 09 y el 11-11; los trámites, del 18 y el 19-11.
- **$6.260.617** objetados y **$1.048.439** aceptados.
- Códigos: TA0201 (24), TA0801 (17), TA2301 (3), CL0301 (3), TA0501, FA2301 y
  TA0101 (1 cada uno).
- Respuestas: RE9901 en 47 y RE9702 en 3.
- Todo lo aceptado es de una factura, la HUS0000573927: 3 CL0301 que respondió
  la médica (212.736 + 212.736 + 622.967). Su nota es la NCDGH338052, del
  24-11, por $1.048.439, «según trámite de objeción 197603». Venía en el ZIP
  como `NC277693.pdf`.
- El ZIP trae el trámite (TR) de cada una de las 41 facturas, el «SOPORTES» de
  la HUS573751 (25 hojas) y esa nota.

**Los textos.** Son los del DGH. Se le preguntó a Yesid por 11 que se habrían
subido con errores, y eligió **«Corregir esos 11 (Recomendado)»**, la opción
que propuso Claude. Quedó en el registro, junto a DS-27.
- 9 decían «ACEPTA GLOSA PARCIAL POR VALOR DE $2.334 POR MVC EN SERVICIO (…)».
  Es siempre la misma cifra, en servicios de $2.889 a $707.133, y en el DGH
  esas 9 están con aceptado $0 y RE9901. Ahora dicen «NO ACEPTA LA GLOSA
  FORMULADA EN SERVICIO (…)», y el resto del texto sigue igual. Son la
  HUS0000568332, la HUS0000570227 (las 4), la HUS0000571355, la HUS0000573817
  (la 2 y la 3) y la HUS0000575456.
- La HUS0000573751 decía «POR VALOR OBJETADO EL VALOR OBJETADO CONSIGNADO EN
  EL EXPEDIENTE»; ahora dice «POR VALOR OBJETADO DE $2.547.918».
- La HUS0000578320 empezaba «A E.S.E. HOSPITAL…»; ahora, «LA E.S.E.».

Además, sin preguntar, por el registro:
- se quitó el «_x000D_» de 49 textos. El único que no lo traía es el de la
  HUS0000573751;
- los 3 textos de la médica de la HUS0000573927 van tal cual (DS-27), aunque
  traen «622.967PESOS» y «SE ACPETA»;
- 37 textos dicen «SE ANEXA COPIA DE LA RESOLUCIÓN TARIFARIA», y ningún PDF la
  trae. Van así, como las 3 del 11-11 (Yesid dijo para ese lote «que vayan así,
  sin esperar la resolución») y las 38 del 13-11. Que valga para este lote lo
  propuso Claude, y se le avisó en el LEEME.
  - El LEEME dice también «el 19-11», pero la bitácora de ese lote no habla de
    esos textos. Es un error de este chat. No cambia nada del cargue.

**El paquete** (`DISPENSARIO_RTA_26112026.zip`, 44 archivos, 4,6 MB). Se armó en
el chat y no está en el repositorio, porque trae datos de pacientes.
- `RESPUESTAS_DISPENSARIO_RTA_26112026.xlsx`, con tres hojas:
  - «Respuestas Glosa», la que lee el robot;
  - CONTROL: por cada objeción, el texto como vino y el que se sube, con las
    11 corregidas en amarillo;
  - RESUMEN, con fórmulas.
- `SOPORTES\HUS<n>.pdf`: el TR de cada factura (41). El de la HUS573751 lleva
  detrás sus 25 hojas de «SOPORTES», 26 en total, porque el robot sube un solo
  PDF por factura.
- `NOTA_PDF\NC277693.pdf`: la nota de la HUS0000573927, tal cual.
- El LEEME, con los pasos.

**Cómo se comprobó.**
- El lector del robot (`leer_excel_respuestas`) lee 41 facturas, 50
  objeciones, $6.260.617 objetados y $1.048.439 aceptados. La numeración va de
  1 a N, ningún texto está vacío y el más largo tiene 1.080 caracteres.
- Cada una de las 41 facturas tiene su PDF en `SOPORTES\`, y no sobra ninguno.
- El Excel se recalculó con LibreOffice. «Respuestas Glosa» quedó idéntica, y
  el RESUMEN da 41, 50, $6.260.617, $1.048.439, 11, 49, 37 y 3.

**Los pasos del LEEME.** Van en PowerShell, con la sesión normal, en
`D:\USUARIO CARTERA\Documents\DISPENSARIO_RTA_26112026`:
1. Desempacar el ZIP desde Descargas.
2. El piloto con la HUS0000568924 (1 objeción, $1.700), con el navegador a la
   vista.
3. Todas (`--todas`) y la segunda pasada (DS-16). Se espera NO_PENDIENTE en
   la piloto y FALTA_NC en la HUS0000573927.
4. La carpeta de la nota, `NOTAS\NCDGH338052`. Lleva el PDF y, del share, el
   XML y el CUV más nuevo, con los nombres con NCDGH (DS-23). Después se revisa
   el CUV en 202611.
5. La nota en «Glosas Factura» (`--pantalla rta-glosa`).

En la pregunta, «Con los bots de siempre» decía 4 comandos: renombrar, traer del
share, consolidar y revisar el CUV. Quedó en uno solo, que copia del share con
PowerShell y corre `verificar_cuv_notas.py`. El consolidador
(`consolidar_carpetas_notas.py`) solo reconoce `NC_<número>_HUS<n>.pdf`, sin el
NCDGH que pide DS-23.

**La subida masiva (26-11, hasta las 12:17).** 41 facturas en 26,6 minutos:
- 38 OK, con su «Registro de respuesta a glosa completado» y su pantallazo;
- 1 NO_PENDIENTE: lo más probable es que sea la del piloto, que ya estaba
  enviada. Yesid no pegó la salida del piloto;
- 1 FALTA_NC: la HUS0000573927, como se esperaba. El portal dijo «El valor
  reportado por el CUV ante el Ministerio de Salud 0.00, no corresponde al
  valor aceptado 1048439.00»: falta la nota;
- 1 OBJECION_NO_CUADRA. Todavía no se sabe cuál es. Las que tienen varias
  objeciones son la HUS0000570227 (4) y la HUS0000573817 (3), además de la
  HUS0000573927 (5), que sí cuadró.

**Un defecto del PASO 4 del LEEME, corregido en el chat.** El comando
elegía el CUV por la hora del archivo (`Sort-Object LastWriteTime`). Los bots
lo eligen por la fecha que trae el nombre, desde el 09-11 (acta 910,
`la_validacion_mas_nueva`). Si la hora del archivo no coincide con esa fecha,
el comando habría copiado un CUV viejo, mientras `verificar_cuv_notas.py`
revisaba el nuevo y decía OK. Es el error que deja la nota mal radicada
(DS-23).
- Se probó con un share de prueba: un CUV del 30-10 con hora de archivo del
  25-11 y otro del 24-11. El comando del LEEME copió el del 30-10, y el nuevo
  copió el del 24-11.
- El comando nuevo copia el XML y el CUV con `xml_de_la_nota()` y
  `cuv_de_la_nota()` de `notas_acta_dispensario.py`, las mismas funciones de
  los bots. Si falta alguno, para y dice cuál.
- El LEEME del ZIP no se cambió: el comando bueno va en el chat.

**La segunda pasada y la nota (26-11, 13:21 a 13:30).**
- Segunda pasada: 41 facturas en 2,6 minutos.
  - 39 NO_PENDIENTE;
  - 1 SIN_PENDIENTES: la HUS0000573927, «5 ya contestadas», a la que solo le
    faltaba la nota;
  - 1 OBJECION_NO_CUADRA: la HUS0000577433.

  Con pantallazo quedaron 39 de 41.
- La carpeta de la nota, con el comando nuevo del PASO 4:
  - copió `ad09000060370002600338052.xml` y
    `ResultadosDoker_NCDGH338052_241126074759877.json` (la validación del
    24-11 a las 07:47);
  - `verificar_cuv_notas.py` dijo OK.
- La nota: OK a las 13:29, con «Registro de respuesta a glosa completado» y
  el pantallazo `HUS573927_20261126_132949.png`. Van 40 de 41.
  - Antes de confirmar la ventanita, el robot avisó «No quedaron «Activo»»
    de los tres soportes, con la barra de subida al 100 %. El botón verde sí
    aceptó, y el portal solo acepta cuando el valor del CUV cuadra con lo
    aceptado: los tres sí subieron.
  - Es la segunda vez que pasa; la otra fue la NCDGH338198, el 23-11. El robot
    no reconoce como subidos los archivos que quedan en esa lista con su
    tamaño. Se pierde casi un minuto por nota y el aviso confunde, pero no
    da un OK falso: si de verdad faltaran, el botón verde diría «pendiente
    por cargar soportes».

**La que no cuadra: HUS0000577433.**
- En el SIMED la objeción #1 es de $13.871. En el DGH hay un solo concepto,
  TA2301 de CURACIONES MEDIANA (869501H1), de $138.710, con aceptado $0 y
  RE9901 (trámite 197657).
- 138.710 = 10 × 13.871, exacto. Lo más probable es que el SIMED tenga 10
  objeciones de $13.871 y que el DGH las haya juntado, como el 19-11 (la
  HUS570020, 4 de $15.312) y el 23-11. No está comprobado con la foto de la
  grilla.
- El texto no nombra el valor: «NO ACEPTA LA GLOSA FORMULADA EN SERVICIO
  OBJETADO (869501H1 - CURACIONES MEDIANA)…». Sirve igual para cada parte.
- Se armó `RESPUESTAS_DISPENSARIO_RTA_26112026_SEGUN_SIMED.xlsx`:
  - 10 objeciones de $13.871 con aceptado $0;
  - cada una con el texto del DGH tal cual. Es la práctica de los lotes del 11,
    19 y 23-11: cada objeción del SIMED lleva el texto de la del DGH de la que
    sale su valor (lo propuso Claude);
  - la hoja CONTROL dice de dónde sale cada valor.

  El lector del robot lee 1 factura, 10 objeciones, $138.710 objetados y $0
  aceptados.
- Si el supuesto falla, no se sube nada mal. El robot compara cada objeción
  con la grilla antes de contestarla. Si no cuadra, no la contesta y no envía
  la factura. Si la grilla tiene menos objeciones, para en la última que
  existe.

**La HUS0000577433 «según el SIMED» (26-11, 13:35 a 13:40).** Salió OK en
4,5 minutos:
- el robot comparó las 10 objeciones con la grilla, y las 10 eran de $13.871.
  El supuesto quedó confirmado así, contra el portal, sin la foto: si una no
  hubiera cuadrado, el robot no habría enviado la factura;
- el portal dijo «Registro de respuesta a glosa completado», y quedó el
  pantallazo `HUS577433_20261126_133958.png`.

**Lote cerrado: 41 de 41 con pantallazo de cierre (DS-19).**

**El GI.** Se le dio el comando de la carpeta, como el 23-11 (G-53):
- pide el número del GI al correrlo (DS-20: lo da Yesid). Si no tiene la forma
  GI-33-NNNN-2026, o si ya existe una carpeta con ese GI, no hace nada;
- copia a `D:\USUARIO CARTERA\Documents\<GI>\SOPORTES\` el último pantallazo
  de cada factura, con el nombre que les pone el robot. Se renombran solo si
  lo pide (P-242);
- arma `<GI>.pdf` con `evidencias_a_pdf.py --gi`, con la carátula y, al pie de
  cada hoja, el GI y la factura.

Como el 23-11, no escribe el GI en el control del mes de Cartera.

**El GI que escribió Yesid: 0000.**
- La primera vez, el comando pedía el GI completo, y 0000 no pasó.
- Se cambió para aceptar solo el número (lo completa a GI-33-NNNN-2026). Además
  rechazaba los puros ceros, una protección que puso Claude. Yesid volvió a
  escribir 0000.
- Un GI que el auditor da de forma explícita se usa tal cual, con un aviso si
  parece raro (regla del repo y DS-20). Por eso se le dio el comando con
  GI-33-0000-2026 y se le avisó que parece provisional. Si lo es, el PDF se
  vuelve a armar con el número real, porque el GI va en la carátula y al pie de
  cada hoja.

#### PENDIENTE

- La salida del comando con GI-33-0000-2026. Si ese número es provisional:
  cuando llegue el real, volver a armar la carpeta y el PDF con él.
- Que el robot de notas reconozca como subidos los archivos que quedan en la
  lista de la ventanita con su tamaño (`estado_de_la_cola()`). Hace falta un
  volcado de la ventanita justo después de subir; sin eso, no se toca.
- `consolidar_carpetas_notas.py` no reconoce los nombres con NCDGH. Mientras
  tanto, las notas de un trámite (la de este lote y las 16 del 23-11) se arman
  con la copia directa del PASO 4.
- La clave del SIMED sigue sin cambiarse (DS-17).

#### LO QUE SIGUE

- Con las salidas del PC: contar los pantallazos, revisar las que no salgan OK
  y armar el GI con el número que dé Yesid.

#### CHANGELOG

Sin cambios de código. En `docs/DECISIONES_DEL_AUDITOR.md`, el lote del 26-11
quedó en la sección 4.6, junto a DS-27.
