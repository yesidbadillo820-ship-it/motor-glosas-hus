### oro el 03-12: minuto a minuto desde las 15:08 de ayer (03-12)

**Lo que pidió Yesid.** El jueves a las 8:22 escribió «minuto a minuto». Lo último que
había mandado eran las capturas de TradingView de las 15:02 y las 15:08 del 02-12 (nota
del mapa, `2026-12-02_1052_…`). Se tomó como en los días anteriores: qué pasó desde la
última captura y cómo está el mapa ahora.

**De dónde salen los números.**

- Velas de 1 minuto de Dukascopy, con el precio de venta y el de compra, bajadas a las 8:31.
- En las capturas del 02-12, TradingView (Tickmill) iba entre 0,10 y 0,19 por encima del
  precio de venta de Dukascopy. Se le sumó 0,14.
- La prueba: con esa suma, el máximo del 01-12 da 3.677,36, y TradingView decía 3.677,41.
  Son 5 centavos.
- Las cuentas usan `replica.py` y `cono.py`, que hacen lo mismo que el script. Se corrieron
  en dos programas desechables en la carpeta temporal del chat (`hoy03/calc/minuto.py` y
  `ruptura_ahora.py`).

**1. El cono de las 15:08 se cumplió.** Desde 3.664,72, la próxima hora daba ±5,17 con
el 68 % y ±10,34 con el 95 %.

- A las 16:08 el oro iba en 3.660,15: 4,57 más abajo, dentro del cono de 68 % por 0,60.
- En esa hora, lo más alto fue 3.669,77 (15:42) y lo más bajo, 3.659,45 (16:06).
- De los 60 cierres de 1 minuto, 3 quedaron fuera del cono de 68 % (15:08, 15:11 y 15:42),
  y ninguno fuera del de 95 %.
- Con los minutos de Dukascopy, la misma cuenta da ±5,23 y ±10,46, un 1 % más que
  TradingView.

**2. El día de ayer** (de las 18:00 del 01-12 a las 17:00 del 02-12):

- abrió en 3.608,46;
- lo más alto, 3.679,86 a las 8:44;
- lo más bajo, 3.570,76 a las 10:16 p. m. del 01-12;
- cerró en 3.659,69.

**3. La Noche del miércoles al jueves.**

- **La cuenta:** compra a las 19:00 al precio de compra (3.642,42) y venta a las 3:00 al de
  venta (3.664,22). Son precios de Dukascopy sin sumar los 0,14, que no cambian la resta. Da
  +21,80 USD por onza. El robot usa 0,01 lote (1 onza): +21,80 USD antes de comisión.
- **Lo peor en contra:** −4,80 a las 7:13 p. m. El stop de emergencia está a 30.
- **El rango de la noche** (de 19:00 a 3:00): de 3.637,75 (7:13 p. m.) a 3.690,30
  (1:46 a. m.).
- **Sin comprobar: si OroBot entró.**
  - En Dukascopy, el spread de 19:00 a 19:30 anduvo entre 0,45 y 0,65. En la apertura y el
    cierre de cada minuto, solo bajó de 0,30 dos veces: 0,22 a las 19:08 y 0,29 a las 19:25.
  - El robot compra en cuanto el spread de Tickmill baja a 0,30. Si no baja en esa media
    hora, no entra.
  - El spread de Tickmill no se ve desde la nube.
  - Compilar OroBot para la demo seguía pendiente. Si ya corre,
    `MQL5\Files\OroBot\operaciones.csv` dice si compró y `spread.csv` trae el spread de
    Tickmill cada 5 minutos.

**4. La mañana: el oro subió 130 USD.**

- Fue de 3.647,86 (3:38) a 3.778,09 (8:12).
- Por horas: de 4 a 5, +46 (de 3.652,64 a 3.698,97); de 5 a 6, +36; de 7 a 8, +17.
- A las 8:00 abrió en 3.754,05.
- Desde las 8:00, lo más alto fue 3.778,09 (8:12) y lo más bajo, 3.751,78 (8:02).
- La vela de las 8:30 bajó de 3.768,91 a 3.756,94 dentro del mismo minuto y cerró en
  3.764,15. Los jueves a esa hora suele salir el dato semanal de solicitudes de subsidio
  por desempleo de EE. UU.; hoy no se comprobó.
- A las 8:31 iba en 3.764,15, que es 104,46 por encima del cierre de ayer (+2,9 %).

**5. El mapa a las 8:31** (cierre de la vela de las 8:30):

- **Oro PRO:**
  - El Supertrend va a la baja (rojo) desde las 8:20.
  - Esa vuelta debió salir como cruz gris (frenada): el precio iba sobre la EMA 200 y la
    tendencia de 15 minutos, al alza.
  - Desde las 8:00 no hubo operaciones: «Por fuera».
- **Próxima señal:** compra si cierra arriba de 3.774,94 (a 10,78 USD). Mientras siga en
  rojo, esa línea solo baja o se queda quieta.
- **Filtros ahora: pasan.**
  - La EMA 200 va en 3.737,44, por debajo.
  - En 15 minutos, el cierre (3.768,61) va sobre su EMA 50 (3.695,55).
  - El RSI va en 49,3.
  - El horario sigue abierto hasta las 12:00.
- **Stop y lote:**
  - Stop a 7,93 USD (1,5 ATR). El ATR va en 5,28, unas cuatro veces el de ayer a las 14:19.
  - Con el saldo de ayer (7.102,93), son 8 onzas: 0,08 lote, y arriesga 63,40.
  - Si la compra saliera en 3.774,94, el stop iría en 3.767,01 y los objetivos en 3.782,86,
    3.790,79 y 3.798,72.
- **Próxima hora:** ±31,63 con el 68 % y ±63,26 con el 95 %. Es seis veces el cono de ayer
  a las 15:08.
- **Esta media hora** (8:30 a 8:59): 1,92 veces el promedio del día.
- **Ruptura (1 h):** sin orden. Espera que la VWAP caiga 2 velas, y viene subiendo desde
  las 3:00.
- **Noche:** hoy es jueves, así que sí hay: compra a las 19:00.
- **Niveles:**
  - de ayer: máximo 3.679,86, mínimo 3.570,76 y cierre 3.659,69;
  - apertura de hoy (18:00): 3.655,27;
  - la noche: de 3.637,75 a 3.690,30.
  - Todos quedan entre 74 y 193 USD por debajo del precio. En la gráfica de 1 minuto no se
    ven junto a la última vela sin alejar el zoom.

**Lo verificado y lo supuesto.**

- **Verificado:**
  - los precios de Dukascopy;
  - las cuentas, con los mismos programas del script;
  - la diferencia con Tickmill en el máximo del 01-12 (5 centavos).
- **Supuesto:** que TradingView vaya 0,14 arriba de Dukascopy todo el día. La línea del
  Supertrend sale de máximos y mínimos, y puede variar más que unos centavos.
- **Supuesto:** el saldo de 7.102,93 del lote. Es el de la captura de las 14:19 de ayer, y
  TradingView vuelve a calcular la estrategia cada vez que recarga.
- **Sin comprobar:** si OroBot entró anoche, y qué dato salió a las 8:30.

#### PENDIENTE

- Saber si OroBot (demo) ya corre y si compró anoche (`MQL5\Files\OroBot\operaciones.csv`).
- Una captura de TradingView de esta mañana, para medir la diferencia de hoy con Dukascopy y
  ver la cruz gris de las 8:20.
- Lo que sigue abierto en la nota del mapa (02-12):
  - la cruz gris de las 11:56;
  - el mouse sobre «Próxima hora»;
  - el mouse sobre los círculos azules, si vuelven.

#### LO QUE SIGUE

- Si Yesid vuelve a escribir «minuto a minuto», actualizar desde la última vela con los
  mismos dos programas.

#### CHANGELOG

- Sin cambios de código.
