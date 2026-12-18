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
  CUV, y que la reemplazó la 311203. Que la 245105 y la 245106 del DGH sean esas
  dos es probable, sin comprobar. De las otras 12 no consta si se reversaron.
  Por eso los PDF de febrero no se dan por las notas vigentes.
- Las notas crédito no van en la carpeta del acta: MC-26 son los cinco del
  ejemplo. Quedan en la lista de control, con ese aviso (lo propuso Claude).

#### PENDIENTE
- Que Yesid suba «ENCONTRADOS 709 Y 720.zip» (16 MB) al chat. Con eso se arma el
  paquete final de cada acta con los originales, y se descartan las actas
  armadas el 18-12. Si el chat no lo recibe por el peso, se le dio un bloque que
  arma uno sin las 50 notas de febrero.
- Ver qué es el «Poder Especial.PDF» y cuál de las dos AC000639 es la que vale.
- Las notas crédito de la 709: cuáles están vigentes, las de febrero o las del
  lote V2, y si las 6 facturas con dos notas tienen una repetida. Es del frente
  de notas crédito del Dispensario, no del acta.
- Ver cuál de las dos versiones del Excel de la 709 es la final, de qué acta es
  cada aval de abogados y si la AC000619 es el acta del Dispensario de la 709.
- El aval del supervisor: buscarlo en el correo (textos en el chat) o pedirlo.
  Pedirlo es decisión de Yesid.
- Que Yesid diga qué hacer con el 1291 y con los demás renglones de la relación
  que no cuadran: corregir la relación o dejarla así.
- La plantilla del Motor rotula «VALOR A REFACTURAR» la casilla del ratificado
  (S9), y el acta 939 ya dice «VALOR RATIFICADO». Si Yesid quiere, se cambia la
  plantilla en un PR con su prueba.

#### LO QUE SIGUE
- Con el ZIP de lo encontrado, abrir cada archivo, comprobar los originales
  contra la relación y entregar las dos carpetas completas, como el ejemplo del
  acta 939, listas para el servidor.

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
- `docs/DECISIONES_DEL_AUDITOR.md`: MC-26, qué lleva la carpeta de un acta.
