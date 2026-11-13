### Dispensario: lote DISPENSARIO_RTA_11112026 para el SIMED (11-11)

**Qué llegó.** Yesid pidió subir estas respuestas del Dispensario.
- `RTA_DISPENSARIO.xlsx`, subido al chat: el export del DGH
  «CRRPSEGUIMIENTOTRAMITEOBJECION», con 68 renglones. Todos son Glosa_Inicial
  y están Confirmados, del Dispensario (U220311).
- `D:\USUARIO CARTERA\Downloads\SOPORTES.zip`, que no se subió al chat
  porque pesa 770 MB.

**Cómo es el lote.**
- 35 facturas y 68 objeciones, por **$10.383.419** objetados.
- Trámites del DGH del 05, 10 y 11-11. Glosas del 23 y 26-10.
- Códigos: TA0801 (26), SO4201 (17), TA0301 (13), TA0201 (3) y CL0101 (3),
  y uno de cada uno de TA0401, TA2301, FA0801, TA0101, FA2301 y FA0301.
- **Una aceptación:** la HUS0000569782, objeción 2 (CL0101, RE9801), acepta
  **$1.279.443**. El SIMED no deja enviar esa factura sin su nota crédito.
- **3 CL0101 médicas** (HUS0000569367 y HUS0000569782). El texto lo escribió
  auditoría médica y está confirmado en el DGH el 05-11. Se suben igual, como
  dice DS-27, y se le avisa a Yesid en una línea (P-171).
- **49 textos prometen un anexo.** 48 dicen «SE ANEXA COPIA DE LA RESOLUCIÓN
  TARIFARIA COMO SOPORTE» y la HUS0000570339 dice «SE ADJUNTA
  INTERCONSULTA». Por eso van con los soportes del zip. Así se entendió que
  lo mandara, y se le avisó en una línea (P-117 y DS-16).
- Lo que se le marcó en la hoja CONTROL, sin cambiar nada, porque los textos
  van igual que en el DGH (DS-27):
  - un «21» y un tabulador sueltos en la HUS0000568589, objeción 5;
  - un tabulador en la HUS0000570417;
  - «LOCALIZACIOM» y «COMN».
- Los textos citan las resoluciones 054 de 2026, 288 de 2025 y 100 de 2026.
  Ninguno dice que el contrato no está vigente.

**El paquete** (`DISPENSARIO_RTA_11112026.zip`). Se armó en el chat y no está
en el repositorio, porque trae datos reales.
- `RESPUESTAS_DISPENSARIO_RTA_11112026.xlsx`, con tres hojas:
  - «Respuestas Glosa», hecha con `tools/convertir_tramite_masivo.py`;
  - CONTROL, con 57 avisos y lo de plata primero;
  - RESUMEN, con fórmulas.
- Se leyó con el propio lector del robot: 35 facturas, 68 objeciones,
  $10.383.419 objetados, $1.279.443 aceptados, ningún texto vacío. El más
  largo tiene 921 caracteres.
- `LEEME.txt`, con los comandos.

**Lo que salió en el PC (11-11, 14:44).**
- **SOPORTES.zip** trae 35 PDF sueltos, uno por factura
  (`HUS<n> - RTA.pdf`), que suman 786 MB. El robot los encuentra con
  `--soportes-glosa`, porque busca cualquier PDF que tenga el número de la
  factura. No hace falta renombrar ni armar índice.
- **Por el tamaño se ve qué trae cada PDF.** Muy probable, sin comprobar:
  - 25 pesan unos 32 MB: la respuesta más la Resolución 054 de 2026;
  - las que también citan la 288 de 2025 pesan 3,6 MB más;
  - la de la 100 de 2026 pesa 1,3 MB.
- **3 facturas no traerían la resolución que prometen:** la HUS0000567603,
  la HUS0000567742 y la HUS0000568592. Su texto dice «SE ANEXA COPIA DE LA
  RESOLUCIÓN» (la 054) y su PDF pesa 0,1 MB. Si van así o se completan, lo
  decide Yesid.
- **Lo que se va a subir:** el robot adjunta el PDF de la factura en cada
  una de sus objeciones, así que son unos **1.450 MB**. El piloto con la
  HUS0000567727, que lleva un PDF de 32 MB, dice si el SIMED acepta un
  archivo de ese tamaño y cuánto se demora.
- **La nota de la HUS0000569782 no existe todavía:** SIN_NOTA_EN_SHARE en
  202611 (97 carpetas) y en 202610 (1.415 carpetas). Hay que pedirla, por
  $1.279.443 (trámite 196202 del 05-11).

**El piloto (11-11, 14:57): OK.** La HUS0000567727 (1 objeción, $1.700) subió
con su PDF de 32 MB:
- el robot pulsó «Iniciar subida» por la clase `start`;
- unos 21 segundos después el portal dijo «Registro de respuesta a glosa
  completado»;
- el pantallazo quedó en `EVIDENCIA\HUS567727_20261111_145746.png`;
- la corrida tardó 0,9 minutos, con el ingreso al portal incluido.

Falta mirar en la pestaña Soportes que el PDF quedó.

Se le dio la subida masiva y la segunda pasada. Para las 3 facturas sin la
resolución hay una línea opcional que pasa su PDF a `SOPORTES\EN_ESPERA`. Así
el robot las deja en SIN_SOPORTES sin tocarlas, y se suben después con el
mismo comando.

**La subida masiva y la segunda pasada (11-11, hasta las 15:31).**
- Primera pasada:
  - 26 OK;
  - 1 NO_PENDIENTE (el piloto);
  - 3 SIN_SOPORTES (las 3 sin la resolución, apartadas en `EN_ESPERA`);
  - 5 OBJECION_NO_CUADRA.
- Segunda pasada: 27 NO_PENDIENTE, 3 SIN_SOPORTES y 5 OBJECION_NO_CUADRA,
  en 1,9 minutos.
- Las 3 sin la resolución: Yesid decidió «que vayan así, sin esperar la
  resolución». Vale para este lote. Se le dio la línea que devuelve los PDF a
  `SOPORTES` y una tercera pasada.
- Las 5 que no cuadran: el SIMED reparte el valor objetado distinto que el
  DGH, como el 10-11. Se le pidió el detalle del reporte y los pantallazos
  `objetado_no_cuadra`, para armar su Excel «según SIMED».

**Tercera pasada y las que no cuadran (11-11, 15:34 a 15:37).**
- Con los 3 PDF devueltos, la HUS0000567742 y la HUS0000568592 salieron.
- La HUS0000567603 se sumó a las que no cuadran.
- Con los pantallazos del robot se leyó la grilla del SIMED de las 6. Las
  sumas cuadran al peso con el DGH:

| Factura | DGH | SIMED |
|---|---|---|
| HUS0000567603 | #1 $53.688 y #2 $52.056 | 4 × $13.422 y 2 × $26.028 |
| HUS0000567759 | #1 $3.400 | 2 × $1.700 |
| HUS0000568589 | #3 $250.811 y #4 $34.211 (hemocultivos, mismo texto) | #3 y #4 de $142.511 cada una |
| HUS0000569771 | igual que la 568589 | igual |
| HUS0000569605 | #7 $507.420 (PIN 1,0 MM) | #7 $170.280 y #9 $337.140; la #8 sigue igual |
| HUS0000569782 | #1 $426.481 y #2 $1.705.924 (acepta $1.279.443), las dos CL | **una sola** de $2.132.405 |

- Para las 5 primeras se armó `RESPUESTAS_DISPENSARIO_RTA_11112026_SEGUN_SIMED.xlsx`
  (27 filas, con CONTROL). Cada objeción del SIMED lleva el texto de la del
  DGH de la que sale su valor, como el 10-11 con la 563749 y la 567110 (lo
  propuso Claude; ese día salió OK).
- **La HUS0000569782 no va en ese Excel.** Juntar los dos textos de auditoría
  médica en una sola respuesta lo decide Yesid. Quedó la propuesta en la hoja
  «PARA DECIDIR HUS569782». Además, sin nota crédito no se puede enviar.

**Las 5 «según SIMED» (11-11, hasta las 16:22).** Corrieron en una sola
línea: primero el piloto y, si salía OK, `--todas`.
- La HUS0000567603 salió OK a las 16:22, con su pantallazo.
- La HUS0000567759 ya estaba enviada desde el piloto.
- La HUS0000568589, la HUS0000569605 y la HUS0000569771 dieron
  NO_PENDIENTE: ya estaban enviadas antes de esa corrida. Muy probable, sin
  comprobar: las envió una corrida anterior del mismo comando, cuyo
  `rep_simed.csv` quedó pisado.
- Se le dio a Yesid el comando que revisa, factura por factura, qué tiene
  pantallazo de cierre en `EVIDENCIA` (DS-19).

**La HUS0000569782: Yesid aprobó el texto único (11-11).** «sí, el texto va
como lo propuso». Va una sola objeción de $2.132.405, que acepta $1.279.443,
con los dos textos de auditoría médica seguidos, tal cual y en el orden del
DGH. Es para esta factura, no una regla general.
- Se armó `RESPUESTAS_DISPENSARIO_RTA_11112026_HUS569782.xlsx`, con su
  CONTROL.
- El lector del robot lee: objeción 1, $2.132.405 objetados, $1.279.443
  aceptados y 685 caracteres de texto.
- Como todavía no hay nota crédito, el robot la contesta y la deja en
  FALTA_NC. La nota se carga cuando exista, con `--pantalla rta-glosa`.

**La HUS0000569782 contestada y su nota (11-11, 16:26).**
- El robot contestó la objeción con $1.279.443 aceptados y quedó en FALTA_NC,
  como se esperaba: «El valor reportado por el CUV ante el Ministerio de
  Salud 0.00, no corresponde al valor aceptado 1279443.00». Una segunda
  corrida dio SIN_PENDIENTES, porque ya estaba contestada. No pasó nada.
- Yesid subió el PDF del CRRP `HUS569782 - NC277163.pdf`. Dice:
  - NOTA Crédito N° 277163, que es el número interno;
  - **Nota Electrónica 337493**, la real (DS-25);
  - factura HUS0000569782, por $1.279.443, del 11-11-2026;
  - «SE REALIZA NC SEGÚN TRAMITE DE OBJECION 196202 DE 05/11/2026».

  Cuadra con lo aceptado.
- Se le dieron los comandos, cada uno con su control:
  - buscar la carpeta NCDGH337493 en 202611 y 202610 del share;
  - ver su factura, valor y CUV;
  - armar `NOTAS\NCDGH337493\` con los nombres NCDGH (DS-23, 10-11), con el
    PDF del CRRP y, si no lo halla, el del share. Solo la arma si el CUV
    está OK, la factura es la HUS569782 y el valor es $1.279.443;
  - cargarla con `--pantalla rta-glosa`.

**Confirmado con los pantallazos: 34 de 35 (11-11, tarde).**
- Cada factura tiene su pantallazo de cierre en `EVIDENCIA`, menos la
  HUS0000569782, que espera su nota.
- Ojo: el de la HUS0000568589 es `_sin_dialogo`: el portal no mostró el
  cartel. Pero la corrida siguiente dijo que ya no estaba en pendientes, así
  que sí quedó enviada.
- `EVIDENCIAS_DISPENSARIO_RTA_11112026.pdf`: 34 hojas, en el orden del
  reporte, hecho con `tools/evidencias_a_pdf.py`. Va sin carátula porque falta
  el GI (DS-20).

#### PENDIENTE

- El GI del lote, para rehacer el PDF con carátula y pie (DS-21).
- El cargue de la nota NCDGH337493. La carpeta ya existe en
  `202611\FACTURAS_NOTA\NCDGH337493`, pero el 11-11 no tenía RIPS, ni XML
  `ad*.xml`, ni validación. Los controles del comando la frenaron y no se armó
  nada. Cuando se llene, se repiten los pasos 2 a 4. Si los RIPS llegan y no
  la validan, hay que pedírselo a SISTEMAS.
- **Por qué está así:** la carpeta solo trae
  `Copianc09000060370002600337493.xml` y `nc09000060370002600337493.xml.txt`
  (16:22). El `.txt` dice: «Error validando Factura en la DIAN: The client
  certificate is not provided. Specify a client certificate in
  ClientCredentials.»
  - El envío a la DIAN falló porque el sistema de facturación no presentó el
    certificado digital. Es de SISTEMAS / Facturación, no de Cartera.
  - Se le redactó a Yesid el correo, y se le dio un comando que busca en
    202611 otras notas con el mismo error, por si el certificado se cayó para
    todas.
- **La nota de la HUS0000569782** ($1.279.443): no está en el share; hay
  que pedirla. Mientras tanto, esa factura queda en FALTA_NC.
- El resultado de la subida masiva y de la segunda pasada (DS-16).
- El GI del lote (DS-20) y la clave del SIMED (DS-17).

#### LO QUE SIGUE

- Con los reportes de la subida masiva: rematar lo que no quede enviado y
  cargar la nota de la HUS0000569782 cuando exista.
