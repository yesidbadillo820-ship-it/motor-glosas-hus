### LA PREVISORA 10463056: OBJECIONES con la causal vieja homologada (01-12)

Yesid mandó la liquidación SOAT de LA PREVISORA (egreso 10463056, factura
HUS576819, liquidada el 16-11-2026) y el export de servicios del DGH. Pidió
homologar a los códigos nuevos las causales que vienen con el número viejo
dentro de la observación y armar el OBJECIONES con todo lo glosado.

- **Se entregaron** `OBJECIONES_LA PREVISORA_16112026.xlsx` y
  `CRUCE_LA PREVISORA_16112026.xlsx`.
  - Son 18 renglones por $1.053.916, lo mismo que objetó LA PREVISORA.
  - La liquidación se leyó completa: 61 renglones, $13.765.971 cobrados y
    $12.712.055 pagados. Cuadra renglón por renglón.
  - La fecha del cargue es 01/12/2026.
- **Los códigos nuevos** (OT-15):

  | Causal vieja | Renglones | Valor | Código |
  |---|---|---|---|
  | 6.08, laboratorios del banco de sangre y una RX comparativa | 5 | $187.400 | CL0801 |
  | 6.23, terapias (10 respiratorias y 1 ocupacional) | 11 | $386.100 | CL5701 |
  | 6.23, honorarios del tratamiento de quemaduras (15160) | 1 | $267.500 | CL5801 |
  | Glosa automática por superación de tope, sobre la UCI | 1 | $212.916 | CO0101 |

  La 6.08 va con CL0801, como en AXA y MUNDIAL, y no se preguntó. Las otras
  tres las escogió Yesid.
- **SLNSERPRO** lleva el código SOAT que nombra LA PREVISORA, como en AXA y
  MUNDIAL. Los honorarios van con el código de su cirugía, el 15160.
  - Cada renglón tiene su servicio en el DGH, con el mismo valor (por ejemplo,
    el Coombs 19261 es el 911003, y la sala especial 38525 es la UCI adulto
    110A01). Eso está en el CRUCE.
  - Ningún servicio lleva más objetado que lo cobrado.
- El verificador del motor da VERDE. El verificador independiente da ROJO en
  los 18, porque el export trae el CUPS y el archivo lleva el SOAT. Pasa lo
  mismo con AXA y MUNDIAL.

#### PENDIENTE

- Subir el archivo a DGH. Si contesta «la cuenta por cobrar no tiene asociado
  el servicio», se arma otra vez completo con el código del DGH, que está en
  el CRUCE.
- Es el primer lote de LA PREVISORA SOAT. Todavía no hay bot: el archivo se
  armó con un programa de una sola vez, sobre las piezas del motor de AXA y
  MUNDIAL.

#### LO QUE SIGUE

- Con el resultado del cargue: si DGH acepta el SOAT, ofrecerle a Yesid el bot
  de LA PREVISORA, para que el próximo PDF salga solo y con los códigos de OT-15.
