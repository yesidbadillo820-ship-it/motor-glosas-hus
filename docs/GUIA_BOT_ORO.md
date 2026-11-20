# Bot de análisis del oro — guía

Junta en un solo informe lo que de verdad mueve el precio del oro (las tasas de
interés reales, el dólar, el miedo en la bolsa, la inflación esperada y lo que
hacen los fondos especulativos) con datos públicos y gratuitos. Además **mide en
la historia real** si las reglas que repiten las guías de trading se cumplen.

Vive en `mercados/oro/`, al lado del análisis de velas japonesas, y reutiliza
su lector de CSV, su detector de velas y su medición honesta. Solo usa Python:
no instala nada y funciona sin internet con la última copia de los datos.

Nació el 19-11-2026 a partir del ZIP «ORO» (8 archivos, uno repetido) y de lo
que se encontró en internet ese día. La lista de fuentes está al final.

---

## Lo primero: qué hace y qué NO hace

| Sí | No |
|---|---|
| Explica qué está pasando con el oro y por qué, con cifras del día | **No predice el precio** |
| Dice qué regla de las guías se está cumpliendo y cuál no, medido | **No dice cuándo comprar ni vender** |
| Mide si las estrategias de las guías le ganan a entrar cualquier día | **No opera solo ni se conecta a ningún bróker** |
| Muestra qué dirían hoy las reglas de las guías, qué les falta y cuánto han funcionado | **No recomienda ninguna entrada** |
| Calcula cuánto se arriesga de verdad con apalancamiento | **No es asesoría de inversión** |

El propio documento del pedido lo dice mejor que nadie (ORO.docx): «entender
esta lógica y estas relaciones no es para predecir si mañana subirá o bajará,
sino para tener claro qué es lo que el mercado está descontando en cada
momento». Ese es el trabajo del bot.

Las decisiones con plata las toma una persona (G-47 del registro del auditor).

---

## 1. Cómo se corre (PC de cartera)

**Una vez fusionado el PR**, el autodespliegue lo lleva solo al PC. Si lo
necesita ya mismo, corra primero con la sesión normal y sin bots corriendo:

```
C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA
```

**Doble clic** (sesión normal, **no** necesita administrador):

```
C:\motor-glosas\repo\tools\ORO.cmd
```

O desde PowerShell, también con la sesión normal:

```
cd C:\motor-glosas\repo
py -m mercados.oro analizar --abrir
```

Tarda menos de un minuto la primera vez del día (baja las 10 fuentes y cada una
avisa al terminar) y un segundo las demás, porque usa la copia guardada.

**Dónde queda el informe:**
`D:\USUARIO CARTERA\Documents\ORO <DD-MM-AAAA>\informe_oro.html` (la convención
G-46). Es un solo archivo: se abre con doble clic, sin internet, en el PC o en
el celular.

Las copias de los datos quedan en `%LOCALAPPDATA%\MercadosOro\cache`, fuera del
repositorio (el autodespliegue hace `git reset --hard`).

---

## 2. Los comandos

```
py -m mercados.oro analizar        # el informe del día (consola + página)
py -m mercados.oro medir           # ¿funcionan las estrategias de las guías?
py -m mercados.oro riesgo --capital 1000 --riesgo 1 --stop 140
py -m mercados.oro plan --meta 4 --perdida 10 --dias 60 --pips 50 --lotes 0.02
py -m mercados.oro preguntar "¿por qué baja el oro si los bancos centrales compran?"
py -m mercados.oro fuentes         # los documentos y las 50 fichas
py -m mercados.oro actualizar      # vuelve a bajar todo aunque la copia esté vigente
py -m mercados.oro exportar        # la página para el celular (static/oro)
```

Opciones que sirven en casi todos:

- `--csv "ruta\de\su\XAUUSD.csv"`: usa el histórico que usted exporte de su
  plataforma en vez del futuro de Yahoo (ver la sección 7).
- `--sin-red`: trabaja solo con la copia guardada, y dice de qué fecha es.
- `--sin-ia`: no usa la IA; la lectura sale armada por reglas.

`riesgo` usa el último cierre si no se le da `--precio`. `--apalancamiento` es
100 si no se dice otra cosa, y `--onzas-lote` es 100 (revise su contrato).

---

## 3. La IA: gratis, y vigilada

- La IA **solo pone en palabras** los números que ya calculó Python: la
  «lectura del día» y las respuestas de `preguntar`. No ve internet ni calcula.
- Usa **Groq**, que es gratis, con los mismos modelos del motor
  (`openai/gpt-oss-120b`, y `gpt-oss-20b` si al primero se le acaba el cupo).
  **No usa IA de pago** (G-24: no se le mete un peso más a Gemini ni a
  Anthropic).
- Si el `.env` del motor ya tiene `GROQ_API_KEY`, el bot la toma de ahí. Si no,
  en PowerShell (sesión normal) y después abra una ventana nueva:

  ```
  setx GROQ_API_KEY "<su clave de console.groq.com>"
  ```

- **Sin clave el bot funciona igual**: la lectura sale armada por reglas, con
  las mismas cifras.

**La guardia.** Después de que la IA responde, se revisa frase por frase:

- una frase con una cifra que no esté en los datos o en las fichas se **borra**
  (redondear está permitido; cambiar el número, no);
- una frase con una fecha que no esté en los datos se **borra**;
- una frase que dé una orden («compre», «venda», «abra una posición», «es buen
  momento para entrar») se **borra**.

El informe dice cuántas frases borró y por qué. Así cada número que se entrega
se puede rastrear hasta su fuente (mandamiento 10).

**La tipografía de la IA (20-11-2026).** En la segunda corrida real la IA
escribió los miles con un espacio angosto («3 685,50», el carácter U+202F) y
las fechas con un guion que no se corta («19‑11‑2026», U+2011). La guardia no
reconocía ni la cifra ni la fecha, y borró tres frases que estaban bien. Ahora
cada frase se revisa con la tipografía de siempre (miles con punto, guion
normal), y se muestra tal como la escribió la IA. Las tres frases de ese día
quedaron como prueba fija (`tests/test_mercados/test_oro_ia.py`), junto con
otra que comprueba que una cifra inventada con esa misma tipografía se sigue
borrando. En la consola la lectura sale sin los `**` de negrita que a veces pone
la IA; en la página, esos títulos se ven en negrita.

---

## 4. De dónde salen los datos

| Qué | Fuente | Código |
|---|---|---|
| Oro (precio) | Yahoo, futuro COMEX continuo | `GC=F` |
| Dólar (DXY) | Yahoo, índice ICE del dólar | `DX-Y.NYB` |
| Tasa real a 10 años (bonos TIPS) | FRED, Reserva Federal de St. Louis | `DFII10` |
| Inflación esperada a 10 años | FRED | `T10YIE` |
| Tasa del Tesoro a 10 años | FRED | `DGS10` |
| Tasa de la Reserva Federal | FRED | `DFF` |
| VIX (miedo en la bolsa) | FRED | `VIXCLS` |
| S&P 500 (últimos 10 años) | FRED | `SP500` |
| Inflación de EE. UU. (IPC, mensual) | FRED | `CPIAUCSL` |
| Fondos especulativos | CFTC, informe semanal (COT) | `088691` |

Todas son públicas, sin clave. Dos cosas comprobadas el 19-11-2026:

- **Cada servidor quiere que el programa se presente distinto.** Yahoo contesta
  «429, demasiadas solicitudes» si el programa no se presenta como navegador;
  FRED, al revés, cuelga la conexión 30 segundos si se presenta como navegador,
  y contesta en 0,1 segundos con la identificación normal de Python. Y Groq (la
  IA), detrás del escudo de Cloudflare, contesta «403, código 1010» si el
  programa NO se presenta: así salió la primera corrida en el PC, el
  20-11-2026, con la lectura por reglas. El bot ya lleva la de cada uno.
- **El máximo y el mínimo del futuro en Yahoo están mal guardados antes de
  2009.** En el 27 % de las sesiones de 2003 a 2008 el cierre queda fuera de su
  propio rango (en 228 casos el máximo y el mínimo son el mismo número); desde
  2009, en menos del 1 %. Por eso lo que depende del máximo y el mínimo (los
  stops y objetivos de las estrategias) se mide **desde 2009**. En esas
  sesiones el rango se amplía hasta el cierre publicado, sin inventar nada, y
  el informe lo cuenta.

**La sesión de hoy**, mientras el mercado está abierto, no entra en las cuentas:
se muestra aparte como «sin cerrar». Yahoo la manda a medio armar.

---

## 5. Cómo se lee el informe

### Los factores

Para cada factor se dicen tres cosas, separadas:

1. **Qué hizo**: cuánto se movió en la semana, el mes y el trimestre (en puntos
   básicos si es una tasa, en % si es un precio).
2. **Qué dice la regla de las guías**, con la ficha de donde sale.
3. **Si esa regla se está cumpliendo**: la correlación de los cambios
   semanales del oro y del factor, con su margen, en el último año, en los
   últimos 3 años, entre 2006 y 2021 y desde 2022.

| Lo que sale | Qué significa |
|---|---|
| **✓ se cumple** | En los últimos 3 años la relación va en la dirección de la regla y su margen no toca el cero. |
| **≈ 0** | La relación no se distingue de cero: la regla no se ve en los datos. |
| **✗ al revés** | La relación existe, pero va contra la regla. |

**Por qué cambios y no niveles.** La tesina de la Pompeu Fabra que vino en el
ZIP explicó el precio del oro con un R² de 0,94, con un Durbin-Watson de 0,058
(pág. 68 del PDF). Ese R² no significa nada: dos series que suben con el tiempo
siempre «se parecen». Los mismos autores lo reconocen. Por eso aquí solo se
comparan cambios.

**Por qué por semanas.** Cada fuente cierra a otra hora (el futuro del oro a la
1:30 p. m. de Nueva York, el dólar a las 5 p. m.). Semana contra semana, eso ya
no pesa.

### Las estrategias

| Columna | Qué es |
|---|---|
| **Casos** | Cuántas operaciones hizo la estrategia. Por debajo de 30, no se concluye nada. |
| **Por operación** | El rendimiento promedio, **ya con costos** (diferencial de 0,30 USD por onza y swap de 2 % al año en las compras, cifras de la guía de FBS). |
| **Margen** | El intervalo de confianza del promedio. |
| **Cualquier día** | Lo que da entrar TODOS los días con el mismo stop y el mismo objetivo, comprando y vendiendo en la misma proporción que la estrategia. **Es la comparación que importa.** |

Si el margen de la estrategia queda entero por encima de «cualquier día», la
señal sirve: **MEJOR QUE ENTRAR CUALQUIER DÍA**. Si abarca ese valor: **NO SE
DISTINGUE DEL AZAR**. Se hacen 22 comparaciones a la vez, así que los márgenes
llevan la corrección de Bonferroni, la misma de las velas: preguntar muchas
cosas a la vez da menos derecho a creerse cada respuesta.

**Sin mirar el futuro.** La señal se calcula con el cierre del día y la entrada
es la apertura del día siguiente. Si en una sesión se tocan el stop y el
objetivo, se cuenta el stop: con velas diarias no se sabe qué pasó primero.

### Las posibles entradas (pestaña «Entradas»)

Lo pidió el auditor el 20-11-2026 al ver su segundo informe: «sin informes de
posibles entradas ni nada». La pestaña va de segunda, al lado de «Hoy», y en
«Hoy» hay un botón que lleva a ella. También sale en la consola (POSIBLES
ENTRADAS HOY) y la IA la comenta en el cuarto párrafo de la lectura.

Se aplican al último cierre las **mismas tres reglas que se miden** en
«Estrategias» (`mercados/oro/planes.py`):

| Regla | Guía | Cuándo se cumple |
|---|---|---|
| Retroceso a la media en tendencia [E01] | LiteFinance | Medias ordenadas (20, 50 y 190), el precio toca la de 20 y cierra del lado de la tendencia. |
| Ruptura del techo o del piso de 20 sesiones [E02] | LiteFinance | Cierre más allá del techo (o del piso) de las 20 sesiones anteriores, del lado de la media de 190, con el RSI entre 50 y 70 para comprar o entre 30 y 50 para vender. |
| Sobreventa o sobrecompra con cruce del MACD [E04] | FBS, pág. 4 | RSI bajo 30 (o sobre 70) en alguna de las 3 últimas sesiones y el MACD cruza su señal a favor. |

Por cada regla, la página muestra:

1. **El lado que busca hoy** (compra o venta) y por qué: la tendencia, el lado
   de la media de 190 o la zona del RSI.
2. **La lista de chequeo**, ✓ o ✗, con el valor de hoy al lado.
3. **Lo que le falta**, con el nivel exacto («que el precio suba a tocar la
   media de 20 (3.952,77)»). Si no se cumple, no se inventa una entrada.
4. **Los niveles que pondría la regla**: referencia en el cierre, stop y
   objetivo, el riesgo por onza (lo que arriesga el lote mínimo, 0,01) y la
   cuenta que hace falta para que eso sea el 1 %. En el retroceso y la ruptura
   el stop va más allá de la vela del día de la señal: mientras la señal no
   aparezca, no hay niveles que dar. En la de RSI y MACD el stop va a 1,5 ATR y
   sí se puede dar por adelantado, marcado «si se cumpliera hoy». La entrada de
   verdad sería la apertura del día siguiente.
5. **Cuánto ha funcionado ese lado en la historia** (desde 2009, con costos):
   de cada 100 operaciones, en cuántas el precio tocó primero el objetivo que
   el stop, contra entrar cualquier día con la misma salida. Esa es la pregunta
   «probabilística» de verdad. Con menos de 30 casos lo dice.

Debajo va **«Qué pasó después de días como hoy»**: los días con el RSI en la
misma zona y el precio del mismo lado de la media de 190. Se entra a la
apertura del día siguiente y se sale a las 5, 10 y 20 sesiones. Se cuentan
**episodios** (rachas separadas por más de 20 sesiones), no días: diez días
seguidos en sobreventa son un caso, no diez. Con menos de 30 episodios el
veredicto es MUESTRA INSUFICIENTE.

El aviso de arriba repite el veredicto que de verdad dio la medición: si algún
día una regla le gana a entrar cualquier día, el aviso lo dice con su nombre.
Una prueba recorre la historia y comprueba, día por día, que «se cumple hoy»
coincide con la señal que se mide: si no coincidiera, la historia que se muestra
al lado no sería la de esa regla.

### Los colores de la página

Desde el 20-11-2026 la página es **azul noche** («cámbiale el color», pidió el
auditor; antes era crema y dorado). El botón «Claro / oscuro» pasa a un claro
azulado y la página lo recuerda en ese celular o ese PC.

### El riesgo

La tabla de apalancamiento supone que todo el capital se usa como margen, que
es lo que hace quien opera «al máximo»: con 1:100, un 1 % en contra borra la
cuenta. El bot cuenta cuántas veces se ha movido así el oro desde el año 2000.

---

## 6. Lo que encontró la primera corrida real (19-11-2026)

Datos al cierre del 18-11-2026 (la sesión del 19 estaba abierta):

| | |
|---|---|
| Precio | 3.741,90 USD (−9,67 % en el mes; −29,64 % desde el cierre más alto, 5.318,40 el 29-01-2026) |
| Máximo del día del récord | 5.586,20 (29-01-2026); al día siguiente cayó 10,78 %, el peor día desde el año 2000 |
| Tendencia | Bajista: precio y media de 50 días por debajo de la de 190 |
| Volatilidad | ATR de 91,50 USD por sesión (2,45 % del precio) |

**Las reglas de las guías, contra los datos (cambios semanales):**

| Regla | ¿Se cumple? | Correlación |
|---|---|---|
| Dólar arriba, oro abajo (FBS) | **Sí** | −0,46 en 2006-2021; −0,40 desde 2022; −0,33 en 3 años |
| Tasa real arriba, oro abajo (FBS) | Se debilitó | −0,31 en 2006-2021; −0,21 desde 2022; en 3 años no se distingue de cero |
| Más inflación esperada, más oro | Ya no | +0,14 en 2006-2021; −0,05 desde 2022 |
| Miedo en la bolsa (VIX), más oro | **No se ve** | No se distingue de cero en ningún periodo |

**Las estrategias de las guías (desde 2009, con costos):**

| Estrategia | Casos | Por operación | Cualquier día | Veredicto |
|---|---|---|---|---|
| Retroceso a la media 20/50/190 (LiteFinance) | 216 | +0,02 % | +0,02 % | No se distingue del azar |
| Ruptura de 20 sesiones, objetivo 2R (LiteFinance) | 151 | +0,08 % | +0,01 % | No se distingue del azar |
| Ruptura de 20 sesiones, objetivo 3R (LiteFinance) | 142 | +0,28 % | +0,03 % | No se distingue del azar |
| RSI en sobreventa + cruce del MACD (FBS) | 29 | +0,08 % | −0,13 % | Muestra insuficiente |
| Cruce de medias 50/190 | 12 | 8,02 % al año | 10,96 % comprar y mantener | Muestra insuficiente |

- **«Marzo es el peor mes» (FBS)**: no aparece. El peor fue junio, y con 26
  años ningún mes se distingue de un mes cualquiera.
- **«Después de un máximo histórico vienen años flojos» (Erb y Harvey)**: entre
  2008 y 2026 pasó lo contrario, pero los 39 meses con récord vienen en solo 5
  rachas independientes: muestra insuficiente para decir nada.
- **«El oro protege en los días de pánico» (Baur y Lucey)**: en los 59 días con
  caídas del S&P 500 de 2 % o más desde 2016, el oro no se distinguió de un día
  cualquiera.

**Qué significa, sin rodeos.** No significa que el análisis técnico «no sirva»
nunca. Significa que **las reglas concretas de estas guías, en el oro diario y
con costos, no le ganan a entrar un día cualquiera con la misma salida**. Es el
mismo resultado que dieron las velas con 16 años de EUR/USD (bitácora del
04-09-2026), y se entrega igual.

**Lo que sí deja claro el riesgo:** desde el año 2000 el oro se movió 1 % o más
de un cierre a otro en el 29 % de los días. Con el apalancamiento de 1:100 que
pone de ejemplo ORO.docx, eso habría borrado la cuenta en 880 sesiones.

---

## 7. Con su propio histórico (`--csv`)

Exporte el XAUUSD **diario** de su plataforma. Se aceptan:

- **MetaTrader 4** («Centro de historial», sin cabecera, fechas `2026.11.19`).
- **MetaTrader 5** (con cabecera `<DATE> <TIME> <OPEN>…` y tabuladores).
- **TradingView** y cualquier CSV con Fecha/Apertura/Máximo/Mínimo/Cierre, en
  español o en inglés, con coma o punto decimal.

Si el archivo es por horas, el bot junta las velas de cada día en una diaria (el
archivo debe venir de la más vieja a la más nueva, como lo exportan esas
plataformas).

```
cd C:\motor-glosas\repo
py -m mercados.oro medir --csv "D:\USUARIO CARTERA\Downloads\XAUUSD1440.csv"
```

Con su CSV, las estrategias se miden con toda la historia del archivo (no desde
2009), porque el máximo y el mínimo del contado de su bróker no traen el
problema de Yahoo.

---

## 8. Los documentos del pedido, y lo que no cuadró

`py -m mercados.oro fuentes` los lista con sus 50 fichas. Lo que hay que saber:

| Documento | Qué es | Ojo |
|---|---|---|
| ORO.docx | Página de Studocu (curso de la Universidad Estatal de Morgan) | Traducción automática defectuosa: «Delaware» = «de», «Naciones Unidas» = «un». Las cifras se verificaron aparte: el 45 % de los bancos centrales y el pico de casi 5.600 son correctos. |
| Comercio.docx | VT Markets, guía del oro 2026 | Bróker, enfoque en México. |
| ES.docx | LiteFinance, estrategias XAU/USD | Bróker registrado en San Vicente y las Granadinas (dice su pie de página). |
| c-mo-operar-oro.pdf | FBS, «Cómo operar oro» | Bróker. Vino dos veces en el ZIP. Sus ejemplos de lotes y margen sí cuadran. |
| Understanding-Gold-ESP.pdf | Erb y Harvey (Duke), versión del 06-10-2025 | El más sólido del paquete. Traducción de Google. |
| Tesina UPF (2012) | Modelo del precio del oro | R² de 0,94 con autocorrelación fuerte: relación engañosa. |
| T658.152 P153.pdf | Tesis UTP Pereira (2021), ARIMA | Los pronósticos no se compararon contra lo que pasó. |
| T-UIDE-1459.pdf | Tesis UIDE Quito (2021) | Su plan de **4 % diario** con tope de pérdida del 10 % exige acertar el **72,9 %** de los días solo para no perder, y su tabla no cuadra: 50 pips con 0,02 lotes son 1 o 10 USD, nunca 8. |

**Sobre los brókers en Colombia.** La Superintendencia Financiera advierte que
las firmas del exterior sin su autorización no están vigiladas: el riesgo lo
asume todo el inversionista y ella no puede atender sus quejas. Una frase vieja
de la SFC dice que «no hay ninguna plataforma de forex autorizada», pero ya no es
exacta: desde 2024 algunas firmas extranjeras obtuvieron autorización (AvaTrade,
según la prensa). **No se verificó** si FBS, LiteFinance o VT Markets la tienen:
se consulta en la lista de entidades vigiladas de superfinanciera.gov.co.

---

## 9. ¿Hay un punto de entrada y salida «probabilístico»? (20-11-2026)

Lo preguntó el auditor al ver su primer informe. Se midió con el mismo motor de
las estrategias, sobre el histórico real hasta el 19-11-2026.

**La salida sí se puede escoger con probabilidades, pero eso cambia cuántas
veces se gana, no cuánto.** Entrando cualquier día desde 2009, con el stop y el
objetivo medidos en ATR (lo que el oro se mueve en un día) y un tope de 20
sesiones, y con costos:

| Stop | Objetivo | El azar daría | Compras: toca primero el objetivo | Resultado por compra | Ventas: toca primero el objetivo | Resultado por venta |
|---|---|---|---|---|---|---|
| 1 ATR | 1 ATR | 50,0 % | 52,4 % | +0,03 % | 46,9 % | −0,10 % |
| 1 ATR | 2 ATR | 33,3 % | 37,6 % | +0,15 % | 29,6 % | −0,15 % |
| 1 ATR | 3 ATR | 25,0 % | 26,5 % | +0,18 % | 19,0 % | −0,20 % |
| 1,5 ATR | 3 ATR | 33,3 % | 32,5 % | +0,26 % | 23,3 % | −0,28 % |

Los aciertos siguen casi exactamente la cuenta del azar (stop ÷ [stop +
objetivo]). Que las compras den un poco más que las ventas no es mérito de la
entrada: el oro subió de unos 880 a más de 3.600 USD entre 2009 y 2026.

**Días como el del informe (RSI de 27, por debajo de la media de 190).** Desde
el año 2000 hubo 26 episodios así. A 20 sesiones el oro subió en promedio 1,9 %
(68 % de las veces), contra 0,9 % de un día cualquiera (57 %). Insinúa un
rebote, pero con 26 episodios el margen va de −0,3 % a +4,1 %: incluye lo
normal, así que **no se puede afirmar**. Contando todos los días con el RSI bajo
30, sin mirar la tendencia, son 29 episodios y +2,2 %, con el mismo veredicto.

**Las caídas de más de 25 % desde el máximo.** Desde el año 2000 hubo dos antes
de la de ahora: la de 2008 se recuperó en 5 meses; la de 2013 tardó 7 años
(hasta junio de 2020). La de 2026 cruzó el −25 % el 29-10-2026.

**El riesgo concreto de hoy.** Con un ATR de 94,89 USD, un stop de 1,5 ATR queda
a 142 USD por onza. Con el lote mínimo (0,01 = 1 onza), eso es arriesgar 142 USD:
el 14 % de una cuenta de 1.000 USD. Para no pasar del 1 % hacen falta unos
14.200 USD.

Conclusión: con lo medido, **ninguna regla de entrada tiene ventaja** y no se
puede decir «compre en X y venda en Y». Lo que sí se puede medir es la
probabilidad y el costo de cada plan de salida, y el tamaño que no quiebra la
cuenta.

**Desde el mismo 20-11 esto sale solo en cada informe**, en la pestaña
«Entradas» (sección 5). Una diferencia con las cifras de arriba: en la página
el margen de «días como hoy» lleva la corrección por 3 preguntas (los tres
plazos) y aquí por 6 (dos condiciones por tres plazos). Por eso allá sale un
poco más angosto (de −0,17 % a +3,93 % a 20 sesiones); el veredicto es el
mismo, MUESTRA INSUFICIENTE, porque no llega a 30 episodios.

## 10. Lo que todavía no hace

- La relación con el dólar australiano (FBS, pág. 14) y los flujos diarios de
  los ETF de oro: faltan esas series.
- Las estrategias de una hora o de minutos (FBS y LiteFinance): necesitan datos
  intradía, y ahí los costos pesan mucho más.
- El calendario de noticias (IPC, empleo, Reserva Federal).
- Correr solo cada mañana: es una tarea programada, y esa decisión es del
  auditor (G-14).
- El «planificador»: que el auditor escriba su entrada, su stop y su objetivo
  y el bot le diga con qué frecuencia se tocó primero el objetivo en la
  historia. Se le propuso el 20-11-2026; falta que lo confirme.

---

## Fuentes consultadas (19-11-2026)

- Consejo Mundial del Oro: encuesta de bancos centrales 2026, Gold Demand Trends
  del tercer trimestre de 2026 y el modelo GRAM (gold.org).
- RBC Wealth Management, «Gold's regime change?».
- Baur y Lucey (2010), *The Financial Review* 45(2); Baur (2013), *Research in
  International Business and Finance* 27(1); arXiv 2003.11027.
- ESMA, medidas de intervención sobre CFD (2018).
- Superintendencia Financiera de Colombia (advertencia sobre SmartSTP, 2025);
  Portafolio y Valora Analitik (autorización de AvaTrade, 2024).
- Prensa del 28-01-2026 (máximo histórico) y de noviembre de 2026 (CBS News,
  StoneX, Anadolu, Nation Thailand).

Las direcciones exactas están en cada ficha (`mercados/oro/conocimiento.json`).
