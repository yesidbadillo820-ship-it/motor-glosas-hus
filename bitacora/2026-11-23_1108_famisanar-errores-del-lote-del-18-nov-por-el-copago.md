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

**Lo que se entregó** (en el chat, no en el repositorio):
- `OBJECIONES_FAMISANAR_18112026.xlsx`, el archivo COMPLETO para volver a
  subir (DGH-01): 62 renglones, $2.876.383, fechas del 23/11/2026 (el
  cargue, G-01; el de antes traía el 18/11).
  - Cambian 25 valores, todos con su texto en el CRDOBSERV.
  - Cada renglón queda con lo que paga FAMISANAR por su línea, la del mismo
    valor facturado. Por ejemplo, las seis DIPIRONAS de $5.100 quedan en
    $4.515 cada una.
  - Son $63.217 menos que lo que objetó FAMISANAR (DGH-09).
- `CRUCE_FAMISANAR_18112026.xlsx`, con la hoja VALOR_AJUSTADO: los 25
  renglones, con el antes, el después, el mensaje de DGH y hasta dónde podría
  llegar cada servicio.
- `verificar_objeciones_dgh` lo da VERDE, con 0 errores.

**Lo que no se sabe:** en cinco servicios de varias líneas, de las líneas que
DGH no nombra se tomó lo mínimo (88,5 %). El total puede quedar corto, hasta
$10.991. Con la factura de la entidad en DGH (FCRPFacturaEntidad) sale exacto
(P-241).

**Cómo se hizo:** con un guion de trabajo, fuera del repositorio. Es el del
17-11, con dos arreglos:
- reconoce la línea con una parte del copago;
- prefiere el servicio donde el tope cuadra exacto.

Con el lote del 11-NOV da el mismo archivo que se entregó. El motor no cambió.

#### PENDIENTE
- P-241, que decida Yesid: si se pide la factura de DGH cuando hay copago, o
  se sube con el 88,5 %.
- El resultado del nuevo cargue.

#### LO QUE SIGUE
- Ya van dos lotes de FAMISANAR rechazados por el copago. Proponerle a Yesid
  que el botón reciba el archivo de errores de DGH y ponga estos topes solo,
  y que avise de una vez cuando una factura tiene copago (el saldo menor que
  lo facturado).
