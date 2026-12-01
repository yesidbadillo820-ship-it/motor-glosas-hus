### oro: estrategias de internet medidas y el bot automatizador (01-12)

**Lo que pidió Yesid (01-12, 2:30 p. m.):** «NECESITO AUTOMIZAR AUN MAS ESTE
SCRITP HASTA EL PUNTO DE QUE SE CONVIERTA EL MEJOR BOT AUTOMATIZADOR DE TRADING
BUSCA EN INTERNET SI HAY MAS ESTRATEGIAS RENTABLES». Dejó seis videos en
`D:\USUARIO CARTERA\Downloads\videoplayback (1).mp4` a `(6).mp4`, que no podía
subir por el peso.

**1. Los videos.** Esta sesión no ve el disco D: (no hay carpetas del PC
compartidas). Se le dio un comando de PowerShell que saca de cada video el
audio (`videoN.m4a`) y un cuadro cada 20 segundos (`videoN_cuadros.zip`), en
`D:\USUARIO CARTERA\Documents\videos_oro`. Es lo mismo que se hizo con los
videos del 23-11.

**2. Lo que hay en internet con respaldo:**

- **De noche sube y de día baja.**
  - Blose, Gondhalekar y Kort (2018, *Journal of Economics and Finance*): en
    el futuro de COMEX y en el fixing de Londres, la ganancia de la noche es
    positiva y la del día negativa.
  - Una tesis de la CBS: el oro sube en las horas de Asia y baja el resto del
    día.
  - Un blog de mql5 probó 49.000 reglas con spread y swap, y solo le
    sobrevivió una: comprar a las 18:00 de Nueva York y vender a las 3:00, de
    lunes a jueves. El mismo autor avisa que de 2011 a 2020 dio cero, que
    aparece desde 2019 con el mercado alcista y que puede desaparecer.
- **El impulso de 12 meses** (Moskowitz, Ooi y Pedersen 2012): en las materias
  primas se debilitó después de 2009.
- **La primera media hora predice la última:** está probado en acciones; en el
  oro la evidencia es floja.
- **La ruptura del rango de apertura:** las pruebas largas con costos (288
  versiones en 18 años) no le encuentran ventaja.

**3. Lo que dio en nuestros datos** (`hoy30/calc/estrategias_internet.py`,
HistData de 2009 a 2026; pb = 0,01 %):

| Estrategia | 2009-2019 | 2020-2026 |
|---|---|---|
| Compra 18:00 → 3:00, lunes a jueves, spread 0,08 | +3,36 pb (t 3,9) | +6,77 pb (t 5,5) |
| La misma, entrando a las 18:15 | +1,82 pb (t 2,2) | +3,81 pb (t 3,1) |
| Compra 19:00 → 3:00, spread 0,08 | +1,90 pb (t 2,3) | +2,96 pb (t 2,5) |
| Compra 19:00 → 3:00, spread 0,20 | +0,98 pb (t 1,2) | +2,38 pb (t 2,0) |
| Compra 19:00 → 3:00, spread 0,50 | −1,35 pb (t −1,6) | +0,92 pb (t 0,8) |
| Venta 8:00 → 17:00 | −0,21 pb (t −0,1) | −1,23 pb (t −0,6) |
| Impulso de 12 meses, por día | +0,85 pb (t 0,4) | +4,57 pb (t 1,7) |
| Primera media hora → última | −0,32 pb (t −1,9) | −0,39 pb (t −1,5) |

- **Por hora**, la de las 18:00 (la reapertura) es la que más sube: +1,37 pb
  (t 4,8) y +3,03 pb (t 5,5).
- **Con los precios reales de compra y venta** (Dukascopy, velas de 1 hora,
  2021 a 2026, `hoy30/calc/bajar_horas.py`):
  - al reabrir, a las 18:00, el spread es de 1,88 USD de promedio (mediana
    1,56). A las 19:00 es de 0,69 y a las 2:00, de 0,47;
  - comprar a las 18:00 y vender a las 3:00 da +1,17 pb (t 0,7);
  - comprar a las 19:00 y vender a las 3:00 da +1,90 pb (t 1,2), unos +0,68
    USD por onza por noche;
  - comprar y mantener dio +4,91 pb por día (t 1,6).
- **Conclusión:** la mitad del «efecto de la noche» sale de la primera hora,
  cuando el spread es más ancho, y no se puede cobrar. Lo que queda, de 19:00 a
  3:00, es de unos +2 a +3 pb por noche antes del spread, y solo sobrevive si
  el spread de esa hora es de 0,20 o menos. Ninguna de las estrategias de
  internet tiene una ventaja segura después de costos.

**4. Automatizar de verdad.**

- TradingView con el plan Basic no manda órdenes al bróker. Las alertas a un
  bróker necesitan webhook, que es de pago, y un puente.
- El camino para que opere solo en Tickmill es un robot para MetaTrader 5.
  Corre en el PC o en un servidor.
- Se le propuso armarlo con:
  - la regla de la noche (19:00 a 3:00) y la de «Oro PRO»;
  - lote fijo;
  - pérdida máxima por día;
  - un interruptor;
  - el registro de cada operación con el spread real.
- Primero va en la cuenta demo, que mide lo único que falta: el spread de
  Tickmill a esa hora.
- Una operación de 19:00 a 3:00 no cruza el corte de las 17:00, así que no
  debería pagar swap. Falta confirmar la hora del servidor de Tickmill.

**5. El robot para MetaTrader 5.** Yesid respondió: «sí, arme el robot para
MetaTrader 5 en demo». Queda como G-66.

- **El archivo:** `mercados/oro/metatrader/OroBot.mq5`.
- **Las reglas:** dos, a escoger. «Noche», de 19:00 a 3:00 de lunes a jueves,
  y «Oro PRO», con los mismos valores de fábrica que la réplica.
- **Las protecciones:**
  - en una cuenta real no abre nada;
  - pérdida máxima del día;
  - spread máximo para entrar;
  - interruptor;
  - solo opera en un gráfico de oro.
- **Los archivos:** `operaciones.csv`, `spread.csv` (cada 5 minutos) y
  `senales.csv` (cada vuelta del Supertrend con sus filtros, para compararla
  con TradingView).
- **No se pudo compilar aquí.** Las pruebas
  (`tests/test_mercados/test_oro_metatrader.py`, 6) revisan las salvaguardas,
  los valores de fábrica frente a la réplica y el horario de verano de Estados
  Unidos frente a zoneinfo, de 2009 a 2030.
- **La guía** tiene la sección 16, con cómo se pone.

**6. Los videos.** Yesid subió los cuadros de los seis
(`video6_cuadros_2.zip`, que trae los seis `videoN_cuadros.zip`), sin el
audio. Lo que se ve:

1. **Hobbiecode (23 minutos):** estrategias del oro en velas de 1 hora,
   hechas con StrategyQuant X, un programa que arma estrategias solo probando
   miles de combinaciones.
   - Se alcanzan a leer dos reglas:
     - «TEMA cayendo y Supertrend en rango», que compra con orden stop en el
       máximo de N velas;
     - otra con el canal de Keltner y el Momentum.
   - Usa datos de Dukascopy de 2008 a 2025.
   - El riesgo de una regla armada así es el sobreajuste.
2. **Análisis del oro (12 minutos):** el índice del dólar, el perfil de
   volumen en diario y el Parabolic SAR en 5 minutos para el «punto de
   entrada». Sale el logo de SimpleFX, un bróker: puede ser publicidad.
3. **TradeStation (9 minutos):** una estrategia en el ETF GLD, en velas
   diarias, de 2005 a 2025. En el reporte se ven unas 116 operaciones, 81 %
   ganadoras y un factor de ganancia de 2,32. Falta oír cuál es la regla.
4. **Bitcoin y la plataforma BingX:** no trae una estrategia del oro.
5. **Cómo abrir una cuenta en Interactive Brokers:** no es una estrategia.
6. **Cómo usar Claude y otras IA para las finanzas personales:** no es una
   estrategia.

**7. ¿El robot se puede dejar en TradingView?** Yesid preguntó «ESE BOT SE
PUEDE DEJAR EN TRADINGVIEW». La respuesta:

- **Con el plan gratis,** TradingView deja la estrategia corriendo en sus
  servidores y avisa con alertas. Las órdenes no salen solas: las pone una
  persona, que puede hacerlo desde el gráfico, porque Tickmill (cuentas Raw,
  también demo) se conecta a TradingView.
- **Para que opere sola desde TradingView** hacen falta tres cosas:
  - un plan de pago (los webhooks empiezan en Essential, unos 15 USD al mes);
  - la verificación en dos pasos;
  - un servicio intermedio que ponga la orden.
- **El robot de MetaTrader 5** lo hace gratis.

Después Yesid pidió «sí, arme las alertas en TradingView». La estrategia
(`oro_pro_estrategia.pine`) ahora hace esto:

- **Arma un aviso por vela,** al cierre: las salidas nuevas (en qué objetivo o
  stop, a qué precio y con qué resultado) y la entrada (precio, SL, TP1, TP2,
  TP3, lote y lo que arriesga).
- **Lo manda con una sola llamada a `alert()`.** Se le dieron los pasos para
  crear la alerta con «Solo llamadas a la función alert()» y la notificación en
  la app, y la guía los tiene en la sección 14.

**8. El plan Basic no deja alertas técnicas.** Al crear la alerta, TradingView
respondió «¡Error! No se pudo guardar la alerta» y «Ahora mismo, tiene un
límite de 0 alertas técnicas en su plan». Para eso recomendaba Essential, con
20 alertas.

- **Lo que se le había dicho estaba mal:** que el plan gratis dejaba unas
  pocas. De alertas técnicas deja cero.
- **Los avisos al celular, gratis:** el robot de MetaTrader 5 ahora los manda
  por la app de MetaTrader (`SendNotification`, con el MetaQuotes ID).
  - Avisa cada entrada y cada salida, cuando la noche no entra por el spread y
    cuando llega la pérdida máxima del día.
  - Al arrancar manda un aviso de prueba.
  - El ajuste «Avisar al celular» viene encendido.
- **Las alertas de la estrategia de TradingView** quedan listas para cuando
  haya un plan que las permita.

**9. Los audios de los seis videos (en la noche del 01-12).** Yesid subió los
audios y pidió «os videos 4, 5 y 6 igual lealos y apliquelos». Se pasaron a
texto aquí mismo, con un programa gratuito de transcripción (Whisper).

- **Video 1:** la regla «Ruptura», explicada paso a paso (el punto 10).
- **Video 2:** pivote, cruce de la EMA 12 y orden limitada en la EMA, en velas
  de 5 minutos. Pierde: entre −0,07 y −0,09 R por operación. El indicador de
  pivotes del video no es público; se usó el estándar.
- **Video 3:** en el ETF GLD, en diario, compra con una caída de 0,75 % en la
  apertura y el RSI de 3 en su mínimo de 3 días. Da +92 pb por operación, pero
  entrar al azar los mismos días da +58: gana porque el oro subió.
- **Videos 4, 5 y 6:** no traen reglas.
  - El 4 explica qué es el trading (criptomonedas y BingX): de 7 a 9 de cada
    10 pierden; sin apalancamiento alto y con tope de pérdida del día. El robot
    ya tiene el tope.
  - El 5 enseña a abrir una cuenta en Interactive Brokers: verificar quién
    regula al bróker antes de poner plata real.
  - El 6 enseña a usar Claude: pedir la fuente de cada dato y dejar las
    instrucciones fijas. Este repositorio ya trabaja así.

**10. La Ruptura, comprobada y metida en el robot.** Yesid: «sí, compruébelo y
agréguelo al script».

- **Se comprobó con otra fuente:** 6 años de velas de 1 minuto de Dukascopy,
  con el precio de compra y el de venta por separado (2,1 millones de minutos
  de cada lado). Así se ejecutaría en MetaTrader: compra con el precio de
  compra (ask) y el stop salta con el de venta (bid).
- **Lo que dio** (R = lo que se arriesga en cada operación):
  - HistData 2009-2017, años que el programa del autor nunca vio (el video
    dice que la buscó con 2018 a 2024): +0,18 R por operación (t 3,9), 664
    operaciones;
  - Dukascopy con compra y venta reales, 2021-2026: +0,14 R (t 2,6), 453
    operaciones;
  - desde que se grabó el video (16-04-2025): +0,17 R (t 1,9), 113 operaciones;
  - con 0,10 de deslizamiento: +0,10 R.
- **Ganó 17 de 18 años.** La peor caída fue de 9 a 12 R, con hasta 9 pérdidas
  seguidas, y uno de cada tres meses en rojo.
- **Un hallazgo:** con el tope de spread de la noche (0,30), la regla pierde
  (−0,01 R), porque espera a que el spread baje y el precio ya se fue. Se le dio
  su propio tope, 1,50, que solo frena la reapertura.
- **Dónde quedó:**
  - la referencia en Python, `mercados/oro/ruptura.py`: las cifras salen de ese
    código;
  - el robot de MetaTrader 5: la regla «Ruptura», encendida de fábrica con la
    Noche, en demo;
  - una estrategia nueva para TradingView, `oro_ruptura_estrategia.pine`, en
    velas de 1 hora.
- **La forma de escoger las reglas del robot cambió:** antes había una lista
  («Noche», «Oro PRO» o «Las dos»). Ahora cada regla se enciende por separado.
  Como Yesid todavía no había compilado el robot, no se le pierde ningún
  ajuste.

**11. La pregunta de los patrones.** Yesid preguntó cómo es que en 17 años no
aparece ni un solo patrón, si el oro no es como Boom o Crash. Se midió y quedó
en la guía (sección 18):

- **Lo que sí se repite es CUÁNDO se mueve:**
  - la media hora de las 9:30 se mueve 3,9 veces lo que la más quieta, y las
    dos mitades de los 17 años se parecen en 0,97;
  - una hora movida trae otra movida;
  - el dato de empleo de las 8:30 mueve 2,7 veces lo normal.
- **Lo que casi no se repite es HACIA DÓNDE:**
  - la reversión de minutos es real, pero vale centavos contra un spread de
    0,20 a 0,40;
  - la noche se llevó casi toda la subida de los 17 años, pero con precios
    reales queda muy poco;
  - seguir la tendencia, el día de la semana y el impulso no se repiten.
- **Por qué:** Boom y Crash los arma un programa. El oro lo mueven noticias que
  nadie conoce antes. Y lo que se repite y paga, lo cobran primero bancos y
  fondos que pagan una fracción del spread.

#### PENDIENTE

- Que Yesid active los avisos de MetaTrader 5 (MetaQuotes ID) y diga si le
  llega el aviso «OroBot · listo en la cuenta DEMO…».
- Que Yesid compile `OroBot.mq5` en MetaEditor y diga si sale «0 errores». Si
  sale un error, se copia el mensaje y se corrige.
- Que lo ponga en la demo con la Noche y la Ruptura y, en una o dos semanas,
  mande `operaciones.csv`, `spread.csv`, `senales.csv` y `ruptura.csv`.
- Que ponga `oro_ruptura_estrategia.pine` en un gráfico de 1 hora y mande la
  captura del Probador.
- Antes de cualquier paso a plata real: saber qué entidad de Tickmill lleva la
  cuenta y quién la regula (lo del video 5).

#### LO QUE SIGUE

- Con los archivos de la demo:
  - el spread real de Tickmill a las 19:00 y en las entradas de la Ruptura;
  - la hora del servidor;
  - si las vueltas del robot coinciden con las de TradingView;
  - si las órdenes de `ruptura.csv` caen en las mismas velas que la referencia
    en Python.

#### CHANGELOG

- Nuevo `mercados/oro/metatrader/OroBot.mq5`: el robot para MetaTrader 5.
- Nuevas pruebas en `tests/test_mercados/test_oro_metatrader.py` (6).
- `docs/GUIA_BOT_ORO.md`: secciones 15 (estrategias de internet) y 16 (el
  robot).
- `docs/DECISIONES_DEL_AUDITOR.md`: G-66.
- `oro_pro_estrategia.pine`: el aviso de cada vela con `alert()`, y las
  salidas sacadas de `strategy.closedtrades`.
- Una prueba nueva en `test_oro_tradingview.py`: una sola alerta por vela, al
  cierre, con el SL, los TP, el lote y el resultado.
- Los programas quedaron en la carpeta temporal del chat (`hoy30/calc`):
  `estrategias_internet.py`, `bajar_horas.py`, `medir_15m.py`,
  `variantes_entradas.py` y `diagnostico_entradas.py`.
- Nuevo `mercados/oro/ruptura.py`: la regla Ruptura, minuto a minuto, con
  precio de compra y de venta; nuevas pruebas en
  `tests/test_mercados/test_oro_ruptura.py` (13).
- `OroBot.mq5` (versión 1.10):
  - la regla Ruptura (magia 26120120), con su archivo `ruptura.csv` y su tope
    de spread;
  - las reglas se encienden por separado (`UsarNoche`, `UsarRuptura` y
    `UsarOroPro`);
  - en una cuenta de neteo, una regla no entra encima de otra
    (`NeteoOcupado`);
  - `Cerrar()` recibe las tres reglas.
- Nueva `mercados/oro/tradingview/oro_ruptura_estrategia.pine`.
- `test_oro_metatrader.py`: 6 magias y el aviso de la Ruptura.
- `docs/GUIA_BOT_ORO.md`: secciones 17 (la Ruptura) y 18 (los patrones); la 16
  con las tres reglas; arriba, que el robot opera solo en demo.
- Más programas en `hoy30/calc`: `bajar_m1_dukas.py` (Dukascopy de 1 minuto,
  compra y venta), `video1_dukas.py`, `video1_fuera_de_muestra.py`,
  `ruptura_repo.py`, `ruptura_caidas.py` y `patrones_17.py`.
