### oro: la captura de las 13:50 del 04-12 y la etiqueta de la Ruptura debajo del tablero (04-12)

**Lo que mandó Yesid.** Una captura de TradingView del viernes 04-12 a las 13:50 de Nueva York
(gráfico de 1 minuto, Tickmill), sin texto, ya con el script de las 10:58 pegado (PR #1422). Se tomó
como las anteriores: comprobar el tablero y el mapa contra Dukascopy y la réplica, contar qué pasó
desde las 10:58 y arreglar lo que se viera mal.

**El arreglo de las 10:58 funcionó.** Las etiquetas cercanas ya no se montan: «Máx. de la noche
3.754,24» quedó encima de «SL Ruptura 3.756,24», y «SL 3.753,96», debajo. «Máx. de ayer 3.777,98»
quedó arriba de la orden de la Ruptura.

**El tablero cuadra.** Se comparó con las velas de 1 minuto de Dukascopy (bid) y la réplica
(`mercados/oro/tradingview/replica.py`).

| Dato | TradingView | Dukascopy y la réplica |
|---|---|---|
| Cierre de la vela de las 13:49 | 3.765,80 (3.750,84 + 14,96) | 3.765,79 |
| EMA 200 | 3.750,84 | 3.751,06 |
| Stop de la próxima señal | 3,11 | 3,15 (1,5 × ATR de 2,103) |
| Lote | 0,24 | 24 onzas (7.632,82 × 1 % ÷ 3,11 a 3,15) |
| Próxima hora, 68 % y 95 % | ±10,13 y ±20,27 | ±9,61 y ±19,21 (un 5 % menos) |
| Factor de la media hora | 0,99 | 0,994 |
| Orden de la Ruptura | 3.777,98 · vale 4 | 3.777,96 bid; se puso con la vela de 1 hora de las 8:00 y después cerraron 4 (9, 10, 11 y 12) |

- El reloj del gráfico sigue diciendo UTC+1 (**B8** del informe de pendientes).
- La noticia que sale en pantalla («Oro suma segundo avance semanal, débiles datos empleo EEUU
  alivian temores sobre tasas») confirma lo que se dijo a las 10:58: el salto de las 8:30 fue el dato
  de empleo de EE. UU.

**Lo que pasó desde las 10:58** (réplica; TradingView muestra lo mismo):

- Compra de las 10:33: las 3 onzas que quedaban salieron a las 10:58 en el stop del TP1. La
  operación dio +1,32 R.
- 11:33: el Supertrend dio la vuelta a la baja, y el filtro de 15 minutos (al alza) frenó la venta.
  Quedó la cruz gris.
- 11:47, compra de 0,21 lote (21 onzas, en tres partes de 7) en 3.757,08, con 3,52 de riesgo. Tocó
  el TP3 a las 11:53: +1,99 R. En el gráfico se ve «Compra 0,21 lote +21» y las tres salidas de −7.
- 12:36 y 13:30: dos vueltas más, fuera del horario de la estrategia (8:00 a 12:00). Cruces grises.

**El Probador: el conteo cuadra.** TradingView: 36 operaciones cerradas, 61,1 % ganadoras, factor
5,28, ganancia +632,82, peor caída 107,17, saldo 7.632,82. La réplica, con las dos diferencias de
las 10:58 (sin la compra del 02-12 a las 11:56 y con las velas de 15 minutos corridas 1 minuto, las
dos sin comprobar): 36 cerradas y 22 ganadoras (61,1 %), igual que TradingView. La ganancia da
+691,91: la diferencia pasó de 56,55 a las 10:58 a 59,09. Las dos operaciones nuevas cuadran con
unos 2,5 USD de diferencia; los 56 de antes siguen sin ubicarse.

**El arreglo: la etiqueta de la orden de la Ruptura quedaba debajo del tablero «Ahora».** De
«Ruptura: compra si toca 3.777,98 · vale 4 velas de 1 h» solo se leía «Ruptura: compra si». Medido en
la captura, la etiqueta mide 226 píxeles, y junto a la última vela solo quedaban 84 antes del
tablero. La orden va en el máximo de las últimas 30 velas de 1 hora: arriba, donde está el tablero.
Por eso le va a pasar casi siempre.

- Mientras la orden espera, ninguna vela pasó de ese precio. A las 13:49, la más alta de las últimas
  120 fue 3.773,18 (a las 12:24). Ahora la etiqueta va encima de la línea y a la izquierda de la
  última vela: ahí no hay velas que tapar, y el tablero queda lejos.
- Lo mismo con «Ruptura: comprada desde…», si el precio no ha vuelto a pasar de la entrada.
- Si alguna de las últimas 120 velas pasó del precio, la etiqueta va en la columna junto a la última
  vela, como antes, para no tapar esas velas. A la orden le pasa cuando se toca en la hora que corre,
  porque la compra se marca al cerrar la hora.
- Se comprobó con 5 semanas de Dukascopy (del 25-10 al 04-12), copiando la regla del script: de
  26.779 minutos con la orden en el mapa, hubo velas encima en 228 (8 horas), todas porque la orden
  se tocó en esa hora. En los demás, la etiqueta va arriba.
- Dónde queda esa etiqueta se tomó de la imagen de TradingView que muestra ese tipo de etiqueta
  («lower right»: el cuerpo arriba y a la izquierda del punto). Se revisó con el lector de Pine
  (pynescript). TradingView no se puede compilar desde aquí.

#### PENDIENTE

- Yesid: pegar el script nuevo en el editor de Pine (encima del anterior) y mandar una captura con la
  orden de la Ruptura a la vista, para ver la etiqueta encima de su línea. Si al guardarlo sale un
  error, mandar el mensaje.
- La «Lista de operaciones» del Probador, del 29-11 al 04-12, en captura o exportada. Cierra B1 y B2
  y dice dónde están los 59 USD.
- La etiqueta «Ruptura: comprada desde…» va en la columna cuando el precio ya pasó de la entrada
  (1.788 de 2.400 minutos en las 5 semanas). Ahí casi siempre queda más abajo y no la tapa el
  tablero, pero no se ha visto en una captura. Lo dice Claude, sin comprobar.
- B4 (la ayuda de «Próxima hora»), B8 (el reloj en UTC+1) y la cruz gris de las 8:20 del 03-12 (B5).
- Lo demás del informe de pendientes del 04-12 sigue igual.

#### LO QUE SIGUE

- Con la lista de operaciones, comparar una por una con la réplica. Si se confirma lo de las velas
  de 15 minutos corridas, proponerle a Yesid que la réplica las arme igual (lo propuso Claude; no se
  hizo).

#### CHANGELOG

- `mercados/oro/tradingview/oro_pro_estrategia.pine`: `altoVelas` (la vela más alta de las últimas
  `VELAS_VISTA`, que ahora también usa `altoVista`) y `etiquetaRuptura`. Si ninguna vela pasó del
  precio, la etiqueta va con `label.style_label_lower_right` en la última vela, sin pasar por
  `yLibre`; si alguna pasó, va por `nuevaEtiqueta`. La usan la orden y la compra de la Ruptura; los
  dos «SL Ruptura» siguen en la columna.
- `tests/test_mercados/test_oro_mapa.py`: prueba nueva con la regla de la Ruptura copiada sobre un
  camino al azar de 20 días (mientras la orden espera, ninguna de las últimas 120 velas pasa de
  ella, salvo si la tocó en la hora que corre). Las de la columna cuentan también `etiquetaRuptura`,
  y en la de las 10:58 «Máx. de ayer» ya no se corre.
- `docs/GUIA_BOT_ORO.md`, sección 19: «La etiqueta de la orden de la Ruptura va encima de su línea».
