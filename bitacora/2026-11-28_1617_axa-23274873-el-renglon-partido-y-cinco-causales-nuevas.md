### AXA 23274873: el renglón partido y cinco causales nuevas (28-11)

**El pedido.** Yesid subió `Liquidacion_23274873.pdf` (AXA) y
`SERVICIOS_FACTURADOS_DGH...xlsx`: «ahora vamos a realizar un archivo de
objeciones de AXA».

**El PDF.** Es la «LIQUIDACIÓN DE RECLAMACIÓN SOAT» de la reclamación
23274873, factura HUS571097 (HUS0000571097 en el DGH), con fecha de
liquidación 03-11-2026:
- 63 renglones en tres páginas, y el DETALLE de medicamentos, insumos y
  osteosíntesis: 78 ítems, ninguno objetado;
- cobrado $35.074.794, objetado $5.135.200 y liquidado $29.939.594.

AXA objetó 14 renglones. En el export, el saldo de la factura es $35.074.794,
lo mismo que cobró el hospital.

**Lo que no dejaba armar el archivo:**
- **El bot se paraba con «no cuadra», por $105.300.**
  - El último renglón de la página 1, la TERAPIA OCUPACIONAL (29113), sigue en
    la página 2, y AXA no le pone la raya de abajo.
  - El lector arma cada renglón de raya a raya, así que lo perdía.
  - El pedazo de texto de la página 2 se le pegaba a la BLEFARORRAFIA, el
    renglón de arriba.
- **Ya leídos, los 14 renglones salían sin código de glosa.** AXA escribió
  causales aprobadas con otras palabras («hace parte integral de 13581», «sin
  indicación clínica relacionada con el AT»). Además trajo cinco que no estaban
  en la lista (OT-05).
- **Los glóbulos rojos tenían el código equivocado.**
  - AXA pone en su tabla el código que reconoce, el 30104.
  - El hospital cobró el 911107 (leucorreducidos, 2 × $591.800), que en el
    SOAT es el 30105. Lo dice el mismo texto de AXA: «no se reconoce cod
    30105… se reconoce 30104».
  - En la cuenta está el 30105. Con el 30104, DGH lo habría rechazado con «no
    tiene asociado el servicio».

**Lo que decidió Yesid** (cinco preguntas sobre esta factura):
- la terapia ocupacional que no se reconoce en simultáneo con las terapias
  físicas: «CL5701». Claude recomendaba FA5702;
- los glóbulos rojos no pertinentes, pagados como la unidad corriente:
  «CL5701 (Recomendado)»;
- el MVC de la aplicación de glóbulos rojos: «TA5701 (Recomendado)»;
- el doppler que hace parte de los derechos de sala del catéter: «FA0502
  (Recomendado)»;
- el Coombs indirecto «sin hallazgos en RAI que soporte su realización»:
  «SO0801 (Recomendado)», falta de soporte.

**Lo que propuso Claude** (son causales ya aprobadas, dichas de otra manera;
falta que Yesid lo confirme):
- la cirugía 13766 y sus honorarios, sala y materiales del grupo 12, que
  «hace parte integral de 13581» → FA5802;
- cuatro laboratorios «sin indicación clínica relacionada con el AT» → CL0801.
  Si él prefiere tomarlo como cobertura (CO0801), se cambia;
- los glóbulos rojos con el 30105 en SLNSERPRO (P-80).

**Lo que se hizo en el motor:**
- El lector cierra el último renglón de la página donde baja la raya de la
  columna, aunque no tenga raya abajo.
- Los códigos de las causales de hoy.
- Cuando AXA nombra el renglón por su código y no dice qué es, lo dice el
  capítulo del manual SOAT de ese código: 19 laboratorio, 21 imágenes, 31
  ecografía y doppler, 30 banco de sangre.
- Cuando AXA liquida con otro código, el renglón va con el que se cobró, y el
  bot lo avisa en REVISAR.
- El lote del 25-11 (`Liquidacion_23191148.pdf`) sale idéntico, en el
  OBJECIONES y en las tres hojas del CRUCE.

**Lo que se entregó** (en el chat):
- `OBJECIONES_AXA_03112026.xlsx`, el que se sube. Lleva en el nombre la fecha
  de la liquidación (DGH-11) y en las celdas la del cargue, 28/11/2026 (G-01).
  - 14 renglones, $5.135.200, lo mismo que objetó AXA. CROTIPOBJ 2 (MIXTA).
  - Los códigos: FA5802 en 5 ($3.817.300), CL0801 en 4 ($209.800), CL5701 en
    2 ($375.100), SO0801 ($34.000), TA5701 ($122.300) y FA0502 ($576.700).
  - VERDE en `verificar_objeciones_dgh`, sobre una copia del export con los
    códigos SOAT y lo que AXA dice que se cobró. Lo cobrado de cada código
    cuadra al peso con su servicio del DGH: el 13766 con el 798701
    ($3.817.300), el 30105 con el 911107 y el 29113 con el 938303.
- `CRUCE_AXA_03112026.xlsx`, con 5 renglones en REVISAR: los cuatro del grupo
  12, que van con el 13766 (P-80), y los glóbulos rojos con el 30105.

#### PENDIENTE
- El resultado del cargue en DGH, sobre todo el del 30105 y el del 13766, que
  lleva la cirugía entera ($3.817.300).
- Que Yesid confirme lo que propuso Claude: FA5802 para «hace parte integral
  de» un código, CL0801 (o CO0801) para «sin indicación clínica relacionada
  con el AT» y el código que se cobró en SLNSERPRO.
- Sigue sin saberse cómo le fue al cargue del 25-11 (la HUS0000556664 y su
  14332).

#### LO QUE SIGUE
- En el PC de cartera, el arreglo llega solo cuando se fusione el PR. Si se
  necesita ya: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).

#### CHANGELOG
- `tools/organizar_objeciones_axa.py`:
  - `_franjas()`: el último renglón de una página sin raya de abajo llega hasta
    donde baja la raya vertical;
  - `codigo_de_glosa()`:
    - `_PARTE_INTEGRAL_DE_OTRO` → FA5802, solo en la cirugía y en sus tarifas
      por grupo;
    - `_EN_LA_SALA` → FA0502;
    - `_SOPORTE_DE_LA_REALIZACION` → SO0801, en un apoyo diagnóstico;
    - `_SIMULTANEO` → CL5701, en una terapia;
    - TA5701 en el MVC de la sangre;
    - «sin indicación clínica» en `_SIN_JUSTIFICACION`;
  - `clase_del_renglon()`, `es_procedimiento_quirurgico()`, `_es_de_la_cirugia()`
    y `_habla_del_renglon()`: qué es el renglón por el capítulo del manual SOAT,
    solo cuando AXA lo nombra por su código;
  - `codigo_cobrado()`: con «no se reconoce cod X… se reconoce Y», el renglón
    va con el X, y se avisa;
  - el aviso de OT-05 dice 19-10, 25-11 y 28-11-2026.
- `tests/test_tools/test_axa_la_liquidacion_en_pdf.py`: 17 pruebas nuevas.
  Cubren el renglón sin raya de cierre, los códigos del lote, lo que sigue sin
  código, el código que se cobró y el lote de punta a punta. Con el bot de
  antes fallan 13.
- Registro (`docs/DECISIONES_DEL_AUDITOR.md`): OT-05 y P-80. Inventario de
  `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`.
