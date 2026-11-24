### FAMISANAR: los errores de DGH del lote del 18-NOV, otra vez por el copago (23-11)

**El pedido.** Yesid mandó `ERRORES_2.xlsx`, `SERVICIOS_FACTURADOS_DGH_22.xlsx`,
`OBJECIONES_4.xlsx` y `FAMISANAR_18_NOV.xlsx`: «vamos a trabajar este archivo
de objecciones porque desde la IA me lo saco mal El valor del servicio en el
archivo objeciones no puede superar al estipulado en el excel llamado servicios
facturados cada item debe corresponder al valor facturado en el excel llamado
servicios facturados dgh».
- El lote es una sola factura, la HUS0000580161: 62 glosas por $2.939.600.
- DGH devolvió 11 «El VALOR OBJECION no puede ser mayor al valor del servicio»,
  todos de esa factura.

**Lo que se encontró:**
- `OBJECIONES_4.xlsx` es igual, celda por celda, a lo que da el botón con esos
  dos archivos: Yesid no le cambió nada a mano.
- **Ningún renglón pasa lo facturado en el export.** Cada valor del OBJECIONES
  es igual a una línea de SERVICIOS_FACTURADOS del mismo código. Poner el tope
  en lo facturado no habría cambiado nada, y DGH lo habría vuelto a rechazar.
- Es el mismo caso del 17-11 (P-241): la factura tiene $373.700 de copago (el
  saldo es $7.441.900 y lo facturado $7.815.600). DGH mide contra lo que paga
  FAMISANAR, y no contra lo facturado.
- Los 11 topes, en el orden del archivo:
  - siete son el 88,5 % exacto (JERINGA 10 ML, AGUJA, CATÉTER 20, DIPIRONA,
    SALINA 100 ML, FOSFATO, IOBITRIDOL);
  - dos son líneas que se pagan completas (JERINGA 20 ML $3.200, SALINA 500 ML
    $3.500), de servicios que tienen otra línea con copago;
  - dos son líneas con solo una parte del copago: HIOSCINA $6.900 → $6.123 y
    PICOSULFATO $281.200 → $260.881.
- Lo que no se toma por un tope: el 4.515 es la DIPIRONA (3 × 1.700, al 88,5 %
  con el redondeo de DGH) y no la DEXTROSA, que con copago daría 4.514.
- El export del 18-NOV (`SERVICIOS_FACTURADOS_DGH_22.xlsx`) trae 4.436
  facturas, entre ellas las 16 del lote del 11-NOV, con los mismos códigos,
  valores y saldos. Solo cambian las tildes de algunos nombres CUPS.

**Primera entrega (topada), que no sirvió.** 62 renglones por $2.876.383: cada
renglón quedó con lo que paga FAMISANAR por su línea, $63.217 menos que lo
glosado. Yesid: «en el archivo que me envio lo que hizo fue que quito los
servicios y por ende ya no me coincide el valor de lo glosado».

**Sus decisiones de ese día** (están en el registro):
- Los dobles (DGH-19): «Si definitivamente el servicio esta doble vez cobrado y
  en el excel de servicios facturados dgh solo esta una vez, que se tenga en
  cuenta el item que esta por el valor total y dentro de la observacion se
  coloca una nota que diga que también esta glosado por otro codigo pero no se
  encuentra facturada la cantidad necesaria». Lo mandó dos veces.
- El copago (OT-11): se le preguntó y escogió «Completar en insumos
  (Recomendado)». Lo que DGH no deja objetar va en insumos y medicamentos de la
  misma factura que FAMISANAR no glosó, como en AXA (OT-06), y el archivo da el
  total de FAMISANAR.
- El lote del 11-NOV: su regla de los dobles le aplicaba a la HUS0000577597. Se
  le preguntó y escogió «Sí, rehágalo».
- Al recibir los cuatro archivos (los dos lotes, cada uno con su CRUCE):
  «unifiquelos en un solo», «que todo quede como siempre me envia».

**Lo que se entregó al final** (en el chat, no en el repositorio): un solo par
de archivos para los dos lotes, que reemplaza a los anteriores.
- `OBJECIONES_FAMISANAR_23112026.xlsx`: 17 facturas (CDCONSEC del 1 al 17),
  270 renglones, $12.426.362, fechas del 23/11/2026 (el cargue, G-01).
  `verificar_objeciones_dgh` lo da VERDE, con 0 errores, contra el export del
  18-NOV.
  - Lote del 18-NOV: 65 renglones por $2.939.600, **cuadra**. Los $63.217 del
    copago van en tres insumos que FAMISANAR no glosó: EXTENSIÓN EN Y (FMQ1921)
    $40.179, EXTENSIÓN BIFURCADA (FMQ3606) $15.045 y EXTENSIÓN MICRO (FMQ3605)
    $7.993, con CO0601.
  - Lote del 11-NOV: 205 renglones por $9.486.762. Es el archivo del 17-11, con
    tres cambios:
    - la HUS0000580335 ya no queda corta: los $57.055 del copago van en la
      HEPARINA (CO0701, $48.740) y el HUMIFICADOR (CO0601, $8.315). La pregunta
      solo hablaba del 18-NOV, y se le avisó;
    - en la HUS0000577597 salen dos interconsultas de $159.900 (su regla de los
      dobles), y las dos que quedan llevan la nota;
    - las fechas pasan al 23/11/2026.
    - **NO CUADRA por $319.800**: son esas dos interconsultas. En el cargue del
      11-NOV DGH no había rechazado esa factura (era el documento 10, y los 10
      mensajes fueron del 15), y se le avisó.
- `CRUCE_FAMISANAR_23112026.xlsx`, con sus tres hojas de siempre:
  - CRUCE: un renglón por cada renglón del OBJECIONES, con el valor que va;
  - REVISAR: 49 renglones, cada uno con su explicación en «Qué revisar»: 35
    ajustados por el copago, 5 completados en otros suministros, los 2 dobles
    con nota, los 2 que no van en el archivo y los 5 que ya marcaba el botón;
  - RESUMEN: por factura, y abajo lo glosado contra lo que va, lote por lote.

**Corrección, esa misma tarde.** El archivo único estaba mal. Yesid: «ese
ultimo que me envio esta super mal la glosa es por 2 millones y algo y ahora
me suman 12 millones». Claude había entendido «unifiquelos en un solo» como
juntar los dos lotes, y no era eso. Se le volvió a mandar el del 18-NOV solo:
`OBJECIONES_FAMISANAR_18112026.xlsx` (1 factura, 65 renglones, $2.939.600,
VERDE). Va con `CRUCE_FAMISANAR_18112026.xlsx`, con las tres hojas de siempre
(CRUCE, REVISAR y RESUMEN), y salió del botón nuevo. El archivo de $12.426.362
no se sube. En el registro quedó: cada lote va en su propio archivo (OT-11).

**Cómo se hizo:** con cuatro guiones de trabajo, fuera del repositorio. El motor
no cambió.
- `topar2.py`: pone el tope que dice DGH, renglón por renglón.
- `completar.py`: completa lo topado en otros suministros con cupo.
- `dobles.py`: aplica la regla de los dobles.
- `unificar.py`: junta los lotes en un solo par de archivos.

#### PENDIENTE
- El resultado del cargue del archivo único.
- Detalles de DGH-19 que propuso Claude y Yesid no ha confirmado: qué renglón
  se queda cuando los dos van por el valor completo con códigos distintos (hoy,
  el primero del archivo).
- Lo que propuso Claude en OT-11 para completar (la misma clase primero, el
  cupo al 88,5 %, CO0601 y CO0701): falta que lo confirme.

#### LO QUE SIGUE
- Ya van dos lotes de FAMISANAR rechazados por el copago. Proponerle a Yesid
  que el botón haga solo lo que hicieron estos guiones:
  - avisar de una vez cuando una factura tiene copago (el saldo menor que lo
    facturado);
  - recibir el archivo de errores de DGH y poner el tope;
  - completar en otros suministros;
  - aplicar la regla de los dobles.
  Toca el bot de FAMISANAR, y hace falta su visto bueno.
