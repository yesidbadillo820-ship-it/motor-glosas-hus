### oro el 30-11: ronda de 8:40 y el MACD hasta las 12:00 (30-11)

**Lo que pidió Yesid.** El lunes escribió «minuto a minuto». A las 8:04 mandó una
captura de TradingView (Tickmill) y a las 8:32 pidió «estrategia para hoy hasta
las 12:00 pm».

**1. La noche.** El oro reabrió el domingo a las 6 p. m. en 3.657,31; el viernes
había cerrado en 3.653,94. Subió hasta 3.704,34 a las 8 p. m. y bajó toda la
madrugada, hasta un mínimo de 3.640,18 a las 7:10. A las 7:57 iba en 3.649,52
(Dukascopy).

**2. Tickmill y Dukascopy.** En la captura de las 8:04, Tickmill iba 0,20 USD por
encima de Dukascopy: el cierre de la vela de 8:03 fue 3.647,63 contra 3.647,43. Se
aplicó a la ronda, así que la partida, los niveles y la gráfica van en precios de
Tickmill. El congelado automático ya estaba programado con desfase 0: se detuvo a
las 8:05 y se volvió a lanzar con 0,20, antes de la partida.

**3. La ronda de 8:40 a 9:30.** Es la misma ventana del viernes, con la misma
forma de 2009-2019 y la misma regla de escala (las dos horas previas con los 20
días hábiles anteriores en esa ventana).

- **La escala de hoy, 13,98 USD.** En s20d pesa el lunes 23-11, cuando el oro subió
  un 2 % en esa misma ventana.
- **Antes de arrancar,** el oro cayó de 3.647,67 (8:20) a 3.625,50 (8:34): 22 USD
  en 14 minutos.
- **El pronóstico, congelado a las 8:40:05 desde 3.626,79:** a las 9:30, entre
  3.617,74 y 3.635,45 con 50 %, y 49,1 % a «más arriba».

Lo que pasó:

- **A las 9:30: 3.615,77,** 11,02 USD más abajo. Quedó fuera del rango del 50 %
  (1,97 USD por debajo), dentro del de 80 % y del de 95 %.
- **Lo más alto, 3.633,32 a las 8:52; lo más bajo, 3.608,63 a las 9:20.** La
  línea de Yesid en 3.619,20 se cruzó hacia abajo a las 9:03, y desde las 9:06
  los cierres quedaron por debajo.
- **Niveles:** tocó 3.630 (80 %), 3.620 (62 %) y 3.615 (41 %). No tocó 3.635
  (54 %, le faltaron 1,68 USD), 3.645 (22 %) ni 3.605 (16 %, le faltaron 3,63).
  Con ±5 USD tocó los dos lados (42 %).
- **Toques:** entre los niveles y ±5/10/15, el modelo esperaba unos 5,7 y hubo
  7 (+5, −5, −10, −15 y los tres niveles).

**4. La estrategia hasta las 12:00: el MACD 12/26/9 en velas de 5 minutos.**

- **La regla, fijada a las 8:34,** antes de medir su historia y de ver lo que
  pasara después de las 8:40:
  - las velas de 5 minutos van alineadas al reloj, y el MACD se calcula desde
    las 3:00 de hoy;
  - a las 8:40 entra del lado del MACD (compra si la línea va sobre la señal,
    vende si va debajo);
  - da la vuelta al cierre de cada vela de 5 minutos que cruza;
  - a las 12:00 cierra todo, y cada operación paga 0,08 USD por onza.
- **La historia (HistData), en dólares de hoy con la escala de 13,98 USD:**
  - en 2009-2019, 2.752 días, 4,2 operaciones por día, el 48,0 % de días
    ganadores y −0,15 ± 1,22 USD por onza por día;
  - desde 2020, 1.435 días, el 47,2 % de días ganadores y +0,16 ± 1,78;
  - antes del spread, +0,18 y +0,50;
  - uno de cada diez días pierde o gana unos 39 USD.
  - No tiene ventaja medida.
- **La señal, congelada a las 8:40:05:** venta desde 3.626,79 (MACD −5,63,
  señal −3,55).
- **A las 9:30 seguía vendido,** con +11,02 USD por onza (+10,94 con el spread).

**5. El script de TradingView «Oro PRO».** A las 9:53, con el Editor de Pine
abierto, Yesid pidió: «CREA UN SCRIP ULTRA MEGA COMPETENTE QUE ME AYUDE ANALIZAR
EL MERCADO DE ENTRADAS Y SALIDAS CON SUS TP Y SL VERSION PREMIUM COLOCA TODO TU
MAXIMO EXFUERMO PARA ENTREGARME ALGO REALMENTE VIP».

- **Lo que se hizo:** `mercados/oro/tradingview/oro_pro.pine` (Pine v6, en
  español) y su réplica en Python (`replica.py`), con 13 pruebas.
  - **Las señales:** un disparador (Supertrend, cruce de EMA, MACD o ruptura) y
    filtros (EMA 200, tendencia en 15 minutos, ADX, RSI y horario de 8:00 a
    12:00 de Nueva York).
  - **La salida:** stop por ATR o por el último mínimo o máximo, y tres objetivos
    (1R, 2R y 3R) con cierre parcial y stop movido.
  - **La cuenta:** el lote para el % de riesgo, con el aviso del lote mínimo.
  - **El tablero:** lleva la cuenta de todas las señales del gráfico con el
    spread.
  - **Alertas** con todos los niveles.
  - **No repinta.**
- **No se pudo compilar aquí:** TradingView compila en sus servidores. La sintaxis
  se revisó con pynescript y la lógica con la réplica.
- **Lo que dio en 17 años con los valores de fábrica** (HistData, R = lo
  arriesgado, ya con el spread):
  - en 1 minuto, −0,154 ± 0,040 R por operación en 2009-2019 y −0,080 ± 0,057
    desde 2020; perdió todos los años de 2009 a 2024;
  - en 5 minutos, −0,090 ± 0,080 R en 2009-2019 y +0,016 ± 0,112 desde 2020,
    o sea en tablas;
  - con 100 USD y el lote mínimo, cada operación arriesga unos 2,7 USD (1
    minuto) o 5,7 USD (5 minutos), y la peor caída desde 2020 (142 R y 31 R)
    pasa toda la cuenta.
  - El detalle está en la sección 14 de `docs/GUIA_BOT_ORO.md`.

**6. La versión «estrategia».** A las 10:31 Yesid preguntó si en TradingView se
pueden «hacer entradas falsas para probar estrategias». Se le explicaron tres
formas: Paper Trading, la Reproducción y el Probador de estrategias. Después
pidió «sí, arme la versión estrategia».

- **El archivo:** `oro_pro_estrategia.pine`, con la misma regla que el
  indicador.
- **Las órdenes:** las llena el simulador de TradingView.
- **El lote:** va en pasos del mínimo, y si no se puede partir en tres, todo
  sale en un solo objetivo (TP2 de fábrica).
- **El spread:** se cobra como comisión de 0,04 USD por onza en cada orden.
- **La cuenta de partida:** 100 USD de capital y margen del 1 %.
- **Las pruebas:** dos nuevas comprueban que la estrategia usa los mismos
  valores de fábrica que el indicador, que cobra el spread, que entra al cierre
  y que no repinta.
- **El tope del plan gratis:** al ponerla, TradingView avisó «Ha aplicado 2
  indicadores, el máximo disponible en su plan». El plan Basic permite 2 por
  gráfico, y Yesid tenía el «Oro PRO» puesto dos veces. Se le dijo que quitara
  el repetido, sin cambiar de plan. El tablero de la estrategia pasó a salir
  abajo a la derecha (se puede cambiar), para no tapar el del indicador.
- **Lo que mostró el Probador (10:40, «ya lo hice»):** la estrategia guardó sin
  errores y corrió con las velas de 1 minuto que TradingView tenía cargadas,
  del 22 al 30 de noviembre:
  - +111,33 USD (+1,59 %);
  - la peor caída fue de 134,85 USD (1,88 %);
  - el factor de ganancia fue de 1,82;
  - comprar y mantener el oro esos días habría dejado −94,75 USD.
- **Ojo con esa cifra:** el Probador usaba 7.000 USD de capital, no los 100
  del script. Se le dijo cómo ponerlo en 100: el botón «7K USD», o
  Propiedades → Capital inicial. Con 100 USD cada operación es de 0,01 lote y
  sale entera en el TP2 o en el stop, así que el resultado cambia. Una semana
  no dice nada frente a los 17 años de la sección 5.
- En la captura no se veía el tablero pequeño de la estrategia.

**7. El MACD a las 12:00: +23,17 USD por onza con el spread** (+23,41 antes
del spread, 3 operaciones). Con 0,01 lote, que es 1 onza, son 23,17 USD.

| # | Lado | Entró | Salió | Resultado | Lo más que llegó a ganar |
|---|---|---|---|---|---|
| 1 | Venta | 8:40 · 3.626,79 | 9:45 · 3.619,71 | +7,08 | +18,16 a las 9:20 |
| 2 | Compra | 9:45 · 3.619,71 | 11:25 · 3.633,36 | +13,64 | +41,52 a las 10:01 |
| 3 | Venta | 11:25 · 3.633,36 | 12:00 · 3.630,67 | +2,69 | +8,34 a las 11:47 |

- **La vuelta de las 11:25:** la vela de 11:20 bajó de 3.642,16 a 3.633,30, y
  el MACD (1,09) pasó por debajo de la señal (1,34).
- **Acertó el lado las tres veces, pero cada operación devolvió buena parte
  de lo que llegó a ganar.** La compra, por ejemplo, llegó a +41,52 y salió en
  +13,64. El MACD confirma tarde, al entrar y al salir.
- **Frente a la historia:** +23,17 es mejor que el 78,4 % de los 1.435 días
  desde 2020 (y que el 79,7 % de los de 2009-2019): uno de cada cinco días sale
  igual o mejor. Fue un buen día, pero la regla sigue sin ventaja medida
  (sección 4).
- **Las velas:** son las 540 de 1 minuto de Dukascopy, de 3:00 a 11:59, sin
  huecos después de las 8:40, más el desfase de 0,20 de Tickmill.

**8. La cuenta de práctica y el «OroPRO v2» (4:43 p. m.).** Yesid escribió «ya
coloque trading paper», con una captura, y después mandó el archivo
`oro_pro_estrategia.pine`.

- **La cuenta de práctica (Paper Trading):** 100.000 USD. En la captura, una
  unidad (1 onza = 0,01 lote) pedía 72,55 USD de margen (50x), y el spread era
  de 0,10.
- **El archivo que mandó es la primera versión de la estrategia de este
  chat**, la del tablero arriba a la derecha. La de ahora solo le agrega dónde
  poner el tablero.
- **En el gráfico no tenía esa, sino «OroPRO v2»**, un script que no salió de
  este chat.
  - Su tablero tiene otras filas: esperanza, R medio, rachas, operaciones de
    hoy, lote abierto y 6 filtros.
  - Marcaba 0 operaciones y un saldo de 7.000.
  - Para saber por qué no opera hace falta su código.
- **La captura de las 10:41 sí era la estrategia de este chat** («Oro PRO E»),
  y ya decía «7K USD»: TradingView le puso 7.000 de capital aunque el código
  dice 100.
- **El defecto de los números:** la estrategia escribía los números con el
  formato «#.00» de Pine. Así el cero salía «.00», el saldo «7000.00» y el lote
  «.01». Ahora usa la misma función del indicador (0,00; 7.000,00; 0,01), y una
  prueba nueva lo vigila en los dos scripts.
- **La guía** tiene un apartado nuevo en la sección 14, «La cuenta de práctica
  (Paper Trading)». Explica que el script no la opera solo, cómo copiar una
  señal con su SL y su TP2, el saldo de 100 y el reloj del gráfico (iba en
  UTC+1).

**9. El 01-12 a las 8:06: la estrategia corregida ya corre en TradingView.**
Yesid mandó una captura, sin texto.

- **El tablero** sale abajo a la derecha y con los números a la colombiana:
  - 14 operaciones cerradas;
  - 42,9 % ganadoras;
  - factor de ganancia de 1,82;
  - +111,33 USD;
  - peor caída de 134,85;
  - saldo de 7.111,33.

  Es la prueba real de la corrección del 30-11: TradingView guardó y corrió
  `numero()` también en la estrategia.
- **El Probador, del 22-11 al 1-12,** da lo mismo que el 30-11 a las 10:41: no
  hubo operaciones nuevas.
  - Las 14 se reparten en 6 ganadoras y 8 perdedoras.
  - La expectativa es de 7,95 USD por operación.
  - La pérdida media es de −0,11 % del precio y el beneficio medio de +0,15 %.
  - «PyG atípicas» marca 77,00 USD.
  - «Mayor beneficio» y «Mayor pérdida» tienen candado, por el plan.
- **Sacado del factor:** la ganancia bruta da unos 247,76 USD y la pérdida bruta
  136,43. La ganadora promedio deja unos 41 USD y la perdedora promedio quita
  unos 17, o sea 2,4 veces.
- **Sigue igual:**
  - el Probador con 7.000 USD de capital;
  - la cuenta de práctica con 100.000;
  - el reloj del gráfico en UTC+1.
- **Ojo con el número de operaciones:** con 7.000 USD el lote alcanza para
  cerrar por partes. Así, las 14 operaciones pueden ser menos señales. Se le
  pidió la Lista de operaciones para contarlas.

**10. ¿Por qué casi no entra? (01-12, 8:40).** Yesid escribió: «deja la cuenta
con esos 7.000 mejor dime porque nunca hace entradas la idea es que vaya
haciendo entradas minuto a minuto».

- **El capital** se queda en 7.000 USD (G-65).
- **La regla revisa cada minuto, pero solo entra si en el mismo minuto se juntan
  seis cosas:**
  - el Supertrend da la vuelta;
  - el precio está del lado de la EMA 200;
  - la tendencia de 15 minutos va a favor;
  - el ADX está en 20 o más;
  - el RSI no está en un extremo;
  - es entre las 8:00 y las 12:00.
- **Esta semana**, con las velas de Dukascopy (`calc/diagnostico_entradas.py`):
  - del 23-11 al 30-11 el Supertrend dio la vuelta 33 veces en el horario, y
    solo 6 pasaron los filtros;
  - los frenos fueron la tendencia de 15 minutos en contra (19 veces), el ADX
    bajo 20 (19) y el precio del otro lado de la EMA 200 (14); una vuelta puede
    tener varios;
  - el 30-11 hubo 4 vueltas y ninguna entrada.
- **Las 6 entradas de la réplica, cerradas por partes, explican las 14
  operaciones del Probador.**
  - Salen 8 perdedoras, como en el Probador.
  - Las ganadoras no cuadran del todo (9 contra 6): las velas de Tickmill no son
    idénticas, y el simulador de TradingView decide distinto algunas velas.
- **Hoy:**
  - a las 8:00 el cierre de Dukascopy quedó 0,10 por debajo de la línea del
    Supertrend (3.668,04 contra 3.668,14). En el gráfico de Tickmill sí dio la
    vuelta hacia arriba (se ve en la captura de las 8:06), con el ADX en 15,2;
  - después el oro cayó de 3.668 a 3.645,71 a las 8:39, pero la tendencia de
    15 minutos seguía al alza, y el ADX no llegó a 20 hasta las 8:24, cuando el
    Supertrend ya iba hacia abajo.
- **En 17 años**, desde 2020, en 1 minuto y con el spread
  (`calc/variantes_entradas.py`, HistData; R es lo arriesgado):

| Versión | Entradas por día | Días sin entradas | Por operación | Antes del spread | Total |
|---|---|---|---|---|---|
| De fábrica | 0,95 | 35,9 % | −0,080 ± 0,057 R | −0,022 R | −118 R |
| Sin ADX | 2,45 | 5,5 % | −0,063 ± 0,036 R | −0,003 R | −241 R |
| Sin tendencia de 15 minutos | 1,41 | 23,1 % | −0,098 ± 0,047 R | −0,039 R | −215 R |
| Sin EMA 200 | 1,08 | 31,2 % | −0,063 ± 0,054 R | −0,005 R | −106 R |
| Sin ningún filtro | 6,74 | 0,2 % | −0,078 ± 0,021 R | −0,018 R | −812 R |
| Supertrend 2,0 con los filtros | 2,08 | 11,0 % | −0,073 ± 0,039 R | −0,017 R | −235 R |
| Supertrend 1,5 sin filtros | 17,51 | 0 % | −0,069 ± 0,013 R | −0,011 R | −1.878 R |
| Cruce de EMA 9/21 sin filtros | 10,96 | 0,1 % | −0,076 ± 0,016 R | −0,016 R | −1.289 R |
| Sin filtros y todo el día | unas 41 | — | −0,142 ± 0,009 R | −0,026 R | −9.089 R |

- **Ninguna versión gana después del spread.** Antes del spread todas quedan
  en cero o un poco abajo: las señales de 1 minuto no adivinan. Más entradas
  solo multiplican el costo: con 7.000 USD y el 1 %, la de fábrica pierde en
  promedio unos 5 USD por día y la que no tiene filtros, unos 37.

**11. Sin el ADX (01-12, 8:50).** Yesid pidió: «quítele el ADX para que entre
más». Mientras se hacía, agregó: «ACA SON PRUEBAS DEJEMOS QUE EL SCRIPT LO HAGA
EN EL TRADINGVIEW».

- **El cambio:** el ADX viene apagado de fábrica en `oro_pro.pine`,
  `oro_pro_estrategia.pine` y la réplica. El ajuste explica por qué.
- **Para tenerlo de inmediato:** se le dijo cómo desmarcarlo en la rueda, sin
  volver a pegar nada, y se le mandó la estrategia nueva.
- **Lo que se le dijo antes de que pidiera el cambio:** sin el ADX entra unas
  2,5 veces más y casi todos los días. Por operación pierde lo mismo
  (−0,063 ± 0,036 R desde 2020), así que en total pierde más: unos 11 USD por
  día con 7.000, contra unos 5.
- **Queda en el registro como G-65**, junto con el capital de 7.000.

- **El caso real (9:05).** La captura de Yesid muestra que, con el ADX
  apagado, la estrategia entró a las 8:00 («Compra 0,19 lote»).
  - Es la vuelta del Supertrend que antes frenaba el ADX.
  - Salió en el stop a los 2 o 3 minutos, con sus tres partes (6, 6 y 7 onzas):
    unos −70 USD.
  - A las 8:15 el Supertrend volvió a bajar, y no vendió: el precio seguía
    centavos encima de la EMA 200 y la tendencia de 15 minutos al alza.
  - El Probador de la semana pasó de 14 operaciones (+111 USD) a 39: 8
    ganadoras, 31 perdedoras y una expectativa de −6,59 USD, o sea unos −257
    USD.
- **La verificación** (PR #1338, que Yesid fusionó antes de que terminara):
  - sobre la rama salió ROJA por
    `test_la_plata_recuperada_con_las_fechas_al_reves_las_voltea_y_lo_dice`.
    Esa prueba fallaba el día 1 de cada mes, porque «hoy» y «el 1» son la misma
    fecha, y ya la había arreglado el PR #1337;
  - en GitHub, el grupo 4 falló por lo mismo;
  - sobre el código fusionado (37983457) salió VERDE: 34.949 pruebas y las 297
    del juego dorado.

**12. El resto del día (01-12).**

- **10:12. La venta de las 10:00 salió completa:** TP1 de 4 onzas, TP2 de 4 y
  TP3 de 3, entre las 10:03 y las 10:08.
  - Ganó unos +117,67 USD, y el tablero pasó a −139,33, con 42 operaciones y
    un saldo de 6.860,67.
  - La operación de práctica de Yesid (1 unidad, de 3.628,44 a las 9:39 a
    3.641,42 a las 10:01) ganó +12,98 USD.
- **Lo que no cuadra:** con las velas de Dukascopy, a las 10:00 la tendencia de
  15 minutos iba al alza (la vela de 9:45 a 10:00 cerró en 3.651,84, sobre su
  EMA 50 de 3.646,07). Con ese filtro encendido, esa venta no debía salir. Se
  le pidió a Yesid la captura de la pestaña «Entradas» para saber si lo apagó.
- **10:14. Yesid pasó el gráfico a 15 minutos.**
  - El Probador cubrió del 31-08 al 1-12: 39 operaciones, 28,2 % ganadoras.
  - En 17 años sin el ADX, desde 2020 (`calc/medir_15m.py`):

    | Velas | Entradas por día | Por operación |
    |---|---|---|
    | 15 minutos | 0,26 | −0,030 ± 0,099 R |
    | 5 minutos | 0,51 | −0,080 ± 0,074 R |
    | 1 minuto | 2,45 | −0,063 ± 0,036 R |

  - En 15 minutos, «15» ya no es una temporalidad mayor. Con 1 hora da casi
    lo mismo: −0,059 ± 0,104 R.
- **14:19. «minuto a minuto»:**
  - el oro iba en 3.609,64;
  - desde las 8:00, lo más alto fue 3.669,48 (8:02) y lo más bajo 3.595,93
    (13:00);
  - el horario de la regla ya había cerrado.
- **El horario, medido sin el ADX desde 2020:**

  | Horario | Entradas por día | Por operación | Total |
  |---|---|---|---|
  | 8:00 a 12:00 | 2,45 | −0,063 ± 0,036 R | −241 R |
  | 8:00 a 17:00 | 5,48 | −0,127 ± 0,025 R | −1.080 R |
  | Todo el día | 14,79 | −0,142 ± 0,015 R | −3.272 R |

#### PENDIENTE

- La captura de la pestaña «Entradas» de «Oro PRO E», para aclarar la venta de
  las 10:00.
- Si Yesid quiere volver a encender el ADX, es la casilla de «2 · Filtros». En
  el código, `usarAdx` y `usar_adx` vuelven a `true`, y la prueba de los
  valores de fábrica se ajusta.
- Si Yesid quiere que se revise el «OroPRO v2», que mande su código: marcaba 0
  operaciones.

#### LO QUE SIGUE

- Sigue en pie lo anotado en la nota del 27-11 (la vela del día en los feriados,
  el salto del contrato de GC=F, los escenarios como comando del bot, medir las
  Acciones de Gracias y P-272, que antes se llamaba P-260).

#### CHANGELOG

- Nuevo `mercados/oro/tradingview/`:
  - `oro_pro.pine`: el script de TradingView;
  - `replica.py`: indicadores como los de TradingView (ATR, Supertrend, EMA,
    MACD, RSI, ADX, temporalidad mayor sin repintar), las señales, la
    simulación vela por vela y el resumen;
  - `__init__.py`.
- Nuevas pruebas en `tests/test_mercados/test_oro_tradingview.py` (13):
  - los objetivos;
  - el stop primero;
  - el stop movido desde la vela siguiente;
  - el spread;
  - el fin del horario;
  - la señal contraria;
  - la venta en espejo;
  - el Supertrend;
  - la temporalidad mayor;
  - un paseo al azar no gana;
  - el Pine no repinta;
  - los valores de fábrica iguales en el Pine y en la réplica.
- La guía `docs/GUIA_BOT_ORO.md` tiene una sección nueva, la 14.
- A las 10:16 Yesid mostró el script ya puesto en su gráfico: TradingView lo
  guardó sin errores y el tablero contaba 5 operaciones. Después de eso, los
  ajustes se quitaron de la línea de estado (`display = display.none`), porque
  la lista larga se montaba encima del tablero.
- En el registro, la P-260 del membrete del oro pasó a P-272: el mismo 26-11
  otro chat tomó P-260 para la mesa de conciliación, y la verificación salió
  ROJA al juntar las ramas (`test_ningun_numero_nuevo_se_repite`).
- Los programas de la ronda quedaron en la carpeta temporal del chat
  (`hoy30/calc`): `macd.py`, `senal_macd_0840.py`, `estrategia_macd.py`,
  `resultado_macd.py`, `esperar_y_bajar.py`, `medir_oro_pro.py` y
  `medir_oro_pro2.py`.
- El resultado de las 12:00 salió de `resultado_macd.py` sobre
  `freeserv/velas_1200.txt` (`macd_1200.json`). El lugar de hoy entre los días
  de la historia salió de `estrategia_macd_dias.py`: es la misma cuenta de
  `estrategia_macd.py`, pero guarda el resultado de cada día.
- `oro_pro_estrategia.pine` usa `numero()`, la función del indicador, para
  los números del tablero y el lote del comentario de cada entrada.
- Nueva prueba:
  `test_los_numeros_salen_a_la_colombiana_y_el_cero_no_sale_como_punto_cero_cero`,
  que va en las 16 del archivo.
- La guía tiene el apartado «La cuenta de práctica (Paper Trading)» y una nota
  sobre el capital del Probador.
- 01-12, en `mercados/oro/tradingview/`:
  - `oro_pro.pine` y `oro_pro_estrategia.pine`: `usarAdx` viene en `false`, con
    un tooltip que dice por qué;
  - `replica.py`: `usar_adx = False`;
  - la prueba de los valores de fábrica ahora revisa que el ADX venga apagado
    en el script y en la réplica.
- 01-12: la guía (sección 14) tiene una tabla con y sin el ADX.
- 01-12, en `docs/DECISIONES_DEL_AUDITOR.md`: G-65.
- 01-12: los programas del diagnóstico quedaron en la carpeta temporal del chat
  (`hoy30/calc`): `diagnostico_entradas.py` y `variantes_entradas.py`.
