### Oro: la captura de las 08:36 del 09-12 (caso 7 del banco) (09-12)

**Lo que llegó.** Una captura de TradingView sin texto: TICKMILL:XAUUSD en 1 minuto, la estrategia
«Oro PRO» con el Probador en 7.000 USD, el miércoles 09-12-2026 a las 08:36 de Nueva York. Es la segunda
con el script del banco (el del 04-12). Por G-72, una foto no trae un script ni un PR propio: se volvió
el caso 7 del banco.

**Lo que se hizo.**

- Se bajaron las velas de Dukascopy que faltaban, del lunes 07-12 a las 08:47 al miércoles 09-12 a las
  08:40 de Nueva York: 2.754 velas, sin huecos fuera de la pausa diaria de una hora. El archivo del banco
  quedó con 44.756, y las 42.002 de antes quedaron idénticas.
- La foto cuadra con el banco al cierre de la vela de las 08:35, sin tocar el script ni `mapa.py`. Los
  textos y los estados son los mismos:
  - Supertrend al alza;
  - próxima señal de venta, sin la EMA;
  - los filtros no pasan, por la temporalidad mayor;
  - por fuera;
  - la orden de la Ruptura vale 3 h;
  - la Noche compra a las 19:00, en 10 h 24 min;
  - la venta posible dice «frenada», al revés de la foto del 07-12.
- Los precios difieren hasta 0,44 USD, dentro de la tolerancia de 0,60. Lo más lejos fue:
  - **el TP3**, 3.761,10 en la foto y 3.760,66 en el banco. Va a 3 stops de la entrada. En el banco, la
    entrada salió 0,19 más abajo y el stop, 0,08 más largo (4,06 contra 3,98): el ATR de 14 velas de 1
    minuto le dio 2 % más alto con Dukascopy;
  - **el SL de la Ruptura**, 3.780,08 en la foto y 3.779,65 en el banco. Su ATR de 200 velas de 1 hora
    salió 1,4 % más alto (19,60 contra 19,33).
- La vela del cursor de la foto (07:10) mostró cuánto se separan los dos precios ese día: Tickmill estuvo
  de 0,08 a 0,28 USD por encima del bid de Dukascopy. El banco le suma 0,03.
- **Entre las dos fotos.** El saldo del Probador pasó de 7.655,62 a 7.875,12 (+219,50 USD). Las cerradas
  pasaron de 39 a 51, y las ganadoras, de 23 a 29. Son 4 entradas de 3 partes, y la réplica tiene las
  mismas 4:
  - venta del 07-12 a las 08:50: el TP1 y dos partes en la entrada;
  - venta del 08-12 a las 08:20: las tres partes, hasta el TP3;
  - compra del 08-12 a las 09:52: el TP1 y dos partes en la entrada;
  - compra del 09-12 a las 08:12, de 0,23 lote: el TP1 a las 08:14 y dos partes en la entrada a las
    08:16. Así lo marca la foto, y así lo hace la réplica.
  - Con las distancias de la réplica, las 4 darían 222,14 USD (2,64 más que el Probador), con las
    mismas reglas del script: lote en onzas enteras, partes de 33 % redondeadas y 0,04 USD de comisión
    por onza en la entrada y en la salida. La diferencia sale del ATR. Por eso la compra de hoy, de 0,23
    lote en el Probador, en la réplica es de 0,22.
- Se agregó una prueba en contra. Si al caso se le quita el «frenada» de la venta, la prueba falla, como
  debe. Así la revisión de «frenada» queda probada con fotos reales en los dos sentidos: la del 07-12 sin
  «frenada» y la del 09-12 con «frenada».
- No hay script nuevo para pegar: el que está en TradingView es el que pasa todas las pruebas.
- La guía del bot (sección 19, «El banco de pruebas») quedó al día: los minutos que se revisan, las 7
  fotos, la tolerancia y «La foto de las 08:36 del 09-12». Ahí también se corrigió una fecha. Las velas
  empiezan el 25-10, pero el banco revisa desde el 27-10 (los primeros 3.000 minutos calientan los
  promedios), como ya decía la nota del 07-12.

#### PENDIENTE

- **¿10 compras de la Ruptura o 9?** Sigue igual que el 07-12. La guía (sección 19) dice 10 compras en 5
  semanas, contadas el 04-12 con otros archivos de Dukascopy; con las velas del banco, el mapa ve 9. Falta
  la del domingo 08-11 a las 20:02, y no se ha averiguado por qué. No cambia nada de lo que se ve en las 7
  fotos.

#### LO QUE SIGUE

- La próxima captura se vuelve el caso 8, de la misma forma. Si cuadra, no hay script nuevo. Si no
  cuadra, se arreglan juntos `mapa.py` y el script, y se entrega uno solo cuando todo pasa (G-72).
- Sigue en pie lo del 04-12: decidir si el mapa debe usar horas en punto, como el robot. Es un cambio
  grande del script.

#### CHANGELOG

- `tests/golden/oro_m1_dukascopy_bid.txt.gz`: 44.756 velas (antes 42.002), hasta el 09-12 a las 13:40
  UTC (08:40 de Nueva York).
- `tests/golden/oro_capturas_tradingview.json`:
  - el caso 7 (`"foto": "08:36"`, `"ultima_vela": "2026-12-09T08:35"`, saldo 7.875,12, filtros
    `["temporalidad mayor"]`, con `fila_noche` y la venta con `"frenada": true`);
  - `por_que_no_es_exacto`, con la foto del 09-12.
- `tests/test_mercados/test_oro_banco_script.py`: el caso alterado «09-12 08:36 con la venta sin frenar»
  (`_con_la_venta_sin_frenar`), y el docstring de la prueba de los casos alterados.
- `docs/GUIA_BOT_ORO.md`, sección 19: la tabla del banco (41.600 minutos revisados, del 27-10 al 09-12, y
  7 capturas), la tolerancia del 09-12, los casos que deben fallar y «La foto de las 08:36 del 09-12».
- Pruebas:
  - las 38 de `tests/test_mercados/test_oro_banco_script.py` pasan, con los 7 casos de las fotos, y los 7
    alterados fallan, como deben;
  - la verificación completa (`bash scripts/verificar.sh`) dio **VERDE**: formato y errores en orden,
    juego dorado 347 de 347, y en la batería completa pasaron 38.635 pruebas y se saltaron 209 (20 min
    17 s).
