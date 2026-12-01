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

#### PENDIENTE

- Que Yesid corra el comando de los videos y suba los `.m4a` y los
  `_cuadros.zip`. Aquí se transcriben y se miden sus reglas, como el 23-11.
- Que Yesid diga si se arma el robot para MetaTrader 5, primero en demo. Es
  dinero real: lo decide él (G-47).

#### LO QUE SIGUE

- Con los videos, medir sus reglas en los 17 años.
- Si dice que sí, el robot de MetaTrader 5 con la regla de la noche y la de
  «Oro PRO», sus límites de riesgo y su registro.

#### CHANGELOG

- Solo documentación: esta nota y la sección 15 de `docs/GUIA_BOT_ORO.md`.
- Los programas quedaron en la carpeta temporal del chat (`hoy30/calc`):
  `estrategias_internet.py`, `bajar_horas.py`, `medir_15m.py`,
  `variantes_entradas.py` y `diagnostico_entradas.py`.
