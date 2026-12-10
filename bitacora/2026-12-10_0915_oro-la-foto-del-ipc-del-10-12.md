### Oro: la foto del IPC del 10-12 (10-12)

Yesid mandó a las 09:04 dos fotos de TradingView, una de las 09:03 y otra de las
09:04 más de cerca, con este mensaje: «OTRA VEZ CON ESA BAADA BIEN DIURA». Era
la bajada después del IPC de las 08:30, como la de la Fed del día anterior.
Grabar esa foto en el banco era lo que había quedado en «LO QUE SIGUE» de la
nota del 09-12 (`2026-12-09_1603_oro-el-renglon-de-noticias-y-la-frase-ahora.md`).

Lo que pasó, según las velas de Dukascopy:

- La vela de las 08:30 subió de 3.802,03 a 3.831,38 y cerró en 3.797,61. A las
  08:33 el oro tocó 3.767,08: 64,30 por debajo del pico, en 3 minutos.
- De las 08:30 a las 09:02, cada vela se movió en promedio 8,85 USD. En la media
  hora anterior se movía 3,53.
- **Oro PRO no entró.** A las 08:31 hubo señal de venta: el Supertrend se volteó
  con cierre en 3.772,96. La frenó el filtro de la temporalidad mayor, porque la
  última vela de 15 minutos cerrada era de antes del dato y estaba por encima de
  su EMA de 50 (3.790,83 contra 3.780,18). Esa venta habría salido en el stop
  (3.784,01) a las 08:35, con −1 R: unos 77 USD con 0,07 lote.
- **La Ruptura no se tocó.** Al pico le faltaron 22,75 para llegar a la orden,
  que estaba en 3.854,13.
- El Probador no cambió (saldo 7.957,87).

Lo que se hizo:

- **La foto de las 09:03 quedó como caso 10 del banco**, en
  `tests/golden/oro_capturas_tradingview.json`.
  - El banco dio lo mismo que la foto sin tocar el script y con las tolerancias
    de siempre. Lo más lejos fue el «Cierre ayer», a 0,46.
  - La foto de las 09:04 también cuadra. Quedó anotada dentro del caso 10 y no
    como caso propio, porque en ella se ve solo una parte del tablero.
- Se bajaron de Dukascopy 1.075 velas, del 09-12 a las 19:11 al 10-12 a las
  14:05 (hora UTC). El banco revisa ahora 43.000 minutos, del 27-10 al 10-12, y
  en ninguno se ve nada mal.
- **Dos pruebas nuevas:**
  - el minuto de la foto con el renglón de la noticia y la frase («Última
    noticia · IPC (inflación) salió 08:30 · hace 33 min»);
  - la foto alterada con la Ruptura comprada en el pico, que debe fallar, y
    falla.
- **Guía, sección 19:** se agregó la foto del IPC y su renglón en la tabla de
  las fotos, y se actualizó la cuenta de minutos con la frase en dos renglones
  (4.758 de 43.000).
- No hubo que arreglar el script. El final sigue siendo el del PR #1476.

Lo que no cuadra: la foto es del script viejo, con el tablero de 13 renglones,
sin la frase ni el renglón de la noticia. Yesid todavía no ha pegado en
TradingView el script del 09-12, y se le dieron los pasos para hacerlo.

#### PENDIENTE

- Que Yesid pegue en TradingView el script fusionado el 10-12 (PR #1476).
- Siguen pendientes de antes:
  - el nombre o el enlace del bot que él conoce;
  - los CSV de OroBot en demo (`MQL5\Files\OroBot`);
  - recargar las fechas de las noticias antes del 10-12-2027.
- Decisión de Yesid: si se mide en 17 años qué pasa si no se entra alrededor de
  las noticias. Se le volvió a ofrecer y no se ha hecho.

#### LO QUE SIGUE

- Cuando llegue la primera foto con el script nuevo, comparar también la frase y
  el renglón de la noticia. Hoy los casos de foto no los comparan, porque todas
  las fotos son del script viejo.

#### CHANGELOG

- `tests/golden/oro_m1_dukascopy_bid.txt.gz`: 1.075 velas nuevas, 46.161 en
  total.
- `tests/golden/oro_capturas_tradingview.json`: el caso 10 (las 09:03 del
  10-12).
- `tests/test_mercados/test_oro_banco_script.py`:
  - el minuto real «10-12 09:03» en `test_la_noticia_y_la_frase_en_minutos_reales`;
  - la foto alterada «10-12 09:03 con la Ruptura comprada en el pico del IPC».
- `docs/GUIA_BOT_ORO.md`: la sección 19.
- Pruebas:
  - las del oro: pasan 490;
  - el gate completo (`bash scripts/verificar.sh`): pasaron 39.473 y fallaron 4, así que dijo ROJO;
  - las 4 que fallaron son del navegador (`tests/test_frontend/test_la_pagina_se_recarga_sola.py`). Fallaron
    con «Target crashed» y «Page crashed» porque el contenedor se quedó sin memoria;
  - esa hoja de pruebas, corrida sola, pasa 75 de 75;
  - lo demás del gate está bien: el formato, los errores, el juego dorado y la cobertura de
    `glosa_service.py` (88,08 %, con piso de 87,70 %).
