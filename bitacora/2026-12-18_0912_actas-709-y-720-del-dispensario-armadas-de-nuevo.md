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

#### PENDIENTE
- Que Yesid corra la búsqueda y pase la salida. Si aparece el original, se usa
  ese y se descartan los armados.
- Si no aparece, falta llenar el periodo, el acta del Dispensario (para la 720,
  ¿la AC000639?), la fecha de cada factura, la descripción de la glosa, el
  abogado, el tipo de las 71 CL y las firmas.
- Conseguir los dos avales y el acta firmada por el Dispensario, o pedirlos con
  los textos que se dieron en el chat. Pedirlos es decisión de Yesid.
- Que Yesid diga qué hacer con el 1291 y con los demás renglones de la relación
  que no cuadran: corregir la relación o dejarla así.
- La plantilla del Motor rotula «VALOR A REFACTURAR» la casilla del ratificado
  (S9), y el acta 939 ya dice «VALOR RATIFICADO». Si Yesid quiere, se cambia la
  plantilla en un PR con su prueba.

#### LO QUE SIGUE
- Con la salida de la búsqueda, revisar lo que aparezca y armar la carpeta
  completa de cada acta para el servidor.

#### CHANGELOG
- Sin cambios de código en el repositorio. Los scripts de esta entrega quedaron
  en el scratchpad de la sesión, como los bots de un solo uso con datos reales:
  - `leer_relacion.py` lee las filas pegadas;
  - `revisar_textos.py` tiene las reglas R1 a R8;
  - `armar_actas.py` y `control_y_leeme.py` arman las actas, el control y el
    LEEME;
  - `buscar_actas_709_720.ps1` es la búsqueda que se le dio a Yesid.
- `docs/DECISIONES_DEL_AUDITOR.md`: MC-26, qué lleva la carpeta de un acta.
