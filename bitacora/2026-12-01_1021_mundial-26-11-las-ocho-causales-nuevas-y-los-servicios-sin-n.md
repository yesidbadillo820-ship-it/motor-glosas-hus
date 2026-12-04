### MUNDIAL 26-11: las ocho causales nuevas y los servicios sin nombre (01-12)

Yesid mandó tres archivos: la liquidación de SEGUROS MUNDIAL
`LIQ-20261126015969.pdf`, el export de servicios del DGH y su
`OBJECIONES_1.xlsx`, que ya traía una parte llena a mano. Pidió completarlo y
homologar al código de lo que se prestó los servicios que el PDF no nombra.
MUNDIAL los escribe como «MEDICAMENTO», «INSUMOS MEDICOS» o «MATERIALES DE
OSTEOSINTESIS», o solo con el nombre del producto.

- **Se entregaron** `OBJECIONES_SEGUROS MUNDIAL_26112026.xlsx` y
  `CRUCE_SEGUROS MUNDIAL_26112026.xlsx`.
  - Son 5 facturas, 240 renglones y $25.949.602, lo mismo que objetó MUNDIAL.
  - Las fechas son las de su archivo, 26/11/2026.
  - No se tocó ninguna celda que él había llenado.
- **Códigos de glosa:** se llenaron 128. Ocho causales no estaban en la tabla,
  y él las decidió con preguntas de opciones (OT-07):

  | Causal | Código |
  |---|---|
  | 3012 | SO0101, en todos los renglones |
  | 9421 | CL0801 |
  | 1121 | CO0601 |
  | 1026 | FA0206 |
  | 1051 | FA0501 |
  | 2033 | TA0301 |
  | 2064 | TA0601 |
  | 3412 | SO4101 |

- **Servicios (SLNSERPRO).** La HUS0000584292 y la HUS0000576100 traen en el
  export sus medicamentos e insumos como «MED · MEDICAMENTO ANULAR», sin
  código.
  - Se buscó el código real de cada producto en todo el export (493 facturas),
    como lo hizo él a mano en la 576100. Primero va el código que él ya había
    usado en el lote para ese producto. Si no lo hay, el del nombre y el valor
    por unidad, con el mismo cruce del motor. Así se llenaron 52 (P-124).
  - **15 quedaron vacíos**, con sus candidatos en la hoja REVISAR, porque
    MUNDIAL no dice cuál es y varios productos valen lo mismo:
    - 6 catéteres «Cateter insyte 18,20,22», cuyos tres calibres valen $5.800;
    - las agujas, donde siete calibres valen $200;
    - otros 8.

    DGH no recibe el archivo con celdas vacías.
- **Un renglón del bot cambiado:** el 122 de la HUS0000554611 pasó del catéter
  18 (FMQ0112) al 22 (FMQ0114). Con FMQ0112, dos renglones sumaban $23.200
  objetados, y la factura cobró $11.600 de ese catéter. La celda era igual a
  la que pone el bot, así que no la escribió él.
- **50 códigos suyos no siguen la cuenta de su causal**, por ejemplo SO0701 en
  laboratorios de la 9421 o FA0701 en la 3012. No se tocaron, y están en la
  hoja «CODIGOS A MANO» del CRUCE para que los mire.
- **El bot aprendió las ocho causales.** El próximo lote de MUNDIAL sale con su
  código sin preguntar.
  - La 9421 y la 1121 valen solo para el servicio sobre el que él las decidió:
    el laboratorio clínico y los materiales de osteosíntesis.
  - En otro servicio, el renglón sale sin código y va a REVISAR, con un aviso
    que lo dice. Antes ese aviso habría dicho, sin ser cierto, que la causal no
    estaba en la tabla.
- **Comprobado con los tres lotes reales de MUNDIAL.**
  - Los del 11-11 y del 19-11 salen idénticos.
  - En el del 26-11 ya no quedan renglones sin código, salvo los de la 1013,
    la 1061 y la 3072.
- **Un error en una pregunta:** la de la 9421 decía que quedaban 22 renglones
  sin código, y eran 27. El código es el mismo.

#### PENDIENTE

- Llenar los 15 servicios vacíos antes de subir: los llena él, o dice cuál va
  y se le arma el archivo completo otra vez.
- Ver si DGH acepta los códigos reales en las dos facturas «MED». Si contesta
  «la cuenta por cobrar no tiene asociado el servicio», se corre otra vez con
  ese archivo de errores.
- Que él mire los 50 códigos puestos a mano que no siguen su causal.
- El archivo lleva la fecha 26/11/2026, como el suyo. G-01 pide la fecha del
  cargue: si la quiere con la fecha del día en que suba, se arma de nuevo.
- La 1013, la 1061 y la 3072 siguen sin código en la tabla. En el próximo lote
  se le preguntan.
- Falta que diga si, en los próximos lotes, el bot homologa solo los «MED» al
  código real (P-124). Hoy el bot pone MED.

#### LO QUE SIGUE

- Con la respuesta de DGH a este cargue: si acepta los códigos reales en las
  facturas «MED», proponerle a Yesid que el bot lo haga solo.

#### CHANGELOG

- `tools/organizar_objeciones_mundial.py`:
  - `CODIGO_DE_CAUSAL` con la 1026, 1051, 2033, 2064, 3412, 3012, 9421 y 1121, y
    las ocho en `CAUSALES_CONFIRMADAS`;
  - `SOLO_PARA` y, en `codigo_de_glosa`, las guardas de la 9421 (sin
    LABORATORIO en el texto) y la 1121 (sobre un servicio);
  - `AVISO_SIN_CODIGO_ACA`, en el renglón y en los avisos del lote, en vez de
    «no está en la tabla».
- `tests/test_tools/test_organizar_objeciones_mundial.py`:
  `TestLasCausalesDelLoteDel26_11`. Prueba la tabla, cada causal con su
  código, las dos guardas, la 9421 de punta a punta y el aviso en otro
  servicio.
- `docs/DECISIONES_DEL_AUDITOR.md`: OT-07 (las ocho del 01-12-2026) y P-124
  (lo que hizo Yesid con el «MED» y cómo se llenaron los 52).
