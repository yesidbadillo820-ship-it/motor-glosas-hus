### Oro: las capturas de las 13:55 y 14:07 del 09-12 (casos 8 y 9 del banco) (09-12)

**Lo que llegó.** Dos capturas de TradingView del miércoles 09-12-2026: TICKMILL:XAUUSD en 1 minuto, la
estrategia «Oro PRO» con el Probador en 7.000 USD.

- La de las 13:55 de Nueva York, sin texto.
- La de las 14:07, con la pregunta «¿a qué cree que se debió esa bajada tan dura?».

Por G-72, una foto no trae un script ni un PR propio: se volvieron los casos 8 y 9 del banco.

**La bajada de las 14:00 (la respuesta a la pregunta).**

- A las 14:00 de Nueva York la Reserva Federal publicaba su decisión sobre las tasas de interés, con sus
  proyecciones (reunión del 8 y el 9 de diciembre). Fuentes: el artículo de CNBC del 09-12 sobre el oro
  y la Fed, y el calendario de fedratecalc.com, citados en el chat.
- En las velas de Dukascopy, el oro cerró en 3.785,41 a las 13:59. En la vela de las 14:00 bajó hasta
  3.749,88: 35,42 USD en un minuto, cuando en la media hora anterior se movía 1,56 USD por minuto. A las
  14:07 tocó 3.728,19: 57,11 USD en 7 minutos.
- Según CNBC, el mercado le daba un 95 % a una subida de un cuarto de punto y un 5 % a una de medio
  punto.
- **Lo que decidió la Fed**, según el en vivo de CNBC y el de Yahoo Finance, hacia las 14:16:
  - subió las tasas un cuarto de punto, a 4 %–4,25 %, la segunda subida del año, como se esperaba;
  - proyecta dos subidas más en 2027 (la tasa llegaría a 4,6 %);
  - subió la inflación que espera para 2027 (de 2,5 % a 2,7 %), la tasa de largo plazo (de 3,2 % a
    3,4 %) y el crecimiento de 2026 (de 2,3 % a 2,9 %);
  - el comunicado dice que la inflación sigue «elevada» y que la economía crece a «buen ritmo».
- **Por qué bajó tanto no está comprobado.** La lectura de Claude: la subida no fue la sorpresa; muy
  probablemente pesó el mensaje de tasas altas por más tiempo, y pudo influir la rueda de prensa de las
  14:30.
- **Después.** El oro siguió bajando hasta 3.717,73 a las 14:17. En la rueda de prensa se devolvió: a las
  14:37 estaba en 3.755,10, casi donde cerró la vela de las 14:00.
- **La segunda pregunta de Yesid:** cuánto habría ganado con 30 operaciones de 0,43 lote (12,9 lotes),
  vendiendo al cierre de las velas rojas. Con las velas del banco, cerrando a las 14:07: +34.353,99 USD
  si las 30 entraban al cierre de la vela de las 14:00, y +18.506,98 si se repartían 5 en cada una de
  las 6 velas rojas (sin contar el diferencial ni los deslizamientos de la noticia, y con 103,20 de
  comisión). Pero a las 14:02 el oro rebotó a 3.766,73: con las 30 de las 14:00 eran −14.833,71 USD,
  casi el doble del saldo (7.957,87), y la cuenta no lo aguantaba. Y a las 14:37 las 30 de las 14:00
  quedaban en cero, y las repartidas, en −15.678. Con su regla del 1 % y el stop del tablero (10,88), el
  lote era 0,07.
- **Las cuentas, verificadas con TradingCalc** (Yesid lo pidió con `/tradingcalc análisis`). Es una
  calculadora de trading que da siempre el mismo resultado; su autoprueba pasó 60 de 60. Sus
  herramientas de divisas no aceptan el oro, así que se usó la lineal (onzas por diferencia de precio),
  con comisiones en cero, y la del Probador se probó aparte (103,20). Solo se le mandaron números.
  - Confirmó al centavo +34.353,99, −14.833,71, +18.506,98 (precio promedio 3.742,95) y +1.145,13 de
    una sola de 0,43. La única corrección: las repartidas, a las 14:37, daban −15.678 y no −15.677.
  - **Las 30 juntas no se podían abrir** con el saldo del Probador (7.957,87): piden 9.688,50 USD de
    margen con apalancamiento 1:500, y 48.442,48 con 1:100. Con 1:500 el nivel de margen queda en 82 % y
    el margen libre en −1.730,63. Además, la cuenta llega a cero si el oro sube a 3.761,40, y a las
    14:02 tocó 3.766,73. No se sabe con qué apalancamiento está la cuenta de Yesid.
  - **Las repartidas** no caben con 1:100: las 5 primeras ya piden 8.073,75. Con 1:500 sí caben (las 5
    primeras piden 1.614,75, y a las 14:07, con todo abierto, el nivel de margen era 274 %), pero había
    que aguantar las 5 primeras en −2.472,28 a las 14:02. Si no se cerraban a las 14:07, la cuenta
    llegaba a cero en 3.749,12, y el oro lo pasó a las 14:34 (3.751,52).
  - Con la regla del 1 % del script y su stop al cierre de la vela de las 14:00 (6,06 USD), el lote era
    0,13 (13,14 onzas, que bajan a 13). Ese stop (3.761,29) se tocaba a las 14:02: −78,72. Y el script
    no vendía: la venta estaba frenada por la temporalidad mayor y el horario.
  - En una descarga nueva de Dukascopy (19:49 UTC), a las 14:39 el oro subió hasta 3.784,32, casi lo
    que valía al abrir la vela de las 14:00 (3.785,30). Esas velas no se agregaron al banco: entran con
    la próxima foto.
- En las velas del banco, desde el 25-10, solo un minuto se movió más: el del viernes 04-12 a las 08:30
  (55,59 USD). Los minutos más bruscos caen casi todos a las 08:30, la hora en que EE. UU. publica sus
  datos.
- Oro PRO estaba fuera de su horario (de 8 a 12) y el Probador no cambió. El script no mira el
  calendario de noticias.

**Lo que se hizo.**

- Se bajaron las velas de Dukascopy que faltaban: 330, del 09-12 a las 13:41 a las 19:10 UTC (de las
  08:41 a las 14:10 de Nueva York). El archivo del banco quedó con 45.086, y las 44.756 de antes quedaron
  idénticas. Las últimas 11 se compararon con una descarga nueva, hecha 5 minutos después, y son
  iguales: no quedó ninguna vela a medias.
- **El caso 8 (13:55).** Cuadra con el banco al cierre de la vela de las 13:54, sin tocar el script ni
  `mapa.py`.
  - Es la primera foto con la Ruptura cerrada con pérdida, en el stop del principio: «salió en el stop
    3.780,08 a las 13:05 (−1,00 R)». El banco dice lo mismo y a la misma hora: compró a las 10:08 en
    3.801,21 y salió en su stop, 3.779,65.
  - Lo más lejos: el TP3, a 0,47 USD, lo más grande hasta hoy (la tolerancia es 0,60).
  - El lote quedó a 0,02 de su tolerancia de 0,025. El 1 % del saldo son 79,58 USD: con el stop de la
    foto (2,08) caben 38,26 onzas, y con el del banco (2,1526), 36,97, que bajan a 36.
- **Entre las 08:36 y las 13:55, el Probador** sumó 12 cerradas, 5 ganadoras y 82,75 USD (192,10
  ganados y 109,35 perdidos). La réplica compra a las 09:01 (stop), 09:48 (TP3), 10:55 (el TP1 y dos
  partes en la entrada) y 11:36 (stop). La foto muestra la última a las 11:46, con 0,34 lote: el TP1 y
  dos partes en la entrada.
  - A las 11:36, con las velas del banco, el cierre pasó la línea del Supertrend por 0,01 USD. Con un
    cierre 0,03 más bajo, la compra sale a las 11:46, como en la foto.
  - Con esa compra dan 12 partes y 5 ganadoras, y lo ganado cuadra (195,66 contra 192,10). Lo perdido no
    cuadra: 81,12 contra 109,35.
  - Esos 28 USD no se ven en la foto (las operaciones de antes de las 11:15 quedan fuera de la
    pantalla) y no están comprobados.
- **El caso 9 (14:07).** Cuadra con el banco al cierre de la vela de las 14:06, sin tocar el script,
  salvo dos números que dependen de los últimos minutos:
  - la distancia a la compra posible, 45,93 en la foto y 46,55 en el banco: el cierre de las 14:06 fue
    3.734,94 en Tickmill (la apertura de la vela de las 14:07 en la foto) y 3.734,24 en Dukascopy, 0,70
    de diferencia (a las 13:54 era de 0,03);
  - el stop, 10,88 y 11,13: va a 1,5 veces el promedio del rango de las últimas 14 velas, todas de la
    noticia.
- Por eso el caso 9 lleva sus propias tolerancias: 0,7 en la distancia y 0,3 en el stop. Se comprobó que
  sin cualquiera de las dos falla en ese renglón. Lo demás cuadra con las tolerancias de siempre; lo más
  lejos, el SL, a 0,33. Desde hoy, un caso puede traer tolerancias propias solo si la foto es de un
  minuto de noticia, con el porqué en `se_leia`. La prueba no deja poner una tolerancia que no exista.
  Esto lo propuso Claude; no es una decisión de Yesid.
- El caso 9 es la primera foto con la compra posible en la EMA de 200 (las de antes eran ventas). Es
  también la primera con la Ruptura salida en una hora anterior con pérdida: «salió en el stop a
  3.780,08 (−1,00 R)».
  - El stop quedó 5 veces más largo que a las 13:55 (10,88 contra 2,08), y el lote bajó de 0,38 a 0,07,
    para arriesgar el mismo 1 %.
  - El renglón «Esta media hora» dijo 1,06 aunque el oro se movía como pocas veces. Ese renglón no mide
    el día: dice cuánto se mueve normalmente esa media hora, según 17 años.
- Dos pruebas en contra nuevas, y las dos fallan, como deben:
  - la foto de las 13:55 con la salida de la Ruptura a las 13:06;
  - la de las 14:07 con el renglón de la Ruptura de las 13:55, el que todavía decía la hora.
- No hay script nuevo para pegar: el que está en TradingView es el que pasa todas las pruebas.
- La guía del bot (sección 19) quedó al día: los minutos que se revisan, las 9 fotos, las tolerancias,
  las pruebas en contra, y «La foto de las 13:55 del 09-12» y «La foto de las 14:07 del 09-12, después
  de la Fed».

#### PENDIENTE

- **¿10 compras de la Ruptura o 9?** Sigue igual que el 07-12. La guía (sección 19) dice 10 compras en 5
  semanas, contadas el 04-12 con otros archivos de Dukascopy. Con las velas del banco, el mapa ve 9:
  falta la del domingo 08-11 a las 20:02, y no se ha averiguado por qué.
- **Los 28 USD de pérdida del Probador** entre las 08:36 y las 13:55 que la réplica no explica. Se
  resuelven con la pestaña «Lista de operaciones» del Probador del 09-12, si Yesid la manda.

#### LO QUE SIGUE

- La próxima captura se vuelve el caso 10, de la misma forma. Si cuadra, no hay script nuevo. Si no
  cuadra, se arreglan juntos `mapa.py` y el script, y se entrega uno solo cuando todo pasa (G-72).
- Ojo con el lote cuando el stop es corto. Con un stop de unos 2 USD, la tolerancia del stop (0,15)
  deja mover el lote hasta 3 centésimas, más que su tolerancia (0,025). Si una foto así falla solo en el
  lote, es por eso y no por el script.
- El jueves 10-12 sale la inflación de noviembre de EE. UU. (CPI), normalmente a las 08:30, dentro del
  horario de Oro PRO. El script no tiene filtro de noticias. Si Yesid lo pide, se puede medir en el
  banco cómo le fue a Oro PRO en los minutos de noticias. La decisión es suya.
- Si Yesid quiere que «Esta media hora» diga también lo que se mueve hoy, es un cambio del script, y la
  decisión es suya.
- Sigue en pie lo del 04-12: decidir si el mapa debe usar horas en punto, como el robot. Es un cambio
  grande del script.

#### CHANGELOG

- `tests/golden/oro_m1_dukascopy_bid.txt.gz`: 45.086 velas (antes 44.756), hasta el 09-12 a las 19:10
  UTC (14:10 de Nueva York).
- `tests/golden/oro_capturas_tradingview.json`:
  - el caso 8 (`"foto": "13:55"`, `"ultima_vela": "2026-12-09T13:54"`, saldo 7.957,87, la Ruptura en
    `"salió"` a las 13:05 con −1,00 R, la venta con `"frenada": true` y `sin` con las 4 etiquetas de la
    Ruptura);
  - el caso 9 (`"foto": "14:07"`, `"ultima_vela": "2026-12-09T14:06"`, saldo 7.957,87, la compra en la
    EMA, la Ruptura en `"salió hace poco"`, y `"tolerancias": {"distancia": 0.7, "stop": 0.3}`);
  - `como_agregar` y `por_que_no_es_exacto`, con las tolerancias propias y las fotos de las 13:55 y las
    14:07.
- `tests/test_mercados/test_oro_banco_script.py`:
  - `_comparar_con_la_foto` toma las tolerancias propias del caso, solo de las que ya existen;
  - los casos alterados «09-12 13:55 con la salida de la Ruptura un minuto después» y «09-12 14:07 con la
    Ruptura como a las 13:55» (`_con_la_ruptura_como_a_las_13_55`);
  - el docstring de la prueba de los casos alterados.
- `docs/GUIA_BOT_ORO.md`, sección 19:
  - la tabla del banco: 41.900 minutos revisados, del 27-10 al 09-12, y 9 capturas;
  - las tolerancias y las pruebas en contra;
  - el paso 3 de «Cuando llega una foto nueva»;
  - «La foto de las 13:55 del 09-12» y «La foto de las 14:07 del 09-12, después de la Fed».
- Pruebas:
  - las 42 de `tests/test_mercados/test_oro_banco_script.py` pasan, con los 9 casos de las fotos, y los
    9 alterados fallan, como deben;
  - la verificación completa (`bash scripts/verificar.sh`) dio **VERDE**: formato y errores en orden,
    juego dorado 347 de 347, en la batería completa pasaron 38.638 pruebas y se saltaron 209 (19 min 25
    s), y la cobertura de `glosa_service.py` quedó en 88,00 % (piso 87,70 %).
