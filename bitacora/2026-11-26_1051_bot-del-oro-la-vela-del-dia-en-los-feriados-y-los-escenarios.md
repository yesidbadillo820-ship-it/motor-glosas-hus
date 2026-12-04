### bot del oro: la vela del día en los feriados y los escenarios de media hora (26-11)

**Lo que pidió Yesid.** Mandó su gráfico de TradingView (XAUUSD de Tickmill,
velas de 5 minutos, 10:25 a. m.) y, después de la lectura, pidió: «sí,
arréglelo y haz escenarios probabilísticos con un recorrido de acá a las 11:00
de este gráfico, a ver cuántas veces se cumplen esas probabilidades». Luego:
«mejor hasta las 11:30».

**1. El arreglo: la vela del día en los feriados.** El 26-11-2026 fue Acción de
Gracias, feriado en EE. UU. Yahoo dejó como sesión vigente la del día anterior,
que terminaba a las 23:59 del 25. Por eso, a las 10:17 de la mañana, el bot
tomó la vela del 26 como cerrada y el informe decía «cierre del 26-11:
3.601,50». Ahora, antes de las 5 p. m. de Nueva York, la vela del día siempre
va aparte como «sin cerrar», diga lo que diga Yahoo. A esa hora terminan la
sesión del oro (CME) y la del índice dólar (ICE). Se comprobó con la respuesta
real de Yahoo de ese día: sin el arreglo, la prueba falla; con él, el informe
dice «cierre del 25-11: 3.535,80» y deja el 26 aparte.

**Lo que no cuadraba (y queda pendiente).** El mismo 26-11, Yahoo pasó GC=F del
contrato de diciembre al de febrero, que vale unos 29 USD más. Hasta el 25,
GC=F es idéntico al de diciembre; el 26, al de febrero. Por eso «Ahora
3.601,50» no se compara con el «Cierre 3.535,80» de ayer: en el mismo
contrato, el oro subía ese día unos 34 USD (+0,96 %), no 66. Las cuentas del
bot todavía no corrigen ese salto, que se repite cada vez que Yahoo cambia de
contrato.

**2. Los escenarios de 10:25 a 11:30.** Yesid pidió primero hasta las 11:00 y
luego hasta las 11:30. Se tomó la hora de Colombia, que en noviembre es la
misma de Nueva York. Su gráfico de TradingView está en UTC+1: allá esas 11:30
son las 17:30.

Cómo se armaron:

- Con los 17 años de velas de 1 minuto de HistData (los mismos de los videos),
  qué hizo el oro de 10:25 a 11:30 de Nueva York en cada día: 4.209 días con
  la ventana completa.
- Una escala de volatilidad que se conoce a las 10:25. Combina cuánto se movió
  el oro de 8:00 a 10:00 ese día con cuánto se movió en esta misma ventana los
  20 días anteriores (media geométrica). Se escogió entre cinco escalas: la de
  menor error en 2009-2019.
- La forma de lo que pasó, medida en esa escala, sale de 2009-2019. Se
  comprueba con 2020 a enero de 2026, que el modelo no vio.
- Para hoy: el precio de Yesid a las 10:25 (3.573,32, Tickmill), la volatilidad
  de 8:00 a 10:00 (Dukascopy, tick por tick) y la de los 20 días anteriores
  (Yahoo, velas de 1 minuto). El pronóstico quedó guardado a las 10:48, antes de
  saber cómo terminaba.

El pronóstico:

- a las 11:30, entre 3.567,86 y 3.579,51 con 50 %; entre 3.560,52 y 3.586,21
  con 80 %; entre 3.547,08 y 3.597,55 con 95 %;
- más arriba que a las 10:25: 52 %, una moneda al aire;
- tocar antes de las 11:30: 3.580, 50 %; 3.587, 19 %; 3.600, 4 %; 3.565,
  39 %; 3.560, 21 %; 3.552, 8 %;
- con 10 USD a cada lado: no toca ninguno 38 %, solo +10 30 %, solo −10 29 %,
  los dos 2 %.

**¿Cuántas veces se cumplen?** En 1.434 días, de 2020 a enero de 2026:

- el rango del 80 % se cumplió el 78,7 % de las veces y el del 95 %, el 96,2 %.
  El del 50 % quedó corto: 45,0 %;
- «más arriba a las 11:30»: dijo 52,3 % y pasó el 52,7 %;
- tocar +10 y −10: dijo 32 y 31 %, y pasó el 34 y el 34 %;
- en toda la escala de probabilidades, para tocar un nivel: cuando dijo entre
  30 y 40 %, pasó el 36 %; entre 50 y 60 %, el 55 %; entre 80 y 90 %, el 84,5 %.

Que el modelo toque los dos lados solo el 2 % de las veces se comprobó contando
otra vez, directo desde las velas: da lo mismo.

Tampoco depende de si el oro anda quieto o movido. Desde 2020, repartidos los
días en cinco grupos según su escala, el rango del 80 % se cumplió entre el
75,6 y el 82,2 % de las veces. La escala de hoy está en el percentil 75; en ese
grupo, el rango del 80 % se cumplió el 79,4 % de las veces y el del 95 %, el
97,2 %.

**Las Acciones de Gracias** (16, de 2009 a 2025, menos 2010, que no tiene la
ventana). La mañana venía quieta: la mitad de la volatilidad de los 20 días
anteriores, contra 1,15 veces en los demás días. El oro se movió todavía menos
de lo que decía el modelo:

- el rango del 50 % se cumplió 11 de 16 veces;
- tocó +10 una vez y −10 tres veces, cuando el modelo daba un 32 % a cada uno.

Hoy la mañana no estuvo quieta: 1,06 veces lo de los 20 días anteriores, como
un día normal.

**Lo que pasó hoy, de 10:25 a 11:30.** Se midió con las velas de 1 minuto de
Dukascopy, oro al contado (precio de compra), comprobadas contra sus ticks de
10:00 a 11:00. A las 10:25:35, Tickmill marcaba 0,555 USD más que Dukascopy;
los precios de abajo ya están corridos a los de Tickmill.

- **A las 11:30: 3.572,30.** Quedó dentro de los tres rangos (50, 80 y 95 %).
  Terminó 1,02 USD por debajo de las 10:25; el modelo daba 52 % a que
  terminara más arriba.
- **Lo más alto: 3.578,69, a las 11:14.** En Dukascopy subió 5,37 USD desde
  las 10:25. En el gráfico de 1 minuto de Tickmill que mandó Yesid a las
  11:35, ese máximo se ve en unos 3.578,3, justo en la raya del +5 (3.578,32).
  Se cuenta como empate: entre las dos plataformas hay de 0,1 a 0,6 USD de
  diferencia. No tocó 3.580.
- **Lo más bajo: 3.569,48, a las 10:54.** No tocó el −5 (3.568,32) ni 3.565.
- **Recorrido con 10 USD a cada lado:** «no toca ninguno», el más probable de
  los cuatro (38 %).

De los 16 niveles, el modelo esperaba unos 3,8 toques y hubo uno o ninguno,
según el empate del +5. El oro se movió 9,21 USD de punta a punta. Es lo típico
de una Acción de Gracias (9,7 con la escala de hoy), no de un día normal
(15,6). Un solo día no dice si el modelo acierta; para eso están los 1.434 días
de 2020-2026.

**3. La segunda ronda: de 11:35 a 12:00, con planes de minutos.** A las 11:35
Yesid mandó otra vez su gráfico: 3.570,79, con una línea suya en 3.580,03. Pidió
«ahora mirar hasta las 12 y con una estrategia de minutos ahora». Se hizo
igual:

- **La escala:** la volatilidad de 9:30 a 11:30 y la de los 20 días anteriores
  en la misma ventana. Desde 2020, el rango del 80 % se cumplió el 82,0 % de las
  veces y el del 95 %, el 95,5 %. Tocar su línea dio 12 % y pasó el 9,9 %.
- **El pronóstico, guardado a las 11:38:** a las 12:00, entre 3.567,41 y
  3.574,12 con 50 %. Tocar 3.575, 42 %; tocar su línea, 12 %.
- **Las «estrategias de minutos»:** se midieron seis planes con stop y objetivo
  que entran a las 11:35 y salen a las 12:00 si no tocan ninguno: compra o
  venta, 1 a 1 hacia su línea, 2 a 1 y 1 a 2. En 25 minutos, entre el 55 y el
  80 % de las veces no se toca ninguno de los dos. Lo que queda es el costo
  más la tendencia del momento. Desde 2020 las compras ganaron unos centavos y
  las ventas perdieron, porque el oro subió. Ninguno tiene ventaja.

Lo que pasó (Dukascopy, corrido −0,095 para que a las 11:35 valga 3.570,79):

- **A las 12:00: 3.571,68.** Quedó dentro de los tres rangos y 0,89 USD más
  arriba que a las 11:35.
- **Lo más alto: 3.574,12, a las 11:45.** A 3.575 le faltaron 0,88. **Lo más
  bajo: 3.569,49, a las 11:38.**
- **No tocó ningún nivel;** el modelo esperaba unos 2.
- **Los seis planes salieron a las 12:00 sin tocar stop ni objetivo:** las
  compras +0,81 USD por onza y las ventas −0,97, ya con el spread.
- **El oro se movió 4,63 USD de punta a punta,** menos que lo típico de una
  Acción de Gracias (6,5) y que un día normal (8,2).

**4. La tercera ronda: de 12:05 a 12:30, con otra estrategia.** Yesid pidió
«ahora hasta las 12:30 con otra estrategia».

- **La escala:** la que mejor anduvo en 2009-2019 para esta ventana fue solo la
  volatilidad de las dos horas previas (10:00 a 12:00). Desde 2020, sus rangos
  del 50, 80 y 95 % se cumplieron el 53,9, el 83,7 y el 96,7 % de las veces. Hoy
  fue de 4,73 USD: una hora muy quieta.
- **El pronóstico, guardado a las 12:05:30, desde 3.570,97:** a las 12:30,
  entre 3.568,77 y 3.572,72 con 50 %. Tocar 3.569, 54 %; tocar 3.573, 47 %.
- **La otra estrategia:** seguir o ir en contra de lo que hizo el oro en la
  media hora anterior (de 11:35 a 12:05), con salida a las 12:30. En 17 años:
  - seguir gana el 46-48 % de las veces y deja de −0,08 a −0,11 USD por onza;
  - ir en contra gana el 50-52 % y deja de −0,05 a −0,08;
  - después de una media hora fuerte (más de una escala), ir en contra gana más
    seguido (56-58 %), pero el resultado medio no se distingue de cero.

  Hoy la media hora subió 0,66 USD, una señal débil. Seguir compraba, ir en
  contra vendía, y la variante de movimientos fuertes no operaba.

Lo que pasó (Dukascopy, corrido −0,09):

- **A las 12:30: 3.568,09.** Quedó fuera del rango del 50 % por 0,68 y dentro
  de los del 80 y 95 %.
- **Niveles:** tocó 3.569 (54 %). No tocó 3.573 (le faltaron 0,64) ni 3.567.
- **La estrategia:** seguir (compra) perdió 2,96 USD por onza; ir en contra
  (venta) ganó 2,80, ya con el spread.
- **El oro se movió 4,35 USD de punta a punta,** lo normal a esta hora con la
  escala de hoy (4,6).

**5. La cuarta ronda: de 12:40 a 1:00, con el RSI de 1 minuto.** Yesid pidió
«ahora hasta la 1:00 con otra estrategia».

- **La escala:** ganó por poco la combinación de las dos horas previas (10:35 a
  12:35) con las 1.200 velas anteriores (unas 20 horas de mercado). Desde 2020,
  sus rangos del 50, 80 y 95 % se cumplieron el 54,6, el 83,5 y el 96,8 % de las
  veces. Hoy, 5,32 USD.
- **El pronóstico, guardado a las 12:40:49, desde 3.566,57:** a la 1:00, entre
  3.564,09 y 3.569,21 con 50 %. Tocar 3.568, 71 %; tocar 3.565, 68 %.
- **La estrategia:** el RSI de 14 en velas de 1 minuto. A las 12:40, bajo 30
  compra y sobre 70 vende; sale a la 1:00. En 17 años da señal a esta hora unos
  10 días al año:
  - comprar bajo 30 ganó el 63 % de las veces en 2009-2019 (98 veces) y el 59 %
    desde 2020 (39);
  - vender sobre 70 ganó el 57 % y el 49 %;
  - ningún resultado medio se distingue de cero.

  Hoy el RSI marcaba 31,0 a las 12:40, así que no operó. Después bajó a 25,8 a
  las 12:44, pero la regla solo mira las 12:40.

Lo que pasó (Dukascopy, corrido −0,085):

- **A la 1:00: 3.567,22.** Quedó dentro de los tres rangos y 0,65 USD más
  arriba que a las 12:40.
- **Lo más alto: 3.567,98 a las 12:48.** Al 3.568 le faltaron 2 centavos.
- **Lo más bajo: 3.564,90 a las 12:45.** Tocó el 3.565 por 10 centavos.

Los dos niveles quedan en empate, porque entre plataformas hay de 0,1 a 0,6 USD
de diferencia. El oro se movió 3,08 USD de punta a punta.

**6. La quinta ronda: de 1:05 a 1:30, con la ruptura del rango.** Yesid pidió
«ahora hasta la 1:30 con otra estrategia».

- **La escala:** otra vez la combinación de las dos horas previas con las 1.200
  velas anteriores. Desde 2020, sus rangos del 50, 80 y 95 % se cumplieron el
  56,7, el 87,8 y el 98,5 % de las veces. Hoy, 5,75 USD.
- **El pronóstico, guardado a la 1:05:27, desde 3.567,45:** a la 1:30, entre
  3.564,29 y 3.570,92 con 50 %. Tocar el techo del rango (3.568,52), 82 %;
  tocar el piso (3.564,90), 63 %.
- **La estrategia:** la ruptura del rango de la media hora anterior (de 12:35 a
  1:05). La primera vela de 1 minuto que pasa el techo compra en el techo; la
  que pasa el piso vende en el piso. El stop va en el otro lado del rango y, si
  no lo toca, sale a la 1:30. En 17 años:
  - en 2009-2019 operó 2.306 días, ganó el 49 % de las veces y dejó +0,26 ±
    0,22 USD por onza;
  - desde 2020 operó 1.187 días, ganó el 45 % y dejó −0,35 ± 0,22.

  Lo que servía antes de 2020 se dio vuelta después.

Lo que pasó (Dukascopy, corrido −0,085):

- **A la 1:30: 3.568,30.** Quedó dentro de los tres rangos y 0,85 USD más
  arriba que a la 1:05 (el modelo daba un 51 % a «más arriba»).
- **Lo más alto: 3.568,90 a la 1:27.** Pasó el techo por 0,38: empate.
- **Lo más bajo: 3.565,19 a la 1:20.** Al piso le faltaron 0,29: empate.
- **La estrategia:** compró en el techo a la 1:25 y salió a la 1:30 en
  3.568,30: −0,30 USD por onza, ya con el spread. En Tickmill pudo no entrar,
  porque el techo se pasó por menos de lo que difieren las plataformas.
- **El oro se movió 3,71 USD de punta a punta.**

**7. La sexta ronda: de 1:30 a 2:00, con el cruce de medias.** Yesid pidió
«ahora hasta las 2:00 con otra estrategia».

- **La escala:** la misma combinación. Desde 2020, sus rangos del 50, 80 y 95 %
  se cumplieron el 47,9, el 80,7 y el 96,4 % de las veces. Hoy, 5,56 USD.
- **El pronóstico, guardado a la 1:30:32, desde 3.568,30:** a las 2:00, entre
  3.565,75 y 3.570,78 con 50 %. Tocar 3.570, 65 %; tocar 3.566, 58 %.
- **La estrategia:** el cruce del promedio de 9 minutos con el de 21 (promedios
  exponenciales de los cierres de 1 minuto). Si a la 1:30 el de 9 está arriba,
  compra; si está abajo, vende; sale a las 2:00. En 17 años pierde:
  - 2009-2019: 2.696 operaciones; ganó el 42,8 % de las veces y dejó −0,51 ±
    0,18 USD por onza;
  - desde 2020: 1.414; ganó el 45,7 % y dejó −0,26 ± 0,25.

  Hoy el de 9 estaba 0,49 USD arriba del de 21: compraba.

Lo que pasó (Dukascopy, corrido −0,085):

- **A las 2:00: 3.568,01.** Quedó dentro de los tres rangos y 0,29 USD más
  abajo que a la 1:30 (el modelo daba un 50,1 % a «más arriba»).
- **Lo más alto: 3.569,70 a la 1:33.** Al 3.570 le faltaron 0,30: empate.
  Esos dos minutos, hacia la 1:33, fueron los únicos fuera de la banda del
  50 %.
- **Lo más bajo: 3.567,73 a la 1:56.** Al 3.566 le faltaron 1,73.
- **La estrategia:** compró a la 1:30 en 3.568,30 y vendió a las 2:00 en
  3.568,01: −0,37 USD por onza, ya con el spread.
- **El oro se movió 1,97 USD de punta a punta,** la media hora más quieta del
  día.

**8. La séptima ronda: de 2:10 a 2:30, con las bandas de Bollinger.** Yesid
pidió «ahora hasta las 2:30 con otra estrategia».

- **La escala:** para esta ventana ganó la combinación de las dos horas previas
  (12:05 a 2:05) con la volatilidad de los 20 días hábiles anteriores a la
  misma hora. Esta última no sale de HistData, que llega hasta enero: se sacó
  de las velas de Dukascopy del 29-10 al 25-11. Desde 2020, sus rangos del 50,
  80 y 95 % se cumplieron el 44,9, el 77,5 y el 95,8 % de las veces. Hoy, 3,06
  USD: la más pequeña del día.
- **El pronóstico, guardado a las 2:10:18, desde 3.566,97:** a las 2:30, entre
  3.565,64 y 3.568,48 con 50 %. Tocar 3.568, 65 %; tocar 3.566, 63 %.
- **La estrategia:** las bandas de Bollinger (20 velas de 1 minuto, 2
  desviaciones), en contra del exceso. De 2:10 a 2:29, la primera vela que
  cierra debajo de la banda de abajo compra; la primera que cierra encima de la
  de arriba vende. Sale cuando el precio vuelve a la media de 20 o, si no
  vuelve, a las 2:30. Sin stop. En 17 años opera 3 de cada 4 días:
  - 2009-2019: 1.907 operaciones; gana el 60 % de las veces, pero deja −0,03 ±
    0,09 USD por onza;
  - desde 2020: 1.058; gana el 59 % y deja −0,07 ± 0,13.

  Cuando el precio vuelve a la media (casi 6 de cada 10 operaciones), gana
  casi siempre, de 0,93 a 1,00 USD. Cuando no vuelve, pierde unos 1,38. Gana
  seguido pero poco, pierde menos seguido pero más: en promedio, nada.

  A las 2:10 el precio estaba 0,24 USD arriba de la banda de abajo (3.566,73);
  la de arriba iba en 3.568,84.

Lo que pasó (Dukascopy, corrido −0,085):

- **A las 2:30: 3.566,05.** Quedó dentro de los tres rangos y 0,92 USD más
  abajo que a las 2:10 (el modelo daba un 51,5 % a «más arriba»).
- **Lo más alto: 3.567,20 a las 2:10.** Al 3.568 le faltaron 0,80.
- **Lo más bajo: 3.565,47 a las 2:25.** Pasó el 3.566 por 0,53 y al 3.565 le
  faltaron 0,47: los dos, empate.
- **La estrategia:** la vela de las 2:20 cerró en 3.565,72, debajo de la banda
  de abajo (3.566,02): compró. Salió a las 2:28, cuando el precio volvió a la
  media (3.566,39): +0,59 USD por onza, ya con el spread. En Tickmill la señal
  pudo ser otra, porque cerró apenas 0,30 debajo de la banda.
- **El oro se movió 1,73 USD de punta a punta.** Las dos bajadas de Dukascopy
  (2:30:04 y 2:30:30) dan lo mismo.

**9. La octava ronda: de 2:30 a 3:00, a favor o en contra de la vela del día.**
Yesid pidió «ahora hasta las 3:00 con otra estrategia».

- **La escala:** para esta ventana ganó la de las dos horas previas sola (12:25
  a 2:25). Desde 2020, sus rangos del 50, 80 y 95 % se cumplieron el 45,5, el
  75,5 y el 94,5 % de las veces: quedan algo cortos. Hoy, 2,46 USD.
- **El pronóstico, guardado solo a las 2:30:04, desde 3.566,05:** a las 3:00,
  entre 3.564,95 y 3.567,14 con 50 %. Tocar 3.567, 56 %; tocar 3.565, 53 %.
  Un programa lo congeló a esa hora, sin esperar a nadie.
- **La estrategia:** la vela del día de Tickmill abre con la sesión, a las 6 de
  la tarde del día anterior. A las 2:30, si el día va verde, «a favor» compra;
  si va rojo, vende. «En contra» hace lo opuesto. Las dos salen a las 3:00. En
  17 años:
  - a favor: 2009-2019, 2.659 operaciones, gana el 49,2 % y deja +0,02 ± 0,08
    USD por onza; desde 2020, 1.390, el 49,9 % y −0,07 ± 0,12;
  - en contra: 2009-2019, el 46,1 % y −0,18 ± 0,08; desde 2020, el 46,4 % y
    −0,09 ± 0,12;
  - en el 25 % de días que más se habían movido, lo mismo: a favor no deja nada
    y en contra pierde.

  Antes del spread, ir a favor ganaba unos 0,10 USD en 2009-2019; desde 2020,
  nada. Ir en contra pierde en los dos tramos.

  Hoy la sesión abrió a las 6 de la tarde del 25 en 3.585,88 (Dukascopy) y a
  las 2:30 el oro iba 19,74 USD abajo: vela roja. A favor vendía y en contra
  compraba.

Lo que pasó: **no hubo mercado.** El oro al contado cerró a las 2:30 por
Acción de Gracias. Dukascopy no tiene velas después de la de las 2:29, y la
cotización de Swissquote quedó quieta desde las 2:30:00, con el spread abierto
a 1,12 USD (3.566,02 / 3.567,13). Se comprobó a las 3:06 en las dos fuentes. La
ronda no se califica, y la venta de las 2:30 no tenía cómo salir a las 3:00.

**Lección:** antes de armar una ronda en un feriado hay que mirar a qué hora
cierra el oro ese día. El programa que congela el pronóstico también debe
comprobar que el precio se sigue moviendo. Esta vez no se hizo, y la ronda se
armó sobre un mercado que ya iba a cerrar.

**Las siete rondas juntas** (la octava no cuenta: el oro cerró a las 2:30):

- el rango del 50 % se cumplió 6 de 7 veces, cuando lo esperable era unas 3,5;
  el del 80 % y el del 95 %, 7 de 7. Los rangos quedaron anchos: el feriado se
  movió menos de lo que calculaba el modelo;
- el modelo le daba a «más arriba al final» entre 48 y 52 %, y pasó 3 de 7
  veces: una moneda al aire. Si se cuenta el lado que el modelo favorecía por
  poco, acertó 4 de 7; tampoco es ventaja. (En las versiones de cuatro y cinco
  rondas, «acertó 2 de 4» y «3 de 5» contaban las veces que terminó más
  arriba, no los aciertos.)
- de los niveles, el modelo esperaba unos 20,1 toques entre las siete rondas
  (3,8 + 2,0 + 1,9 + 3,1 + 3,9 + 2,7 + 2,7) y hubo de 1 a 9, contando los
  empates.
  Aquí decía antes que en cuatro rondas hubo «de 1 a 3»: la cuenta correcta era
  de 1 a 4 (uno seguro en la tercera ronda y tres empates).
- **Ninguna de las estrategias de minutos tiene ventaja medida:** los planes
  con stop y objetivo, seguir o ir en contra de la media hora, el RSI de 1
  minuto, la ruptura del rango (ganaba en 2009-2019 y pierde desde 2020), el
  cruce de medias (pierde en los dos tramos) y las bandas de Bollinger (ganan 6
  de cada 10 veces, pero el promedio da cero).
- **Lo que hizo hoy cada estrategia en su ronda** (un solo día no prueba nada):
  - los planes con stop y objetivo (11:35 a 12:00) no tocaron ni el stop ni el
    objetivo: las compras salieron a las 12:00 con +0,81 USD por onza y las
    ventas con −0,97;
  - seguir la media hora (12:05 a 12:30) perdió 2,96 e ir en contra ganó 2,80;
  - el RSI (12:40 a 1:00) no dio señal;
  - la ruptura (1:05 a 1:30) perdió 0,30;
  - el cruce de medias (1:30 a 2:00) perdió 0,37;
  - las bandas de Bollinger (2:10 a 2:30) compraron a las 2:20 y salieron en la
    media a las 2:28: +0,59.

Siete rondas no alcanzan para juzgar el modelo; para eso están los más de 1.400
días por ventana desde 2020.

**Lo que dicen y lo que no.** El modelo acierta en cuánto se mueve el oro, no
hacia dónde: «más arriba a las 11:30» o «a las 12:00» es una moneda al aire. No
es una señal de compra ni de venta (G-47).

**10. El informe en Word.** Yesid pidió: «sí, arme el informe en Word sin el
membrete de SINAC». Se entregó por el chat
`Informe_rondas_oro_26112026.docx`: 12 páginas en carta, letra Bookman Old
Style y sin membrete. Trae lo esencial, lo que se pidió, el método, la tabla de
las ocho rondas, una página por ronda con su gráfica, las estrategias en 17
años, lo que no se pudo medir, los pendientes y de dónde sale cada número.

Las tablas se llenaron leyendo los archivos de cada ronda, no a mano. Va con
`rondas_oro_26112026_respaldo.zip` (176 archivos, 3,1 MB): los pronósticos
congelados, los resultados, las estrategias, las velas, las gráficas y los
programas, con un LEEME. No viene la historia de HistData (282 MB), que se
rehace con los programas.

Los dos archivos se armaron en la carpeta temporal del chat y no entran al
repositorio: si se pierden, se rehacen con los programas del ZIP. La excepción
al membrete quedó en `docs/DECISIONES_DEL_AUDITOR.md` (G-36). Si vale para
todos los informes del oro, queda pendiente en P-260.

**11. ¿Y con una cuenta de 100 USD?** Yesid preguntó: «con las que hicimos si
hubiéramos tenido una cuenta de 100 usd cuánta pérdida o ganancia hubiéramos
tenido?». Las cuentas se hicieron con la operación mínima (0,01 lote = 1
onza) y el costo de 0,08 USD por onza del resto del día:

- en las rondas 1 y 4 no hubo operación, y en la 8 no se podía, porque el
  mercado estaba cerrado;
- ronda 2: comprar daba +0,81 y vender, −0,97. Ronda 3: seguir daba −2,96 e
  ir en contra, +2,80;
- rondas 5, 6 y 7: −0,30, −0,37 y +0,59. Juntas, −0,08.

Según el lado que se tomara en las rondas 2 y 3, el día habría terminado
entre 95,99 y 103,53 USD (de −4,01 a +3,53).

Si esta misma tanda se repitiera todos los días, los promedios desde 2020 dan
una pérdida de unos 0,53 USD por día con 1 onza (± 0,47). Casi todo es el costo
de unas 5,7 operaciones diarias.

Falta saber el apalancamiento y la comisión de su cuenta. Con 1:500, la
operación mínima pide unos 7 USD de margen; con 1:20, unos 178, que no caben
en 100.

**12. La tarde, minuto a minuto, hasta las 5:30.** Yesid pidió «ahora sigue el
minuto a minuto hasta las 5:30». El oro al contado no volvió a abrir:
Dukascopy siguió sin velas después de las 2:29, y Swissquote publicó desde las
3:18:24 una cotización suelta. Se grabó cada 5 segundos, de 3:20 a 5:30 (1.435
consultas, ninguna con error):

- la cotización cambió 61 veces, y desde las 4:55 no cambió más;
- el precio medio se movió entre 3.567,07 y 3.567,47, y a las 5:30 quedó en
  3.567,19;
- entre compra y venta hubo en promedio 6,17 USD, con un máximo de 12,09 (lo
  normal es menos de 0,50).

No se hizo pronóstico, porque el modelo se armó con días normales y esto era
un mercado cerrado con una cotización indicativa. La gráfica
`oro_tarde_26112026.png` se entregó por el chat.

#### PENDIENTE

- P-260: ¿todos los informes del oro van sin membrete, o solo este?
- Decidir si el bot corrige el salto del cambio de contrato de GC=F. Se puede
  empalmar la serie o avisar el día del cambio.
- Lo nota Claude: el arreglo de los feriados (PR #1290) da por cerrada la vela
  del día a las 5 p. m. de Nueva York, y la guía dice que a esa hora termina la
  sesión del oro. El 26-11, Acción de Gracias, el oro al contado dejó de
  cotizar a las 2:30. No da cifras malas: solo llama «sin cerrar» a la vela
  entre las 2:30 y las 5. Decidir si se ajusta o si basta con anotarlo en la
  guía.

#### LO QUE SIGUE

- Que Yesid corra `py -m mercados.oro analizar` (el arreglo se fusionó el
  26-11, PR #1290). En un feriado, antes de las 5 p. m. de Nueva York, debe
  decir «sin cerrar» para la sesión del día.
- Los escenarios se armaron con programas de una sola vez, fuera del
  repositorio. Si Yesid quiere repetirlos desde su PC, con otro horario o con
  su propio precio, se vuelven un comando del bot.
  Para eso hacen falta el histórico de HistData (sección 11 de la guía) y el
  precio del momento.
- Lo propone Claude, sin confirmar: medir en los días de Acción de Gracias de
  2009 a 2025 si el modelo exagera el movimiento, como pasó hoy (rangos del
  50 % cumplidos 6 de 7 veces y unos 20 toques esperados contra 1 a 9). Si se
  confirma, en los feriados de EE. UU. se achica la escala. Y si los
  escenarios se vuelven comando del bot, que miren el horario del día y no
  armen una ventana después del cierre.

#### CHANGELOG

- `mercados/oro/fuentes.py`: `HORA_DE_CIERRE = 17`; `velas_de_yahoo()` trata
  como abierta la vela del día antes de las 5 p. m. de Nueva York, aunque el
  horario que manda Yahoo ya haya terminado.
- `tests/test_mercados/test_oro_fuentes.py`: 2 pruebas con la respuesta real
  de Yahoo del 26-11-2026. A las 10:27 la vela del 26 va aparte; a las 5:30 p. m.
  ya cuenta.
- `docs/GUIA_BOT_ORO.md`, sección 4: los feriados y el cambio de contrato.
