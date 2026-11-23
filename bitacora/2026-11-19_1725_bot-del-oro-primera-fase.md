### Bot de análisis del oro: primera fase (19-11, noche)

**Qué se pidió.** «Un bot IA de análisis financiero enfocado en el oro», a
partir de las guías del ZIP «ORO» y de todo el material disponible en internet.

**Lo primero, porque decide todo lo demás.** Igual que con las velas (31-08):
explicar qué mueve el oro y medir si las reglas se cumplen **sí** se puede;
predecir el precio o decir cuándo comprar **no**. El propio ORO.docx lo dice:
entender la lógica «no es para predecir si mañana subirá o bajará, sino para
tener claro qué está descontando el mercado». Eso es lo que hace el bot.

**Lo que quedó hecho** (`mercados/oro/`, guía en `docs/GUIA_BOT_ORO.md`):

1. **Datos del día, gratis y sin clave**: precio del oro y dólar (Yahoo), tasa
   real, inflación esperada, tasas, VIX, S&P 500 e IPC (FRED), y la posición
   de los fondos especulativos (CFTC). Se guardan fuera del repositorio; si la
   red se cae, el bot trabaja con la copia y dice de qué fecha es.
2. **Los factores**, en los cuatro grupos del Consejo Mundial del Oro: qué hizo
   cada uno, qué dice la regla de las guías y **si se está cumpliendo**, medido
   con los cambios semanales y su margen de error (nunca con niveles: la tesina
   de la Pompeu Fabra tenía un R² de 0,94 que no valía nada).
3. **Las estrategias de las guías medidas** contra la historia, con costos y
   contra «entrar cualquier día con la misma salida».
4. **La calculadora de riesgo**: lotes, margen, cuánto borra la cuenta y cuántas
   veces se ha movido así el oro. Reproduce al centavo los ejemplos de FBS.
5. **La base de conocimiento**: 50 fichas, una afirmación cada una, con su
   fuente y página (los 7 documentos y lo que se verificó en internet).
6. **La IA (Groq, gratis)** solo redacta la lectura y responde preguntas con los
   números ya calculados. Una **guardia** borra toda frase con una cifra o una
   fecha que no salga de los datos, y toda frase que dé una orden de compra o
   venta. Sin clave, el bot funciona igual. No usa IA de pago (G-24).
7. **La página del informe**, un solo archivo que abre sin internet en el PC o el
   celular (Hoy, Factores, Estrategias, Riesgo, Fuentes), y el bot de doble clic
   `tools\ORO.cmd` (sesión normal).

**Lo que encontró la primera corrida real** (datos al 18-11-2026):

- El oro cerró en 3.741,90 USD: −9,67 % en el mes y −29,64 % desde el cierre
  más alto (5.318,40, el 29-01-2026). Tendencia bajista. El día después del
  récord (30-01-2026) cayó 10,78 %, el peor día desde el año 2000.
- **Dólar arriba, oro abajo: se cumple** (correlación semanal −0,33 en 3 años).
  **Tasas reales: se debilitó** desde 2022 (de −0,31 a −0,21; en 3 años ya no
  se distingue de cero). **VIX: no se ve** en ningún periodo.
- **Ninguna estrategia de las guías le ganó a entrar cualquier día** (retroceso
  a la media, rupturas 2R y 3R); la de RSI con MACD no llega a 30 operaciones
  en 17 años. «Marzo es el peor mes» no aparece en los datos.
- Con apalancamiento 1:100 (el ejemplo de ORO.docx), un 1 % en contra borra la
  cuenta: el oro se movió así 880 veces al cierre desde el año 2000.

**Lo que no cuadró en los documentos (se dice aunque nadie lo preguntó):**

- ORO.docx es una página de Studocu con traducción automática defectuosa
  («Delaware» por «de», «Naciones Unidas» por «un»). Sus cifras se verificaron:
  el 45 % de los bancos centrales y el pico de casi 5.600 son correctos.
- La tesis de la UIDE propone ganar 4 % diario con tope de pérdida del 10 %:
  hay que acertar el 72,9 % de los días solo para no perder, y su tabla no
  cuadra (50 pips con 0,02 lotes son 1 o 10 USD, nunca 8).
- LiteFinance (ES.docx) está registrada en San Vicente y las Granadinas.
- «c-mo-operar-oro (1).pdf» es idéntico a «c-mo-operar-oro.pdf».
- La frase vieja de la Superfinanciera («no hay ninguna plataforma de forex
  autorizada») ya no es exacta: desde 2024 hay firmas extranjeras autorizadas.

**Dos hallazgos de los datos reales que los datos de prueba no habrían
mostrado** (mandamiento 12): FRED cuelga la conexión si el programa se presenta
como navegador y Yahoo la rechaza si no lo hace; y el máximo-mínimo del futuro
en Yahoo está mal guardado en el 27 % de las sesiones de 2003 a 2008 (por eso
los stops se miden desde 2009).

**Cómo se trabajó.** Sin agentes ni flujos de trabajo, aunque la sesión venía en
el modo que los pide: manda G-38 («trabaje solo… para no gastar tanto cupo»).

**Cómo se corre** (cuando el PR esté fusionado y el autodespliegue lo traiga):
doble clic en `C:\motor-glosas\repo\tools\ORO.cmd`, con la sesión normal.

#### PENDIENTE

- **La IA de verdad no se ha probado.** En la nube no hay clave de Groq: la
  capa de la IA y su guardia se probaron con respuestas simuladas. La primera
  corrida real con IA es la del PC (si el `.env` del motor tiene
  `GROQ_API_KEY`, el bot la toma sola).
- La relación con el dólar australiano, los flujos diarios de los ETF y el
  calendario de noticias: faltan esas series.
- Las estrategias de una hora o de minutos de las guías: necesitan datos
  intradía.
- Que el bot corra solo cada mañana: es decisión del auditor (G-14).

#### LO QUE SIGUE

- Correr `tools\ORO.cmd` en el PC y mirar la lectura de la IA y lo que borre la
  guardia.
- Si el auditor exporta su XAUUSD diario de MetaTrader, medir las estrategias
  con ese histórico (`py -m mercados.oro medir --csv "…"`).
- Cuando se junte la bitácora, el renglón 11 del mapa de proyectos («Módulos
  personales de estudio») debe sumar el bot del oro (`mercados/oro/`, guía
  `docs/GUIA_BOT_ORO.md`). No se escribió a mano en `BITACORA.md`.

#### CHANGELOG

- `mercados/oro/` (nuevo): `fuentes.py` (Yahoo, FRED, CFTC y el CSV del
  bróker, con copia guardada y control de calidad), `series.py` (cambios
  semanales y correlación con margen de Fisher y Bonferroni), `indicadores.py`
  (EMA, RSI de Wilder, ATR, MACD, Bollinger), `factores.py`, `estrategias.py`
  (motor de operaciones sin mirar el futuro, base por lado, 22 comparaciones),
  `riesgo.py`, `conocimiento.py` + `conocimiento.json` (50 fichas), `ia.py`
  (Groq gratis y guardia de cifras, fechas y órdenes), `analisis.py`,
  `informe.py`, `web.py` + `plantilla_oro.html`, `cli.py` (8 comandos).
- `mercados/datos.py`: acepta fechas de MetaTrader 4 y 5 (`2026.11.19`).
- `tools/ORO.cmd` (nuevo, CRLF): bot de doble clic, sesión normal.
- `.gitignore`: `static/oro/` (página derivada, no se versiona).
- Pruebas: 119 nuevas. 116 en `tests/test_mercados/test_oro_*.py` (con su
  `conftest.py`): entre ellas el RSI contra el ejemplo publicado de
  StockCharts, los ejemplos de FBS y de la UIDE, que con datos al azar ninguna
  estrategia «gane» y dos portillos de la guardia de la IA que se encontraron y
  cerraron en la sesión. Y 3 casos de fechas de MetaTrader en `test_datos.py`.
- Docs: `docs/GUIA_BOT_ORO.md` (nueva); `docs/GUIA_ANALISIS_VELAS.md` (fechas
  de MetaTrader).
