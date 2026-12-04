### oro: la captura de las 14:30 del 04-12, la Ruptura tocada a mitad de hora y las etiquetas lejos de su línea (04-12)

**Lo que mandó Yesid.** Una captura de TradingView del viernes 04-12 a las 14:30 de Nueva York (gráfico
de 1 minuto, Tickmill), sin texto. Se tomó como las anteriores: comprobar el tablero y el mapa contra
Dukascopy y la réplica, contar qué pasó desde las 13:50 y arreglar lo que se viera mal. Ese rato Yesid
fusionó el PR #1425 (el arreglo de las 13:50).

**El tablero cuadra.** Se comparó con las velas de 1 minuto de Dukascopy (bid, más la diferencia de 0,14
que tiene con TradingView) y la réplica (`mercados/oro/tradingview/replica.py`).

| Dato | TradingView | Dukascopy y la réplica |
|---|---|---|
| Cierre de la vela de las 14:29 | 3.783,38 (3.759,82 + 23,56) | 3.783,32 |
| EMA 200 | 3.759,82 | 3.759,96 |
| Stop de la próxima señal | 3,27 | 3,35 (1,5 × ATR de 2,234) |
| Lote | 0,23 | 23 onzas con el saldo y el stop de TradingView (7.632,82 × 1 % ÷ 3,27) |
| Próxima hora, 68 % y 95 % | ±8,50 y ±17,01 | ±8,46 y ±16,93 |
| Factor de la media hora | 1,06 | 1,064 |
| Orden de la Ruptura | 3.777,98 · vale 3 | 3.777,95 bid; se puso con la vela de 1 hora de las 8:00 y después cerraron 5 (de las 9 a las 13) |

- El reloj del gráfico sigue diciendo UTC+1 (20:30:26): **B8** del informe de pendientes.
- La captura no deja ver si ya está pegado el script de las 13:50: en este caso las dos versiones ponen
  la etiqueta de la orden en el mismo sitio, porque el precio ya había pasado de ella.

**Lo que pasó desde las 13:50.**

- Ninguna operación de Oro PRO: va fuera del horario de la estrategia (8:00 a 12:00). El Supertrend va al
  alza desde las 13:30. El Probador sigue igual: 36 cerradas, 61,1 % ganadoras, factor 5,28, +632,82,
  peor caída 107,17, saldo 7.632,82.
- La vela de 1 hora de las 14:00 abrió en 3.767,04. A las 14:09 una vela de 1 minuto subió de 3.773,72 a
  3.783,40 (Dukascopy) y pasó por la orden de la Ruptura (3.777,98). El robot de MetaTrader compra en ese
  momento (`VigilarOrdenRuptura`, con el precio de compra), con el stop 21,74 abajo (3.756,24).
- Máximo a las 14:26: 3.789,40. A las 14:29, 3.783,38.

**Arreglo 1: la Ruptura tocada a mitad de hora se marca al momento.** A las 14:30, 21 minutos después del
toque, el mapa seguía diciendo «Ruptura: compra si toca 3.777,98 · vale 3 velas de 1 h», y el tablero
«orden en 3.777,98 · vale 3 h». El script leía la Ruptura de la última vela de 1 hora cerrada (para no
repintar), así que la compra salía al cierre de la hora.

- Ahora el script mira también el máximo de la hora que corre. Desde la vela que toca la orden, el mapa
  dice «Ruptura: comprada desde 3.777,98 (tocó a las 14:09)» con su SL, y el tablero «comprada desde
  3.777,98 a las 14:09 · stop 3.756,24».
- La entrada y el stop son los mismos que la regla da al cierre de la hora: la orden, o la apertura de la
  hora si abrió más arriba, y 1,1 ATR de 200 velas de 1 hora debajo.
- Si toca el stop en esa misma hora, el tablero dice «tocó … y salió en el stop …» y el mapa no la dibuja.
- En 5 semanas de Dukascopy (del 25-10 al 04-12) la orden se tocó a mitad de hora 8 veces. El mapa lo dijo
  entre 2 y 55 minutos tarde, y en ninguna se tocó el stop en esa misma hora.

**Arreglo 2: la etiqueta que no cabe a un renglón de su línea se junta con la más cercana.** En la captura,
«SL Ruptura 3.756,24» estaba en 3.748, debajo de TP3, a 8 USD de su línea, y «Máx. de la noche 3.754,24»
en 3.746.

- «Venta posible < 3.759,82», su SL y sus tres objetivos iban a 3,27 uno de otro, y la distancia mínima
  entre etiquetas era de 1,76 (Dukascopy, 14:29). Entre dos de ellas no cabía otra, y la regla de las
  10:58 las corría hasta salir del grupo. Copiando esa regla con los precios de la captura, salen en
  3.747,9 y 3.745,9, lo mismo que se ve.
- Ahora una etiqueta se corre a lo sumo un renglón. Si ahí tampoco cabe, su texto va en la etiqueta más
  cercana, separado con «·». En la captura se leerían «TP1 3.756,55 · SL Ruptura 3.756,24» y «TP2 3.753,28
  · Máx. de la noche 3.754,24».
- En 5 semanas de Dukascopy, copiando lo que dibuja el script minuto a minuto, 7.147 de 40.769 minutos
  tenían alguna etiqueta a más de un renglón de su línea. La peor, «Apertura de hoy», a 20 USD (04-12,
  9:24). Casi siempre eran niveles del día cerca de otros (la apertura de las 18:00, el cierre de las 16:59
  y el máximo de la noche). Con el arreglo, en esos minutos la etiqueta más cercana lleva un texto de más
  (6.798 minutos), dos (332) o tres (17).

**Cómo se comprobó.** Las 20 pruebas del mapa y las 17 del script pasan, y el lector de Pine (pynescript)
lee el script sin error. TradingView no se puede compilar desde aquí.

#### PENDIENTE

- Yesid: pegar el script nuevo (reemplaza al de las 13:50) y mandar capturas: una con una orden de la
  Ruptura esperando (su etiqueta encima de la línea) y otra cuando una orden se toque («comprada desde …
  (tocó a las …)»). Si al guardarlo sale un error, mandar el mensaje.
- La etiqueta junta queda con el color de la que ya estaba (TP1 en verde, con «SL Ruptura» adentro). Lo
  decidió Claude; si a Yesid no le gusta, se cambia.
- El robot compra cuando el precio de compra toca la orden; el mapa mira el máximo de las velas, que es
  el de venta. El robot puede comprar unos segundos antes que lo que marca el mapa. Lo dice Claude, sin
  comprobarlo en MetaTrader.
- La «Lista de operaciones» del Probador, del 29-11 al 04-12: cierra B1 y B2 y dice dónde están los 59 USD.
- B4 (la ayuda de «Próxima hora»), B8 (el reloj en UTC+1) y la cruz gris de las 8:20 del 03-12 (B5). Lo
  demás del informe de pendientes del 04-12 sigue igual.

#### LO QUE SIGUE

- Con la lista de operaciones, comparar una por una con la réplica.
- Con las capturas del script nuevo, ver las etiquetas juntas y la Ruptura tocada en TradingView.

#### CHANGELOG

- `mercados/oro/tradingview/oro_pro_estrategia.pine`:
  - la hora que corre: `horaRup`, `altoHoraRup`, `abreHoraRup`, `rupTocada`, `rupEntHora`, `rupStopHora`,
    `rupToque` y `rupFueraHora`. El mapa y el renglón «Ruptura (1 h)» del tablero marcan la compra desde
    la vela del toque;
  - `yLibre` busca a lo sumo un renglón (`for k = 0 to 4`) y da `na` si no hay lugar; `enColumna` mueve la
    etiqueta a su lugar o junta su texto al de la más cercana (`etiquetasColumna`). Pasan por ahí
    `nuevaEtiqueta` y `nivelDelDia`.
- `tests/test_mercados/test_oro_mapa.py`:
  - dos pruebas nuevas: la de la columna de las 14:30 y la de la Ruptura tocada en un camino al azar de 20
    días (si la orden se toca en una hora, al cierre la regla la da por comprada con la misma entrada);
  - la de las 13:50 ahora pide que, mientras el mapa muestra la orden, ninguna de las últimas 120 velas pase
    de ella; la de las tres etiquetas en el mismo precio, que la cuarta se junte.
- `docs/GUIA_BOT_ORO.md`, sección 19: «Si no cabe a un renglón de su línea, se junta con la etiqueta más
  cercana» y «La Ruptura tocada en la hora que corre se marca al momento».
