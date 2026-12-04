### oro: la captura de las 15:22 del 04-12, el stop de la Ruptura que sube y la regla del viernes (04-12)

**Lo que mandó Yesid.** Una captura de TradingView del viernes 04-12 a las 15:22 de Nueva York (gráfico
de 1 minuto, Tickmill), sin texto. Se tomó como las anteriores: comprobar el tablero y el mapa contra
Dukascopy y la réplica, contar qué pasó desde las 14:30 y arreglar lo que se viera mal. Antes de eso se
dejó un comentario en el PR #1427: las pruebas de GitHub salen en rojo porque no arrancan (pagos o
límite de gasto de la cuenta, igual en `motor-glosas`), no por el código.

**El tablero cuadra** con el cierre de la vela de las 15:21 (el tablero se calcula al cierre de cada vela).

| Dato | TradingView | Dukascopy y la réplica |
|---|---|---|
| Cierre de la vela de las 15:21 | 3.787,43 (apertura de la de las 15:22) | 3.787,48 (bid de Dukascopy, 3.787,34, más la diferencia mediana de +0,14) |
| EMA 200 | 3.769,51 | 3.769,60 |
| Próxima señal | venta si cierra abajo de 3.769,51 (la EMA), a 17,92 | a 17,88 |
| Stop de la próxima señal | 3,56 | 3,63 (1,5 × ATR de 2,42) |
| Lote | 0,21 | 21 onzas con el saldo y el stop de TradingView (7.632,82 × 1 % ÷ 3,56) |
| Próxima hora, 68 % y 95 % | ±9,14 y ±18,29 | ±9,18 y ±18,36 |
| Factor de la media hora | 0,89 | 0,886 |
| Supertrend | al alza | al alza desde las 14:52 |

- Las etiquetas del mapa están todas a menos de un renglón de su línea.
- «Ejecución de scripts 2», abajo, ya salía en la captura de las 14:30: no es nuevo.
- La captura no deja ver si ya está pegado el script de las 14:30: a esta hora las dos versiones dibujan
  lo mismo.

**Lo que pasó desde las 14:30.**

- El Supertrend dio la vuelta a la baja a las 14:32 y al alza a las 14:52, con las dos cruces grises: la
  estrategia no entra fuera de su horario (8:00 a 12:00). El Probador sigue igual: 36 cerradas, 61,1 %
  ganadoras, saldo 7.632,82.
- Mínimo 3.776,40 a las 14:34; máximo 3.789,19 a las 15:09; a las 15:21, 3.787,37. Estos precios y los
  de abajo son el bid de Dukascopy más 0,03, la diferencia que tiene TradingView en aperturas, máximos y
  cierres.
- **La Ruptura comprada a las 14:09 en 3.777,98 ya salió.** La hora de las 15:00 abrió en 3.784,55, y la
  regla subió el stop a 3.783,74 (la apertura menos 0,8). En ese mismo minuto el precio bajó a 3.783,56
  (Dukascopy): salió en 3.783,74, con +5,76 USD por onza (+0,26 R). El robot de MetaTrader hace lo mismo
  (`VelaNuevaRuptura`: en la apertura de cada hora pone el stop en el precio de venta menos 0,8); en la
  demo debió salir a las 15:00, o a más tardar a las 15:03, cuando bajó a 3.781,50. Lo dice Claude sin
  ver MetaTrader.

**Arreglo 1: la compra de la Ruptura en la hora que corre.** A las 15:22 el mapa seguía diciendo
«Ruptura: comprada desde 3.777,98» con «SL Ruptura 3.756,24», y el tablero «comprada desde 3.777,98 ·
stop 3.756,24»: el stop ya estaba 27,50 más arriba y la compra ya había salido. El script leía la Ruptura
de la última vela de 1 hora cerrada, así que el stop nuevo y la salida aparecían al cierre de la hora.

- Ahora el mapa dibuja el stop de la hora que corre (`rupStopSube`), con la misma cuenta de la regla.
- Si la compra sale (en ese stop, a las 5 velas o el viernes a las 16:00), desde ese minuto el mapa ya
  no la dibuja y el tablero dice, por ejemplo, «salió en el stop a 3.783,74 a las 15:00 (+0,26 R)».
- En 5 semanas de Dukascopy (del 25-10 al 04-12), las 8 compras salieron en la hora siguiente a la de la
  entrada, y el mapa lo dijo entre 55 y 60 minutos tarde (59 en promedio). En 6, el stop ya había subido,
  en promedio 29 USD más arriba del que mostraba el mapa (el que más, 43,51).

**Arreglo 2: la regla del viernes.** El robot, la regla en Python (`ruptura.py`) y la estrategia aparte
(`oro_ruptura_estrategia.pine`) no compran en la última vela del viernes (16:00 de Nueva York), y la
compra que venía sale en su apertura. El `rupturaH1()` del mapa no la tenía: habría mostrado la compra
abierta todo el fin de semana. En las 5 semanas no pasó ninguna vez. Ahora la tiene, y ese rato la orden
dice «Ruptura: orden en … · el viernes desde las 16:00 no compra».

**Cómo se comprobó.** Pasan las 21 pruebas del mapa (una nueva) y las 279 del oro, y el lector de Pine
(pynescript) lee el script sin error. TradingView no se puede compilar desde aquí. La copia de la regla
que usan las pruebas da, en esas 5 semanas, las mismas salidas y los mismos R que `ruptura.py`.

#### PENDIENTE

- Yesid: pegar el script nuevo (reemplaza al de las 14:30) y mandar capturas: una con la Ruptura comprada
  después de la hora de la entrada (el SL debe subir en la apertura de la hora) y otra cuando salga
  («salió en el stop a … a las …»). Si al guardarlo sale un error, mandar el mensaje.
- Ver en MetaTrader (demo) a qué hora y a qué precio salió la Ruptura de hoy: la cuenta de arriba dice
  3.783,74 a las 15:00, pero el precio del bróker y el mínimo de distancia del stop pueden moverlo.
- Si en la hora de la compra el precio toca el stop y vuelve a subir antes del cierre, el tablero dice
  «salió» (como el robot), pero a la hora siguiente la regla de 1 hora la da por comprada (solo cuenta el
  stop si la hora cerró debajo). En 5 semanas no pasó. Lo vio Claude; no se arregló.
- Lo que seguía de las 14:30: la «Lista de operaciones» del Probador (29-11 a 04-12), B4, B5 y B8, y el
  color de las etiquetas juntas.

#### LO QUE SIGUE

- Con las capturas del script nuevo, comprobar en TradingView el stop que sube y la salida al momento.
- Con la lista de operaciones, comparar una por una con la réplica.

#### CHANGELOG

- `mercados/oro/tradingview/oro_pro_estrategia.pine`:
  - `rupturaH1()`: la regla del viernes (`viernes`): la compra sale en la apertura de la vela de las
    16:00 del viernes y esa vela no compra, como `ruptura.py` (`cerrar_viernes`);
  - la hora que corre de la compra: `rupSigue`, `rupStopSube` (la apertura menos 0,8 si va ganando),
    `rupSalHora`, `rupSalT`, `rupSalPor`, `rupSalioHora` y `rupRHora`; `rupViernes` y `rupTocada` ya no
    compra el viernes desde las 16:00;
  - el mapa dibuja `rupStopSube` en vez del stop de la hora anterior y no dibuja la compra que ya salió;
    el renglón «Ruptura (1 h)» del tablero dice la salida desde ese minuto, y la orden del viernes.
- `tests/test_mercados/test_oro_mapa.py`: `_ruptura_al_cierre` copia ahora toda la regla (stops, ATR y
  viernes); `_compra_en_la_hora` copia la hora que corre; prueba nueva
  `test_la_compra_de_la_ruptura_sube_el_stop_y_sale_en_la_hora_que_corre` (en un camino al azar de 60
  días, lo que dice la hora que corre es lo que la regla da al cierre; y dos caminos con el viernes); las
  de las 13:50 y 14:30, con la excepción del viernes.
- `docs/GUIA_BOT_ORO.md`, sección 19: «La compra de la Ruptura: el stop que sube y la salida, al
  momento» y «La regla del viernes».
