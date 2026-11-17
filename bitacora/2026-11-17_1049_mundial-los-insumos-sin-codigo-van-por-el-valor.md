### SEGUROS MUNDIAL: los OBJECIONES del lote del 11-11, y los insumos sin código van por el valor (17-11)

**El pedido.** Yesid mandó `LIQ-20261111012689.pdf` y
`SERVICIOS_DE_FACTURAS_DGH..xlsx`: «ahora vamos hacer este de mundial y de una
vez lo colocamos en el motor que algunos servicios no tienen código de servicio
entonces tener en cuenta por el valor con el archivo de servicios facturados
para saber que servicio estan glosando».
- El PDF es una liquidación de siniestros SOAT de SEGUROS MUNDIAL, del
  11-11-2026: 4 reclamaciones, 90 renglones, 53 de ellos objetados por
  $11.087.283,74.
- El export del DGH trae 18.637 servicios de 482 facturas. Están las cuatro.

**Lo que salía con el bot de antes:**
- 12 renglones de medicamentos e insumos en BAJA, con «lo completó el bot»:
  - 11 de ellos con el código genérico de MUNDIAL: «00010 INSUMOS MEDICOS» y
    «00000 MEDICAMENTO». La observación no dice cuál es, porque son los
    insumos de la tomografía: «Se objeta tomografía de abdomen no
    pertinente». El bot tomaba «tomografía de abdomen» como el nombre del
    ítem y lo escribía en el CRDOBSERV;
  - el otro, la «IC2510 Bureta 150ml» de la HUS570805, cayó en la JERINGA
    DESECHABLE 10 ML: las dos dicen «ML». En el DGH es el BURETROL, de $6.900.
- 8 renglones sin código de glosa: las causales 2022, 2062 y 6232 no estaban
  en la tabla, y DGH rechaza el archivo así.
- El «Iobitridol» de la HUS570805 salía como si MUNDIAL no lo nombrara: la
  observación dice «Se objeta medicamento Iobitridol…», y el bot botaba todo
  lo que empezara por «medicamento».

**Lo que se entregó** (en el chat, no en el repositorio):
- `OBJECIONES_SEGUROS MUNDIAL_11112026.xlsx`, el que se sube:
  - 53 renglones por $11.087.283, igual a lo objetado en el PDF;
  - un consecutivo por factura (1 a 4);
  - CROTIPOBJ: la HUS572870 es 1 (solo CL), las otras tres son 2 (mixtas);
  - fechas del 17/11/2026, la del cargue (G-01);
  - ningún código de glosa ni de servicio vacío.
- `CRUCE_SEGUROS MUNDIAL_11112026.xlsx`, con 7 renglones en REVISAR (antes
  eran 18).

| Factura | Objetados | Valor |
|---|---:|---:|
| HUS0000572870 | 1 | $838.500 |
| HUS0000568369 | 14 | $2.534.196 |
| HUS0000570805 | 19 | $5.033.270 |
| HUS0000572172 | 19 | $2.681.317 |
| **Total** | **53** | **$11.087.283** |

- La Bureta objetada en $1.825,74 va como $1.825. El cargue no recibe
  centavos, y así lo hace `_dinero.a_entero` en todos los bots.
- 26 renglones van con el código SOAT que nombra MUNDIAL (P-80). Ninguno está
  en el export, que trae los CUPS. Por eso `verificar_objeciones_dgh --base`
  los da ROJO.

**Los 12 que se ubicaron por el valor.** En cada factura, un solo servicio del
export vale lo que MUNDIAL dice que se cobró, y con la misma cantidad:

| Factura | MUNDIAL | Vale | Quedó con |
|---|---|---:|---|
| HUS568369 | 00010 INSUMOS MEDICOS | $6.900 | FMQ0535 EQUIPO… BURETROL |
| HUS568369 | 00010 INSUMOS MEDICOS | $5.800 | FMQ0112 CATETER INTRAVENOSO 18 |
| HUS568369 | 00000 MEDICAMENTO (2) | $206.000 | 224249-2 IOBITRIDOL 300MG/50ML |
| HUS568369 | 00010 INSUMOS MEDICOS (2) | $291.600 | FMQ1352 SISTEMA… MEDIOS DE CONTRASTE |
| HUS570805 | 00000 Iobitridol (2) | $206.000 | 224249-2 IOBITRIDOL |
| HUS570805 | 00010 sistema para… medios de contraste | $145.800 | FMQ1352 |
| HUS570805 | 00010 equipo extensión doble válvula | $45.400 | FMQ1921 |
| HUS570805 | IC2510 Bureta 150ml | $6.900 | FMQ0535 BURETROL (MEDIA, en REVISAR) |
| HUS572172 | 00010 INSUMOS MEDICOS | $145.800 | FMQ1352-1 |
| HUS572172 | 00010 INSUMOS MEDICOS | $45.400 | FMQ1921 |
| HUS572172 | 00000 MEDICAMENTO (2) | $206.000 | 224249-2 IOBITRIDOL |
| HUS572172 | 00010 INSUMOS MEDICOS | $6.900 | FMQ0535-2 BURETROL |

**Los 7 de REVISAR:**
- 4 con la causal 2062 (TA0601, falta confirmarla): las jeringas y los
  catéteres, de $28 a $1.389;
- los 2 TAC de columna de la HUS570805 ($711.500 cada uno), con la 6232: van
  con CL0801 y no con CL2301;
- la Bureta (MEDIA, por el valor).

**Comprobado aparte:**
- Con otro lector del PDF (`pdftotext`), los 53 renglones objetados tienen el
  mismo código y el mismo valor, en el mismo orden y en cada factura. También
  coinciden las causales y lo reclamado por factura.
- `verificar_objeciones_dgh` sale VERDE, con 0 errores, sobre una copia del
  export a la que se le agregaron los 40 códigos SOAT con lo que MUNDIAL dice
  que se cobró. Revisó formato, consecutivo, reglas 1 a 4 y topes. Sin esa
  copia sale ROJO solo por los 26 SOAT.
- No se pudo correr otra vez el lote del 23-10, porque sus dos PDF no están en
  este contenedor. De las 39 pruebas que ya tenía el bot, 38 pasan igual. La
  otra decía que el genérico sin nombre va siempre a REVISAR, y se cambió.

**Lo que decidió Yesid, el mismo día** (después de fusionado el #1172):
«dale con las tres como las propusiste». Quedó en OT-07 como decisión suya, y
salió de P-124:
1. lo ubicado por el valor, si es uno solo y con la misma cantidad, no va a
   REVISAR;
2. las causales 2022 → TA0201, 2062 → TA0601 (no FA0105) y 6232 → CL2301, con
   CL0801 en la tomografía;
3. los insumos de la tomografía objetados con la 6082 van con CL0801, el de la
   causal.

En el bot: la 2062 deja de ser dudosa, la 6232 en el TAC ya no pide
confirmar, y el aviso del lote solo nombra las causales que siguen sin
confirmar. Con eso el lote del 11-11 queda con 1 renglón en REVISAR, la
Bureta (antes 7). El OBJECIONES no cambia, celda por celda: solo cambia la
hoja REVISAR del CRUCE, y se le volvió a mandar.

#### PENDIENTE
- El resultado del cargue en DGH. Todavía no se sabe de ningún cargue de
  MUNDIAL, ni del SOAT en los procedimientos.
- P-124: la tabla de las demás causales (la del 28-10) sigue sin confirmar.

#### LO QUE SIGUE
- Si DGH devuelve errores, se ajusta el bot con ese archivo y se entrega otra
  vez el archivo COMPLETO (DGH-01).
- Si el cargue se hace otro día, se corre otra vez con esa fecha (`--fecha`).
- `verificar_objeciones_dgh.py` no sabe que en MUNDIAL y AXA los
  procedimientos van por el SOAT: con el export solo, siempre los da ROJO.

#### CHANGELOG
- **`tools/organizar_objeciones_mundial.py`**:
  - `_por_el_valor`: el medicamento o insumo de la factura que vale lo que
    MUNDIAL dice que se cobró. Va primero en los códigos genéricos (00000,
    00009, 00010, 00014), y en los demás cuando el nombre no cruza;
  - `CODIGO_DE_CAUSAL`: 2022, 2062 y 6232. La 2062 queda como dudosa, y
    `codigo_de_glosa` pone CL0801 a la 6232 sobre una imagen o un laboratorio;
  - `nombre_del_item`: quita «medicamento» del principio («medicamento
    Iobitridol…»). En un código genérico de suministros, una tomografía no es
    el ítem;
  - `_completar`: el «ML» y los números no cuentan como nombre;
  - si hubo renglones por el valor, el lote lo avisa.
- **`tools/_cruce_dgh.py`**: `palabras_del_nombre`, que era de POSITIVA y ahora
  la usan los dos bots. No cambia ningún criterio del cruce (DGH-17).
- **`tools/organizar_objeciones_positiva.py`**: usa la de `_cruce_dgh`. Sus 87
  pruebas pasan igual.
- **`tests/test_tools/test_organizar_objeciones_mundial.py`**: de 39 a 59
  pruebas. Lo nuevo se dañó a propósito de 19 maneras. 18 rompen al menos una
  prueba. La otra no cambia nada: lo que no es genérico ya va siempre con
  aviso.
- **`docs/DECISIONES_DEL_AUDITOR.md`**: OT-07 y P-124.
- (Después de la decisión de Yesid) **`tools/organizar_objeciones_mundial.py`**:
  `CAUSALES_CONFIRMADAS` (2022, 2062 y 6232), que ya no van a REVISAR por el
  código de glosa; la 2062 sale de `CAUSALES_DUDOSAS`; el aviso del lote
  nombra solo las causales que faltan por confirmar. Tres pruebas más (60), y
  el registro: lo decidido pasa de P-124 a OT-07.
- **`docs/OBJECIONES_DGH_WEB.md`**: el renglón de SEGUROS MUNDIAL, que no
  estaba.
- **`docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`**: el tamaño de los dos bots.
