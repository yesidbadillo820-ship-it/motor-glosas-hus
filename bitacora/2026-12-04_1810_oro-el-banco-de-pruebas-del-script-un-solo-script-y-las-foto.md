### oro: el banco de pruebas del script, un solo script y las fotos como casos (04-12)

**Lo que pidió Yesid** (04-12, después de recibir ese día un script y un PR por cada captura: 10:58,
13:50, 14:30, 15:22 y 16:21): «si le subo mil fotos me va a abrir mil PR con mil SCRITP osea que mamada,
la idea es hacer algo que pase pruebas que con un solo scritp ya estemos seguros de que va a funcionar
porque no se que hace entregandome un script en cada foto». Queda anotado como G-72 en
`docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que se hizo: un banco de pruebas del script.** Se explica en la guía del bot
(`docs/GUIA_BOT_ORO.md`, sección 19, «El banco de pruebas» y «Cuando llega una foto nueva»).

- `mercados/oro/tradingview/mapa.py` copia en Python el mapa y el tablero «Ahora» del script, minuto a
  minuto, y revisa en cada minuto que nada se vea mal.
- `mercados/oro/tradingview/compilar.py` pasa el script por el compilador del editor de TradingView, sin
  los comentarios (llevan nombres y rutas) y sin mandar nada si en el código queda un dato personal. Si
  compila limpio, anota su huella en `compilados.json`. Los 3 scripts del oro compilan sin errores ni
  avisos.
- `mercados/oro/tradingview/bajar_velas.py` baja velas de 1 minuto de Dukascopy y las agrega al archivo
  del banco. Se probó de verdad: bajó las 36 que faltaban del 04-12 (de las 16:24 a las 16:59 de Nueva
  York), y las 41.079 que ya estaban quedaron idénticas.
- `tests/test_mercados/test_oro_banco_script.py`: 34 pruebas, unos 30 segundos.
  - El script es el que compiló, y al compilador no le llegan datos personales.
  - La copia tiene los mismos textos, ajustes de fábrica y constantes del script.
  - 37.971 minutos reales (del 25-10 al 04-12) con 3 ajustes (de fábrica, con ADX y sin tablero): 0
    problemas. Semanas armadas: 8 semanas con saltos de precio, 3 con un viernes con orden pendiente y 1
    con una compra que llega a las 5 velas: 0 problemas.
  - Con los 2 errores del 04-12 puestos de nuevo (y 1 inventado en la salida a las 5 velas), las mismas
    semanas salen con problemas.
  - Las 5 fotos del 04-12 salen en el banco, con las tolerancias de la diferencia entre Dukascopy y
    Tickmill. Con lo que decía el script viejo a las 14:30 y a las 15:22, con la entrada corrida 1 USD,
    con un filtro de menos o con una etiqueta que no estaba, la prueba falla.
- Las fotos quedaron como casos en `tests/golden/oro_capturas_tradingview.json`, y las velas, en
  `tests/golden/oro_m1_dukascopy_bid.txt.gz` (41.115 velas, 280 KB).

**Lo que el banco encontró, arreglado en el script antes de entregarlo:**

1. Etiquetas que al juntarse pasaban de los 46 caracteres que caben antes del tablero. Ahora los niveles
   del día van con su nombre corto («Máx. ayer», «Máx. noche»…). La etiqueta que no cabe va en la vecina
   donde quepa completa; si en ninguna, solo su nombre, y lo demás sale al pasar el mouse («Aquí también:
   …»).
2. Renglones del tablero de más de 48 caracteres: «Próxima señal» con la EMA (55, ahora 44), «Filtros
   ahora» con dos filtros (58, ahora «no pasan: temporalidad mayor y horario», 38), la Ruptura tocada (51,
   ahora «compró … a las … · stop …», 43) y la del viernes (56, ahora 43).
3. El viernes: el mapa contaba desde el minuto de las 16:00 y la regla, desde la vela de 1 hora de las
   16:02. A las 16:00 y 16:01 el tablero decía que ya no compraba y la regla sí podía comprar. Lo
   encontraron las semanas armadas (semillas 14, 40 y 60).
4. La compra que salía en el stop en la misma hora del toque volvía a salir como «comprada» desde la hora
   siguiente, porque la regla de 1 hora no ve los minutos. Ahora el tablero dice «salió en el stop … a las
   … (−1,00 R)». En las 5 semanas reales no pasó; era el pendiente «la compra que toca el stop en su hora
   y vuelve a subir» de las 15:22.
5. Las etiquetas de los niveles del día se ponían contando tiempo: en las últimas velas de la sesión caían
   después del cierre. Ahora se cuentan en velas, en la misma columna que las demás.
6. `oro_ruptura_estrategia.pine`: un aviso del compilador (la suma de la VWAP dentro de una condición). El
   resultado es el mismo.

**Lo que se le entrega a Yesid:** un solo `oro_pro_estrategia.pine`. El de la Ruptura cambió solo por el
aviso: puede pegarse cuando quiera.

#### PENDIENTE

- Que Yesid pegue el script nuevo y mande la próxima captura: se vuelve el caso 6 del banco, no un script.
  En la captura debe verse:
  - «Filtros ahora» con «no pasan: …» y nombres cortos (antes «la frenan: …»);
  - «Próxima señal» con «Compra si cierra > … (a …)» o «Venta si cierra < … (la EMA; a …)»;
  - «Ruptura (1 h)» con «compró … a las … · stop …» si se toca la orden;
  - los niveles del día con nombre corto, y «Aquí también: …» al pasar el mouse por una etiqueta juntada;
  - lo que ya quedó pendiente a las 16:21: la entrada posible completa y el cono sin rayas al cierre.
- Lo que seguía de antes (nota de las 16:21): el Historial de MetaTrader (demo) de la salida de la
  Ruptura del 04-12; decidir si el mapa usa horas en punto, como el robot; las capturas de la próxima
  compra de la Ruptura; la «Lista de operaciones» del Probador (29-11 a 04-12); B4, B5 y B8; el color de
  las etiquetas juntas.

#### LO QUE SIGUE

- Con cada captura nueva (G-72): leerla, bajar sus velas si es de otro día (`python -m
  mercados.oro.tradingview.bajar_velas`), agregarla como caso, correr el banco y el compilador, y entregar
  un solo script cuando todo pase. Los arreglos van en el PR abierto.
- El archivo de velas crece unos 56 KB por semana. Cuando pese mucho, se le quitan las semanas más viejas,
  dejando al menos 3 antes de la foto más vieja.

#### CHANGELOG

- Nuevos: `mercados/oro/tradingview/mapa.py`, `compilar.py`, `bajar_velas.py` y `compilados.json`;
  `tests/test_mercados/test_oro_banco_script.py` y `test_oro_bajar_velas.py`;
  `tests/golden/oro_capturas_tradingview.json` y `oro_m1_dukascopy_bid.txt.gz`.
- `oro_pro_estrategia.pine`: `frenos(d, p, corto)` arma la lista con nombres cortos o completos;
  `frenosPlan(corto)`; `rupViernes` desde la vela de 1 hora; `rupYaSalio` y las variables `rupVista*`
  (la salida vista en la hora del toque); `enColumna` con `LARGO_ETIQUETA = 46` y `tipsColumna`;
  `nivelDelDia` con nombre corto y `bar_index + ETQ_VELAS`; renglones 2, 3 y 6 del tablero; `enR()`.
- `oro_ruptura_estrategia.pine`: `math.sum` fuera de la condición.
- `replica.py`: `simular(..., estado=None)` devuelve el lado y la entrada de cada vela, para el banco.
- `tests/test_mercados/test_oro_mapa.py`: las pruebas que fijan el texto del script, al día.
- `docs/GUIA_BOT_ORO.md` (sección 19) y `docs/DECISIONES_DEL_AUDITOR.md` (G-72).
