### POSITIVA: los OBJECIONES de la HUS575460 y la HUS575880, y el bot nuevo que lee su PDF (10-11)

**El pedido.** Yesid mandó `ESTADO_DE_GLOSA_INICIAL_2_1.pdf` y
`SERVICIOS_FACTURADOS_DGH_20.xlsx`: «necesito armar el de obecciones de la
entidad positiva».
- El PDF es la «Notificación de glosa» de POSITIVA (la ARL), del 24-10-2026,
  radicado 202601112176948. Trae una sola factura, la HUS575460, de
  $40.859.479, con 283 glosas por $30.491.254.
- El export del DGH trae 3.973 servicios de 126 facturas de POSITIVA. La
  HUS0000575460 está completa: 296 renglones que suman los $40.859.479.
- No había bot de POSITIVA, y el botón «Objeciones DGH» tomaba su PDF como si
  fuera de EMSSANAR.

**Cómo viene el PDF.** Un cuadro por cada glosa («Registro N° 1», «2»…), con
el código de glosa ya de seis (SO4201, TA0801…), el servicio con su código y
su nombre, la observación y el valor. POSITIVA glosa renglón por renglón de la
factura.

**Lo que se entregó** (en el chat, no en el repositorio):
- `OBJECIONES_POSITIVA_24102026.xlsx`, el que se sube:
  - 283 renglones por $30.491.254, igual al «Valor total glosado» del PDF;
  - un solo consecutivo, porque es una factura; tipo 0 (administrativa), porque
    no trae ninguna glosa CL;
  - las fechas van del 10/11/2026, la del cargue (G-01);
  - ningún SLNSERPRO vacío ni inventado. `verificar_objeciones_dgh` lo dio
    VERDE, con 0 errores.
- `CRUCE_POSITIVA_24102026.xlsx`, el respaldo, con 2 renglones en REVISAR.
- **De dónde salió el servicio de cada renglón:**
  - 216 llevan el código que nombra POSITIVA, que es el mismo del DGH;
  - 9 llevan ese mismo código, que POSITIVA escribe distinto: 129A02 por
    129A02H, 00029523-05 por 29523-5, 19924520-04 por 19924520-4;
  - 58, que suman $391.684, traen un código que la factura no tiene en DGH.
    Se ubicaron por el nombre y el valor:

    | POSITIVA | Quedó con | Renglones | Confianza |
    |---|---|---|---|
    | M19275 GLUCOMETRIA | 903883H GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA | 53 | ALTA |
    | 873432 Radiografía de antepié | 873333 RADIOGRAFIA DE PIE | 1 | ALTA |
    | 931000 TERAPIA FISICA INTEGRAL SOD | 931001 TERAPIA FÍSICA INTEGRAL | 1 | ALTA |
    | 1C1016781004101 CEFAZOLINA | 20197845-2 CEFAZOLINA VIAL X 1 G | 1 | ALTA |
    | 903822-02 Creatina en Suero | 903895 CREATININA EN SUERO | 2 | BAJA, en REVISAR |

    Las 53 glucometrías de POSITIVA son las 53 que tiene el DGH, a $4.700 cada
    una.
- **Comprobado aparte**, con otro lector del PDF (`pdftotext`): los 283
  registros, uno por uno, tienen el mismo código de glosa, el mismo servicio y
  el mismo valor que el archivo. Contra el DGH, ningún servicio lleva objetado
  más de lo facturado, ni en la suma ni renglón por renglón.

**El repaso, el mismo día.** El bot se fusionó en el #1123 y `verificar.sh`
dio VERDE sobre ese código (25.868 pruebas). Después se repasó todo otra vez,
desde este chat (Yesid: «hazlo todo desde aca sin agentes»):
- **El archivo entregado está bien.** Los 283 registros que lee el bot tienen
  las mismas palabras, y en el mismo orden, que el texto del PDF sacado con
  `pdftotext`: concepto de la glosa, servicio, observación y valor. Con el bot
  corregido, los dos archivos salen iguales a los entregados, celda por celda.
- **Tres defectos del bot, que no tocan este lote** (segundo PR del día):
  - una observación que dijera «Valor total glosado: $1» o «Número factura:
    HUS…» se tomaba como dato de la carta, y el bot se paraba diciendo que no
    cuadraba. Ahora la carta se busca solo por fuera de los cuadros;
  - un PDF dañado, con la entidad escogida a mano, le salía a la pantalla
    como error del servidor. Ahora dice «no se pudo abrir»;
  - cuando el código que nombra POSITIVA lo tienen dos servicios de la factura
    y ni el nombre ni el valor decían cuál, el bot podía poner un tercero. En
    el export real pasa en una factura, la HUS0000573099: el CUPS 903603 es
    del CALCIO AUTOMATIZADO y del CALCIO ARTERIAL (19177G), y lo mismo el
    sodio, el cloro y el potasio. Ahora escoge entre esos dos y el renglón va
    siempre a REVISAR.

**La segunda factura, el mismo día: la HUS575880.** Yesid mandó
`HUS0000575880.pdf`: «hacer ahora esta».
- Es otra notificación de POSITIVA, del 28-10-2026, radicado 202601112190438:
  la HUS575880, de $30.450.513, con 268 glosas por $13.107.927. Está en el
  mismo export del DGH: 269 renglones que suman los $30.450.513.
- **Lo que se entregó** (en el chat):
  - `OBJECIONES_POSITIVA_28102026.xlsx`: 268 renglones por $13.107.927, igual
    al total del PDF; un consecutivo; tipo 0 (solo trae glosas TA y SO); fechas
    del 10/11/2026; ningún SLNSERPRO vacío ni inventado.
    `verificar_objeciones_dgh`, VERDE.
  - `CRUCE_POSITIVA_28102026.xlsx`, con 13 renglones en REVISAR.
- **De dónde salió el servicio:**
  - 222 llevan el código que nombra POSITIVA;
  - 25 llevan ese código escrito distinto (869501 por 869501H, el CUM con
    ceros) o el CUPS de un código propio del hospital: el 39202 es el CUPS del
    5DS002, los derechos de sala de curaciones (2 renglones);
  - 21, que suman $166.226, se ubicaron por el nombre y el valor:

    | POSITIVA | Quedó con | Renglones | Confianza |
    |---|---|---|---|
    | 174665 CONSTILAX | 20087761-2 LACTULOSA SOBRE 66.7% X 15ML | 8 | ALTA |
    | 931000 TERAPIA FISICA INTEGRAL SOD | 931001 TERAPIA FÍSICA INTEGRAL | 12 | MEDIA, en REVISAR |
    | 903822-02 Creatina en Suero | 903895 CREATININA EN SUERO | 1 | BAJA, en REVISAR |

    En los tres, los renglones de POSITIVA son tantos como los del DGH (8, 12
    y 1). La terapia física quedó en MEDIA porque la glosa es la diferencia de
    tarifa ($7.144 de $38.200) y el valor no ayuda a confirmarla.
- **Comprobado aparte**, como la primera: los 268 registros tienen las mismas
  palabras y el mismo orden que con `pdftotext`, y ningún servicio lleva
  objetado más de lo facturado, ni en la suma ni renglón por renglón.
- El respaldo decía «escrito distinto (39202 = 5DS002)», que no se entiende.
  Ahora dice «POSITIVA nombra el 39202, que en el export del DGH es el CUPS
  del 5DS002».

#### PENDIENTE
- Que Yesid confirme lo que propuso Claude en OT-12: cómo se escoge el
  servicio, el «POSITIVA reg. N» del CRDOBSERV y las fechas.
- P-180: los seis códigos de las dos tablas de arriba, y el resultado de los
  dos cargues. Son los primeros OBJECIONES de POSITIVA. En AXA y MUNDIAL, DGH solo aceptó el
  código SOAT en los procedimientos; POSITIVA nombra CUPS, y por eso se puso el
  del DGH, pero no está comprobado.
- Los renglones de REVISAR: en la HUS575460, 2 (la creatinina, registros 9 y
  14); en la HUS575880, 13 (la creatinina, registro 5, y las 12 terapias
  físicas).

#### LO QUE SIGUE
- Si DGH devuelve errores, se ajusta el bot con ese archivo y se entrega otra
  vez el archivo COMPLETO (DGH-01).
- Si el cargue se hace otro día, se corre otra vez con esa fecha (`--fecha`).
- **Para proponerle a Yesid (DGH-17):** el motor común deja en MEDIA, y manda a
  REVISAR, el renglón que trae el código de la factura con un nombre distinto.
  En este lote habrían sido 28: POSITIVA escribe el genérico (ENOXAPARINA
  SODICA) y el DGH el comercial (HEPARINA DE BAJO PESO MOLECULAR ENOXAPARINA).
  El bot de POSITIVA mira primero el código y no los manda a REVISAR. El motor
  común no se tocó.
- `docs/OBJECIONES_DGH_WEB.md` lista 11 de las 16 entidades del botón y todavía
  habla de la celda vacía (está anotado en la sección 6 del registro).

#### CHANGELOG
- **`tools/organizar_objeciones_positiva.py`** (nuevo):
  - lee el PDF por las rayas del cuadro: el corte entre el rótulo y el dato
    cambia de un cuadro a otro, y un renglón partido entre dos páginas se junta
    (el rótulo queda en uno solo de los pedazos);
  - se para si los registros no van del 1 al último, si a alguno le falta un
    dato o si no suman el «Valor total glosado»;
  - el servicio: primero el código que nombra POSITIVA, si la factura lo
    tiene; si no, el motor común por nombre y valor; si no cruza, se completa
    con un servicio de la factura, en BAJA y a REVISAR (DGH-06);
  - avisa qué código quedó en lugar de cuál, la glosa mayor que el renglón más
    caro de su servicio y la factura que el export no trae completa;
  - (repaso) la carta se busca por fuera de los cuadros; el PDF dañado sale
    con un error claro; el código que tienen varios servicios de la factura se
    decide entre ellos y va a REVISAR;
  - sin `--salida`, deja los dos archivos en la carpeta del PDF, con la fecha
    de la notificación en el nombre.
- **`tests/test_tools/test_organizar_objeciones_positiva.py`** (nuevo): 66
  pruebas con PDF armados a propósito, con la forma del real y sin datos de
  pacientes (45 en el #1123 y 21 en el repaso). Se dañó el bot de 18 maneras
  y cada una rompe al menos una prueba.
- **`app/services/objeciones_dgh_service.py`**: la entidad `positiva`. El botón
  reconoce la notificación por su texto; un PDF que no es de MUNDIAL ni de
  POSITIVA sigue siendo de EMSSANAR.
- **`static/index.html`**: el texto de ayuda de «Glosas de la entidad» nombra
  el PDF de POSITIVA.
- **`docs/OBJECIONES_DGH_WEB.md`**: el renglón de POSITIVA.
- **`docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`**: POSITIVA en la lista de
  bots de OBJECIONES.
- **`docs/DECISIONES_DEL_AUDITOR.md`**: OT-12, P-180; DGH-06 cuenta a POSITIVA
  entre los que ya cumplen; DGH-16, ya son 16 entidades.
