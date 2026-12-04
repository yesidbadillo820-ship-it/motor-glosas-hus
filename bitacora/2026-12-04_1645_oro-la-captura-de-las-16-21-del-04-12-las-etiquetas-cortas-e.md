### oro: la captura de las 16:21 del 04-12, las etiquetas cortas, el cono al cierre y las horas de TradingView (04-12)

**Lo que mandó Yesid.** Una captura de TradingView del viernes 04-12 a las 16:21 de Nueva York (gráfico
de 1 minuto, Tickmill), sin texto. Se tomó como las anteriores: comprobar el tablero y el mapa contra
Dukascopy y la réplica, contar qué pasó desde las 15:22 y arreglar lo que se viera mal. El PR #1427 (las
capturas de las 14:30 y las 15:22) ya estaba fusionado, así que este trabajo va en un PR nuevo.

**El tablero cuadra** con el cierre de la vela de las 16:20 (el tablero se calcula al cierre de cada vela).

| Dato | TradingView | Dukascopy y la réplica |
|---|---|---|
| Supertrend | a la baja | a la baja desde las 15:31 |
| Próxima señal | compra si cierra arriba de 3.786,85, a 1,81 | 3.786,95, a 2,00 |
| Stop de la próxima señal | 2,18 | 2,28 (1,5 × ATR de 1,52) |
| Lote | 0,35 | 35 onzas con el saldo y el stop de TradingView (7.632,82 × 1 % ÷ 2,18) |
| Esta media hora | 0,61 | 0,612 |
| Próxima hora, 68 % y 95 % | ±7,70 y ±15,41 | ±7,69 y ±15,39 |
| Ayer | máx 3.777,98 · mín 3.637,81 | igual |
| La noche | 3.630,92 a 3.754,24 | igual |

- El Probador sigue igual: 36 cerradas, 61,1 % ganadoras, saldo 7.632,82.
- La captura no deja ver si ya está pegado el script de las 15:22: a esta hora todas las versiones dibujan
  lo mismo.

**Lo que pasó desde las 15:22** (bid de Dukascopy más 0,03, la diferencia de TradingView en máximos y
cierres):

- máximo 3.789,71 a las 15:58; mínimo 3.778,49 a las 15:32;
- el Supertrend dio la vuelta a la baja a las 15:31, con la cruz gris: la estrategia no entra fuera de su
  horario (8:00 a 12:00);
- la Ruptura no tiene orden: la VWAP de 11 horas va subiendo (3.695, 3.708, 3.721 y 3.734 en las horas de
  las 13, 14, 15 y 16). Además, el viernes desde las 16:00 no compra.

**La salida de la Ruptura fue 3.784,96 en TradingView, no 3.783,74.** El tablero dice «salió en el stop a
3.784,96 (+0,32 R)». A las 15:22 se anotó que diría 3.783,7x (+0,26 R): esa cuenta era con horas en punto.

- En Tickmill, TradingView arma las velas de 1 hora desde que abre la sesión, a las 18:02 de Nueva York:
  van del minuto 2 de una hora al minuto 2 de la siguiente. Se ve en el eje de tiempo de la captura:
  después de la vela de las 16:56 sigue la de las 18:02 del domingo (00:02 en la hora del gráfico, UTC+1).
- La hora de las 15:02 abrió en 3.785,60 (Dukascopy), el stop subió a 3.784,80 (3.784,96 en TradingView) y
  el precio lo tocó a las 15:03, cuando bajó a 3.781,47. Da +0,32 R, lo mismo que TradingView.
- Con horas en punto, la de las 15:00 abrió en 3.784,51, y el stop de 3.783,71 se tocó en ese mismo minuto
  (+0,26 R). El robot de MetaTrader usa horas en punto (`PERIOD_H1`): en la demo debió salir cerca de
  3.783,7 a las 15:00. Lo dice Claude sin ver MetaTrader.
- En 5 semanas de Dukascopy (del 25-10 al 04-12), con las horas de TradingView la Ruptura tuvo 10 compras
  (+1,86 R sumados) y con horas en punto, 8 (+1,03 R). Las 8 están en las dos, con la misma entrada, pero
  todas salen a otro precio (el ATR, y con él el stop, también cambia un poco), y 6 con otro resultado en
  R. Las 2 de más, solo con las horas de TradingView: domingo 08-11 a las 20:02 y miércoles 02-12 a las
  8:02. Con tan pocas compras, la diferencia es suerte, no una ventaja.
- Esto no se arregló en el script: con las velas de 1 hora de TradingView no se pueden usar horas en
  punto. Habría que armarlas con las velas de 1 minuto del gráfico, y el ATR de 200 horas pide 12.000. Por
  ahora lo dicen el tablero, al pasar el mouse por «Ruptura (1 h)», y la guía.

**Arreglo 1: con el tablero «Ahora» a la vista, las etiquetas van cortas.** De «Compra posible > 3.786,85 ·
0,35 lote · frenada ahora» (53 caracteres) se leía hasta «frenad», y el resto quedaba detrás del último
renglón del tablero. Entre la etiqueta y el tablero cabían unos 46 caracteres.

- Ahora las etiquetas de la columna dicen qué son, su precio y si están frenadas: «Compra posible >
  3.786,85 · frenada» (35 caracteres).
- El lote, la EMA, las velas que le quedan a la orden de la Ruptura y la hora del toque ya estaban en el
  tablero. El lote también sale al pasar el mouse por la etiqueta.
- Lo mismo pasa con la contraria (sin «(EMA)») y con la Ruptura cuando va en la columna: «Ruptura: compra
  si toca …», «Ruptura: comprada desde …» y «Ruptura: orden en … · hoy no compra».
- Con el tablero apagado, las etiquetas van completas, como antes.

**Arreglo 2: el cono llega hasta el cierre de la sesión.** A la derecha, el cono bajaba en rayas
verticales. La sesión de Tickmill cierra a las 16:57 y abre a las 18:02, y TradingView pone en la primera
vela de la sesión siguiente los puntos que caen en ese hueco. Los 6 puntos de las 16:57 a las 17:22
quedaron en la vela de las 18:02 del domingo. Pasaba todos los días, en la última hora de la sesión.

- Ahora el cono llega hasta la última vela de la sesión (`time_close("D")`).
- Si el tablero está apagado, la punta del cono dice «Al cierre» en vez de «En 1 h».

**Cómo se comprobó.** Pasan las 24 pruebas del mapa (3 nuevas) y las 417 del oro, y el lector de Pine
(pynescript) lee el script sin error. Verificación completa (`bash scripts/verificar.sh`): **VERDE**,
37.965 pruebas pasadas y 209 saltadas (15 min 12 s), sobre el commit e9281a9d.

Después se encontró cómo compilar con el compilador de TradingView, el mismo del editor, sin entrar a la
cuenta y quitando los comentarios (que llevan el nombre de Yesid). Este script compila sin errores y sin
avisos. Con eso arranca el banco de pruebas que pidió Yesid (nota aparte).

#### PENDIENTE

- Este script no se le manda solo. Yesid pidió no recibir un script y un PR por cada foto, así que va con
  el banco de pruebas, en un solo script (nota aparte). Cuando lo pegue, en la captura debe verse:
  - «Compra posible > …» o «Venta posible < …» completa, sin el lote;
  - el cono sin rayas verticales en la última hora de la sesión.
- Ver en MetaTrader (demo) a qué hora y a qué precio salió la Ruptura de hoy. Con horas en punto la cuenta
  da 3.783,7 a las 15:00; TradingView dijo 3.784,96 a las 15:03. Esto corrige lo anotado a las 15:22, que
  esperaba 3.783,7x en el tablero.
- Decidir si el mapa debe usar horas en punto, como el robot. Es un cambio grande del script: armar las
  horas con las velas de 1 minuto y resolver el ATR de 200 horas. Lo propone Claude; no se hizo.
- Lo que seguía de las 15:22:
  - las capturas de la próxima compra de la Ruptura: una en la hora después de la entrada y otra a la
    salida;
  - la «Lista de operaciones» del Probador (29-11 a 04-12);
  - B4, B5 y B8;
  - el color de las etiquetas juntas;
  - la compra que toca el stop en su hora y vuelve a subir.

#### LO QUE SIGUE

- Con la captura del script nuevo, comprobar en TradingView las etiquetas cortas y el cono al cierre.
- Con el Historial de MetaTrader, comparar la salida del robot con la de TradingView.

#### CHANGELOG

- `mercados/oro/tradingview/oro_pro_estrategia.pine`:
  - `textoPlan`: la entrada posible va corta con el tablero «Ahora» a la vista (`verAhora`), y el lote
    también va en su tooltip;
  - la contraria, sin «(EMA)» con el tablero a la vista;
  - `etiquetaRuptura(…, corto, …)`: en la columna, con el tablero a la vista, el texto corto;
  - `finSesion = time_close("D")` y `ultimaVela`: el cono no pasa de la última vela de la sesión; la punta
    va en el último punto (`tFin`, `dFin`, `hFin`) y dice «Al cierre» si no llega a la hora;
  - el renglón «Ruptura (1 h)» del tablero dice, al pasar el mouse, que las horas de TradingView van del
    minuto 2 al minuto 2 y las del robot, en punto;
  - el comentario de la hora que corre, con las dos salidas del 04-12.
- `tests/test_mercados/test_oro_mapa.py`:
  - tres pruebas nuevas: `test_con_el_tablero_a_la_vista_las_etiquetas_de_la_columna_van_cortas`,
    `test_el_cono_no_pasa_del_cierre_de_la_sesion` y
    `test_el_tablero_dice_que_las_horas_de_tradingview_no_son_las_del_robot`;
  - la de las 13:50, con la firma nueva de `etiquetaRuptura`;
  - la de las 15:22, con la aclaración de las horas.
- `docs/GUIA_BOT_ORO.md`, sección 19:
  - párrafos nuevos: «Las horas de la Ruptura en TradingView no son las del robot», «Con el tablero «Ahora»
    a la vista, las etiquetas van cortas» y «El cono llega hasta el cierre de la sesión»;
  - el ejemplo de las 15:22 corregido;
  - un límite nuevo.
