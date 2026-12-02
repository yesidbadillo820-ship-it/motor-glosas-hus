### oro: el mapa de posibles entradas y salidas del script (02-12)

Yesid mandó la captura de la estrategia Oro PRO en el gráfico de 1 minuto, a las
10:30 a. m. del 02-12. La regla iba en +78,72 USD (+1,12 %) en 10 días y ese día
llevaba dos compras ganadoras. Después pidió: «como podriamos mejorar este
scritp que nos de movientos o lineas de posibles entrdas con salidas … no te
limites».

**Lo que se hizo:** la estrategia `oro_pro_estrategia.pine` trae un **mapa de lo
que viene** (sección 6 de sus ajustes). Cada capa se apaga sola, y ninguna
cambia las operaciones de la estrategia: una prueba lo vigila.

- **Oro PRO:** dónde daría la vuelta el Supertrend, con el stop, los tres
  objetivos y el lote de esa entrada, y qué filtro la frenaría hoy.
- **Vueltas frenadas:** una cruz gris donde el Supertrend dio la vuelta y la
  estrategia no entró. Con el mouse encima, dice qué filtro la frenó.
- **Ruptura (velas de 1 hora):** la orden pendiente, su stop y cuántas velas le
  quedan. Se calcula en velas de 1 hora aunque el gráfico sea de 1 minuto, y no
  repinta.
- **Noche:** la franja de 19:00 a 3:00, de lunes a jueves, y la línea de la
  próxima compra.
- **Niveles:** máximo, mínimo y cierre de ayer, apertura de hoy y el rango de la
  noche.
- **El cono de la próxima hora** (68 % y 95 %): sale del perfil de cada media
  hora del día medido en 17 años (sección 18 de la guía).
  - Se midió en HistData 2009-2026, con 285.856 partidas: acertó el 70,5 % y
    el 92,8 %.
  - Sin el perfil, entre las 8:00 y las 10:00 se quedaba corto: 55,2 % y 82,6 %.
- **La línea del dato de empleo** del primer viernes a las 8:30, que mueve 2,7
  veces lo normal.
- **El tablero «Ahora»,** que dice todo lo anterior en palabras.

**Primera prueba en TradingView (10:54 a. m.):** compiló a la primera y se vio
el mapa. Con la captura se corrigieron tres cosas:

- **La Ruptura decía «compró cerca de 3.677,41»** varias horas después. Esa
  orden se tocó hacia las 8:45 y el precio cayó a 3.646, así que el stop
  seguramente ya había saltado. Ahora el mapa lleva esa compra hora por hora:
  el stop que sube, el stop y la salida a las 5 velas. Dice «salió en el stop a
  X (−1 R)» o «comprada desde X · stop Y».
- **La etiqueta de la señal contraria** era muy larga y quedaba debajo del
  tablero de resultados. Ahora son cortas («Venta posible < X · 0,20 lote»).
- **Con una operación abierta,** el mapa mostraba el stop y los objetivos de la
  venta posible, que se confundían con los de la compra abierta. Ahora solo
  muestra la línea de la señal contraria.

**Segunda captura (11:01 a. m.):** las tres correcciones funcionaron.

- La Ruptura del mapa dijo «salió en el stop a 3.656,39 (−1,00 R)».
- La señal contraria salió corta y fuera del tablero.
- Con la compra abierta ya no apareció el stop de la venta posible.

Quedaron dos detalles, que se arreglaron enseguida:

- la etiqueta del cono de 95 % se cortaba debajo del tablero «Ahora». Las del
  cono ahora van a la izquierda de su punto;
- la cuenta regresiva de la Noche contaba desde la apertura de la vela y daba
  un minuto de más.

La verificación de lo fusionado en el PR #1377 salió VERDE: 36.149 pruebas.

**Tercera captura (11:20 a. m.):** se revisaron las cuentas que salen en
pantalla y todas cuadran:

- stop y objetivos (1, 2 y 3 R de 2,95 USD);
- el lote: 1 % de 7.098,90 entre 2,95 da 24 onzas, 0,24 lote;
- el factor de esa media hora (1,50);
- el cono: el de 95 % es el doble del de 68 %.

Ese gráfico todavía tenía la versión anterior a los dos detalles: decía «en 7 h
41 min» con la vela de las 11:19, y la nueva dice 7 h 40 min. Además, las
etiquetas del cono seguían a la derecha de su punto.

Se arregló una palabra:

- «Venta posible … · frenada hoy» hacía creer que la venta quedaba frenada todo
  el día;
- el filtro que la frenaba era la temporalidad mayor, que cambia en el día;
- ahora dice «frenada ahora», y el tablero dice «Filtros ahora».

En la guía (sección 19) quedó explicado que el mapa cambia al cerrar cada vela
de 1 minuto, no con cada movimiento del precio.

**Cuarta captura (11:33 a. m.):** ya tenía la versión nueva.

- El tablero decía «Filtros ahora».
- La cuenta de la Noche cuadraba: 7 h 27 min a las 11:33.
- Las etiquetas del cono iban a la izquierda de su punto.
- Lo que el mapa dijo a las 11:20 se cumplió. A las 11:27 el precio cerró debajo
  de 3.643,56 y el Supertrend se volvió rojo. La estrategia no vendió: seguía
  con 51 operaciones, por fuera, y quedó la cruz gris de la vuelta frenada.

Se vio un detalle: la etiqueta «Ruptura: salió en el stop a 3.656,39 (−1,00 R)»
tapaba la del TP2 de la próxima compra (3.655,76). Las dos van en la misma
columna, a 0,63 USD una de otra. Esa salida ya pasó, así que ahora va solo en el
tablero «Ahora», durante 4 horas, y no se dibuja a la derecha.

La ganancia neta pasó de 98,90 a 102,93 sin operaciones nuevas. Lo que cambió en
el script no toca las operaciones, y una prueba lo vigila. **Lo más probable,
sin comprobar:** al pegar la versión, TradingView recalculó desde otra primera
vela del gráfico de 1 minuto, y la primera operación de la lista cambió un poco.
Se mira en el Probador de estrategias, en la lista de operaciones (la n.º 1).

**Quinta captura (11:42 a. m.):** ya tenía la versión del #1381. La salida de la
Ruptura ya no tapaba los objetivos, y las cuentas cuadraban:

- el lote: 1 % de 7.102,93 entre 2,62 da 27 onzas;
- stop y objetivos de 2,62 USD;
- 7 h 18 min para la Noche.

Se vio algo de fondo: decía «Compra posible > 3.645,58 · frenada ahora», y la
razón era «precio bajo la EMA». Se revisó la regla en el código:

- la estrategia compra en la vela que hace dar la vuelta al Supertrend, y solo
  si esa misma vela cierra arriba de la EMA (unos 3.646,8);
- o sea que una vela que cerrara en 3.647 sí compraba;
- la EMA no frenaba la compra, subía el nivel.

Ahora el mapa pone la entrada posible en la EMA cuando la EMA queda más allá de
la línea del Supertrend, y lo dice: «Compra posible > 3.646,80 (EMA)». El
tablero dice «Compra si cierra arriba de … (la EMA; a … USD)». Con el mouse
encima, la etiqueta explica que la vela que cierre entre las dos da la vuelta
sin comprar.

La verificación de lo fusionado en el #1380 salió VERDE: 36.189 pruebas.

**Sexta captura (12:00 m.):** las cuentas cuadran:

- el lote: 1 % de 7.102,93 entre 2,26 da 31 onzas, 0,31 lote;
- el stop (3.644,00) y los objetivos van a 2,26 USD uno de otro (TP2 3.637,20
  y TP3 3.634,94, que se alcanzan a leer debajo del tablero);
- 7 h 0 min para la Noche;
- el factor 1,30 es el de 11:30 a 12:00 en el perfil.

Hacia las 11:56, una vela cerró encima de la línea roja del Supertrend (unos
3.645,5) y el Supertrend se volvió verde. La estrategia no compró: quedó la cruz
gris debajo de esa vela, y siguió con 51 operaciones. Esa vela cerró casi pegada
a la EMA (unos 3.646,0). **Lo más probable, sin comprobar:** la frenó la EMA o
el RSI, que venía de una subida seguida de 3.640 a 3.646. Se sabe pasando el
mouse por la cruz gris.

Se vio un detalle:

- el tablero de resultados (abajo a la derecha) tapaba los números de TP1, TP2
  y TP3 de la venta posible;
- el tablero «Ahora» (arriba a la derecha) tapaba la etiqueta del máximo de
  ayer.

Las etiquetas iban al final de las líneas, 40 velas a la derecha, justo donde
están los tableros. Ahora van junto a la última vela, y las líneas siguen hacia
la derecha.

Desde las 12:00 la estrategia no entra hasta las 8:00 del otro día, porque su
horario es de 8:00 a 12:00. Desde esa vela, el tablero suma «fuera del horario»
a los filtros.

La verificación de lo fusionado en el #1382 salió VERDE: 36.190 pruebas.

**Séptima captura (12:28 p. m.):** ya tenía la versión del #1383. Las etiquetas
de la venta posible salen junto a la última vela y se leen enteras: el tablero
de resultados ya no las tapa. Las cuentas cuadran:

- el stop (3.642,86) y los objetivos (3.639,06, 3.637,16 y 3.635,27) van a
  1,90 USD uno de otro;
- el lote: 1 % de 7.102,93 entre 1,90 da 37 onzas, 0,37 lote;
- 6 h 32 min para la Noche, y el factor 1,19, el de 12:00 a 12:30;
- el tablero ya suma «fuera del horario» a los filtros.

Lo que el mapa dijo a las 12:00 se cumplió. Hacia las 12:02 una vela cerró en
unos 3.641,5, debajo de 3.641,73, y el Supertrend se volvió rojo. La estrategia
no vendió: quedó la cruz gris encima de esa vela, y siguió con 51 operaciones.
Hacia las 12:26 el Supertrend volvió a verde, también sin entrar (otra cruz
gris). Las dos vueltas fueron después de las 12:00, fuera del horario de la
estrategia.

El máximo de ayer quedó fuera de la pantalla, así que la etiqueta de los
niveles del día todavía no se ha visto en su sitio nuevo.

La verificación del #1383 salió VERDE: 36.191 pruebas.

**Octava captura (2:19 p. m.):** las cuentas cuadran:

- la venta posible es la EMA (3.651,47), que queda más abajo que la línea verde
  del Supertrend (unos 3.659): una vela que cierre entre las dos da la vuelta
  sin vender;
- el stop (3.653,39) y los objetivos (3.649,56, 3.647,64 y 3.645,73) van a
  1,915 USD uno de otro;
- el lote: 1 % de 7.102,93 entre 1,915 da 37 onzas, 0,37 lote;
- 4 h 41 min para la Noche, y el factor 1,06, el de 14:00 a 14:30;
- el cono de 95 % (±11,48) es el doble del de 68 % (±5,74);
- siguen 51 operaciones y 7.102,93 de saldo: desde las 12:00 la estrategia no
  entra.

Se vio un detalle: la etiqueta «68 %: ±5,74» del cono quedaba detrás del
tablero «Ahora», borrosa, encima de «Filtros ahora». La de 95 % quedaba fuera de
la pantalla. La punta del cono va una hora a la derecha y arriba, donde está el
tablero, y pasar el texto a la izquierda de la punta (11:01) no alcanzó. Ahora,
con el tablero a la vista, los números del cono van solo en su renglón «Próxima
hora», que ya los traía, y con el mouse encima dice lo que acertó el cono en 17
años. En la punta salen solo si el tablero está apagado.

El tablero decía «a 11,13 USD» de 3.651,47, o sea, un cierre de 3.662,60, y el
eje iba en 3.663,08. No es un error: la estrategia calcula al cierre de cada
vela (`calc_on_every_tick = false`) y el eje va en vivo. Que la última vela
cerrara en 3.662,60 sale de la cuenta; no se pudo ver en la captura. Quedó
explicado en la guía.

El máximo de ayer (3.677,41) seguía fuera de la pantalla.

**Novena captura (3:02 p. m.):** las cuentas cuadran:

- la venta posible es la EMA (3.655,40). El stop (3.656,96) y los objetivos
  (3.653,85, 3.652,29 y 3.650,73) cuadran con un stop de 1,556 USD y la EMA en
  unos 3.655,402;
- el lote: 1 % de 7.102,93 entre 1,556 da 45 onzas, 0,45 lote;
- 3 h 58 min para la Noche, y el factor 0,89, el de 15:00 a 15:30;
- el cono de 95 % (±10,52) es el doble del de 68 % (±5,26);
- «a 9,47 USD» de 3.655,40 da un cierre de 3.664,87, y el eje iba en
  3.664,78: es el cierre de la vela contra el precio en vivo;
- siguen 51 operaciones y 7.102,93 de saldo.

En TradingView seguía la versión anterior: la etiqueta «68 %: ±5,26» salía
cortada en el borde de arriba. Con la del #1389 y el tablero a la vista, esa
etiqueta ya no se dibuja.

En el gráfico salen unos círculos azules huecos, cada uno sobre una vela,
hacia las 10:38, 11:08, 12:38, 13:08, 13:38, 14:08 y 14:38 de Nueva York (leído
en la escala de tiempo de la captura). No los dibuja ninguno
de los tres scripts del oro: ninguno tiene una orden que dibuje círculos. No se
sabe de dónde salen.

**Décima captura (3:08 p. m.):** ya tenía la versión del #1389. En la punta del
cono no hay etiqueta, y detrás del tablero «Ahora» no se ve nada; los números
del cono salen solo en «Próxima hora» (±5,17 y ±10,34, el doble). Las cuentas
cuadran:

- la venta posible es la EMA (3.655,92). El stop (3.657,47) y los objetivos
  (3.654,36, 3.652,80 y 3.651,25) cuadran con un stop de unos 1,557 USD;
- el lote: 1 % de 7.102,93 entre 1,557 da 45 onzas, 0,45 lote;
- 3 h 52 min para la Noche, y el factor 0,89, el de 15:00 a 15:30.

Quedó comprobado que el tablero usa el cierre de la última vela. Decía «a 8,80
USD» de 3.655,92, o sea, un cierre de 3.664,72. El encabezado de TradingView
mostraba la vela en curso: C 3.664,56, igual al eje, y «−0,16» frente al cierre
anterior. Ese cierre anterior es 3.664,56 + 0,16 = 3.664,72, el mismo del
tablero.

Los círculos azules ya no salieron.

Arriba decía «Unnamed · Guardar»: el diseño del gráfico tenía cambios sin
guardar.

#### PENDIENTE

- Pasar el mouse por la cruz gris de las 11:56 para saber qué filtro frenó esa
  compra.
- Ver en una captura una etiqueta de los niveles del día (por ejemplo, el
  máximo de ayer) junto a la última vela.
- Ver que el renglón «Próxima hora» muestre la ayuda al pasar el mouse. Que
  no quede nada detrás del tablero ya se vio a las 3:08 p. m.
- Si vuelven los círculos azules, pasarles el mouse para saber qué son.

#### LO QUE SIGUE

- Con la captura, ajustar colores, largos o etiquetas si se montan.
- Revisar que la orden de la Ruptura del mapa coincida con la del robot
  (`ruptura.csv`) cuando el robot esté en la demo.

#### CHANGELOG

- `oro_pro_estrategia.pine`: sección 6 de ajustes («El mapa») y bloque 7 al
  final. `max_lines_count`, `max_labels_count` y `max_polylines_count` en la
  declaración. Las órdenes de la estrategia no cambian.
- Nuevo `mercados/oro/tradingview/cono.py`: el cono y su calibración. Nuevo
  `perfil_volatilidad.json`: el perfil de 48 medias horas, con su fuente.
- Nuevas pruebas en `tests/test_mercados/test_oro_mapa.py` (14). Las tres
  últimas vigilan que no vuelva lo que se vio en las capturas de las 11:01,
  11:20, 11:33, 11:42 y 12:00.
- Después de las capturas:
  - las etiquetas del cono usan `label.style_label_right` y la cuenta de la Noche
    usa `nyMinCierre` (PR #1379);
  - los textos de los filtros dicen «ahora» (PR #1380);
  - la salida de la Ruptura ya no se dibuja a la derecha (PR #1381);
  - la entrada posible pasa a la EMA cuando la EMA queda más allá de la línea
    del Supertrend: `emaPide`, `nivelEnt` y `frenosPlan()` (PR #1382). Prueba
    nueva: `test_la_ema_sube_la_entrada_posible_en_vez_de_frenarla`;
  - las etiquetas van junto a la última vela (`ETQ_VELAS = 3`, `xEtq`), también
    las de los niveles del día; las líneas siguen hasta `largoMapa` (PR
    #1383). Prueba nueva:
    `test_las_etiquetas_del_mapa_no_quedan_debajo_de_los_tableros`;
  - con el tablero «Ahora» a la vista, las etiquetas del cono no se dibujan
    (`if not verAhora`). El renglón «Próxima hora» trae la ayuda
    (`table.cell_set_tooltip`) y el ajuste del tablero lo dice (captura de las
    14:19). Prueba nueva:
    `test_los_numeros_del_cono_no_quedan_debajo_del_tablero_ahora`.
- `test_oro_tradingview.py`: la regla anti-repintado también revisa la función
  de la Ruptura del mapa, que devuelve solo valores de la vela anterior.
- `docs/GUIA_BOT_ORO.md`: sección 19.
- La calibración quedó en la carpeta temporal del chat
  (`mapa/calibrar_cono.py`, `calibracion_cono.json`).
