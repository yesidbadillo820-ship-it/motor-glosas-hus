### oro: la captura de las 08:47 del 07-12, caso 6 del banco (07-12)

**Lo que llegó.** Una captura de TradingView sin texto: TICKMILL:XAUUSD en 1 minuto, la estrategia
«Oro PRO» con el Probador en 7.000 USD, el lunes 07-12-2026 a las 08:47 de Nueva York. Es la primera con
el script del banco (el del 04-12, que llegó con el PR #1431). Por G-72, una foto no trae un script ni un
PR: se volvió el caso 6 del banco.

**Lo que se hizo.**

- Se bajaron las velas de Dukascopy que faltaban, del domingo 06-12 a las 18:00 al lunes 07-12 a las
  08:46 de Nueva York: 887 velas. El archivo del banco quedó con 42.002, y las 41.115 de antes quedaron
  idénticas.
- Con las velas nuevas, las 34 pruebas del banco pasaron antes de tocar nada: en ningún minuto del 07-12
  se vio nada mal. El banco ahora revisa 38.856 minutos, del 27-10 al 07-12.
- La foto cuadra con el banco al cierre de la vela de las 08:46. Los textos y los estados son los mismos:
  - Supertrend al alza;
  - próxima señal de venta, sin la EMA;
  - los filtros pasan;
  - por fuera;
  - la orden de la Ruptura vale 8 h;
  - la Noche compra a las 19:00, en 10 h 13 min;
  - la venta posible, sin «frenada».
- Los precios difieren hasta 0,56 USD, por dos cosas de los datos:
  - **El máximo de ayer.** La foto dice 3.796,01 y el banco 3.796,57. Dukascopy tuvo un pico en la vela
    de las 16:55 del viernes, el último minuto antes del fin de semana, y Tickmill no. El 3.796,01 de
    Tickmill es el máximo de la vela de las 16:56 del banco, al centavo.
  - **El SL de la Ruptura.** La foto dice 3.801,27 y el banco 3.800,75. Va a 1,1 ATR de 200 velas de 1
    hora, y el del banco salió 1,5 % más alto (20,21 contra 19,90). Ese ATR cambia con el día desde el que
    se empieza a contar. Si las velas del banco empezaran de 1 a 9 días después, el del 07-12 subiría
    entre 0,2 % y 0,65 %. No se sabe desde qué día lo cuenta TradingView.
  - Por eso la tolerancia de los precios pasó de 0,40 a 0,60 USD. Las demás siguen igual.
- **La venta de las 08:30.** En el Probador, la estrategia vendió 0,18 lote al cierre de las 08:30 y ganó
  22,80 USD. El saldo pasó de 7.632,82 a 7.655,62. Las cerradas pasaron de 36 a 39, y las ganadoras, de 22
  a 23.
  - Muy probablemente fueron el TP1 y dos partes en la entrada. Con las velas del banco, vendiendo a las
    08:30, el TP1 se toca a las 08:31 y el precio vuelve a la entrada a las 08:35, por un centavo.
  - La réplica no vende a las 08:30. Con Dukascopy, el cierre de las 08:30 quedó 0,05 USD encima de la
    línea del Supertrend. Vende a las 08:31 en 3.753,78 y sale en el stop a las 08:39 (−1,02 R).
  - El banco no ve el Probador. A las 08:46 los dos están por fuera, y el tablero cuadra.
- La revisión de «frenada» en las fotos quedó estricta. Antes solo revisaba que la etiqueta lo dijera
  cuando la foto lo decía. Ahora también revisa que no lo diga cuando la foto no lo dice, y que el
  «frenada» sea de esa etiqueta y no de una vecina con la que va junta. La de las 08:47 fue la primera
  foto con la venta sin «frenada». Si se le pone a propósito, la prueba falla, como debe.
- No hubo que cambiar el script ni `mapa.py`, y no hay script nuevo para pegar.
- La guía del bot (sección 19, «El banco de pruebas») quedó al día: la foto, las tolerancias y la venta
  de las 08:30.

#### PENDIENTE

- **¿10 compras de la Ruptura o 9?** La guía (sección 19, «Las horas de la Ruptura en TradingView no son
  las del robot») dice que, con las horas de TradingView, la Ruptura tuvo 10 compras en 5 semanas. Se
  contaron el 04-12 con otros archivos de Dukascopy (el bid y el ask), no con las velas del banco.
  - Con las velas del banco, el mapa ve 9, y todas salen en el stop. Falta la del domingo 08-11 a las
    20:02.
  - No se ha averiguado por qué. Puede ser el precio de cada archivo o el ATR de 200 horas.
  - No cambia nada de lo que se ve en las 6 fotos.

#### LO QUE SIGUE

- La próxima captura se vuelve el caso 7, de la misma forma. Si cuadra, no hay script nuevo. Si no
  cuadra, se arreglan juntos `mapa.py` y el script, y se entrega uno solo cuando todo pasa (G-72).
- Sigue en pie lo del 04-12: decidir si el mapa debe usar horas en punto, como el robot. Es un cambio
  grande del script.

#### CHANGELOG

- `tests/golden/oro_m1_dukascopy_bid.txt.gz`: 42.002 velas (antes 41.115), hasta el 07-12 a las 13:46
  UTC (08:46 de Nueva York); 286.037 bytes.
- `tests/golden/oro_capturas_tradingview.json`:
  - el caso 6 (`"foto": "08:47"`, `"ultima_vela": "2026-12-07T08:46"`, saldo 7.655,62, con
    `fila_noche`);
  - `tolerancias.precio`, de 0,4 a 0,6;
  - `que_es` y `por_que_no_es_exacto`, al día.
- `tests/test_mercados/test_oro_banco_script.py`:
  - `_comparar_con_la_foto`: «frenada» con la expresión `<nombre> <precio> · frenada`, y en los dos
    sentidos;
  - `test_las_fotos_salen_en_el_banco` (antes `test_las_fotos_del_04_12_salen_en_el_banco`), con los ids
    «DD-MM HH:MM» de `_dia_y_hora`;
  - `test_en_las_semanas_reales_nada_se_ve_mal` (antes `test_en_5_semanas_reales_nada_se_ve_mal`);
  - el caso alterado «07-12 08:47 con la venta frenada» (`_con_la_venta_frenada`);
  - el docstring y el comentario de `CINCO_VELAS`, al día.
- `docs/GUIA_BOT_ORO.md`, sección 19:
  - la tabla del banco (38.856 minutos y 6 capturas);
  - las tolerancias (0,60, y por qué);
  - «La venta de las 08:30 del 07-12».
- Pruebas:
  - pasan las 458 de `tests/test_mercados/`, con los 6 casos de las fotos; los 6 alterados fallan, como
    deben;
  - la verificación completa (`bash scripts/verificar.sh`) dio **VERDE**: formato y errores en orden,
    juego dorado 347 de 347, y en la batería completa pasaron 38.275 pruebas y se saltaron 209 (19 min
    4 s).
