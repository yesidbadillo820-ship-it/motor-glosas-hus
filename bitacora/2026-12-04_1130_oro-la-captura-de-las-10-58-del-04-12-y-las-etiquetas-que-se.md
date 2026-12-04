### oro: la captura de las 10:58 del 04-12 y las etiquetas que se montaban (04-12)

**Lo que mandó Yesid.** Una captura de TradingView del viernes 04-12 a las 10:58 de Nueva York
(gráfico de 1 minuto, Tickmill), sin texto. Se tomó como las anteriores: comprobar el tablero y el
mapa contra Dukascopy y la réplica, contar qué pasó desde la última vez (03-12, 8:31) y arreglar lo
que se viera mal.

**El tablero cuadra.** Se comparó con las velas de 1 minuto de Dukascopy (bid) y la réplica
(`mercados/oro/tradingview/replica.py`). TradingView va entre 0,02 y 0,20 por encima del bid; hoy, en
cierres, aperturas y máximos, unos 0,03.

| Dato | TradingView | Dukascopy y la réplica |
|---|---|---|
| Cierre de la vela de las 10:57 | 3.735,47 | 3.735,45 |
| EMA 200 y distancia a la venta | 3.705,93 · 29,54 | 3.705,89 · 29,56 |
| Stop de la próxima señal | 5,18 | 5,26 |
| Lote | 0,14 | 0,14 (14 onzas) |
| Próxima hora, 68 % y 95 % | ±17,31 y ±34,61 | ±17,43 y ±34,86 |
| Factor de la media hora | 1,65 | 1,648 |
| Orden de la Ruptura | 3.777,98 · vale 7 h | 3.777,95 bid (el máximo del jueves, 8:12); la VWAP cayó 2 velas en la de las 8:00, así que le quedan 7 |
| Stop de la Ruptura | 3.756,24 | 3.755,66 bid |
| Saldo | 7.491,28 | 7.000 + 469,89 + 3 onzas × (3.735,47 − 3.728,34) = 7.491,28 |

- El stop de la Ruptura difiere 0,58 porque el ATR de 200 velas de 1 hora da 20,27 en Dukascopy y
  19,76 en Tickmill (21,74 ÷ 1,1). Va en la misma dirección que el stop de la próxima señal (5,26
  contra 5,18): las velas de Dukascopy son un poco más largas. Sin comprobar cuál es «la buena».
- Las etiquetas de los niveles ya salen junto a la última vela: se cierra **B3** del informe de
  pendientes. De **B5** queda medida la diferencia de precio; la cruz gris de las 8:20 del 03-12 no
  sale en esta captura. **B8** sigue: el reloj del gráfico dice UTC+1.

**Lo que pasó desde el jueves 8:31.**

- Jueves 03-12: máximo 3.772,01 a las 10:12; cerró en 3.733,71 bid (TradingView, «Cierre de ayer
  3.733,75»).
- La Noche del jueves al viernes: en Dukascopy el spread de 19:00 a 19:29 fue de 0,315 a 0,637 y
  nunca bajó a 0,30, así que OroBot no habría comprado (en Tickmill no se pudo ver). Si hubiera
  comprado a las 19:00 (ask 3.728,62), el stop de emergencia (3.698,62) habría saltado a las 21:59:
  −30 USD por onza. La noche bajó de 3.754,22 (20:09) a 3.630,92 (02:54).
- Viernes 04-12: mínimo 3.631,08 a las 8:13. La vela de las 8:30 subió unos 52 USD en un minuto
  (3.638,62 a 3.690,16) y siguió hasta 3.741,59 a las 10:50. Lo más probable es el dato de empleo de
  EE. UU. (primer viernes del mes), sin comprobar con un calendario.
- Las operaciones de hoy en la réplica:
  - 8:00, venta: TP1 y luego el stop en la entrada (+0,30 R);
  - 9:31, compra de 0,10 lote: igual (+0,32 R);
  - 10:33, compra de 0,11 lote (3.728,34 en TradingView): TP1 a las 10:48 y TP2 a las 10:50. Las 3
    onzas que quedaban salieron a las 10:58, un minuto después de la captura, en el stop del TP1
    (3.734,71 bid; esa vela bajó a 3.733,07). La operación dio +1,32 R. A las 11:05 el precio llegó
    a 3.749,20, por encima del TP3 (3.747,63).

**El Probador: el conteo cuadra, la plata no.** TradingView: 32 operaciones cerradas, 56,3 %
ganadoras, factor 4,17, ganancia +469,89. La réplica, armada en dólares con las reglas del script
(tamaño, tres partes, comisión de 0,04 por onza en cada orden), da 30 cerradas, 15 ganadoras y
+382,27. Dos diferencias explican el conteo exacto:

1. **La compra del 02-12 a las 11:56 (la cruz gris, B2).** En Dukascopy cerró 0,03 por encima de la
   EMA 200. En Tickmill la EMA probablemente la frenó. Probable, sin comprobar.
2. **La venta del 01-12 a las 10:00 (B1, la que Yesid vio en vivo).** La réplica la frena con el
   filtro de 15 minutos: la vela de 9:45 a 10:00 cerró 5,66 por encima de su EMA 50. Si las velas
   de 15 minutos de Tickmill empiezan entre 1 y 9 minutos después de la hora en punto (por ejemplo
   :01, :16, :31 y :46), la venta pasa, y en la semana no cambia nada más (se probaron los 15
   corrimientos). Lo propuso Claude, sin comprobar: hay corredores que reabren el oro a las 18:01 de
   Nueva York. La apertura de hoy (3.730,13) no alcanza para saberlo.

Con las dos quedan 32 cerradas y 18 ganadoras (56,25 %), igual que TradingView. La ganancia da unos
+526, contra +469,89: faltan unos 56 USD que no se ubicaron. Ningún toque de objetivo o stop de la
réplica quedó a menos de 0,20, así que no es un TP3 que en Tickmill no llegó.

**El arreglo del mapa: las etiquetas cercanas no se montan.** En la captura, «SL Ruptura 3.756,24»
tapaba «Máx. de la noche 3.754,24», que estaban a 2 USD. Además, «Máx. de ayer» (3.777,98) caía en el
mismo precio que la orden de la Ruptura, porque la orden va en el máximo del jueves (fuera de la
pantalla, pero se habrían montado). La causa: todas las etiquetas van en una sola columna junto a la
última vela, cada una en su precio, y Pine no sabe cuánto mide una etiqueta en la pantalla.

- Ahora cada etiqueta de esa columna queda al menos a una distancia mínima de las que ya se
  pusieron. Si choca, se corre de a un cuarto de esa distancia, primero hacia arriba y luego hacia
  abajo, hasta encontrar un hueco. La línea sigue en el precio y el número no cambia.
- Las de las entradas (Oro PRO y Ruptura) se ponen primero y quedan en su precio exacto. Los niveles
  del día van al final y son los que se corren.
- La distancia mínima es el 3,5 % de lo que recorrieron las velas, la EMA y el Supertrend en las
  últimas 120 velas. A las 10:57 daba 2,82 USD, y en esa pantalla una etiqueta pequeña mide unos 2,3
  USD. Con los precios de la captura, «Máx. de la noche» baja 1,41 y «Máx. de ayer» sube unos 3; las
  demás no se mueven.
- Se revisó con el lector de Pine (pynescript). TradingView no se puede compilar desde aquí.

#### PENDIENTE

- Yesid: pegar el script nuevo en el editor de Pine (encima del anterior) y mandar una captura para
  ver que ya no se montan. Si al guardarlo sale un error, mandar el mensaje.
- La «Lista de operaciones» del Probador, del 29-11 al 04-12, en captura o exportada. Cierra B1 y B2,
  dice si la venta del 01-12 a las 10:00 está y dónde quedaron los 56 USD.
- B4 (la ayuda de «Próxima hora»), B8 (el reloj del gráfico en UTC+1) y la cruz gris de las 8:20 del
  03-12 (B5).
- Lo demás del informe de pendientes del 04-12 sigue igual.

#### LO QUE SIGUE

- Con la lista de operaciones, comparar una por una con la réplica. Si se confirma lo de las velas
  de 15 minutos corridas, proponerle a Yesid que la réplica las arme igual (lo propuso Claude; no se
  hizo).

#### CHANGELOG

- `mercados/oro/tradingview/oro_pro_estrategia.pine`: `yLibre` (la etiqueta busca el hueco libre
  más cercano), `VELAS_VISTA = 120`, `sepEtq` (3,5 % del recorrido de velas, EMA y Supertrend) y
  `yEtiquetas`, que se limpia en cada vela. `nuevaEtiqueta` y `nivelDelDia` pasan su etiqueta por
  `yLibre`; los niveles del día se dibujan después de la Ruptura.
- `tests/test_mercados/test_oro_mapa.py`: dos pruebas nuevas, una con los precios de la captura y
  otra con tres etiquetas en el mismo precio.
- `docs/GUIA_BOT_ORO.md`: sección 19, «Cuando dos niveles quedan muy cerca».
