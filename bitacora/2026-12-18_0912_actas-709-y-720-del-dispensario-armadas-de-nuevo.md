### actas 709 y 720 del dispensario armadas de nuevo (18-12)

**18-12-2026.** Otro chat revisó las 12 carpetas del servidor contra la relación
de actas 2026 (232 actas) y faltaban cuatro: la **709** y la **720** del
Dispensario Médico Bucaramanga, la 824 de Mundial SOAT y la 933 de ESM Comando
Aéreo. Yesid pidió buscar la 709 y la 720 en su PC y, si no aparecen, armarlas
«con todo lo que lleva una acta», con el ZIP del acta 939 de Seguros del Estado
SOAT como ejemplo de cómo debe quedar.

- **Lo que lleva la carpeta de un acta**, según ese ZIP: el Excel del acta, su
  PDF, el aval de abogados (correo impreso), el aval del supervisor de Cartera
  HUS (correo impreso) y el acta que firmó la entidad. Quedó en el registro como
  MC-26.
- **Las dos actas se armaron** con la plantilla oficial
  (`plantillas/ACTA_SINAC_2026.xlsx`) y el generador del Motor
  (`escribir_en_modelo`, MC-25). El PDF tiene la cara del acta 868
  (`pdf_acta`), y el nombre sigue MC-12:
  `ACTA Nº 709 ESE HUS - DISPENSARIO MEDICO BUCARAMANGA` (.xlsx y .pdf), y lo
  mismo con la 720.
- **De dónde salió cada dato:**
  - los renglones, del texto que pegó Yesid. En la relación, las filas N 1114 a
    1373 son la 709 (260 glosas de 100 facturas, firmada el 28/01/2026) y las
    N 1402 a 1412 son la 720 (11 glosas de la HUS0000381744, firmada el
    13/02/2026). Se copiaron tal cual: no se cambió ningún valor ni texto;
  - el NIT 901541137, del export del DGH del Dispensario;
  - la fecha de conciliación, de la fecha de firma de la relación.
- **Cuadre.** Las dos actas se leyeron de nuevo con `leer_acta`, y cada renglón
  trae la misma factura, código y valores que la relación:
  - la 709: glosa $294.502.690, aceptado $64.500.725 y levantado $230.001.965;
  - la 720: glosa $16.470.834, aceptado $852.280 y levantado $15.618.554.
- **Lo que no cuadra en la relación** (hoja REVISAR del control):
  - el **1291** (HUS0000433664, $3.058.255) dice que el hospital acepta, pero
    va como levantado;
  - el 1195 dice $797.160 y vale $398.580 (es el texto copiado del 1194);
  - el 1284 dice $108,204 y vale $108.024;
  - en el 1319 el código es CL0101 y el texto dice CL0801;
  - en el 1276 y el 1277 el código es FA0303 y el texto dice SO4201;
  - el 1212 («$2.69.040») y el 1197 («$895.1201») tienen el valor mal escrito;
  - hay 23 renglones de «aceptado en glosa inicial» que van como aceptados en
    conciliación (riesgo de una nota crédito doble, como la HUS0000420099);
  - el Motor marca 10 renglones que aceptan sin decir por qué.
- **Las 71 glosas CL de la 709 quedaron «◄ DEFINIR».** La regla por factura da
  23 MIXTA y 48 MÉDICA, y el acta original, según el Motor
  (`app/services/acta_conciliacion_armar.py`), tenía 46 y 25. Como no se puede
  deducir, lo define una persona.
- **Se le dio a Yesid un bloque de PowerShell**, solo de lectura, que busca en
  sus tres carpetas:
  - `D:\USUARIO CARTERA\Documents`;
  - `D:\USUARIO CARTERA\Downloads`;
  - `X:\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\1-INFORMACION GESTORES\21. YESID PEREZ`.
    Si X: no existe en el PC, se busca la misma carpeta en Z:.

  Busca por nombre, por fecha (enero a marzo de 2026) y por dentro de los Excel
  (facturas 381744, 414638, 420099 y 445477, y el acta AC000639). No cuenta lo
  armado el 18-12 (la carpeta y el ZIP «ACTAS 709 Y 720 DISPENSARIO MEDICO») ni
  la carpeta donde deja su resultado: sin eso, las actas armadas salían como
  «encontradas». Se probó con PowerShell 7 sobre una carpeta armada a propósito,
  con la entrega del 18-12 copiada en Documents y el ZIP en Downloads; no en el PC.
- **Los avales son correos**, así que no están en el disco sino en el buzón de
  quien concilió en enero y febrero. En el chat se dieron los textos para
  buscarlos en el correo, y los textos para pedirlos si no aparecen.
- **Lo más probable es que los originales sí estén en el PC**:
  - la 720 la subió Yesid a un chat en julio
    («ACTA_SINAC_N_720__ESE_HUS__DISPENSARIO_MEDICO.xlsm», ver
    `tools/generar_acta_conciliacion_dispensario.py`);
  - la 709 se usó en septiembre para verificar el armador del acta.

**Resultado de la búsqueda en el PC (18-12, la corrió Yesid).** Revisó 158.406
archivos y carpetas en Documents, 11.353 en Downloads y 17.812 en X: (X: sí
existe en ese PC; no hizo falta Z:). Encontró 94. Los que sirven, por nombre y
fecha (todavía sin abrirlos):
- **Acta 709:** «ACTA SINAC N° 709 ESE HUS - DISPENSARIO MEDICO (2).xlsm» en
  dos versiones, del 19/02/2026 (435 KB) y del 29/04/2026 (702 KB), dos copias
  de cada una, y su PDF del 29/04/2026 (402 KB), dos copias.
- **Acta 720:** «ACTA SINAC N°720  ESE HUS - DISPENSARIO MEDICO.xlsm» del
  23/02/2026 (325 KB), tres copias. Su PDF no apareció.
- **Acta del Dispensario de la 720:** «ACTA_AC_AC000639.pdf», del 25/02/2026
  (89 KB) y otra del 23/07/2026 (62 KB).
- **Nota crédito de la 720:** «NOTA Credito N° 244684 - HUS381744.pdf», del
  25/02/2026. Con eso, las dos actas ya tuvieron nota crédito (la 709, la 311203).
- **Avales de abogados:** «AVAL ABOGADOS GROW.pdf» (25/02/2026, 691 KB) y «AVAL
  ABOGADOS.pdf» (26/02/2026, 430 KB). Falta ver de qué acta es cada uno.
- **«ACTA_AC_AC000619.pdf»** (25/02/2026, 615 KB) y las carpetas «ACTA
  DISPENSARIO 619» y «ACTA DISPENSARIO 639». Que la AC000619 sea el acta del
  Dispensario de la 709 es una suposición por la fecha, sin comprobar.
- **El aval del supervisor no apareció** con ningún nombre.

Lo demás son otras actas del Dispensario (500, 865, 879, 910, 918…) y cortes de
cartera. El acta 863 de FAMISANAR y «ACTA_SINAC_NUEVA (1).xlsx» salen con
facturas del Dispensario adentro porque vienen de la plantilla vieja con hojas
ocultas de otra mesa (lo que se arregló el 05-10-2026); no son de estas actas.

**Yesid pidió el paquete completo y, «a últimas», PDF dañados: solo el nombre,
que no se puedan abrir.** Los PDF dañados no se hicieron: un «AVAL
ABOGADOS.pdf» que no abre hace creer a quien revise la carpeta que el aval
existe y solo se dañó. Lo propuso Claude: lo que de verdad falte va en un PDF
que sí abre y dice PENDIENTE, qué falta y qué se buscó. Se le dio un segundo
bloque, también solo de lectura en el origen, que junta lo encontrado en
`D:\USUARIO CARTERA\Documents\BUSQUEDA ACTAS 709 Y 720\ENCONTRADOS\`:
- copia una sola vez cada archivo, aunque esté en varias carpetas (compara el
  contenido);
- hace el PDF de la 720 con Excel, desde la copia;
- lista lo que hay al lado de cada archivo encontrado;
- deja todo en «ENCONTRADOS 709 Y 720.zip», para subirlo al chat.

**Resultado del bloque de juntar (18-12, lo corrió Yesid).** Copió 63 archivos
distintos y dejó el ZIP de 16.108 KB. Sacó el PDF de la 720 con Excel, pero el
aviso no dijo de qué hoja: el bloque pedía el nombre de la hoja después de
cerrar el libro, y salió vacío. Se corrigió en el script del scratchpad; la
hoja se ve al abrir el PDF. Lo copiado, por el número que le puso el bloque:
- 709: los dos Excel (03, del 19/02, y 05, del 29/04) y el PDF (04);
- 720: el Excel (59) y el PDF hecho hoy;
- AC000619 (06), y dos AC000639 distintas (61, del 25/02, 89 KB; 02, del
  23/07, 62 KB);
- los avales de abogados (07 y 62), el acta de reunión 358 (60) y la nota
  244684 de la 720 (63);
- nuevo: «Poder Especial.PDF» (58), del 25/02/2026 10:03, cinco copias
  iguales;
- «VERDAD_REFERENCIA_ACTA720.xlsx» (01), del 22/07/2026;
- 50 notas crédito del 25 y el 26/02/2026 (08 a 57), que estaban al lado, en la
  carpeta del Dispensario.

**Las 50 notas crédito de febrero, cruzadas con la relación:**
- todas son de facturas de la 709: 44 facturas, y 6 con dos notas cada una
  (HUS428425, 428523, 432884, 435485, 437582 y 440328);
- de las 100 facturas de la 709, 50 tienen valor aceptado, y las 50 notas son
  todas de esas;
- sin nota de febrero en lo copiado: HUS412682, 416671, 420099, 422238, 433664
  y 437218. La 416671, la 420099 y la 422238 tienen nota del lote V2 (301906,
  311188 y 311199, `docs/CONTEXTO_DISPENSARIO_NOTAS.md` §7). La 433664 es el
  renglón 1291. De la 412682 y la 437218 no salió ninguna nota;
- el número del nombre del PDF es el interno del DGH, no el de la DIAN
  (`tools/renombrar_y_organizar_notas.py`). La 244684 de la 720 también.
- **Ojo:** 13 de esas 44 facturas están en el lote V2 de junio: 12 con nota
  nueva (311xxx) y la HUS440328, que allí figura sin número de nota. De la
  HUS428425 está comprobado: la bitácora del 25-11
  dice que sus notas de febrero, la 302004 y la 302005 de la DIAN, se
  reversaron el 22-06-2026 con las notas débito 311200 y 311201, por falta de
  CUV, y que la reemplazó la 311203. Leídos los PDF, queda comprobado que la
  245105 y la 245106 del DGH son esas dos. De las otras 12 no consta si se
  reversaron. Por eso los PDF de febrero no se dan por las notas vigentes.
- Primero se propuso dejar las notas fuera de la carpeta del acta (MC-26 son los
  cinco del ejemplo). Después Yesid pidió «colocamelos en una carpeta por acta»,
  y van dentro, en la subcarpeta NOTAS CREDITO, con el aviso en el control.

**El paquete final con los originales (18-12).** Yesid subió el ZIP completo
(16 MB), el ZIP sin notas y la lista de la búsqueda, y pidió: «colocamelos en una
carpeta por acta y organizamelo bien y mete los que me hagan falta». Se le
entregó «ACTAS 709 Y 720 DISPENSARIO MEDICO - ORIGINALES.zip» (70 archivos,
16.543 KB). Reemplaza la carpeta armada el 18-12 con la relación, que se
descarta.
- **Cada archivo tiene los mismos bytes que el del PC**: el SHA256 de cada copia
  es el que dejó la búsqueda en «00 LISTA DE LO ENCONTRADO.csv». El ZIP sin notas
  trae los mismos 16 archivos que el completo.
- **Acta 709**:
  - el Excel del 29/04/2026, que es la versión final: el PDF es de ese Excel
    (mismos textos), y los dos firman Leidy Zulay González Contreras y Yesid
    Pérez Badillo;
  - la AC000619, el poder especial y las 50 notas;
  - tres PDF que dicen PENDIENTE, con el membrete de SINAC (habilidad
    oficios-sinac): el aval de abogados, el aval del supervisor y el acta del
    Dispensario de las 5 facturas que no trae la AC000619. Cada uno dice qué
    falta, dónde se buscó y los asuntos para buscarlo en el correo de glosas.
    Su Word va aparte, en «WORD DE LOS PAPELES PENDIENTES».
  - El Excel del 19/02/2026 trae los mismos valores; solo cambia el texto de la
    conciliación en 252 renglones. Estaba en dos carpetas de COMPENSAR y no va.
- **Acta 720, completa**:
  - el Excel del 23/02/2026 y el PDF que sacó Excel el 18-12;
  - los dos avales y la AC000639 del 25/02/2026;
  - el acta de reunión 358, el poder y la nota 244684.
  - La otra AC000639, del 23/07/2026, tiene el mismo texto y no va.
- **Los avales tenían los nombres cruzados, y los dos son de la 720.**
  - «AVAL ABOGADOS.pdf» estaba en la carpeta de la 709 (ACTA DISPENSARIO 619),
    pero es de la HUS0000381744. Se pidió a LEYES Y NEGOCIOS el 20/02/2026 y
    contestó GROW SOLUCIONES SAS el 26/02/2026.
  - «AVAL ABOGADOS GROW.pdf» no es de abogados: es el visto bueno del
    supervisor para la 720 («Solicitud Vo Bo Acta No 720 DISPENSARIO»). Contestó
    «ok» Fabio Sahid Ramírez Chinchilla, de Cartera HUS, el 21/02/2026. En la
    carpeta va como «AVAL SUPERVISOR.pdf».
- **La AC000619 es el acta del Dispensario de la 709, pero trae 95 de las 100
  facturas.**
  - Es del 10/02/2026, de Auditool, con glosa ratificada de $291.545.243,
    aceptado de $62.241.180 y $229.304.063 a pagar.
  - Las 95 facturas tienen los mismos valores que la 709.
  - Faltan la HUS380363, la 402399, la 432292, la 437218 y la 437559. Suman glosa
    de $2.957.447, aceptado de $2.259.545 y levantado de $697.902: justo la
    diferencia.
- **El cuadre de las notas.**
  - Las 50 notas de la 709 suman $57.655.477.
  - Seis facturas no tienen ninguna nota en lo encontrado: la HUS412682, la
    416671, la 420099, la 422238, la 433664 y la 437218. Suman $6.048.088.
  - A la HUS417459 le faltan $797.160: su nota 245064 (DIAN 301961) es de
    $1.931.651, y el acta le acepta $2.728.811. Tiene nota en el lote V2, la
    311186, sin PDF.
  - Las tres cifras dan los $64.500.725.
  - $797.160 es también lo aceptado en la HUS437218, que no tiene nota. Puede ser
    coincidencia; no se comprobó.
  - De las notas, 31 nombran el acta 709 (del 16 al 26/02/2026) y 19 nombran
    un trámite de objeción (de noviembre y diciembre de 2025).
- **En la 720, el aval de abogados (26/02) llegó después de la nota crédito
  (23/02).**
- **Lo demás que no cuadra** está en la hoja NO CUADRA del control:
  - En el Excel de la 709, la celda R1 de la hoja ACTA trae un texto del acta
    710 de la Secretaría de Salud de Santander.
  - En ese mismo Excel, la Hoja1 trae 2.181 renglones de Seguros del Estado SOAT.
    Ni esto ni lo de la R1 sale en el PDF, y no se tocó.
  - En las dos actas AC, la firma del ESM que recibe está en blanco.
  - El visto bueno de la 720 y el poder también están en la carpeta del acta
    N° 806 de Sanidad Naval.
- **El texto de la conciliación del Excel de la 709 no se puede revisar renglón
  por renglón.** En las 42 facturas con varios renglones, el texto es el mismo
  en todos. Por ejemplo, la HUS433664 dice en sus 10 renglones «IPS ACEPTA GLOSA
  POR $108.024», y el renglón del CL0101 ($3.058.255) va como levantado: es el
  1291 de la relación.
- **Fuera de este encargo, en el ejemplo del acta 939 de Seguros del Estado,
  las facturas del aval de abogados no son las del acta.**
  - El aval nombra la HUS500995, la 507083, la 509590, la 517713 y la 520654.
  - El acta trae la HUS507083, la 509590, la 520654, la 570943 y la 573363.
  - Solo coinciden tres.

#### PENDIENTE
- Que Yesid revise el control y copie las dos carpetas a la carpeta de actas
  del servidor.
- Los papeles que faltan de la 709: los dos avales y el acta del Dispensario de
  las 5 facturas. Hay que buscarlos en el correo de glosas, con los asuntos que
  traen los PDF. Pedirlos es decisión de Yesid; si se piden ahora, salen con
  fecha de diciembre.
- Las notas crédito de la 709 (es del frente de notas crédito del Dispensario):
  - cuáles están vigentes, las de febrero o las del lote V2 (13 facturas);
  - la HUS417459, a la que le faltan $797.160;
  - la HUS412682, la 433664 y la 437218, que no tienen nota.
- Que Yesid diga qué hacer con el 1291 y con los demás renglones de la relación
  que no cuadran: corregir la relación o dejarla así.
- La plantilla del Motor rotula «VALOR A REFACTURAR» la casilla del ratificado
  (S9), y el acta 939 ya dice «VALOR RATIFICADO». Si Yesid quiere, se cambia la
  plantilla en un PR con su prueba.
- El acta 939: revisar el aval de abogados contra las facturas del acta.

#### LO QUE SIGUE
- Con la respuesta del correo, cambiar cada PDF PENDIENTE de la 709 por el papel
  de verdad, con su nombre sin « - PENDIENTE».

#### CHANGELOG
- Sin cambios de código en el repositorio. Los scripts de esta entrega quedaron
  en el scratchpad de la sesión, como los bots de un solo uso con datos reales:
  - `leer_relacion.py` lee las filas pegadas;
  - `revisar_textos.py` tiene las reglas R1 a R8;
  - `armar_actas.py` y `control_y_leeme.py` arman las actas, el control y el
    LEEME;
  - `buscar_actas_709_720.ps1` es la búsqueda que se le dio a Yesid;
  - `juntar_encontrados.ps1` junta lo encontrado y arma el ZIP para el chat.
    Se probó con PowerShell 7 sobre un árbol armado a propósito: no copia los
    temporales de Office (~$), copia una sola vez lo repetido y deja bien los
    nombres con «°» y «º». La parte de Excel solo se puede probar en el PC.
    En el PC sí sacó el PDF; el 18-12 se le corrigió el aviso, que pedía el
    nombre de la hoja después de cerrar el libro.
  - `armar_paquete_final.py` arma las dos carpetas con los originales.
    Comprueba el SHA256 de cada copia contra la lista de la búsqueda y lee las
    AC del texto del PDF. Si no cuadra algo de lo de arriba, se detiene. Deja el
    control (8 hojas), el LEEME y el ZIP. Los tres PDF PENDIENTE salen de
    `armar_oficio.py --pdf`. El contenedor no tiene la letra Bookman Old Style,
    así que salen con una parecida; el LEEME lo dice.
  - La fecha de las notas se lee ahora con `\d{1,2}/\d{1,2}/\d{4}`: con dos
    dígitos fijos se perdían 10, que tienen el día de un solo dígito.
- `docs/DECISIONES_DEL_AUDITOR.md`: MC-26, qué lleva la carpeta de un acta. El
  18-12 se le agregó, como propuesta de Claude, lo que se hizo con lo que falta
  y con las notas.
