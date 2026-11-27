### oro el 27-11: rondas del viernes y el Boom 1000 (27-11)

**Lo que pidió Yesid.** El viernes después de Acción de Gracias escribió «seguimos
con los análisis del oro» y «minuto a minuto». Después preguntó por los índices
sintéticos («TAMBIEN E MIRADO EL MERCADO DE INDICES SINTETICOS BOOM CRASH QUE
OPINAS DE ESO?») y pidió «sí, mida el Boom 1000 con datos». Como no se pudieron
bajar los datos, dijo: «SI NO SE PUEDE SEGUIMOS CON EL ORO MEJOR». Al cerrar la
primera ronda pidió «ahora cierre con otra estrategia», y se tomó como una ronda
nueva hasta el cierre, con otra estrategia. Durante esa ronda pidió varias veces
«minuto a minuto», y a las 12:52 mandó una captura de TradingView con «asi se ve».
A la 1:05 mandó otra captura, sin texto.

**1. La noche después del feriado.** El oro reabrió a las 6 p. m. del 26 en
3.565,70 y desde las 8 de la noche subió fuerte. A las 4 a. m. tocó 3.685,20,
unos 120 USD (+3,3 %) por encima del cierre del feriado, y a las 8:26 iba en
3.646,52. Fue un día movido, nada parecido al feriado.

**2. El horario de hoy.** Fuentes de terceros dicen que el oro cierra temprano,
a la 1:45 p. m. de Chicago (2:45 de Nueva York). En lo que se pudo leer, CME no lo
confirmó. Por eso la ronda larga termina a la 1:00. **Las velas lo confirmaron:**
la última de Dukascopy fue la de 2:44, y a las 2:47 y a las 2:52 no había salido
ninguna más. A la 1:48 se le dijo por error que había cerrado a la 1:45 (sección 8).

**3. La primera ronda: de 8:40 a 9:30, minuto a minuto.**

- **La escala:** las dos horas previas con la misma ventana de los 20 días
  anteriores, bajados de Dukascopy (HistData llega hasta enero). Hoy, 15,82
  USD. Desde 2020, sus rangos del 50, 80 y 95 % se cumplieron el 48,5, el 77,7
  y el 94,5 % de las veces.
- **El pronóstico, guardado solo a las 8:40:04, desde 3.645,45:** a las 9:30,
  entre 3.635,21 y 3.655,25 con 50 %. Los precios son de Dukascopy: hoy no hubo
  captura de Tickmill para medir la diferencia.

Lo que pasó:

- **A las 9:30: 3.636,84.** Quedó dentro de los tres rangos y 8,61 USD más
  abajo (el modelo daba un 49,1 % a «más arriba»).
- **Lo más alto, 3.650,93 a las 8:47; lo más bajo, 3.632,22 a las 9:15.**
- **Niveles:** tocó 3.650 (75 %), 3.640 (73 %) y 3.635 (51 %). No tocó 3.655
  (53 %), 3.665 ni 3.625. Con ±10 USD salió «solo abajo» (40 %).
- **Toques:** el modelo esperaba unos 6,2 entre niveles y ±5/10/15, y hubo 6.
  En un día normal, el modelo cuadró, al contrario que en el feriado.

**4. El Boom 1000.**

- **La opinión que se le dio:** no es un mercado sino un juego de azar. Deriv
  lo genera con un algoritmo aleatorio y es la contraparte de cada operación.
  Si el spike no tiene memoria, «cazarlo porque va tarde» es la falacia del
  jugador. Sin ventaja, el costo es lo único seguro. No se encontró ninguna
  advertencia de la Superintendencia Financiera que nombre a Deriv, y se le
  recomendó buscarlo en la lista de vigilados.
- **Por qué no se midió:** Deriv solo da los ticks por WebSocket. El proxy de
  la nube no deja pasar ese tipo de conexión, y no había un computador de
  Yesid conectado a la sesión.
- **Lo que se intentó:** se le entregó un script de PowerShell para bajarlos
  desde su PC (`bajar_boom1000.ps1` y una versión para pegar). En el PC de
  cartera no conectó («Se han producido uno o varios errores»). Se mandó otra
  versión que prueba dos direcciones, con y sin el proxy del sistema, y dice la
  causa. Ahí Yesid prefirió seguir con el oro.
- **El programa que los mide** (`medir_boom.py`, en la carpeta temporal del
  chat) quedó probado con una serie inventada, solo para comprobar la lógica:
  encontró los spikes, dio «sin memoria» y promedio cero, como debía.

**5. La segunda ronda: de 10:00 a 1:00, con el Supertrend.**

- **La regla:** Supertrend de 10 velas y 3 veces el ATR, en velas de 1 minuto,
  siempre dentro del mercado. Entra a las 10:00 del lado de su color y da la
  vuelta cada vez que cambia. A la 1:00 cierra.
- **En 17 años** (cifras provisionales, con una escala de 27 USD): unas 6
  operaciones por día. En 2009-2019 ganó el 44,7 % de los días y dejó −1,63 ±
  0,98 USD por onza por día; desde 2020, el 45,6 % y −1,39 ± 1,27. Pierde
  incluso antes del spread (−1,15 y −0,94): seguir la tendencia de 1 minuto a
  esta hora va en contra del oro.
- **El pronóstico y la señal** se congelaron solos a las 10:00:10, desde
  3.636,80 y con una escala de 27,76 USD. A la 1:00, entre 3.624,11 y 3.652,16
  con 50 %, y 51,7 % a «más arriba». El Supertrend arrancó comprando (su línea
  estaba en 3.632,84).

**6. Lo que pasó de 10:00 a 1:00.**

- **A la 1:00: 3.648,07.** Quedó dentro de los tres rangos y 11,27 USD más
  arriba de la partida, así que se cumplió «más arriba» (51,7 %).
- **Lo más bajo, 3.615,88 a las 10:54; lo más alto, 3.649,35 a las 12:59.** De
  los 180 minutos, el precio cerró 163 por debajo de la partida. En los últimos
  seis subió 12,9 USD, con seis velas verdes seguidas (de 12:54 a 12:59).
- **Niveles:** tocó 3.645 (72 %), 3.630 (72 %) y 3.620 (43 %). No tocó 3.655
  (42 %, le faltaron 5,65 USD), 3.670 ni 3.605. Con ±5 USD tocó los dos lados
  (61,9 %).
- **Toques:** entre los niveles y ±5/10/15, el modelo esperaba unos 6,5 y hubo
  8. Lo único que no tocó fue +15, por 2,45 USD. Tocó además −20 (36 %), por
  0,92 USD. Se movió un poco más de lo esperado y terminó en el rango del 50 %.
- **El Supertrend: 7 operaciones, −6,53 USD por onza antes del spread y −7,09
  con él.** A las 11:30 iba en +1,40. Entre las 11:35 y las 12:54 cambió de lado
  cinco veces, y en cada vuelta llegó tarde: compró a 3.637,59 cerca del
  máximo de las 12:30 y vendió a 3.632,70 poco antes del mínimo de las 12:47.
  La última compra (12:54) agarró la subida final (+11,06), pero no alcanzó a
  reponer lo perdido.

  | # | Lado | Entra | Sale | Hora | USD por onza |
  |---|---|---|---|---|---|
  | 1 | Compra | 3.636,80 | 3.632,14 | 10:02 | −4,66 |
  | 2 | Venta | 3.632,14 | 3.629,24 | 11:35 | +2,91 |
  | 3 | Compra | 3.629,24 | 3.630,09 | 12:03 | +0,86 |
  | 4 | Venta | 3.630,09 | 3.637,59 | 12:27 | −7,49 |
  | 5 | Compra | 3.637,59 | 3.632,70 | 12:44 | −4,89 |
  | 6 | Venta | 3.632,70 | 3.637,02 | 12:54 | −4,32 |
  | 7 | Compra | 3.637,02 | 3.648,07 | 1:00 | +11,06 |

- **La historia, con la escala exacta de hoy (27,76 USD):** −1,67 ± 1,01 USD
  por onza por día en 2009-2019 y −1,42 ± 1,31 desde 2020, con el 44,7 % y el
  45,6 % de días ganadores. Las cifras de la sección 5 eran provisionales.
  Hoy fue un día perdedor, como más de la mitad, y peor que el promedio.

**7. Tickmill y Dukascopy hoy.** Con la captura de Yesid (12:52), en las velas
de 10:27 y 10:28 Tickmill iba entre 0,20 y 0,29 USD por encima de Dukascopy, unos
0,26. El jueves iba 0,09 por debajo. La diferencia cambia de un día para otro,
pero cabe en el margen de empate (0,1 a 0,6 USD) y no cambió ninguna
calificación. La captura muestra además dos líneas trazadas por Yesid, en
3.645,14 y 3.619,20.

**8. Correcciones que se le hicieron en el chat.**

- El rango del 95 % de la ronda de 8:40 se cumplía el 94,5 % de las veces
  desde 2020, no el 95,8 %. El 95,8 es el de la ventana de 10:00.
- La historia del Supertrend desde 2020 pierde −1,42 USD por día. A las 12:53 se
  le dijo −1,39, que era la cifra provisional.
- **La hora del cierre.** A la 1:48 se le dijo que «todo indica» que el oro
  había cerrado a la 1:45 de Nueva York. La vela de 1:46 casi no se movió:
  0,12 USD, con el volumen más bajo del día. Pero las velas de 1:47 a 1:51
  siguieron moviéndose (hasta 3.641,82), con un volumen parecido al de antes,
  y se le corrigió a la 1:53. *Lección:* un solo minuto quieto no prueba un
  cierre; hacen falta varias velas planas o que dejen de llegar.

**9. Después de la 1:00.** El oro siguió subiendo: a la 1:05 estaba en 3.654,60
(Dukascopy), 19,4 USD por encima de las 12:53. Eso es casi cuatro veces el
movimiento normal de 12 minutos de las dos horas anteriores. Cruzó hacia arriba
la línea de Yesid en 3.645,14 en la vela de 12:58. En la segunda captura (1:05),
Tickmill iba entre 0,15 y 0,19 USD por encima de Dukascopy.

Se midió qué hizo el oro en los 30 minutos siguientes a subidas parecidas. La
regla: de 3,2 a 5 desviaciones en 12 minutos, entre las 11:00 y las 2:00, el
primer caso de cada día, en HistData 2009-2026. El programa es
`despues_del_salto.py`, en la carpeta temporal del chat. Los dólares están
llevados a la volatilidad de hoy.

- **Hubo 384 días así.** El oro subió en el 45,3 % de ellos (sin salto, en el
  50,9 %). El promedio, +1,37 ± 1,45 USD, no se distingue de cero.
- **Lo que cambia es el tamaño:** subió 5 USD o más el 29,2 % de las veces y
  bajó 5 USD o más el 30,7 %. Sin salto, fueron el 18,0 y el 16,3 %.
- **Desde 2020 hubo 66 días:** subió el 48,5 % de las veces, 30,3 % con 5 USD o
  más y 25,8 % con −5 o más.
- **En resumen:** después de un salto así el oro se mueve más, pero no se sabe
  hacia dónde.
- **Hoy devolvió casi todo:** desde el máximo de 3.655,78 (1:06) bajó hasta
  3.637,62 a la 1:35. En los 30 minutos siguientes al salto, de 1:05 a 1:35,
  bajó 16,9 USD: cayó en el grupo de «bajó 5 USD o más» (30,7 %).

**10. El cierre del viernes.** El oro cerró a las 2:45 de Nueva York y su último
precio fue 3.653,94, el cierre de la vela de 2:44 en Dukascopy. En los cinco
minutos anteriores subió 8,6 USD. Frente al cierre del jueves en Tickmill, el
día terminó unos 87 USD arriba (+2,4 %). Ese cierre, 3.566,66, se sacó de la
captura de la 1:05: el precio menos el cambio del día.

#### PENDIENTE

- Si Yesid consigue los ticks del Boom 1000 (con el script desde otra red, o
  exportados de MetaTrader 5), medirlos con `medir_boom.py`. Si la carpeta
  temporal se perdió, el programa se rehace con lo que dice esta nota.

#### LO QUE SIGUE

- Lo del 26-11 sigue en pie:
  - el salto del contrato de GC=F;
  - la vela del día en los feriados, que el bot da por cerrada a las 5 p. m.
    Ya hay dos datos, en hora de Nueva York: el jueves de Acción de Gracias la
    última vela fue la de 2:29, y el viernes, la de 2:44;
  - volver los escenarios un comando del bot;
  - medir las Acciones de Gracias;
  - P-260.

#### CHANGELOG

- Sin cambios de código en el repositorio. Los programas de las rondas y del
  Boom 1000 se corrieron en la carpeta temporal del chat.
