### AXA COLPATRIA: la liquidación en PDF entra al botón (25-11)

**El pedido.** Yesid subió `Liquidacion_23191148.pdf` (AXA) y
`SERVICIOS_FACTURADOS_DGH…xlsx` al botón «Objeciones DGH»: «subi este de axa en
pdf pero el motor no lo reconocio ayudame hacer y de paso saca esto de axa y el
de famisanar para que el motor sepa que hacer».

**Por qué no lo tomaba:**
- el bot de AXA solo leía el Excel de la hoja GLOSA, el que se armó a mano el
  19-10;
- la pantalla tomaba como de EMSSANAR todo PDF que no fuera de MUNDIAL ni de
  POSITIVA.

**El PDF.** Es la «LIQUIDACIÓN DE RECLAMACIÓN SOAT» de la reclamación
23191148, factura HUS0000556664 (fecha de liquidación 11-10-2026):
- una tabla con los 25 servicios de la cuenta: Cant., Código SOAT,
  Procedimiento, Observaciones, Cobrado, Objetado, Liquidado y Aceptado;
- los totales: cobrado $10.043.380, objetado $3.025.800 y liquidado
  $7.017.580;
- el DETALLE de los materiales de osteosíntesis (MAOS): tres tornillos y un
  pin, ninguno objetado.

AXA objetó 9 renglones. En el DGH la factura tiene un saldo de $3.025.800, lo
mismo que objetó AXA.

**Lo que se hizo en el motor:**
- **El lector del PDF** (`leer_axa_pdf`). Lee la tabla por la cuadrícula
  dibujada, así que un texto de seis líneas sigue siendo un solo renglón, y si
  el renglón sigue en la otra página, también. Entran solo los renglones con
  Objetado, iguales a los de la hoja GLOSA.
  - Si los renglones no suman al peso los totales del PDF, se para y no
    entrega nada.
  - La misma reclamación subida dos veces entra una sola vez.
  - El nombre del accidentado no se lee.
- **El DETALLE.** Si AXA objeta un ítem, va con su renglón de grupo (el que
  dice «VISUALIZAR DETALLE LIQUIDACION MAOS») y con el código del hospital que
  trae (FMO00515). Si la factura tiene ese código en el DGH, manda ése, sin
  buscar por el nombre.
  - En este lote AXA escribió «FMO0516», y el DGH lo tiene como FMO00516:
    para ése se busca por el nombre.
- **La pantalla** reconoce el PDF de AXA y lo manda al bot de AXA. No deja
  mezclar el PDF con el Excel. La consola también recibe PDF (`--entrada`, uno
  o varios).
- **Los códigos de glosa salen del texto de AXA**, porque el PDF no trae la
  causal de trabajo del Excel. Lo propuso Claude, sobre las causales que ya
  estaban aprobadas (OT-05), y falta que Yesid lo confirme:
  - «hace parte integral de la cirugía mayor» es lo incluido en la cirugía
    principal (FA5802): la ligamentorrafia, la sutura (AXA escribió
    «PROCEDIMIMIENTO») y los honorarios del grupo 10;
  - un RX o un TAC objetado por un porqué clínico es apoyo diagnóstico no
    pertinente (CL0801). Los tres del lote lo dan: «no son pertinentes», el
    examen físico y «no se cumplen criterios de costo eficiencia»;
  - si el porqué es que falta un soporte, no lleva código.
- **Lo que decidió Yesid** (con las dos preguntas, para este lote y los que
  vengan):
  - la interconsulta «que derivó en procedimiento» (39140, $87.400): «FA0206
    (Recomendado)». La FA0202 sigue para las consultas posteriores a la
    cirugía (Art. 75);
  - el MVC de la consulta de urgencias (39145, $100, cobrada en $90.100 y
    reconocida en $90.000): «TA0201 (Recomendado)», el mismo de MUNDIAL.

  La consulta de urgencias que AXA reliquida porque no era urgencia sigue con
  CL5301.
- **CRDOBSERV.** El nombre SOAT del PDF («…AL VALOR DE LA REGIÓN AGREGAR:») ya no
  deja dos puntos dobles antes del texto.

**Lo que se entregó** (en el chat):
- `OBJECIONES_AXA_11102026.xlsx`, el que se sube. Lleva en el nombre la fecha
  de la liquidación (DGH-11) y en las celdas la del cargue, 25/11/2026 (G-01).
  - 9 renglones, $3.025.800, igual a lo que objetó AXA.
  - CROTIPOBJ 2 (MIXTA).
  - Los códigos: FA5802 en 4, CL0801 en 3, FA0206 y TA0201.
- `CRUCE_AXA_11102026.xlsx`, con 2 renglones en REVISAR: los honorarios del
  grupo 10 (39108 y 39121), que van con el 14332 de la ligamentorrafia (P-80).

**Cómo se comprobó:**
- Otro lector de PDF (pdfplumber) saca los mismos 25 renglones, con la misma
  cantidad, el mismo código y los mismos cuatro valores.
- `verificar_objeciones_dgh` sale VERDE sobre una copia del export con los
  códigos SOAT agregados, con lo que AXA dice que se cobró. Sin esa copia sale
  ROJO solo por los 9 SOAT, como en MUNDIAL (P-80).

**Un riesgo que queda:** el 14332 lleva $813.800: la ligamentorrafia,
$358.600, más sus honorarios del grupo 10, $308.800 y $146.400. En el export
del DGH la ligamentorrafia (817204) vale $662.100. Si la cuenta de AXA tiene el
14332 por ese valor, DGH lo devuelve con «El VALOR OBJECION no puede ser
mayor…». En ese caso se vuelve a armar el archivo completo con el archivo de
errores o con la factura de la entidad en DGH (`--factura-dgh`, P-82).

#### PENDIENTE
- El resultado del cargue en DGH, sobre todo el del 14332.
- Que Yesid confirme lo que propuso Claude: los códigos que salen del texto,
  sin la causal de trabajo (OT-05).
- Las cifras con centavos en el PDF no se han visto en un lote real. El lector
  las corta al peso, como todos los bots.

#### LO QUE SIGUE
- En el PC de cartera, el arreglo llega solo cuando se fusione el PR. Si se
  necesita ya: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).

#### CHANGELOG
- `tools/organizar_objeciones_axa.py`:
  - `es_liquidacion_axa()`, `leer_liquidacion_axa()`,
    `comprobar_liquidacion_axa()`, `objeciones_de_la_liquidacion()` y
    `leer_axa_pdf()`: el PDF, por su cuadrícula (`_rayas_pdf`, `_bordes_en`,
    `_franjas`, `_celdas_pdf`);
  - `_items_del_detalle()`: los ítems objetados del DETALLE, con
    `codigo_dgh`, y `_planear_grupo()` usa ese código si la factura lo tiene;
  - `codigo_de_glosa()`: `_INCLUIDO_EN_PRINCIPAL` reconoce «hace parte
    integral de la cirugía mayor»; `_SIN_JUSTIFICACION` y `_FALTA_SOPORTE`
    sacan la pertinencia del porqué; `_INTERCONSULTA_QUE_DERIVO` → FA0206;
    `_CONSULTA` → TA0201 (con porqué clínico, CL5301);
  - `construir_crdobserv()`: sin dos puntos dobles;
  - `main()`: `--entrada` acepta uno o varios PDF;
  - el aviso de los ítems del PDF que no tienen su renglón.
- `app/services/objeciones_dgh_service.py`: `detectar_entidad()` reconoce el
  PDF de AXA; `_filas_axa()` lee los PDF y no los deja mezclar con el Excel.
- `static/index.html`: la ayuda de la casilla 1 nombra la liquidación de AXA.
- Pruebas:
  - `tests/test_tools/test_axa_la_liquidacion_en_pdf.py` (35, nueva). Con el
    bot de antes fallan 29;
  - `test_organizar_objeciones_axa.py`: la tarifa de la consulta ya no es «sin
    código»; en su lugar, la del traslado.
- Registro (`docs/DECISIONES_DEL_AUDITOR.md`): OT-05.
- Guías: `docs/OBJECIONES_DGH_WEB.md` (AXA en la tabla de entidades) y el
  inventario de `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`.
