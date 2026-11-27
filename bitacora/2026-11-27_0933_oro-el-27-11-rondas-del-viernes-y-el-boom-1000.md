### oro el 27-11: rondas del viernes y el Boom 1000 (27-11)

**Lo que pidió Yesid.** El viernes después de Acción de Gracias escribió «seguimos
con los análisis del oro» y «minuto a minuto». Después preguntó por los índices
sintéticos («TAMBIEN E MIRADO EL MERCADO DE INDICES SINTETICOS BOOM CRASH QUE
OPINAS DE ESO?») y pidió «sí, mida el Boom 1000 con datos». Como no se pudieron
bajar los datos, dijo: «SI NO SE PUEDE SEGUIMOS CON EL ORO MEJOR». Al cerrar la
primera ronda pidió «ahora cierre con otra estrategia», y se tomó como una ronda
nueva hasta el cierre, con otra estrategia.

**1. La noche después del feriado.** El oro reabrió a las 6 p. m. del 26 en
3.565,70 y desde las 8 de la noche subió fuerte. A las 4 a. m. tocó 3.685,20,
unos 120 USD (+3,3 %) por encima del cierre del feriado, y a las 8:26 iba en
3.646,52. Fue un día movido, nada parecido al feriado.

**2. El horario de hoy.** Fuentes de terceros dicen que el oro cierra temprano,
a la 1:45 p. m. de Chicago (2:45 de Nueva York). En lo que se pudo leer, CME no lo
confirmó. Por eso la ronda larga termina a la 1:00.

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
- **El pronóstico y la señal** se congelan solos a las 10:00:03. Se califica a
  la 1:00.

#### PENDIENTE

- Calificar la ronda de 10:00 a 1:00 y el Supertrend.
- **Una corrección en el chat:** a Yesid se le dijo que el rango del 95 % de la
  ronda de 8:40 se cumplía el 95,8 % de las veces desde 2020. Es el 94,5 %; el
  95,8 es el de la ventana de 10:00.
- Confirmar con las velas a qué hora cierra hoy el oro.
- Si Yesid consigue los ticks del Boom 1000 (con el script desde otra red, o
  exportados de MetaTrader 5), medirlos con `medir_boom.py`. Si la carpeta
  temporal se perdió, el programa se rehace con lo que dice esta nota.

#### LO QUE SIGUE

- Lo del 26-11 sigue en pie:
  - el salto del contrato de GC=F;
  - la vela del día en los feriados, que el bot da por cerrada a las 5 p. m.;
  - volver los escenarios un comando del bot;
  - medir las Acciones de Gracias;
  - P-260.

#### CHANGELOG

- Sin cambios de código en el repositorio. Los programas de las rondas y del
  Boom 1000 se corrieron en la carpeta temporal del chat.
