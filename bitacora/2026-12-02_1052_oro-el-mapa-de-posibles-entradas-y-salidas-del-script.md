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

#### PENDIENTE

- Que Yesid pegue el script nuevo en TradingView y diga si compila. Aquí no se
  pudo: se revisó con un lector de Pine (pynescript) y con las pruebas. Si sale
  un error, se copia el mensaje y se corrige.
- Que mande una captura del gráfico con el mapa, para revisar que las líneas
  y las etiquetas no se monten unas sobre otras.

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
- Nuevas pruebas en `tests/test_mercados/test_oro_mapa.py` (11).
- `test_oro_tradingview.py`: la regla anti-repintado también revisa la función
  de la Ruptura del mapa, que devuelve solo valores de la vela anterior.
- `docs/GUIA_BOT_ORO.md`: sección 19.
- La calibración quedó en la carpeta temporal del chat
  (`mapa/calibrar_cono.py`, `calibracion_cono.json`).
