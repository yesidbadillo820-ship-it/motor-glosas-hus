### Bot del oro: las estrategias de los tres videos, medidas en minutos (23-11)

**Lo que pidió Yesid.** Que se analizaran tres videos de YouTube «para
aplicarlos en nuestro agente de análisis de mercado y hacerlo aún más eficiente
y productivo». Los subió convertidos en audio y cuadros:

1. «La mejor estrategia de trading con ICT en el oro»;
2. «Cómo hacer scalping para ganar en el oro»;
3. «Manual del trader uniactivo XAUUSD», de Enigmatic Trading (72 minutos).

Se transcribieron aquí con Whisper, sin costo.

**Lo que dice cada uno, como regla:**

1. **ICT.** Una operación al día, de 20:00 a 22:00 de Nueva York:
   - antes de las 20:00 se marcan el último máximo y el último mínimo en 15
     minutos;
   - si el precio barre uno, se espera en 1 minuto el cambio de estructura y se
     entra a mercado o en el order block;
   - objetivo a 2 veces el riesgo, y el stop a la entrada cuando va 1 vez a
     favor.

   El autor dice al final que no le ha hecho la prueba histórica.
2. **Scalping.** En 1 minuto:
   - se espera el retroceso al 61,8 % de Fibonacci y una vela de confirmación;
   - el stop va un poco más allá de la mecha, y el objetivo en el final del
     impulso.

   El video invita a abrir cuenta en un bróker con el enlace de la descripción
   (suele ser de afiliado; no se pudo comprobar).
3. **El curso largo.** No trae una entrada, sino cómo leer el oro: rangos,
   regímenes, el dólar y la macro como filtros. Su base es comprar después de
   una caída rápida, con stop proporcional al rango y objetivo 1 a 1.

**El histórico.** Yahoo solo da 30 días de velas de 1 minuto. Se encontraron
gratis 17 años de HistData, del 15-03-2009 al 09-01-2026: 5,9 millones de velas,
en una copia publicada en Hugging Face. La hora se sacó del cierre diario del
oro, a las 17:00 de Nueva York. Se comprobó contra Yahoo: las velas horarias
coinciden en la misma hora (correlación 0,96) y no corridas una hora.

En el camino aparecieron dos cosas que se corrigieron:

- 56 sesiones reabrían tarde. Por eso la hora se ancla al cierre y no a la
  reapertura.
- Hasta 2014 la pausa del oro empezaba a las 17:15, y desde 2015 a las 17:00.

**Lo que dio.** Se probaron 24 lecturas: 12 de ICT, 6 de Fibonacci y 6 de la
caída. Se midieron con la vara del banco:

- costo de 0,30 USD por operación, y swap en las que pasan la noche;
- se escoge con 2009-2019 y se comprueba desde 2020;
- corrección por probar 24 a la vez;
- contra las velas barajadas, o contra comprar a cualquier hora.

**Ninguna pasa la corrección ni se sostiene desde 2020.**

- **ICT.** Llegan al objetivo 25 a 28 de cada 100. Hasta 2019, antes de costos,
  dejaba un poco (+0,06 a +0,10 veces el riesgo), apenas más que las velas
  barajadas; desde 2020 pierde aun sin costos. Con un stop de 1,2 USD, el costo
  termina de hundirla: queda en −0,19 a −0,27 veces el riesgo por operación.
- **Fibonacci.** Da cero aun sin costos, igual que las velas barajadas. Con
  costos pierde de 0,37 a 0,94 veces el riesgo en cada una de sus miles de
  operaciones al año.
- **La caída.** Gana cerca de la mitad de las veces, no el 55 a 60 % que dice
  el video. No le gana a comprar a cualquier hora con la misma salida (+0,02
  veces el riesgo hasta 2019 y +0,07 desde 2020, porque el oro subió): la
  mejor t es 0,43.

Para que cada cifra se pueda rastrear (mandamiento 10), se rehicieron a mano
dos operaciones desde el archivo crudo, sin el código del bot. Las dos
coinciden al centavo:

- la compra ICT del 03-01-2024;
- la compra de la caída del 13-02-2024.

Ninguna de estas cifras es una recomendación de operar o de no operar: es
plata, y es decisión de Yesid (G-47).

**Lo que gana el bot.** El comando nuevo `py -m mercados.oro videos <carpeta>`:

- lee exportaciones de MetaTrader 4 y 5 y los archivos de HistData;
- pone sola la hora de Nueva York;
- mide cualquier regla de minutos con el mismo rigor del banco;
- deja dos CSV: las lecturas, y cada operación con su hora, para revisarla en
  el gráfico.

Cualquier video o curso nuevo se puede medir igual antes de arriesgar plata.
La guía (`docs/GUIA_BOT_ORO.md`, sección 11) trae el comando de PowerShell para
bajar el histórico al PC.

#### PENDIENTE

- Que Yesid corra en el PC el comando de PowerShell de la guía (sección 11),
  que baja el histórico a `D:\USUARIO CARTERA\Documents\ORO HistData`, y luego
  `py -m mercados.oro videos "D:\USUARIO CARTERA\Documents\ORO HistData"`.
  Funciona cuando este cambio esté fusionado y el autodespliegue lo haya
  bajado. Con los mismos archivos debe dar las mismas cifras (mandamiento 12).
- Del curso largo queda una idea que sí es útil para leer el contexto: el
  régimen del oro (expansión, normalización o transición). Se mide con la
  proporción del movimiento que fue avance neto. Lo propuso Claude para el
  informe del día; falta que Yesid diga si lo quiere.

#### LO QUE SIGUE

- Si Yesid quiere medir otra estrategia de un video o de un curso: se escribe
  como regla en `mercados/oro/intradia.py` y se corre `videos`.
- El régimen del oro en el informe del día, si lo pide.

#### CHANGELOG

- `mercados/oro/intradia.py` (nuevo):
  - `leer()`: MetaTrader 4 y 5, HistData MT y ASCII; un archivo o una carpeta;
  - `anclar()`: la hora de Nueva York sacada del cierre de las 17:00 (o 17:15),
    sesión por sesión, con los cierres raros corregidos por sus vecinos;
  - `juntar()` y `barajar()` (dentro de cada hora: conserva el precio de cada
    hora);
  - `_operar()`: stop antes que el objetivo en la misma vela, la orden llenada
    no gana en su vela, salida a la apertura si salta el stop, cierre a las
    17:00 o a las horas de mercado, swap triple el miércoles;
  - las reglas `ReglasICT` con `ict_franja()`, `ReglasFibo` con `fibo_618()` y
    `ReglasCaida` con `caida_rapida()`, más `comprar_a_cualquier_hora()`;
  - `medir()`: califica con `banco.calificar`.
- `mercados/oro/cli.py`: el comando `videos` (`--solo`, `--azar`, `--salida`,
  `--diferencial`, `--swap`).
- `mercados/oro/informe.py`: `texto_videos()`, `csv_videos()` y
  `csv_operaciones_videos()`.
- Pruebas: `tests/test_mercados/test_oro_intradia.py` (nuevo, 18) y dos más en
  `test_oro_cli_y_web.py`. Cubren:
  - los formatos y la hora de un bróker;
  - las semanas desfasadas y las caídas de datos;
  - las tres reglas armadas vela por vela;
  - el orden stop-objetivo, el plazo y el swap;
  - la auditoría: en un paseo al azar y sin costos, ninguna lectura pasa la
    corrección.
- `docs/GUIA_BOT_ORO.md`: la sección 11 nueva; la de lo que falta pasa a ser la
  12.
