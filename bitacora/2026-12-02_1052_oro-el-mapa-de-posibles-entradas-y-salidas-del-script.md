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

#### PENDIENTE

- Que Yesid pegue la versión nueva y confirme. Se reconoce porque el tablero
  dice «Filtros ahora».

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
- Nuevas pruebas en `tests/test_mercados/test_oro_mapa.py` (12; la última
  vigila que no vuelva lo que se vio en las capturas de las 11:01 y las 11:20).
- Después de las capturas: las etiquetas del cono usan `label.style_label_right`,
  la cuenta de la Noche usa `nyMinCierre`, y los textos de los filtros dicen
  «ahora» (PR #1379).
- `test_oro_tradingview.py`: la regla anti-repintado también revisa la función
  de la Ruptura del mapa, que devuelve solo valores de la vela anterior.
- `docs/GUIA_BOT_ORO.md`: sección 19.
- La calibración quedó en la carpeta temporal del chat
  (`mapa/calibrar_cono.py`, `calibracion_cono.json`).
