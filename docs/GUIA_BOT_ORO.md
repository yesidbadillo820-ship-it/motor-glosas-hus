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
| Mide si las estrategias de las guías le ganan a entrar cualquier día | **El bot de análisis no opera ni se conecta a ningún bróker.** El robot de MetaTrader 5 (sección 16) sí opera, pero solo en la cuenta demo (G-66) |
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
py -m mercados.oro fuentes         # los documentos y las 51 fichas
py -m mercados.oro actualizar      # vuelve a bajar todo aunque la copia esté vigente
py -m mercados.oro exportar        # la página para el celular (static/oro)
py -m mercados.oro banco           # 1.172 variantes de estrategias medidas en el oro (sección 10)
py -m mercados.oro fondeo DON-55-20-intradia-ambos-s2   # el reto de una cuenta de fondeo
py -m mercados.oro videos "D:\USUARIO CARTERA\Documents\ORO HistData"   # los videos (sección 11)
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

**Los feriados (arreglado el 26-11-2026).** Ese día, Acción de Gracias, Yahoo
dejó como sesión vigente la del día anterior, que terminaba a las 23:59 del 25.
Con eso, a las 10:17 de la mañana, el bot tomó la vela del 26 como cerrada, con
3.601,50 de «cierre». Ahora, antes de las 5 p. m. de Nueva York, la vela del
día siempre va aparte como «sin cerrar», diga lo que diga Yahoo. A esa hora
terminan la sesión del oro (CME) y la del índice dólar (ICE).

**El cambio de contrato (pendiente).** GC=F es el futuro del oro más cercano a
vencer. El 26-11-2026, Yahoo lo pasó del contrato de diciembre al de febrero,
que ese día valía unos 29 USD más: el 25-11 cerraron en 3.535,80 y 3.564,60.
Ese día, el «Ahora (sin cerrar)» es del contrato de febrero y el «Cierre» de
ayer es del de diciembre: unos 29 de los 62 USD de diferencia son el cambio de
contrato, no un movimiento del oro. Las cuentas del bot todavía no corrigen ese
salto.

**Las fechas en horario de verano (arreglado el 23-11-2026).** Yahoo marca
cada vela a la medianoche de Nueva York: 05:00 UTC en invierno y 04:00 UTC en
verano. El bot usaba para todo el año el desfase de invierno (−5 horas), y por
eso, de marzo a noviembre:

- cada vela salía con la fecha del día anterior (800 sesiones del oro con fecha
  de domingo desde el año 2000, unas 30 por año);
- la sesión abierta no se reconocía como «sin cerrar» y entraba a las cuentas
  con su precio a medio armar.

Ahora la fecha sale de la hora de la bolsa, con su horario de verano. Los
precios no cambian. Se recupera además la sesión del 04-07-2025, que se perdía
porque caía en la misma fecha que la del 03-07-2025. Los informes armados
desde el 19-11-2026 no tuvieron el problema de la sesión abierta, porque ya
era horario de invierno; lo que sí pudo salir corrido un día es la fecha de
algún dato viejo de verano (un «peor día», por ejemplo).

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

### El régimen del oro (en «Hoy», antes de las posibles entradas)

Lo pidió Yesid el 23-11-2026: «sí, ponga el régimen del oro en el informe del
día». Sale del curso «Manual del trader uniactivo XAUUSD» (ficha M05). Según
el curso, antes de buscar una entrada hay que preguntarse si el oro «tiene
razones para desarrollar recorrido o no», y para eso lo lee en tres regímenes:
expansión, normalización y transición. El autor los lee a ojo; el bot los mide
con tres cuentas sobre el último mes (21 sesiones, el mismo «mes» del resto del
informe):

| Cuenta | Qué es |
|---|---|
| **Recorrido** | Lo que se movió el oro sumando cada día, de cierre a cierre, sin importar si subió o bajó. |
| **Avance neto** | La diferencia entre el cierre de hoy y el de hace 21 sesiones. |
| **Eficiencia** | Avance neto ÷ recorrido. Es 100 % si subió (o bajó) todos los días, y 0 % si fue y vino y terminó donde empezó. Es la «eficiencia» de Kaufman. |

Los cortes no se inventan: los días del oro desde el año 2000 se reparten en
tres partes iguales.

- El tercio menos eficiente es **normalización**.
- El del medio es **transición**.
- El más eficiente es **expansión**.

Los cortes quedan cerca de 13 % y 29 %, y casi no cambian entre 2000-2008,
2009-2019 y 2020 en adelante. La página lo muestra en una barra de tres
tercios, con una marca en el día de hoy. También dice cuántas sesiones lleva
en ese régimen y en cuál estaba antes.

Debajo va **qué pasó en el mes siguiente** a los días que estaban en el mismo
régimen, contra un día cualquiera:

- si el oro siguió en la dirección del mes anterior, y cuánto;
- si el mes siguiente fue igual de eficiente, y cuántas veces cayó en el mismo
  régimen.

Se cuenta por episodios (rachas separadas por más de un mes), con la corrección
por mirar dos cosas a la vez. Con menos de 30 episodios dice «muestra
insuficiente». La frase final sale de esos veredictos; no está escrita a mano.

El régimen describe el último mes. Si en la historia no anticipó nada, el
informe lo dice así: «describe el último mes, no el que viene». No es una
señal de compra ni de venta. Lo que dio con los datos reales está en la
sección 12.

**Lo que le llega a la IA es más corto:** el régimen, su eficiencia, los cortes
y la conclusión, en una sola línea. La lectura del día ya usaba 6.210 tokens
de entrada (medido el 23-11-2026). El cupo gratis de Groq es de 8.000 por
minuto, contando los 1.400 que se reservan para la respuesta. Con el régimen
completo se pasaba, y la IA no habría contestado. Con la línea corta queda en
7.726. El detalle completo sigue en la consola y en la página.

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

`py -m mercados.oro fuentes` los lista con sus 51 fichas. Lo que hay que saber:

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

## 10. El banco de estrategias y el reto de fondeo (20-11-2026)

Lo pidió el auditor: «busques en internet al menos 1000 estrategias que realicen
trader profesionales al día de hoy y de esas 1000 cuáles tienen una rentabilidad
superior al 60 % y cómo la podríamos implementar en pruebas y luego en al menos
una cuenta de fondeo». Se le explicó que las rentabilidades publicadas en
internet las pone quien vende el curso o la cuenta, y que no se pueden
comprobar. Escogió **medirlas aquí** («Medir 1.000+ aquí»).

### Qué es el banco

`mercados/oro/banco.py` tiene **16 familias** de estrategias, cada una con su
fuente: medias móviles (Brock, Lakonishok y LeBaron, 1992; Faber, 2007),
momentum de serie de tiempo (Moskowitz, Ooi y Pedersen, 2012), canales de las
Tortugas, el RSI de 2 días de Connors, Bollinger, el RSI, el ADX y el
parabólico de Wilder (1978), MACD, estocástico, Keltner, el rango estrecho de
Crabel (1990), la ruptura de volatilidad de Larry Williams, la estacionalidad
del oro, las tasas reales y el dólar, y las tres reglas de las guías del
pedido. Cada familia se prueba con una rejilla de parámetros: **1.172
variantes**. Son familias y no 1.000 ideas distintas: así las prueban también
los estudios.

Cómo se mide cada variante:

- se escoge con 2009-2019 y se comprueba desde 2020;
- con costos (diferencial y swap de la guía de FBS) y sin mirar el futuro;
- contra la **deriva**: lo que daba estar comprado (o vendido) esos mismos días.
  El oro subió de unos 880 a más de 3.600 USD: cualquier estrategia compradora
  «gana»;
- con la corrección por probar 1.172 a la vez: Bonferroni (t de 4,09 o más) y la
  tasa de falsos descubrimientos de Benjamini y Hochberg (10 %);
- contra **velas barajadas**: el mismo banco sobre series armadas con las velas
  del oro en otro orden, donde no hay nada que encontrar.

### Lo que dio con el histórico real hasta el 19-11-2026

| | Oro real | Velas barajadas (3 series) |
|---|---|---|
| Pasan la corrección | 0 | 0 · 0 · 0 |
| Aciertan el 60 % o más (con 30 operaciones o más) | 162 (146 lo mantienen desde 2020) | 128 · 143 · 113 |
| Dan 60 % al año o más (sin apalancamiento) | 0 | 0 |
| Mayor t | 2,74 | 2,43 · 2,02 · 2,31 |

- **Ninguna variante pasa la corrección**, y ninguna se sostiene desde 2020. La
  de mayor ventaja (Larry Williams, 0,25 del rango, t 2,74 entre 2009 y 2019)
  perdió desde 2020 (t −0,52).
- **Un 60 % de aciertos no dice nada**: lo dan tantas variantes en el oro real
  como en las velas barajadas. Son casi todas de vuelta a la media (Connors,
  estocástico, Bollinger, Keltner): compran después de una caída y venden en el
  rebote. La de Keltner que acierta el 80 % gana en promedio +2,66 % por
  operación y pierde −5,89 %, y su peor operación perdió −20,62 % (2009-2019).
- **Ninguna da 60 % al año.** Con apalancamiento, las cinco de mayor ventaja
  tampoco llegan. Lo más que dan entre 2009 y 2019, en el mejor de sus años, es
  entre 27 % y 40 % al año, con 8 a 20 veces el capital y caídas de la cuenta de
  74 % a 92 %.

Es lo mismo que encontraron Sullivan, Timmermann y White (1999) y Bajgrowicz y
Scaillet (2012) con miles de reglas técnicas en un siglo de bolsa (ficha A13).

**Un defecto que se encontró y se corrigió en el camino.** La primera corrida
le dio a la ruptura de Larry Williams 41 % al año con un t de 11. Era mentira.
En un paseo al azar, con caminos de verdad dentro del día, daba 60 % al año, y
ahí no hay nada que ganar. La causa: los días en que se tocaban la orden de
compra y la de venta, el motor escogía un lado sin saber cuál se tocó primero.
Ahora cuenta el que peor termina el día, igual que con el stop y el objetivo.
Hay una prueba que corre unas 200 variantes de todas las familias sobre un paseo
al azar y exige que ninguna pase la corrección.

### El reto de fondeo

`py -m mercados.oro fondeo <variante>` corre el reto con las operaciones de la
variante, **arrancando cada semana desde 2020** (los años en que no se
escogió). Reglas por defecto (las del reto de dos fases de FTMO, consultadas el
20-11-2026):

- meta de 10 % y luego de 5 %;
- pérdida máxima de 5 % en un día y de 10 % en total, contando lo flotante;
- al menos 4 días con operaciones (lo que piden varias firmas; revise la suya).

Se prueba con riesgo de 0,5 %, 1 % y 2 % por operación, sin límite de tiempo y
con 21 y 42 sesiones (el plazo de 30 y 60 días que usaban varias firmas). Todo
se puede cambiar (`--meta`, `--fase2`, `--diaria`, `--total`, `--riesgo`,
`--plazo1`, `--plazo2`). Al lado sale lo mismo sobre velas barajadas: lo que da
la suerte.

Lo que dio:

- **Con el plazo de 30 y 60 días, ninguna estrategia diaria pasa** arriesgando
  0,5 % o 1 %. No alcanza a sumar el 10 % en un mes. Para lograrlo habría que
  arriesgar mucho más, y eso es lo que hace caer en la pérdida diaria.
- **Sin límite de tiempo**, las Tortugas de 55 y 20 sesiones con 1 % pasan las
  dos fases en el 35 % de los arranques, pero tardan en promedio unos 43 meses.
  Y no es mérito de la regla: su ventaja sobre la deriva desde 2020 es −1,8 % al
  año. Pasan porque el oro subió de 1.500 a más de 5.000 USD.

Según estimaciones del sector (no cifras oficiales), entre el 5 % y el 15 % de
quienes compran un reto lo pasan, y alrededor del 7 % llega a cobrar. Comprar un
reto es una decisión con plata, y es del auditor (G-47).

### Cómo se haría «en pruebas y luego en una cuenta de fondeo»

1. **Medir** con el banco (ya hecho). Si algún día una variante pasa la
   corrección y se sostiene desde 2020, ese es el único candidato.
2. **Cuenta demo**, sin plata, durante unos meses: anotar cada operación y
   compararla con lo que dice el banco. Una cuenta demo no cuesta nada y dice
   si la regla se puede seguir en la práctica.
3. **El reto**, solo si los dos pasos anteriores salen bien, y revisando antes
   las reglas de la firma (plazo, pérdida diaria, si deja operaciones abiertas el
   fin de semana o en noticias). En Colombia, la Superfinanciera ha ordenado
   suspender captaciones de personas que pedían plata para «trading» y «cuentas
   de fondeo»: antes de pagarle a cualquiera, se consulta su lista de entidades
   vigiladas.

Las estrategias de una hora o de minutos (scalping, «smart money», ruptura de
Londres…) no se pueden medir con velas diarias. Desde el 23-11-2026 se miden con
velas de 1 minuto: ver la sección 11.

## 11. Las estrategias de los videos, medidas en minutos (23-11-2026)

**Lo que pidió Yesid.** Analizar tres videos de YouTube «para aplicarlos en
nuestro agente de análisis de mercado y hacerlo aún más eficiente y
productivo»:

1. «La mejor estrategia de trading con ICT en el oro» (15 minutos). Una
   operación al día, entre las 20:00 y las 22:00 de Nueva York. Antes de las
   20:00 se marcan el último máximo y el último mínimo de 15 minutos. Cuando el
   precio barre uno de los dos, se baja a 1 minuto y se espera el cambio de
   estructura. Se entra a mercado o en el order block, con objetivo a 2 veces el
   riesgo y el stop a la entrada cuando va 1 vez a favor. El propio autor dice
   al final que no le ha hecho la prueba histórica.
2. «Cómo hacer scalping para ganar en el oro» (8 minutos, 1 minuto). Se espera
   un cambio de movimiento y el retroceso al 61,8 % de Fibonacci del impulso, y
   luego una vela de confirmación. El stop va un poco más allá de la mecha y el
   objetivo en el final del impulso. El video invita a abrir cuenta en un bróker
   con el enlace de la descripción (suele ser de afiliado; no se pudo
   comprobar).
3. «Manual del trader uniactivo XAUUSD», de Enigmatic Trading (72 minutos). No
   trae una entrada, sino una forma de leer el oro: rangos, regímenes, el dólar
   y la macro como filtros. Su base operativa es comprar después de una caída
   rápida, cuando pierde fuerza, con un stop proporcional al rango (40 puntos
   con un rango diario de 47), objetivo 1 a 1 y operaciones de 12 a 40 horas.

**El comando.** Las tres se escribieron como reglas exactas en
`mercados/oro/intradia.py`. Lo que cada video deja abierto (cuántas velas hacen
un «máximo», qué es «caer demasiado rápido») está escrito en la ficha de cada
regla. Como hay varias lecturas posibles, se prueban todas: 12 de ICT, 6 de
Fibonacci y 6 de la caída. Todas cuentan para la corrección.

```
cd C:\motor-glosas\repo
py -m mercados.oro videos "D:\USUARIO CARTERA\Documents\ORO HistData"
```

Se corre en una sesión normal, sin elevación. Con 17 años de velas de 1 minuto
tarda unos 4 minutos, y avisa paso a paso. Deja dos CSV en la carpeta del día:

- `videos_oro.csv`: una lectura por fila;
- `videos_oro_operaciones.csv`: cada operación con su fecha y su hora de Nueva
  York, para buscarla en el gráfico.

Opciones: `--solo ict|fibo|caida`, `--azar 0` (sin las velas barajadas),
`--diferencial` y `--swap`.

**El histórico de minutos.** Yahoo solo da 30 días de velas de 1 minuto. El
comando lee tres clases de archivo:

- la exportación de MetaTrader 4;
- la de MetaTrader 5 (Ver → Símbolos → Barras → Exportar);
- los archivos gratuitos de HistData (`DAT_MT_XAUUSD_M1_<año>.csv`), uno por año
  o una carpeta con todos.

La medición del 23-11-2026 se hizo con los de HistData del 15-03-2009 al
09-01-2026, 5,9 millones de velas. Se bajaron de una copia publicada en Hugging
Face (`fokan/xauusd-2009-2026`): no es la página de HistData sino una copia que
puso otra persona, pero los archivos traen la cabecera de HistData y la hora
coincide con la de Yahoo (ver abajo). Para bajarlos en el PC, en PowerShell
(unos 380 MB):

```
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'
$destino = "D:\USUARIO CARTERA\Documents\ORO HistData"
New-Item -ItemType Directory -Force $destino | Out-Null
$base = "https://huggingface.co/datasets/fokan/xauusd-2009-2026/resolve/main"
foreach ($a in @(2009..2025) + @("202601")) { Invoke-WebRequest "$base/DAT_MT_XAUUSD_M1_$a.csv" -OutFile "$destino\DAT_MT_XAUUSD_M1_$a.csv" -UseBasicParsing }
```

**La hora.** Ningún archivo dice en qué hora está, y la franja de ICT depende
de eso. El oro cierra todos los días a las 17:00 de Nueva York (hasta 2014,
a las 17:15), y el bot saca la hora de ese cierre, sesión por sesión. Con
HistData salió:

- la hora de Nueva York en 3.769 sesiones;
- una hora menos en 149, las semanas en que Estados Unidos y Europa no han
  cambiado de hora a la vez;
- 56 cierres raros (caídas de los datos) que tomaron la hora de sus vecinos.

La comprobación: las velas horarias del archivo coinciden con las de Yahoo en
la misma hora, con una correlación de 0,96. Corridas una hora en cualquier
sentido, la correlación da cerca de cero.

**Cómo se mide.** Con la vara del banco (sección 10):

- costo de 0,30 USD por onza en cada operación, y swap en las compras que pasan
  la noche;
- se escoge con 2009-2019 y se comprueba desde 2020;
- la corrección por probar 24 lecturas a la vez: t de 3,08 o más;
- dentro de una vela de 1 minuto, el stop cuenta antes que el objetivo.

Las reglas de 1 y 15 minutos se comparan con las mismas velas barajadas dentro
de cada hora. Así se conserva el precio de cada hora y se pierde el orden de
los minutos, que es lo que dicen aprovechar. La de la caída se compara con
comprar a cualquier hora con la misma salida, porque el oro subió de 900 a más
de 4.000 dólares y casi cualquier compra ganó algo.

Los resultados van en veces el riesgo (R): +2 R es ganar el doble de lo
arriesgado y −1 R es tocar el stop. Arriesgando el 1 % de la cuenta por
operación, 1 R es el 1 % de la cuenta.

**Lo que dio (17 años, 23-11-2026).** Ninguna de las 24 lecturas pasa la
corrección ni se sostiene desde 2020.

- **ICT**: entre 30 y 192 operaciones al año, según la lectura. Llegan al
  objetivo solo 25 a 28 de cada 100 (el video promete «un porcentaje de acierto
  elevado»). Entrando a mercado, hasta 2019 dejaba +0,06 a +0,10 R por
  operación antes de costos. En las velas barajadas daba +0,00 a +0,06, una
  diferencia que no se distingue de la suerte. Desde 2020 ni eso: −0,06 a
  −0,01 R aun sin costos. El stop mide apenas 1,13 a 1,27 USD, así que 0,30 de
  costo son unos 0,25 R. Después de costos queda en −0,20 a −0,26 R por
  operación, y en −0,19 a −0,27 desde 2020. Entrando en el order block, el stop
  baja a unos 0,60 USD y queda en −0,57 a −0,69 R.
- **Fibonacci 61,8 %**: entre 2.000 y 5.000 operaciones al año. Antes de costos
  da −0,01 a −0,05 R, lo mismo que en las velas barajadas: no hay nada que
  aprovechar ni sin costos. Después de costos, −0,37 a −0,94 R por operación.
  Ganan 29 a 45 de cada 100, nunca 60.
- **La caída rápida**: de 1 a 25 operaciones al año. Ganan 25 a 56 de cada 100
  (la de 25 tiene solo 12 operaciones; casi todas rondan la mitad, y el video
  habla de 55 a 60). Después de costos y swap deja −0,44 a +0,04 R por
  operación hasta 2019 y −0,09 a +0,10 desde 2020. Comprar a cualquier hora con
  la misma salida dio +0,02 y +0,07. Ninguna lectura le gana a eso: la mejor t
  es 0,43.

Esto no dice que nadie gane con estos videos. Dice que las reglas, tal como se
explican, no tienen ventaja en 17 años de datos. Las cifras son repetibles:
`py -m mercados.oro videos` con los mismos archivos da lo mismo.

**Lo que sí se rescata del video largo (para leer el contexto, no para
entrar):**

- medir el oro por rangos: el stop tiene que ser proporcional a lo que se mueve
  el oro en el plazo de la operación. El informe del día ya trae el ATR, la
  volatilidad y el «stop por ATR»;
- distinguir amplitud (cuánto va y viene) de desplazamiento (cuánto avanza en
  una dirección). Eso se puede medir, y desde el 23-11-2026 está en el informe
  del día como el régimen del oro (sección 12);
- su advertencia de que el último año es «una anomalía estadística» dentro de
  una serie más larga. Por eso el banco escoge con 2009-2019 y comprueba
  después.

## 12. El régimen del oro, con los datos reales (23-11-2026)

Cómo se lee: sección 5. Todo sale de `mercados/oro/regimen.py`, con el oro de
Yahoo del 30-08-2000 al 20-11-2026 (6.583 sesiones, ya con las fechas de
verano corregidas).

**Hoy (cierre del 20-11-2026): expansión, a la baja.**

- En el último mes el oro recorrió 1.269,60 USD sumando cada día. Es el
  36,12 % del precio: más que en el 97,2 % de los días desde el año 2000.
- Bajó 545,00 USD en neto (−13,42 %). El 42,9 % de lo que recorrió fue avance
  neto. Los cortes son 13,2 % y 28,6 %.
- Lleva 3 sesiones en expansión; antes estaba en transición.

**Lo que vino después, en la historia: nada que se distinga.** En el mes
siguiente a cada régimen, contra un día cualquiera:

| Régimen | Días (episodios) | Siguió en la misma dirección | A favor, en promedio | Eficiencia del mes siguiente | El mes siguiente, mismo régimen |
|---|---|---|---|---|---|
| Expansión | 2.181 (74) | 47,7 % | −0,12 % | 22,8 % | 31,5 % |
| Transición | 2.177 (24) | 52,0 % | +0,32 % | 23,1 % | 32,8 % |
| Normalización | 2.177 (74) | 50,6 % | +0,19 % | 24,2 % | 32,5 % |
| Un día cualquiera | | 50,1 % | +0,13 % | 23,4 % | 33,3 a 33,4 % |

- En expansión y en normalización, el veredicto de las dos preguntas es «no se
  distingue de lo normal».
- En transición es «muestra insuficiente». Esos días están tan repartidos que
  se juntan en solo 24 episodios, y para concluir hacen falta 30.
- La eficiencia del mes siguiente queda en la que da el puro azar: cerca de
  1 ÷ √21, unos 22 %.

El régimen tampoco dura. Una racha de expansión dura 3 sesiones (mediana; la
más larga, 42), una de transición 2 y una de normalización 3. Las «fases de
semanas o meses» del curso se ven en el gráfico mirando hacia atrás, pero hacia
adelante no se sostienen. Lo mismo dio la exploración con ventanas de 20, 40 y
60 sesiones y plazos de 5 a 60.

**El ejemplo del propio curso.** El autor grabó en diciembre de 2025 y mostró
en su gráfico tres fases:

1. una normalización (a la izquierda);
2. una expansión (al lado);
3. una transición «en el momento actual», con el oro en 4.460 USD.

El bot, día por día y con la historia que había cada día:

- coincide en la normalización: de mayo a agosto de 2025, el 71, 60, 78 y 52 %
  de los días;
- coincide en la expansión: el 100 % de septiembre y el 61 % de octubre;
- no coincide en la transición. Del 16 al 26 de diciembre dice expansión; el
  23-12-2025, por ejemplo, el mes había subido 10,45 % con el 67,4 % de
  eficiencia. Marca transición recién el 29 y el 30, y normalización el 31.

La diferencia tiene explicación. El autor compara con la expansión anterior;
el bot compara el último mes con 26 años de historia.

Nada de esto es una recomendación de operar o de no operar: es plata, y es
decisión de Yesid (G-47).

## 13. Lo que todavía no hace

- La relación con el dólar australiano (FBS, pág. 14) y los flujos diarios de
  los ETF de oro: faltan esas series.
- Las estrategias de minutos de FBS y LiteFinance: el comando `videos` ya puede
  medirlas, pero falta escribirlas como reglas.
- El calendario de noticias (IPC, empleo, Reserva Federal) en el bot de
  Python. El script de TradingView lo trae desde el 09-12-2026 (sección 19,
  «Las noticias y la frase «Ahora»»).
- Correr solo cada mañana: es una tarea programada, y esa decisión es del
  auditor (G-14).
- El «planificador»: que el auditor escriba su entrada, su stop y su objetivo
  y el bot le diga con qué frecuencia se tocó primero el objetivo en la
  historia. Se le propuso el 20-11-2026; falta que lo confirme.

## 14. El script de TradingView «Oro PRO» (30-11-2026)

Lo pidió Yesid el 30-11-2026, con el Editor de Pine abierto: «CREA UN SCRIP ULTRA
MEGA COMPETENTE QUE ME AYUDE ANALIZAR EL MERCADO DE ENTRADAS Y SALIDAS CON SUS TP
Y SL VERSION PREMIUM».

- **El script:** `mercados/oro/tradingview/oro_pro.pine` (Pine Script v6, en
  español).
- **Su réplica en Python:** `mercados/oro/tradingview/replica.py`. Hace las mismas
  cuentas para probarlas con casos armados (`tests/test_mercados/test_oro_tradingview.py`)
  y medirlas en la historia.

### Cómo se pone en TradingView

1. Abra el gráfico del oro (XAUUSD de Tickmill) y, abajo, el **Editor de Pine**.
2. Borre lo que haya (Ctrl+A y Supr) y pegue el archivo completo.
3. **Guardar** (con el nombre «Oro PRO») y **Añadir al gráfico**.
4. En la rueda del indicador se ajustan la cuenta (saldo y % de riesgo), el
   spread, el disparador, los filtros, el stop y los objetivos.
5. Para las alertas: **Alerta** → condición «Oro PRO». Con la opción «Cualquier
   llamada a la función alert()», cada entrada llega con su SL, sus tres TP y el
   lote; también están las alertas de compra, venta, objetivo y stop.

### Qué hace y qué no

| Sí | No |
|---|---|
| Marca las entradas de una regla: un disparador (Supertrend, cruce de EMA, MACD o ruptura) que pasa los filtros encendidos (EMA 200, tendencia en 15 minutos, ADX, RSI y horario de 8:00 a 12:00 de Nueva York). El ADX viene apagado desde el 01-12-2026 | **No predice el precio ni da órdenes**: una señal es lo que dice una regla |
| Pone el stop (por ATR o por el último mínimo o máximo) y tres objetivos en múltiplos del riesgo (1R, 2R y 3R), con cierre parcial, stop a la entrada después del TP1 y al TP1 después del TP2 | **No repinta**: decide al cierre de cada vela, y la temporalidad mayor usa su última vela cerrada |
| Calcula el lote para el % de riesgo escogido (1 lote = 100 onzas) y avisa cuando el lote mínimo obliga a arriesgar más | No opera solo ni se conecta al bróker |
| Lleva la cuenta de todas las señales del gráfico con el spread: operaciones, ganadoras, factor de ganancia, promedio por operación, total en USD con los lotes reales y peor racha | No garantiza que lo que funcionó en el gráfico vuelva a funcionar |

Los supuestos de la cuenta (los mismos en el script y en la réplica):

- Entra al cierre de la vela de la señal y paga el spread una vez.
- Desde la vela siguiente revisa, en este orden, el fin del horario, el stop y
  los objetivos.
- Si una vela toca el stop y un objetivo, cuenta el stop.
- Un stop movido vale desde la vela siguiente.

### Lo que dio en 17 años con los valores de fábrica

Se midió el 30-11-2026 con la réplica, sobre HistData (oro al contado, de 2009 a
enero de 2026). Esos valores todavía llevaban el filtro del ADX. R es lo que se
arriesga en cada operación, y el resultado ya descuenta el spread de 0,08 USD.

| Gráfico | Operaciones | Ganadoras | Factor de ganancia | Promedio por operación | Antes del spread |
|---|---|---|---|---|---|
| 1 minuto, 2009-2019 | 3.047 | 46,8 % | 0,74 | −0,154 ± 0,040 R | −0,044 R |
| 1 minuto, desde 2020 | 1.481 | 47,5 % | 0,85 | −0,080 ± 0,057 R | −0,022 R |
| 5 minutos, 2009-2019 | 675 | 47,0 % | 0,83 | −0,090 ± 0,080 R | −0,041 R |
| 5 minutos, desde 2020 | 369 | 49,6 % | 1,03 | +0,016 ± 0,112 R | +0,043 R |

- **En 1 minuto perdió todos los años de 2009 a 2024.** Solo 2025 terminó
  arriba, con +14,7 R. Ahí el spread pesa más porque el stop es más corto: a
  precios de hoy, la mediana es de 2,69 USD por onza en 1 minuto y de 5,73 en 5
  minutos.
- **En 5 minutos, desde 2020, quedó en tablas:** el promedio no se distingue de
  cero.
- **Con una cuenta de 100 USD y el lote mínimo** (0,01 = 1 onza), cada operación
  arriesga lo que mida el stop: unos 2,7 USD en 1 minuto y 5,7 en 5 minutos, o
  sea el 2,7 % y el 5,7 % de la cuenta, no el 1 %. La peor caída acumulada
  desde 2020 fue de 142 R en 1 minuto y de 31 R en 5 minutos, más que toda la
  cuenta en los dos casos.
- **Con los valores de fábrica el script no tiene ventaja medida.** Sirve para
  ver lo que dice la regla y para probar otras combinaciones con su tabla. Una
  combinación que Yesid escoja se puede medir aquí en 17 años con la réplica, en
  menos de un minuto (`replica.senales` y `replica.simular`).

**Desde el 01-12-2026 el ADX viene apagado** en el indicador, en la estrategia y
en la réplica. Yesid preguntó por qué la estrategia «nunca hace entradas» y
después pidió: «quítele el ADX para que entre más». Con los cuatro filtros, el
Supertrend daba la vuelta muchas veces, pero en ese minuto casi siempre fallaba
alguno: la tendencia de 15 minutos, el ADX o la EMA 200. Sin el ADX, en 1 minuto
y con el spread:

| Periodo | Entradas por día | Días sin entradas | Ganadoras | Promedio por operación | Antes del spread |
|---|---|---|---|---|---|
| 2009-2019, con el ADX | 1,09 | 31,4 % | 46,8 % | −0,154 ± 0,040 R | −0,044 R |
| 2009-2019, sin el ADX | 2,57 | 4,6 % | 47,2 % | −0,146 ± 0,026 R | −0,030 R |
| Desde 2020, con el ADX | 0,95 | 35,9 % | 47,5 % | −0,080 ± 0,057 R | −0,022 R |
| Desde 2020, sin el ADX | 2,45 | 5,5 % | 48,2 % | −0,063 ± 0,036 R | −0,003 R |

- **Entra unas 2,5 veces más.** Casi no hay días sin entrada.
- **Por operación sigue perdiendo lo mismo**, porque las diferencias caben en el
  margen. Al entrar más, pierde más en total: desde 2020, −241 R contra −118 R.
- **Con 7.000 USD y el 1 % de riesgo**, eso son unos 11 USD por día en promedio,
  contra unos 5 con el ADX. La medición de nueve versiones más está en la
  bitácora del 30-11 (sección 10).

### La versión «estrategia», para el Probador de estrategias

Yesid la pidió el mismo 30-11: «sí, arme la versión estrategia». Es
`mercados/oro/tradingview/oro_pro_estrategia.pine`: las mismas señales, filtros,
stop y objetivos que el indicador, pero las órdenes las llena el simulador de
TradingView. El **Probador de estrategias** (abajo del gráfico) muestra la curva
de la cuenta, la peor caída y la lista de cada operación.

**Cómo se pone:**

1. En el Editor de Pine, abra un script nuevo.
2. Borre lo que trae, pegue el archivo y guárdelo como «Oro PRO Estrategia».
3. Póngalo en el gráfico con **Añadir al gráfico**.

**Lo que cambia frente al indicador, para parecerse a una cuenta de verdad:**

- **El lote va en pasos del lote mínimo** (0,01 lote = 1 onza). Si no alcanza
  para partirlo en tres, toda la operación sale en un solo objetivo: TP2 de
  fábrica, y se escoge en los ajustes. Con 100 USD casi siempre pasa eso, porque
  en la cuenta real tampoco se puede cerrar una parte de 0,01 lote.
- **El spread se cobra como comisión:** 0,04 USD por onza en cada orden, o sea
  0,08 ida y vuelta.
- **La cuenta de partida:** capital inicial de 100 USD y margen del 1 %
  (apalancamiento 1:100). El apalancamiento real de la cuenta de Yesid no se
  conoce; las tres cosas se cambian en Configuración → Propiedades.
- **Si una vela toca el stop y un objetivo,** el simulador decide el orden según
  la apertura de la vela. El indicador contaba siempre el stop.
- **El fin del horario** cierra al cierre de la primera vela fuera del horario.
  El indicador cerraba a su apertura.

Lo que muestra el Probador es lo que habría pasado en las velas cargadas, no lo
que va a pasar. En 1 minuto esas velas cubren pocos días, según el plan.

**El capital del Probador:** el 30-11 TradingView le puso 7.000 USD a la
estrategia, aunque el código dice 100 (en el Probador salía «7K USD»). Se cambia
en ese botón o en Propiedades → Capital inicial.

**Las alertas de la estrategia** (01-12-2026, «sí, arme las alertas en
TradingView»):

- **Qué avisan:** cada entrada (precio, SL, TP1, TP2, TP3, lote y lo que
  arriesga) y cada salida (en qué objetivo o stop, a qué precio y con qué
  resultado). Van en un solo aviso al cierre de la vela.
- **Cómo se crean:**
  1. Clic en Alerta.
  2. En la condición, «Oro PRO E» → «Solo llamadas a la función alert()».
  3. Marque «Notificar en la app» y, si quiere, el correo.
  4. Clic en Crear.
  El mensaje lo arma el script.
- **Corren en los servidores de TradingView** aunque el PC esté apagado, y
  solo suenan con velas nuevas.
- **Si se cambia el script o sus ajustes,** la alerta se borra y se crea otra
  vez.
- **No mandan órdenes.** La orden la pone una persona: desde el gráfico, con la
  cuenta de Tickmill conectada a TradingView, o en la cuenta de práctica.
- **Para que opere sola desde TradingView,** hace falta un plan de pago (los
  webhooks empiezan en Essential) y un servicio intermedio. El robot de
  MetaTrader 5 de la sección 16 lo hace gratis.
- **El plan Basic no deja crear alertas técnicas.** El 01-12 TradingView
  respondió «No se pudo guardar la alerta» y «tiene un límite de 0 alertas
  técnicas en su plan». Las de una estrategia son técnicas: hace falta
  Essential (20 alertas) o más. Mientras tanto, los avisos al celular los manda
  gratis el robot de MetaTrader 5 (sección 16).

### La cuenta de práctica (Paper Trading)

Yesid la conectó el 30-11-2026 a las 4:43 p. m., con 100.000 USD de práctica.

- **El script no la opera solo.** TradingView no deja que una estrategia de Pine
  mande órdenes a la cuenta de práctica: el Probador simula por su lado. Las
  órdenes de práctica se ponen a mano.
- **Para copiar una señal tal como la cuenta la regla:**
  1. La señal sale al cierre de la vela. La etiqueta del indicador «Oro PRO» (y
     su alerta) trae la entrada, el SL y los tres TP.
  2. En el panel de órdenes: **Mercado** y **Unidades 1**. Una unidad es una
     onza, o sea 0,01 lote de Tickmill.
  3. Se encienden **Stop Loss** y **Take profit**, con «Precio», y se escriben
     el SL y el TP2 de la etiqueta. Con una unidad no hay cierre parcial, y la
     estrategia saca todo en el TP2.
  4. Si el precio toca el TP1, el stop se pasa a la entrada, como hace la regla.
  5. A las 12:00 la regla cierra lo que siga abierto.
- **Para que se parezca a la cuenta de 100 USD:** se reinicia la cuenta de
  práctica con 100 USD, si TradingView deja escoger el saldo. En la captura,
  una unidad pedía 72,55 USD de margen (50x), así que con 100 USD cabe una sola.
- **El reloj del gráfico:** en la captura iba en UTC+1, seis horas adelante de
  Bogotá. Se cambia haciendo clic en la hora de abajo a la derecha del gráfico
  y escogiendo «(UTC-5) Bogotá». Así coincide con Nueva York hasta el 14-03-2027.
  El horario del script no cambia, porque se calcula en hora de Nueva York.

### Límites

- **Aquí no se puede compilar.** TradingView compila en sus servidores. La
  sintaxis se revisó con un analizador de Pine (pynescript) y la lógica con la
  réplica. Si al guardar TradingView marca un error, se copia el mensaje y se
  corrige.
- **La réplica cubre el stop por ATR**, que es el de fábrica. El stop por mínimo
  o máximo solo está en el script.
- **La tabla del gráfico mide solo las velas que TradingView carga.** En 1 minuto
  son pocos días, según el plan, y con pocas operaciones el resultado es suerte.
  Por eso la medición larga se hace con la réplica.

## 15. Las estrategias de internet, medidas (01-12-2026)

Yesid pidió buscar en internet «si hay más estrategias rentables». Las que
tienen respaldo, medidas en HistData (2009-2026) y en los precios reales de
compra y venta de Dukascopy (velas de 1 hora, 2021-2026); pb = 0,01 %:

| Estrategia | De dónde sale | Lo que dio aquí |
|---|---|---|
| Comprar de noche (18:00 a 3:00 de Nueva York, lunes a jueves) | Blose y otros (2018); una tesis de la CBS; la única regla que sobrevivió a 49.000 pruebas en mql5 | HistData: +3,4 pb (2009-2019) y +6,8 pb (2020-2026). Con compra y venta reales: +1,2 pb (t 0,7) |
| Comprar de noche desde las 19:00 | La misma, sin la hora de la reapertura | +1,9 a +3,0 pb por noche si el spread es de 0,08; con 0,50 desaparece |
| Impulso de 12 meses (diario) | Moskowitz, Ooi y Pedersen (2012) | No le gana a comprar y mantener (t 0,4 en 2009-2019) |
| La primera media hora predice la última | Gao y otros (2018), en acciones | Negativo en el oro (t −1,9 y −1,5) |
| Ruptura del rango de apertura | Muchos blogs | Las pruebas largas con costos no le encuentran ventaja |

- **El spread de la reapertura** (18:00) es de 1,5 a 1,9 USD en Dukascopy. Por
  eso la primera hora, que es la que más sube en las velas, no se puede cobrar.
- **De 19:00 a 3:00** quedan unos +2 a +3 pb por noche, más o menos 1 USD por
  onza a precios de hoy. Solo sirve si el spread de Tickmill a esa hora es de
  0,20 o menos. Eso se mide en la cuenta demo.
- **Ninguna tiene una ventaja segura después de costos.** El detalle está en la
  bitácora del 01-12 (`bitacora/2026-12-01_1504_oro-estrategias-de-internet-…`).

## 16. El robot para MetaTrader 5, en cuenta demo (01-12-2026)

Lo pidió Yesid el 01-12: «sí, arme el robot para MetaTrader 5 en demo». Es
`mercados/oro/metatrader/OroBot.mq5`, un asesor experto (EA) para la cuenta de
Tickmill.

**Las tres reglas** (cada una se enciende en «1 · Qué opera»; de fábrica van
la Noche y la Ruptura):

- **Noche:** compra a las 19:00 de Nueva York y vende a las 3:00, de lunes a
  jueves.
  - Lote fijo (0,01 de fábrica) y stop de emergencia a 30 USD.
  - Si a las 19:00 el spread pasa de 0,30, espera hasta 30 minutos. Si no
    baja, ese día no entra y lo anota.
- **Ruptura** (desde el 01-12-2026): la regla del video 1, en velas de 1 hora.
  Está en la sección 17.
- **Oro PRO:** la regla del script de TradingView, con los mismos valores de
  fábrica (el ADX apagado).
  - Calcula los indicadores igual que TradingView y que la réplica.
  - Cuando el lote alcanza, abre tres posiciones, una por objetivo. Después
    del TP1 pone el stop en la entrada, y después del TP2, en el TP1.

**Las protecciones:**

- **En una cuenta real no abre nada.** «Permitir cuenta real» viene en falso
  (G-66).
- **Pérdida máxima del día** (200 USD de fábrica): al llegar ahí cierra lo suyo
  y no abre nada más hasta las 17:00 de Nueva York.
- **El interruptor «Activo»,** el spread máximo para entrar, y solo opera en un
  gráfico de oro.

**Los archivos,** en `MQL5\Files\OroBot` (en MetaTrader: Archivo → Abrir
carpeta de datos):

- `operaciones.csv`: cada entrada y salida, con el spread y el motivo;
- `spread.csv`: el precio de compra y de venta cada 5 minutos;
- `senales.csv`: cada vuelta del Supertrend en el horario, con sus filtros y
  por qué entró o no;
- `ruptura.csv`: cada orden de la Ruptura (nivel y ATR), cuándo venció,
  cuándo entró y cuándo no entró por el spread.

**Cómo se pone** (sesión normal de Windows, sin administrador):

1. En MetaTrader 5, con la cuenta demo de Tickmill, vaya a Archivo → Abrir
   carpeta de datos → `MQL5` → `Experts`, y copie ahí `OroBot.mq5`.
2. Abra MetaEditor (F4), abra `OroBot.mq5` y compílelo (F7). Debe decir «0
   errores». Si sale alguno, se copia el mensaje y se corrige.
3. En MetaTrader, en el Navegador → Asesores expertos → OroBot (si no
   aparece, clic derecho → Actualizar). Arrástrelo a un gráfico de XAUUSD, de
   cualquier temporalidad.
4. En la ventana que se abre:
   - en «Común», marque «Permitir trading algorítmico»;
   - en «Parámetros de entrada», deje encendidas las reglas que quiera (de
     fábrica: Noche y Ruptura).
5. El botón «Trading algorítmico» de la barra de arriba debe quedar en verde.
   El panel del robot sale arriba a la izquierda del gráfico.
6. En la pestaña «Expertos», abajo, debe salir «OroBot listo… Nueva York …».
   Confirme que esa sea la hora de Bogotá, que es la misma de Nueva York hasta
   el 14-03-2027.
7. Para la noche, el PC y MetaTrader tienen que quedar prendidos de 19:00 a
   3:00. La Ruptura opera a cualquier hora, así que para ella tienen que quedar
   prendidos todo el día. Si no, el robot tiene que ir en un servidor (VPS).

**Los avisos al celular (gratis).** El robot avisa por la app de MetaTrader 5:

- cada entrada, con el SL y los TP;
- cada salida, con su resultado;
- cuando la noche no entra por el spread;
- cuando llega la pérdida máxima del día.

Para activarlos:

1. Instale en el celular la app MetaTrader 5.
2. En la app, en Ajustes → Mensajes, anote el **MetaQuotes ID**.
3. En el MetaTrader 5 del PC, vaya a Herramientas → Opciones → Notificaciones,
   marque las notificaciones push, escriba el MetaQuotes ID y dé «Prueba».
4. Al poner el robot, el primer aviso dice «OroBot · listo en la cuenta DEMO…».
   Se apagan con el ajuste «Avisar al celular».

**¿Y el robot en el MetaTrader del celular? No se puede** (lo preguntó Yesid
el 09-12-2026). La app del celular no corre robots (asesores expertos):
OroBot corre en el MetaTrader 5 de un computador con Windows o de un servidor
(VPS). Desde el celular sí se puede:

- recibir los avisos de arriba;
- ver la cuenta demo y sus operaciones, entrando a la misma cuenta;
- cerrar una operación a mano.

Para que el robot siga con el PC apagado hay que alquilar un servidor:

- **El de MetaQuotes** (hosting virtual). Se alquila desde el MetaTrader 5 del
  PC: en el Navegador, clic derecho sobre la cuenta (en inglés, «Register a
  Virtual Server»). Es por un mes como mínimo. El 09-12-2026 su página decía
  unos 15 USD por un mes, y menos por mes en los planes largos; el precio que
  vale es el que muestra el terminal al alquilar. OroBot sí se puede subir,
  porque no usa DLL. Pero:
  - allá no hay acceso a los archivos, solo a los registros, así que los CSV
    de la demo no se podrían bajar (se deduce de sus reglas; no se probó);
  - cuando se cambia un ajuste en el PC, hay que volver a pasarlo al servidor;
  - no se encontró si acepta cuentas demo ni si manda los avisos al celular.
- **Otro servidor Windows** alquilado, con MetaTrader 5 instalado como en un
  PC. Ahí sí se ven los archivos.

Fuentes: [MQL5](https://www.mql5.com/en/blogs/post/777309) y
[Axi](https://help.axi.com/en-GB/axiv2--axicorp-prod/article/2h1Bj94Q-can-i-use-indicators-and-expert-advisors-on-the-android-mt5-app)
(el celular no corre robots); los
[planes](https://www.mql5.com/en/vps/forex-plans) y las
[reglas](https://www.mql5.com/en/vps/rules) del hosting de MetaQuotes.

**Lo que mide la demo:**

- **El spread real de Tickmill a las 19:00** (`spread.csv`). Si pasa de 0,20,
  la noche no tiene ganancia.
- **La hora del servidor** (debería ir 7 horas adelante de Nueva York) y que la
  noche no pague swap.
- **Que las vueltas de `senales.csv` coincidan con las de TradingView.** La
  venta del 01-12 a las 10:00 no cuadró con la réplica.

**Límites:**

- **Aquí no se pudo compilar**, porque MetaTrader no corre en este contenedor.
  Las pruebas (`tests/test_mercados/test_oro_metatrader.py`) revisan las
  salvaguardas, los valores de fábrica frente a la réplica y el cálculo del
  horario de verano de Estados Unidos.
- **El stop movido** se pone en cuanto sale el objetivo. En TradingView y en la
  réplica vale desde la vela siguiente.
- **En una cuenta de neteo** (una sola posición por símbolo), una regla no
  entra mientras otra tenga una posición abierta, para que no se mezclen. Las
  cuentas de Tickmill suelen ser de cobertura, y ahí no aplica.

## 17. La regla «Ruptura» del video 1, comprobada y en el robot (01-12-2026)

Lo pidió Yesid el 01-12: «sí, compruébelo y agréguelo al script». La regla
sale del video 1. Al autor se la encontró un programa que busca estrategias
(StrategyQuant), probando miles de reglas con el oro de 2018 a 2024.

**La regla** (velas de 1 hora, solo compras):

1. La VWAP de 11 velas: el promedio del precio típico de cada vela.
2. Cuando la VWAP lleva 2 velas cayendo, queda una orden de compra en el
   máximo de las últimas 30 velas. Se renueva mientras la VWAP siga cayendo. Si
   en 8 velas el precio no la toca, se borra.
3. El stop va a 1,1 ATR de 200 velas debajo de la entrada.
4. En cada vela nueva, si va ganando, el stop sube a la apertura menos 0,8.
5. Sale de tres maneras:
   - con el stop;
   - en la apertura de la 5.ª vela;
   - el viernes a las 16:00 de Nueva York, para no pasar el fin de semana.

**Lo que dio.** Se mide en R: 1 R es lo que se arriesga en cada operación. Con
1 % de riesgo sobre 7.000 USD, 1 R son 70 USD.

| Prueba | Operaciones | Por operación | Factor de ganancia |
|---|---|---|---|
| HistData 2009-2017, años que el programa del autor **no vio** | 664 | +0,18 R (t 3,9) | 1,53 |
| HistData 2018-2024, los años con que la buscó | 531 | +0,17 R | 1,55 |
| Dukascopy, precios reales de compra y venta, 2021-2026 | 453 | +0,14 R (t 2,6) | 1,43 |
| Dukascopy, desde que se grabó el video (16-04-2025) | 113 | +0,17 R (t 1,9) | 1,66 |
| Dukascopy con 0,10 USD de deslizamiento | 453 | +0,10 R (t 2,0) | 1,31 |

HistData no trae el precio de compra y el de venta por separado: se le cobró
un spread fijo de 0,08. Dukascopy sí los trae, minuto a minuto.

- **La prueba que más pesa** es la de los años que el programa no vio. Si se
  prueban miles de reglas, alguna gana por suerte en los años con que se buscó.
  En 2009-2017 y desde abril de 2025 esta también ganó.
- **Ganó 17 de 18 años** en HistData (2016 dio −0,8 R) y 5 de 6 en Dukascopy
  (2021 dio −0,1 R).
- **La peor caída fue de 12 R** en HistData y de 9 R en Dukascopy, con hasta 9
  pérdidas seguidas. Uno de cada tres meses termina en pérdida. Con 1 % de
  riesgo, se puede perder del 9 % al 12 % de la cuenta antes de recuperarse.
- **En plata:** son unas 75 operaciones al año. Con los precios reales dio +10
  R al año en promedio, unos 700 USD con 7.000 de capital, con años de casi
  cero.
- **Hay que verla minuto a minuto.** Con velas de 1 hora no se sabe si el
  precio tocó el stop antes o después de comprar. Contando siempre lo peor
  pierde (−0,49 R), por eso se midió minuto a minuto.
- **El spread pesa, pero un tope de spread la daña.** En Dukascopy, la mitad de
  las entradas tuvieron un spread de 0,39 o más. Con el tope de la noche
  (0,30), el robot espera a que el spread baje y para entonces el precio ya se
  fue: la regla pierde (−0,01 R). Con 0,60 gana menos (+0,09 R). Por eso la
  Ruptura tiene su propio tope, 1,50, que solo frena la reapertura de las 18:00.
- **La VWAP con volumen,** como en el video, dio +0,10 R en vez de +0,14 R. Se
  dejó sin volumen, que es la versión que se midió en los 17 años. En el
  robot y en TradingView se puede encender.

**Dónde está:**

- **La referencia en Python:** `mercados/oro/ruptura.py`. Las cifras de arriba
  salen de ese código, y sus 13 pruebas están en
  `tests/test_mercados/test_oro_ruptura.py`.
- **El robot:** `OroBot.mq5`, regla «Ruptura», encendida de fábrica y en
  demo.
  - No deja la orden en el bróker: la vigila y compra cuando el precio de
    compra (ask) toca el nivel.
  - Deja `ruptura.csv` con cada orden, cada vencimiento y cada entrada.
  - Avisa al celular cada entrada y cada salida.
- **TradingView:** `mercados/oro/tradingview/oro_ruptura_estrategia.pine`.
  - Va en un gráfico de oro de 1 hora y se pone igual que el de la sección 14.
  - El Probador de TradingView no ve lo que pasa dentro de la vela de 1 hora;
    eso lo da la «lupa de barras» de los planes pagos. Por eso sus cifras
    pueden salir distintas de las de arriba.

**Los videos del 01-12, todos:**

| Video | Qué trae | Lo que dio aquí |
|---|---|---|
| 1 · StrategyQuant | La Ruptura | La primera regla que gana en años que no se usaron para encontrarla (arriba) |
| 2 · SimpleFX | Pivote y cruce de la EMA 12, en 5 minutos | Pierde: entre −0,07 y −0,09 R por operación |
| 3 · GLD | Compra tras una caída de 0,75 % con el RSI de 3 en su mínimo | +92 pb por operación, pero entrar al azar los mismos días da +58 pb: gana porque el oro subió |
| 4 · Qué es el trading | Criptomonedas y BingX; sin regla | De 7 a 9 de cada 10 pierden. Recomienda no usar apalancamiento alto y tener un tope de pérdida del día; el robot ya lo tiene (200 USD) |
| 5 · Interactive Brokers | Cómo abrir la cuenta y comprar acciones; sin regla | Antes de poner plata real, verificar quién regula al bróker. Para Tickmill: qué entidad lleva la cuenta, [entidad de Tickmill de la cuenta] |
| 6 · Cómo usar Claude | Rol, contexto, tarea y formato; pedir la fuente de cada dato; proyectos con instrucciones fijas | Este repositorio ya trabaja así: CLAUDE.md, la bitácora y las decisiones del auditor |

## 18. ¿Por qué casi no aparecen patrones en el oro? (01-12-2026)

Yesid preguntó el 01-12: «si el mercado de oro no es como boom o crash si no
es un mercado que se mueve por noticias o cosas reales cómo es que en 17 años
[…] no identifiques ni un solo patrón». Se midió en HistData (2009-2026), en
dos mitades que no se tocan (2009-2017 y 2018-2026). Un patrón que se repite
tiene el mismo signo en las dos; pb = 0,01 %, sin costos.

**Lo que sí se repite, y mucho: CUÁNDO se mueve.**

| Patrón | Lo que se midió | ¿Se repite? |
|---|---|---|
| La hora del día | La media hora más movida (9:30) se mueve 3,9 veces lo que la más quieta | Sí: las dos mitades se parecen en 0,97 (1 = idénticas) |
| Los racimos | Después de una hora movida suele venir otra movida: correlación de 0,24 y 0,28 (t 55 y 58) | Sí |
| El dato de empleo de EE. UU. (primer viernes, 8:30) | De 8:29 a 8:44 se mueve 41 pb; los otros viernes, 15 | Sí: 2,7 veces |

**Lo que casi no se repite: HACIA DÓNDE se mueve.**

| Patrón | Lo que se midió | ¿Sirve? |
|---|---|---|
| Reversión de minutos | Lo que sube en un minuto tiende a devolver un poco en el siguiente: correlación de −0,01 y −0,02 (t de −19 y −37) | Se repite siempre, pero vale centavos por onza y el spread cuesta de 0,20 a 0,40 USD |
| La noche (19:00 a 3:00) | Casi toda la subida de 17 años pasó de noche: +10.052 pb, contra −579 pb de 8:00 a 17:00 | Con los precios reales de compra y venta quedan +1,2 pb por noche (t 0,7; sección 15) |
| El día de la semana | Viernes: +12 y +7 pb | Débil (t 2,5 y 1,5) |
| Seguir la tendencia de 20 días | 0 pb por día en las dos mitades | No |
| El día siguiente a un día muy grande | Sin un signo fijo y sin t que alcance | No |
| La dirección después del dato de empleo | Correlación de 0,13 (t 1,8) | No alcanza |
| Impulso de 1 hora, 4 horas, 1 día y 1 mes | Correlaciones entre −0,02 y +0,04 | No |
| Reversión de 1 semana | −0,03 en la primera mitad y −0,14 en la segunda (t −2,8) | Solo en una mitad: no se repite |

**Por qué:**

1. **El oro no es Boom ni Crash.** Esos índices de Deriv son sintéticos: los
   genera un programa que mete un salto cada cierto número de ticks, en
   promedio. Su patrón lo programó la empresa que los vende. El precio del oro
   lo ponen millones de personas, bancos y fondos.
2. **Las noticias mueven el precio, pero no se saben antes.** Por eso se sabe
   CUÁNDO se va a mover (8:30, la apertura de Nueva York) y no HACIA DÓNDE:
   eso depende del número que salga, y si se supiera antes ya estaría en el
   precio.
3. **Lo que se repite y paga, alguien ya lo está cobrando.** Bancos y fondos
   con computadores buscan estos mismos patrones, y operan pagando una
   fracción del spread de una cuenta como esta. Sobrevive lo que vale menos
   que el spread (la reversión de minutos) o lo que exige aguantar meses en
   rojo (la noche, la Ruptura).

**Lo que sí deja:**

- **La Ruptura** (sección 17): la primera regla que ganó en años que no se
  usaron para encontrarla, y con precios reales.
- **La volatilidad, para el riesgo:**
  - medir el stop con el ATR, como hace la Ruptura;
  - no poner un stop apretado a las 8:30;
  - no entrar justo antes de un dato.

## 19. El mapa del script: las próximas entradas y salidas posibles (02-12-2026)

Yesid, 02-12, con la captura de la estrategia en el gráfico de 1 minuto: «como
podriamos mejorar este scritp que nos de movientos o lineas de posibles
entrdas con salidas … no te limites».

La estrategia `oro_pro_estrategia.pine` trae ahora un **mapa de lo que
viene**. Va en la sección 6 de sus ajustes y cada capa se apaga sola. **El mapa
no cambia ninguna operación de la estrategia**; una prueba lo vigila. Son las
líneas de lo que harían las reglas, no órdenes ni pronósticos.

| Capa | Qué dibuja | Qué tanto creerle |
|---|---|---|
| Oro PRO | Por fuera: dónde entraría en la próxima vuelta del Supertrend, con el stop, los tres objetivos y el lote, y qué filtro la frenaría ahora (los filtros cambian en el día: «frenada ahora» no quiere decir «todo el día»). Si dice «(EMA)», ver abajo. Con una operación abierta: solo la línea de la señal contraria | La regla no tiene ventaja medida en 17 años (sección 14) |
| Vueltas frenadas | Una cruz gris donde el Supertrend dio la vuelta y la estrategia no entró. Con el mouse encima, dice qué filtro la frenó | Explica por qué no entra |
| Ruptura (velas de 1 hora) | La orden de compra pendiente, su stop y cuántas velas de 1 hora le quedan. Si el precio la toca, la compra se marca desde esa vela, con la hora del toque, porque ahí compra el robot. Si compró, su stop, que sube en la apertura de cada hora como lo sube el robot. Cómo salió y cuántos R dio lo dice el tablero «Ahora» desde el minuto de la salida y durante 4 horas más; no se dibuja, porque ya pasó. El viernes desde las 16:00 no compra, y la compra que venía sale en la apertura de esa hora | La regla con más respaldo (sección 17) |
| Noche | La franja de 19:00 a 3:00, de lunes a jueves, sombreada en morado, y la línea de la próxima compra | Con compra y venta reales queda poco (sección 15) |
| Niveles | Máximo, mínimo y cierre de ayer, apertura de hoy y el rango de la noche | Solo contexto: romper un rango no dio ventaja (sección 15) |
| El cono | Hasta dónde suele llegar el oro en la próxima hora: 68 % (rayas) y 95 % (puntos) | Medido en 17 años (abajo). Dice cuánto, no hacia dónde |
| Noticias (desde el 09-12) | Una línea ámbar en la hora de la Fed (14:00) y de los datos de EE. UU. de hoy (IPC y empleo, 8:30), con las fechas oficiales. Hasta el 09-12 era solo la línea de las 8:30 del primer viernes | Se sabe cuándo, no hacia dónde. El rato del empleo se mueve 2,7 veces lo normal (sección 18) |
| Tablero «Ahora» | Todo lo anterior en palabras, arriba a la derecha. Desde el 09-12, arriba va la frase «Ahora: …» y, después de la Noche, la próxima noticia | — |

**Cuando la entrada dice «(EMA)».** La estrategia entra en la vela que hace dar
la vuelta al Supertrend, y solo si esa misma vela cierra también del lado bueno
de la EMA de la tendencia. Si la EMA queda más allá de la línea del Supertrend,
la entrada posible es la EMA, no la línea. Ejemplo del 02-12 a las 11:42:

- el Supertrend daba la vuelta con un cierre arriba de 3.645,58 y la EMA iba en
  unos 3.646,8;
- una vela que cerrara en 3.646,00 hacía dar la vuelta al Supertrend sin comprar,
  y quedaba la cruz gris;
- una que cerrara en 3.647,00 sí compraba.

Antes el mapa ponía «frenada ahora (precio bajo la EMA)», y no era cierto del
todo: la EMA no frenaba la compra, subía el nivel.

**Dónde van las etiquetas.** Junto a la última vela. Las líneas siguen hacia la
derecha: 40 velas, que se cambian en «Largo de las líneas». Antes las etiquetas
iban al final de las líneas, y los dos tableros, que van pegados a la derecha,
las tapaban. Captura del 02-12 a las 12:00:

- el tablero de resultados tapaba los números de TP1, TP2 y TP3 de la venta
  posible;
- el tablero «Ahora» tapaba la etiqueta del máximo de ayer (3.677,41).

**Cuando dos niveles quedan muy cerca.** Las etiquetas no se montan. Las de las
entradas (Oro PRO y la Ruptura) se ponen primero y quedan en su precio exacto.
Los niveles del día van al final: si uno choca, su etiqueta se corre lo justo
hacia arriba o hacia abajo. La línea sigue en el precio y el número de la
etiqueta no cambia; solo la flechita queda un poco al lado de su línea. Captura
del 04-12 a las 10:58:

- «SL Ruptura 3.756,24» tapaba «Máx. de la noche 3.754,24», que estaban a 2 USD;
  con el arreglo, la del máximo de la noche baja 1,41 USD;
- «Máx. de ayer» (3.777,98) caía en el mismo precio que la orden de la Ruptura,
  porque la orden va en el máximo del jueves. Desde el arreglo de las 13:50 (el
  párrafo siguiente), la etiqueta de la orden ya no va en esa columna, y la del
  máximo de ayer se queda en su precio.

Pine no sabe cuánto mide una etiqueta en la pantalla. La distancia mínima es el
3,5 % de lo que recorrieron las velas, la EMA y el Supertrend en las últimas 120
velas: ese día, a las 10:57, 2,82 USD. Si en otra captura todavía se montan, se
sube ese 3,5 %.

**Si no cabe a un renglón de su línea, se junta con la etiqueta más cercana.**
Una etiqueta se corre a lo sumo un renglón (esa distancia mínima). Si ahí
tampoco cabe, su texto va en la etiqueta más cercana, separado con «·», y esa
etiqueta queda a menos de un renglón de las dos líneas. Captura del 04-12 a las
14:30:

- «Venta posible < 3.759,82», su SL y sus tres objetivos iban a 3,27 USD uno de
  otro, y la distancia mínima era de 1,76: entre dos de ellas no cabía otra;
- «SL Ruptura 3.756,24» se corrió hasta 3.748, debajo de TP3, a 8 USD de su
  línea, y «Máx. de la noche 3.754,24», hasta 3.746;
- con el arreglo se leen «TP1 3.756,55 · SL Ruptura 3.756,24» y «TP2 3.753,28 ·
  Máx. de la noche 3.754,24», cada una en el renglón de su TP.

En 5 semanas de Dukascopy (del 25-10 al 04-12), copiando lo que dibuja el
script, 7.147 de 40.769 minutos tenían alguna etiqueta a más de un renglón de
su línea. La peor fue «Apertura de hoy», a 20 USD (04-12, 9:24). Casi siempre
eran niveles del día cerca de otros: la apertura de las 18:00, el cierre de las
16:59 y el máximo de la noche. Con el arreglo, en esos minutos la etiqueta más
cercana lleva un texto de más (6.798 minutos), dos (332) o tres (17).

**La etiqueta de la orden de la Ruptura va encima de su línea, a la izquierda
de la última vela.** La orden va en el máximo de las últimas 30 velas de 1 hora:
arriba, donde está el tablero «Ahora». En la captura del 04-12 a las 13:50, de
«Ruptura: compra si toca 3.777,98 · vale 4 velas de 1 h» solo se leía «Ruptura:
compra si». La etiqueta mide unos 225 píxeles, y junto a la última vela solo
quedaban 84 antes del tablero.

- Mientras la orden espera, ninguna vela pasó de ese precio. A las 13:49, la más
  alta de las últimas 120 fue 3.773,18 (a las 12:24). Encima de la línea y a la
  izquierda de la última vela no hay velas que tapar, y el tablero queda lejos.
- Lo mismo pasa con «Ruptura: comprada desde…», si el precio no ha vuelto a
  pasar de la entrada.
- Si alguna de las últimas 120 velas pasó del precio, la etiqueta va en la
  columna, como las demás, para no tapar esas velas. Antes le pasaba a la orden
  cuando se tocaba en la hora que corre (en 5 semanas de Dukascopy, 8 horas: 228
  de 26.779 minutos con la orden en el mapa). Desde el arreglo de las 14:30, la
  vela que la toca ya marca la compra, así que la orden siempre va encima.

**La Ruptura tocada en la hora que corre se marca al momento.** El robot de
MetaTrader compra en cuanto el precio toca la orden, sin esperar a que cierre la
hora. El script, en cambio, sabía de la compra al cierre de la hora. Captura del
04-12 a las 14:30:

- el mapa decía «Ruptura: compra si toca 3.777,98 · vale 3 velas de 1 h», y el
  tablero, «orden en 3.777,98 · vale 3 h»;
- el precio iba en 3.783,88: la orden se había tocado a las 14:09, en una vela
  que subió de 3.773,72 a 3.783,40 (Dukascopy).

Ahora el script mira el máximo de la hora que corre. Desde la vela que toca la
orden, el mapa dice «Ruptura: comprada desde 3.777,98 (tocó a las 14:09)» con su
SL, y el tablero, «compró 3.777,98 a las 14:09 · stop 3.756,24». La entrada y el
stop son los de la regla: la orden, o la apertura de la hora si abrió más
arriba, y 1,1 ATR de 200 velas de 1 hora debajo. Si en esa misma hora toca el
stop, el tablero dice «compró … a las … y salió en el stop» y el mapa no la
dibuja. En 5 semanas de Dukascopy la orden se tocó a mitad de hora 8 veces: el
mapa lo dijo entre 2 y 55 minutos tarde, y en ninguna se tocó el stop en esa
misma hora.

**La compra de la Ruptura: el stop que sube y la salida, al momento.** En la
apertura de cada hora, el robot sube el stop a esa apertura menos 0,8 USD, si
va ganando. Con ese stop, la compra puede salir antes de que cierre la hora. El
script, en cambio, lo sabía al cierre. Captura del 04-12 a las 15:22:

- el mapa decía «Ruptura: comprada desde 3.777,98» y «SL Ruptura 3.756,24», y el
  tablero, «comprada desde 3.777,98 · stop 3.756,24»;
- con horas en punto, como las del robot, la hora de las 15:00 abrió en
  3.784,55, y el stop subió a 3.783,74;
- en ese mismo minuto el precio bajó a 3.783,56 (Dukascopy): la compra salió en
  3.783,74, con +5,76 USD por onza (+0,26 R).

Ahora el mapa dibuja el stop de la hora que corre. Si la compra sale, desde ese
minuto el mapa ya no la dibuja, y el tablero dice «salió en el stop … a las …»
con su resultado en R. En TradingView ese día dijo «salió en el stop 3.784,96 a
las 15:03 (+0,32 R)», porque allí la hora empieza en el minuto 2: ver «Las horas
de la Ruptura en TradingView no son las del robot», más abajo. Si sale en la
apertura, el tablero lo dice desde el primer minuto de la hora: «salió a las 5
velas a …» o «salió el viernes a …».

En 5 semanas de Dukascopy (del 25-10 al 04-12), las 8 compras salieron en la
hora siguiente a la de la entrada: con un stop tan pegado (0,8 USD), casi
siempre pasa. El mapa lo dijo entre 55 y 60 minutos tarde (59 en promedio; la
del 04-12, a las 16:00). En 6 de ellas, el stop ya había subido, en promedio 29
USD más arriba del que mostraba el mapa (el que más, 43,51).

**La regla del viernes.** El robot y la regla en Python (`ruptura.py`) no
compran en la última vela del viernes (de 16:00 a 17:00 de Nueva York), y la
compra que venía sale en su apertura, para no pasar el fin de semana abierta.
El mapa no tenía esa regla: habría seguido mostrando la compra abierta durante
el fin de semana. En esas 5 semanas no pasó ninguna vez, pero ahora el mapa la
tiene. Ese rato, la orden pendiente dice «Ruptura: orden en … · el viernes
desde las 16:00 no compra», y el tablero, «orden en … · el viernes ya no
compra».

En TradingView esa última vela es la de las 16:02 (ver «Las horas de la Ruptura
en TradingView no son las del robot», más abajo). Hasta el 04-12, el mapa
contaba el viernes desde el minuto de las 16:00, y la regla del script, desde
esa vela: a las 16:00 y a las 16:01 el tablero decía que ya no compraba, y la
regla todavía podía comprar. Lo encontró el banco de pruebas (más abajo) en
semanas armadas. Ahora los dos cuentan desde la vela de 1 hora.

**La compra que sale en el stop en la misma hora del toque.** La regla de 1 hora
no ve los minutos. Si la hora del toque cierra arriba del stop, la sigue dando
por comprada, aunque a mitad de hora el precio haya tocado el stop y el robot ya
haya salido. Hasta el 04-12, desde la hora siguiente el tablero volvía a decir
«comprada desde …». Ahora dice «salió en el stop 3.756,24 a las 14:15 (−1,00 R)»
(ejemplo) mientras la regla la siga dando por comprada, y hasta 3 horas después
de que la cierre. En las 5 semanas de Dukascopy no pasó; lo encontró el banco en
semanas armadas con saltos de precio.

**Las horas de la Ruptura en TradingView no son las del robot.** En Tickmill,
TradingView arma las velas de 1 hora desde que abre la sesión, a las 18:02 de
Nueva York: van del minuto 2 de una hora al minuto 2 de la siguiente. El robot
de MetaTrader usa horas en punto. Captura del 04-12 a las 16:21 (precios de
Dukascopy):

- el tablero decía «salió en el stop a 3.784,96 (+0,32 R)»: la hora de las
  15:02 abrió en 3.785,60, el stop subió a 3.784,80 (3.784,96 en TradingView) y
  el precio lo tocó a las 15:03;
- con horas en punto, la de las 15:00 abrió en 3.784,51, y el stop de 3.783,71
  se tocó en ese mismo minuto: +0,26 R. Es lo que se dijo a las 15:22, y lo que
  debió hacer el robot (lo dice Claude sin ver MetaTrader).

En 5 semanas de Dukascopy (del 25-10 al 04-12):

| | Horas de TradingView (desde el minuto 2) | Horas en punto (las del robot) |
|---|---|---|
| Compras | 10 | 8 |
| Resultado sumado | +1,86 R | +1,03 R |

Las 8 compras de las horas en punto también salen con las de TradingView, con la
misma entrada, pero todas salen a otro precio (el ATR, y con él el stop, también
cambia un poco); 6, con otro resultado en R. Las 2 de más (domingo 08-11 a las
20:02 y miércoles 02-12 a las 8:02) solo salen con las horas de TradingView. Con
tan pocas compras, esa diferencia es suerte, no una ventaja.

Con las velas de 1 hora de TradingView, el script no puede usar horas en punto.
Tendría que armarlas con las velas de 1 minuto del gráfico, y el ATR de 200
horas pide 12.000 velas de 1 minuto, que el gráfico no siempre trae. Por ahora
el renglón «Ruptura (1 h)» lo dice al pasar el mouse. Lo que vale es lo que haga
el robot.

**Con el tablero «Ahora» a la vista, las etiquetas van cortas.** Las de la
columna dicen qué son, su precio y si la señal está frenada. El lote, la EMA,
las velas que le quedan a la orden de la Ruptura y la hora del toque van en sus
renglones del tablero; el lote también sale al pasar el mouse por la etiqueta.
Captura del 04-12 a las 16:21:

- de «Compra posible > 3.786,85 · 0,35 lote · frenada ahora» (53 caracteres) se
  leía hasta «frenad», y el resto quedaba detrás del tablero: entre la etiqueta y
  el tablero cabían unos 46 caracteres;
- con el arreglo dice «Compra posible > 3.786,85 · frenada» (35), y el tablero
  sigue diciendo «0,35 lote · stop a 2,18 USD» y, en «Filtros ahora», «no
  pasan: horario».

Con el tablero apagado, las etiquetas van completas. La de la Ruptura que va
encima de su línea, a la izquierda de la última vela, también: ahí no hay
tablero.

Los niveles del día van con su nombre corto («Máx. ayer», «Cierre ayer»,
«Apertura hoy», «Máx. noche»…): con los nombres completos, dos niveles juntos
ya pasaban de los 46 caracteres. Si una etiqueta no cabe a un renglón de su
línea, su texto va en la etiqueta más cercana donde quepa completo; si en
ninguna cabe, en la más cercana va solo su nombre, y si tampoco, nada. Lo que no
se lee sale al pasar el mouse: «Aquí también: …».

**El tablero también va corto.** Cada renglón cabe en 48 caracteres, el más
largo que se vio en la captura de las 16:21. Si un renglón se alarga, el
tablero se ensancha y les quita a las etiquetas lo mismo que crece. Antes, con
dos filtros, «la frenan: temporalidad mayor a la baja; fuera del horario»
llegaba a 58. Ahora:

| Renglón | Antes | Ahora |
|---|---|---|
| Próxima señal | «Venta si cierra abajo de 3.705,93 (la EMA; a 29,54 USD)» (55) | «Venta si cierra < 3.705,93 (la EMA; a 29,54)» (44) |
| Filtros ahora | «la frenan: temporalidad mayor a la baja; fuera del horario» (58) | «no pasan: temporalidad mayor y horario» (38) |
| Ruptura (1 h), tocada | «comprada desde 3.777,98 a las 14:09 · stop 3.756,24» (51) | «compró 3.777,98 a las 14:09 · stop 3.756,24» (43) |
| Ruptura (1 h), el viernes | «orden en 3.777,98 · el viernes desde las 16:00 no compra» (56) | «orden en 3.777,98 · el viernes ya no compra» (43) |

- El número del paréntesis de «Próxima señal» es cuántos USD le faltan al
  precio para llegar a esa línea (lo dice al pasar el mouse).
- En «Filtros ahora», con el mouse encima salen completos: «Ahora la frenaría:
  temporalidad mayor a la baja; fuera del horario».
- Lo más largo que puede decir «Filtros ahora» es «no pasan: temporalidad
  mayor, RSI, ADX y horario»: justo 48. La EMA no entra en esa cuenta: si la EMA
  pide más que el Supertrend, la entrada posible ya es la EMA, y si no, la EMA
  queda detrás. Solo frenaría con un gráfico sin las 200 velas de la EMA.

**Los números del cono.** Van en el renglón «Próxima hora» del tablero
«Ahora». Con el mouse encima, el renglón dice lo que acertó el cono en 17 años.
En la punta del cono solo salen si el tablero «Ahora» está apagado. La punta
queda una hora a la derecha de la última vela y arriba, justo donde va el
tablero. Captura del 02-12 a las 14:19: «68 %: ±5,74» se veía borrosa detrás
de «Filtros ahora». Pasar el texto a la izquierda de la punta, como se hizo a
las 11:01, no alcanzó.

**El cono llega hasta el cierre de la sesión.** En Tickmill, la sesión de
TradingView cierra a las 16:57 de Nueva York y abre a las 18:02. Un punto del
cono que cae en ese hueco, TradingView lo pone en la primera vela de la sesión
siguiente. En la captura del 04-12 a las 16:21, los 6 puntos de las 16:57 a las
17:22 quedaron en la vela de las 18:02 del domingo, y el cono bajaba en rayas
verticales. Pasaba todos los días, en la última hora de la sesión. Ahora el
cono llega hasta la última vela de la sesión (la de las 16:56). Si el tablero
está apagado, su punta dice «Al cierre» en vez de «En 1 h». En la última vela
de la sesión, y con el mercado cerrado, no se dibuja.

**Por qué el tablero no da el precio de este segundo.** La estrategia calcula
al cierre de cada vela (`calc_on_every_tick = false`), para que lo que muestra
sea lo mismo que haría en el Probador. El tablero y las etiquetas usan el cierre
de la última vela; el eje de la derecha va en vivo. Mientras la vela no cierre,
pueden diferir unos centavos. En la captura de las 14:19:

- el tablero decía «a 11,13 USD» de 3.651,47, o sea, un cierre de 3.662,60;
- el eje iba en 3.663,08.

A las 15:08 se comprobó con el encabezado de TradingView, que muestra la vela en
curso:

- el tablero decía «a 8,80 USD» de 3.655,92, o sea, un cierre de 3.664,72;
- el encabezado decía C 3.664,56, igual que el eje, y «−0,16» frente al cierre
  anterior;
- ese cierre anterior es 3.664,56 + 0,16 = 3.664,72, el mismo del tablero.

**El cono, medido.** Sale de lo único que se repite casi igual en 17 años:
cuánto se mueve el oro en cada media hora del día (sección 18). El perfil está
en `mercados/oro/tradingview/perfil_volatilidad.json`.

Cómo se calcula:

1. Se toma lo que se movió cada minuto en las últimas 2 horas, descontando lo
   que suele moverse esa media hora.
2. Para la próxima hora se proyecta con el factor de cada media hora que viene.

Se probó en HistData de 2009 a 2026, con una partida cada 15 minutos (285.856
en total):

| Partidas | Cono con el perfil: 68 % / 95 % | Cono plano: 68 % / 95 % |
|---|---|---|
| Todas | 70,5 % / 92,8 % | 70,2 % / 91,3 % |
| De 8:00 a 10:00 | 69,4 % / 91,8 % | 55,2 % / 82,6 % |
| De 19:00 a 3:00 | 70,1 % / 92,4 % | 73,5 % / 93,0 % |

- **El perfil es lo que hace que sirva en la mañana.** Sin él, entre las 8:00 y
  las 10:00 el cono se queda corto: el de 68 % solo acierta el 55 %.
- **El de 95 % acierta un poco menos** (93 %): el oro da más saltos grandes de
  los que supone una curva normal.
- Las cuentas están en `mercados/oro/tradingview/cono.py` y sus pruebas, en
  `tests/test_mercados/test_oro_mapa.py`.

**El banco de pruebas: un solo script, probado antes de entregarlo
(04-12-2026).** Yesid, 04-12: «si le subo mil fotos me va a abrir mil PR con
mil SCRITP […] la idea es hacer algo que pase pruebas que con un solo scritp ya
estemos seguros de que va a funcionar». Hasta ese día, cada captura traía un
arreglo, y cada arreglo, un script nuevo. Ahora el script se prueba antes de
entregarlo, y una foto se vuelve un caso del banco, no un script.

| Qué revisa | Cómo |
|---|---|
| Que compile | El script pasa por el mismo compilador del editor de TradingView (`compilar.py`) y sale sin errores ni avisos. Su huella queda anotada en `compilados.json`: si alguien cambia el código y no lo vuelve a compilar, el banco sale en rojo |
| Que no salgan datos personales | Antes de mandarlo se le quitan los comentarios, que llevan nombres y rutas. Si en el código queda un nombre, un correo o un número de cédula, no se manda |
| Que la copia diga lo mismo | `mapa.py` copia en Python el mapa y el tablero «Ahora». El banco revisa que tenga los mismos textos, los mismos ajustes de fábrica, las mismas constantes y las mismas fechas de las noticias del script |
| Que nada se vea mal en ningún minuto | Las velas reales de Dukascopy (desde el 25-10; se revisan 43.000 minutos, del 27-10 al 10-12, porque los dos primeros días calientan los promedios; con cada foto nueva se agregan las velas de su día) con 3 ajustes (de fábrica, con ADX y sin tablero), y semanas armadas a propósito. En cada minuto: ninguna etiqueta montada ni lejos de su línea, ninguna de más de 46 caracteres, ningún renglón del tablero de más de 48, ningún renglón de la frase «Ahora» de más de 54, ningún «NaN», el cono no pasa del cierre, y la Ruptura dice lo mismo que su regla |
| Que el banco vea los errores | Con los dos errores que encontró el 04-12 puestos de nuevo (y uno inventado), las mismas semanas salen con problemas |
| Las fotos | Los números de las 10 capturas (las del 04-12 a las 10:58, 13:50, 14:30, 15:22 y 16:21, la del 07-12 a las 08:47, las del 09-12 a las 08:36, 13:55 y 14:07 y la del 10-12 a las 09:03) salen en el banco: el tablero, las etiquetas, su precio y si dicen «frenada» |

Las semanas armadas están para lo que en las semanas reales no pasó: compras de la
Ruptura que salen en el stop en la misma hora del toque, el viernes a las 16:00
con una orden pendiente, y una compra que llega a las 5 velas (en las semanas
reales todas salieron antes, en el stop).

Las fotos no dan exacto: el banco usa velas de Dukascopy (el bid más 0,03) y
TradingView, las de Tickmill. Los precios difieren unos centavos (de 0,03 a 0,20
USD, según el día), y el ATR de 200 velas de 1 hora y el cono, un poco más. Las
tolerancias (0,60 USD en los precios, 0,15 en el stop, 0,025 en el lote, 0,02 R
y el 6 % en el cono) salen de comparar las fotos. Con las 5 del 04-12, los
precios se pasaban hasta 0,40. En la del 07-12 llegaron a 0,56, por dos cosas:

- **El máximo del viernes.** Dukascopy tuvo un pico de 3.796,57 en la vela de
  las 16:55, el último minuto antes del fin de semana, y Tickmill no. Su máximo,
  3.796,01, es el de la vela de las 16:56.
- **El SL de la Ruptura,** que va a 1,1 ATR de 1 hora: el del banco salió 1,5 %
  más alto. Ese ATR cambia con los datos y con el día desde el que se empieza a
  contar. Si las velas del banco empezaran de 1 a 9 días después, el del 07-12
  subiría entre 0,2 % y 0,65 %. No se sabe desde qué día lo cuenta TradingView.

En la del 09-12 a las 08:36, lo más lejos fue 0,44: el TP3, que va a 3 stops de
la entrada (en el banco, la entrada salió 0,19 más abajo y el stop, 2 % más
largo), y el SL de la Ruptura, a 0,43 (su ATR de 1 hora salió 1,4 % más alto).
En la de las 13:55, el TP3 llegó a 0,47, lo más lejos hasta hoy.

La de las 14:07 se tomó 7 minutos después de la decisión de la Reserva Federal,
y lleva sus propias tolerancias (más abajo). Un caso puede llevarlas solo si la
foto es de un minuto de noticia, y con el porqué escrito. La del 10-12 a las
09:03, 33 minutos después del IPC, no las necesitó: lo más lejos fue el «Cierre
ayer», a 0,46.

Se probó que el banco falla con lo que decía el script viejo a las 14:30 y a las
15:22, con un precio corrido 1 USD, con un filtro de menos, con un «frenada»
que la foto no decía, sin el «frenada» que sí decía, con la salida de la
Ruptura un minuto después, con el renglón de la Ruptura de las 13:55 puesto en
la foto de las 14:07 y con la Ruptura comprada en el pico del IPC en la foto del
10-12.

Lo que el banco encontró antes de entregar el script del 04-12, ya arreglado:

1. Etiquetas que al juntarse pasaban de los 46 caracteres (los nombres cortos,
   más arriba).
2. Renglones del tablero de más de 48 («El tablero también va corto»).
3. El viernes contado por minuto en el mapa y por vela de 1 hora en la regla
   («La regla del viernes»).
4. La compra que volvía a salir como «comprada» después de salir en el stop
   («La compra que sale en el stop en la misma hora del toque»).
5. Las etiquetas de los niveles del día se ponían contando tiempo. En las
   últimas velas de la sesión caían después del cierre, donde TradingView las
   habría corrido a la sesión siguiente, como pasaba con el cono. Ahora se
   cuentan en velas, en la misma columna que las demás.
6. Un aviso del compilador en `oro_ruptura_estrategia.pine`: la suma de la VWAP
   se calculaba dentro de una condición, y TradingView pide calcularla en todas
   las velas. El resultado es el mismo.

Cómo se corre, en el contenedor o en el PC de cartera (sesión normal, sin
permisos de administrador). El banco corre solo, en unos 30 segundos, y también
dentro de la verificación completa (`tools\VERIFICAR.cmd`):

```
python -m pytest tests/test_mercados/test_oro_banco_script.py
```

Para compilar el script (necesita internet), y anotar su huella si sale limpio:

```
python -m mercados.oro.tradingview.compilar mercados/oro/tradingview/oro_pro_estrategia.pine --anotar
```

**Cuando llega una foto nueva.** No sale un script ni un PR por foto:

1. Se leen de la foto la hora del título, el saldo del Probador, los renglones
   del tablero «Ahora» y las etiquetas con su precio.
2. Si es de un día que el banco no tiene, se bajan sus velas de Dukascopy (sin
   fecha, hasta ese momento; con fecha, hasta el final de ese día en UTC):

   ```
   python -m mercados.oro.tradingview.bajar_velas
   ```

3. Se agrega como caso en `tests/golden/oro_capturas_tradingview.json`, con lo
   que se leía mal en `se_leia`. Si la foto es de un minuto de noticia, el caso
   puede llevar sus propias tolerancias, con el porqué en `se_leia`.
4. Se corre el banco. Si no da lo mismo que la foto, se arreglan juntos
   `mapa.py` y el script, hasta que todo pase y el script compile sin errores ni
   avisos.
5. Los arreglos van en el PR que esté abierto, y el script se entrega uno solo,
   cuando todo pasa.

El banco no ve píxeles. Que dos etiquetas no se monten depende del zoom: el
banco usa la misma distancia mínima del script (el 3,5 % de la vista) y los 46
caracteres medidos en la captura de las 16:21. Tampoco ve el Probador: el saldo
de la estrategia sale de toda la historia del gráfico, y el banco usa el de la
foto. Por eso las fotos siguen sirviendo, como casos.

**La venta de las 08:30 del 07-12 (la foto de las 08:47).** En el Probador, la
estrategia vendió 0,18 lote al cierre de la vela de las 08:30 y ganó 22,80 USD.
El saldo pasó de 7.632,82 a 7.655,62, con 3 operaciones cerradas más y una
ganadora más. Muy probablemente fueron el TP1 y dos partes en la entrada: con
las velas del banco, vendiendo a las 08:30, el TP1 se toca a las 08:31 y el
precio vuelve a la entrada a las 08:35.

La réplica no vende a las 08:30, porque con esas velas el cierre quedó 0,05 USD
encima de la línea del Supertrend. Vende un minuto después, en 3.753,78, y sale
en el stop a las 08:39 (−1,02 R).

Cuando el cierre pasa a centavos de la línea, la vuelta puede caer en otro minuto
según de dónde salgan los precios. Con eso, el resultado puede ser otro, como en
la venta del 01-12 a las 10:00 (sección 16). El banco no lo revisa, porque no ve
el Probador. El tablero de las 08:47 cuadra igual: a esa hora, los dos ya
estaban por fuera.

**La foto de las 08:36 del 09-12.** Entró al banco sin tocar el script: el
tablero y las 10 etiquetas que se veían dieron lo mismo. Entre las dos fotos, el
Probador sumó 12 operaciones cerradas, 6 ganadoras y 219,50 USD (el saldo pasó
de 7.655,62 a 7.875,12). Son 4 entradas de 3 partes cada una, y la réplica tiene
las mismas 4:

| Entrada | Cómo salió |
|---|---|
| Venta del 07-12 a las 08:50 | El TP1 y dos partes en la entrada |
| Venta del 08-12 a las 08:20 | Las tres partes, hasta el TP3 |
| Compra del 08-12 a las 09:52 | El TP1 y dos partes en la entrada |
| Compra del 09-12 a las 08:12 | El TP1 a las 08:14 y dos partes en la entrada a las 08:16 |

Con las distancias de la réplica (las velas de Dukascopy), las 4 darían 222,14
USD; la diferencia sale del ATR. Por eso la compra de hoy, que en el Probador
fue de 0,23 lote, en la réplica es de 0,22.

**La foto de las 13:55 del 09-12.** Entró al banco sin tocar el script. Es la
primera con la Ruptura cerrada con pérdida, en el stop del principio: «salió en
el stop 3.780,08 a las 13:05 (−1,00 R)». El banco dice lo mismo y a la misma
hora: compró a las 10:08 en 3.801,21 y salió en su stop, 3.779,65.

El lote quedó a 0,02 de su tolerancia de 0,025. El 1 % del saldo son 79,58 USD:
con el stop de la foto (2,08) caben 38,26 onzas, y con el del banco (2,1526),
36,97, que bajan a 36. Con un stop así de corto, 0,07 USD de diferencia en el
stop ya mueven el lote 2 centésimas.

Entre las dos fotos del día, el Probador sumó 12 cerradas, 5 ganadoras y 82,75
USD. La réplica tiene 4 compras:

| Compra | Cómo salió |
|---|---|
| 09:01 | En el stop |
| 09:48 | Las tres partes, hasta el TP3 |
| 10:55 | El TP1 y dos partes en la entrada |
| 11:36 | En el stop |

La foto muestra la última a las 11:46, con 0,34 lote (el TP1 y dos partes en la
entrada). A las 11:36, con las velas del banco, el cierre pasó la línea del
Supertrend por 0,01 USD; con un cierre 0,03 más bajo, la compra sale a las
11:46, como en la foto. Con esa compra, las cuentas dan 12 partes y 5
ganadoras, y lo ganado cuadra (195,66 USD contra 192,10), pero lo perdido no
(81,12 contra 109,35). Esos 28 USD no se ven en la foto, porque las operaciones
de antes de las 11:15 quedan fuera de la pantalla. No están comprobados.

**La foto de las 14:07 del 09-12, después de la Fed.** A las 14:00 la Reserva
Federal publicó su decisión sobre las tasas. En las velas de Dukascopy, el oro
bajó de 3.785,30 a 3.728,19 entre las 14:00 y las 14:07, y en la vela de las
14:00 se movió 35,42 USD (en la media hora anterior, 1,56 por minuto). Desde el
25-10, solo un minuto se había movido más: el del 04-12 a las 08:30 (55,59).

El banco dio lo mismo que la foto sin tocar el script, salvo dos números que
dependen de los últimos minutos:

| Renglón | Foto | Banco | Por qué |
|---|---|---|---|
| Distancia a la compra posible | 45,93 | 46,55 | El cierre de las 14:06 fue 3.734,94 en Tickmill y 3.734,24 en Dukascopy; a las 13:54 se separaban 0,03 |
| Stop | 10,88 | 11,13 | Va a 1,5 veces el promedio del rango de las últimas 14 velas, todas de la noticia |

Por eso esta foto lleva sus propias tolerancias: 0,7 en la distancia y 0,3 en
el stop. Sin cualquiera de las dos, falla en ese renglón. Lo demás cuadra con
las de siempre; lo más lejos, el SL, a 0,33.

El script hizo lo que debía: el stop pasó de 2,08 a 10,88 USD y el lote, de
0,38 a 0,07, para arriesgar el mismo 1 %. Oro PRO estaba fuera de su horario y
el Probador no cambió. El renglón «Esta media hora» dijo 1,06 aunque el oro se
movía como pocas veces: no mide el día, sino el factor de esa media hora en 17
años (el del cono, más arriba).

**La foto de las 09:03 del 10-12, después del IPC.** A las 08:30 salió el IPC
(la inflación de EE. UU.). En las velas de Dukascopy, la vela de las 08:30 subió
de 3.802,03 a 3.831,38 y cerró en 3.797,61, y a las 08:33 el oro tocó 3.767,08,
64,30 por debajo del pico. De las 08:30 a las 09:02, cada vela se movió en
promedio 8,85 USD; en la media hora anterior, 3,53.

El banco dio lo mismo que la foto sin tocar el script y con las tolerancias de
siempre. Lo más lejos fue el «Cierre ayer»: 3.832,61 en la foto y 3.833,07 en el
banco. La segunda foto, de las 09:04 y más de cerca, también cuadra. En las dos
reglas pasó esto:

- **Oro PRO no entró.** A las 08:31 el Supertrend se volteó a la baja, con
  cierre en 3.772,96. La última vela de 15 minutos ya cerrada era de antes del
  dato y seguía por encima de su EMA de 50 (3.790,83 contra 3.780,18), así que
  el filtro de la temporalidad mayor frenó la venta. Esa venta habría salido en
  el stop (3.784,01) a las 08:35, con −1 R: con el lote del tablero (0,07), unos
  77 USD, el 1 % de la cuenta.
- **La Ruptura no se tocó.** El pico no llegó a la orden (3.854,13 en el
  banco): le faltaron 22,75.

El Probador no cambió. La foto todavía es del script de antes, sin la frase ni
el renglón de la noticia. Lo que habría dicho el tablero nuevo está en la tabla
de las fotos, más abajo.

**Las noticias y la frase «Ahora» (09-12-2026).** Yesid, 09-12, después de la
Fed: «si agregue el renglon de noticias y la frase». Fue lo que se le propuso:
un renglón con la próxima noticia y cuánto falta, con las fechas oficiales de la
Fed y del BLS, y arriba del tablero una frase con lo que pasa ahora. El tablero
«Ahora» quedó así:

| Renglón | Qué dice | Ejemplo |
|---|---|---|
| La frase (arriba) | Qué está abierto: Oro PRO, la Ruptura (comprada o con la orden puesta) y la Noche, o «nada». Después, la noticia de la próxima hora, de hoy o de mañana (o la que salió hace una hora o menos) y, de lunes a jueves entre las 3:00 y las 19:00, la Noche que viene | Ahora: nada · IPC mañana 08:30 · Noche a las 19:00 |
| Próxima noticia (después de «Noche») | Cuál, qué día, a qué hora y cuánto falta. A más de un día, el día de la semana y la fecha | IPC (inflación) mañana 08:30 · en 17 h 29 min |
| Última noticia (en su lugar) | Durante la hora siguiente a la noticia: cuál salió y hace cuánto | Fed (tasas) salió 14:00 · hace 7 min |

- La frase y el renglón van en ámbar desde una hora antes de la noticia hasta
  una hora después.
- En el gráfico, cada noticia de hoy lleva una línea ámbar en su hora, con su
  nombre («14:00 · Fed (tasas)»). Reemplaza la de «8:30 · empleo de EE. UU.
  (probable)», que salía todos los primeros viernes del mes aunque ese mes el
  dato saliera otro día. Se apaga en Configuración → Entradas → «6 · El mapa» →
  «Noticias».
- Al pasar el mouse por el renglón o por la línea sale quién publica la
  noticia y a qué hora, y que se sabe cuándo sale, no hacia dónde se mueve el
  oro.

En los minutos de las dos fotos de la tarde del 09-12 y en el de la foto del IPC
del 10-12, el tablero nuevo dice:

| Foto | Frase | Renglón de la noticia |
|---|---|---|
| 13:55 | Ahora: nada · Fed en 5 min · Noche a las 19:00 | Próxima noticia · Fed (tasas) hoy 14:00 · en 5 min |
| 14:07 | Ahora: nada · Fed salió hace 7 min · Noche a las 19:00 | Última noticia · Fed (tasas) salió 14:00 · hace 7 min |
| 09:03 del 10-12 | Ahora: orden de la Ruptura · IPC salió hace 33 min, y en el segundo renglón, Noche a las 19:00 | Última noticia · IPC (inflación) salió 08:30 · hace 33 min |

**Por qué la frase tiene a lo sumo 54 caracteres por renglón.** Va en una celda
del ancho de las dos columnas del tablero, y 54 es lo que el tablero ya mide en
cualquier minuto:

- en la columna de los nombres, «Esta media hora» (15);
- en la de los valores, el de ese renglón, que siempre mide 39 («se mueve 0,59
  veces el promedio del día»).

Más larga, ensancharía el tablero y le quitaría espacio a las etiquetas de la
derecha. Lo que no cabe baja a un segundo renglón, y no se pierde nada. En las
semanas reales (hasta el 10-12), la frase fue de dos renglones en 4.758 de los
43.000 minutos: en 4.416 de ellos estaba puesta la orden de la Ruptura, y en
4.528 iba una noticia de hoy o de mañana. La frase de la propuesta decía «la Noche entra a
las 19:00», que no cabía junto a la noticia; por eso dice «Noche a las 19:00».

**Las fechas.** Son las oficiales, bajadas el 09-12-2026:

| Noticia | Quién la publica | Hora de Nueva York | Fechas cargadas |
|---|---|---|---|
| Fed (tasas) | La Reserva Federal (federalreserve.gov) | 14:00 | 10, del 28-10-2026 al 17-11-2027 |
| IPC (inflación) | La Oficina de Estadísticas Laborales de EE. UU., el BLS (bls.gov) | 8:30 | 14, del 10-11-2026 al 10-12-2027 |
| Empleo de EE. UU. | El mismo BLS | 8:30 | 14, del 06-11-2026 al 03-12-2027 |

- Las de la Fed de 2027 son tentativas: la Fed confirma cada una en la reunión
  anterior. A la de octubre de 2027 la llama «reunión de estrategia de política
  monetaria»; se cargó igual, a las 14:00.
- El dato de empleo no siempre sale el primer viernes del mes: el 08-01-2027 y
  el 08-10-2027 sale el segundo.
- Antes del 28-10-2026 el renglón dice «no hay fechas cargadas antes del
  28-10-2026», porque no se sabe si antes hubo otra noticia. Después del
  10-12-2027 dice «no hay fechas cargadas después del 10-12-2027»: hay que
  cargar las nuevas.

**Lo que no hace.** No deja de entrar antes de una noticia: la estrategia y el
Probador siguen igual. Así se le propuso: «Que el script deje de entrar antes de
una noticia es decisión suya, y antes se mide en 17 años». Tampoco dice hacia
dónde se va a mover el oro (sección 18).

**Cómo se cargan las fechas nuevas** (antes del 10-12-2027, o si la Fed o el
BLS cambian una):

1. Se bajan de las mismas páginas: federalreserve.gov/monetarypolicy/fomccalendars.htm,
   bls.gov/schedule/news_release/cpi.htm y bls.gov/schedule/news_release/empsit.htm.
2. Se escriben igual en los dos lados: la lista `NOTICIAS` de
   `mercados/oro/tradingview/mapa.py` y los renglones `noticia(…)` de la
   sección 7.8 del script.
3. Se corre el banco y se compila el script, como se explica más arriba. El
   banco revisa que las dos listas sean iguales y que cada fecha caiga donde
   debe: la Fed un miércoles a las 14:00, el empleo un viernes a las 8:30 y el
   IPC un día hábil a las 8:30.

**Lo que revisa el banco de las noticias**, además de lo de siempre en cada
minuto de las semanas reales y armadas:

- que ningún renglón de la frase pase de 54 caracteres ni el de la noticia de 48
  (el más largo midió 47);
- el renglón, la frase y la línea del gráfico en 5 minutos reales: la Fed del
  09-12 antes y después, el empleo del 04-12, el IPC del 10-11 y la víspera de
  la Fed del 09-12, con Oro PRO comprado;
- los bordes: la noticia en punto, una hora después y un minuto más, antes y
  después de las fechas cargadas, y el cambio de hora de Nueva York del 01-11;
- que el banco vea el error: sin el segundo renglón, la frase de las 14:10 del
  09-12 tendría 55 caracteres, y el banco lo marca.

**Cómo se pone.** Igual que en la sección 14:

1. Copie el `oro_pro_estrategia.pine` nuevo en el editor de Pine.
2. Guárdelo encima del anterior y póngalo en el gráfico de 1 minuto.
3. Las capas se prenden y se apagan en Configuración → Entradas → «6 · El
   mapa».

**Límites:**

- **Se compila antes de entregarlo,** con el mismo compilador del editor de
  TradingView (el banco de pruebas, más arriba). Si al guardarlo sale un error
  de todos modos, se copia el mensaje y se corrige.
- **El mapa y el tablero cambian al cerrar cada vela de 1 minuto,** no con
  cada movimiento del precio: así trabaja la estrategia en TradingView. Por eso
  la distancia a la próxima señal se cuenta desde el cierre de la última vela,
  no desde el precio de ese segundo. Ejemplo, 02-12 a las 11:20:54:
  - el tablero decía «11:20» y «a 2,39 USD», contados desde el cierre de la
    vela de las 11:19 (3.645,95);
  - el precio en pantalla ya iba en 3.645,52.
- **La Ruptura necesita 200 velas de 1 hora** para el ATR del stop. Si el
  gráfico de 1 minuto no las trae, usa el ATR de 50 velas y lo dice en la
  etiqueta.
- **La Ruptura del mapa** se calcula con el precio del gráfico. El robot compra
  con el precio de compra (ask), que va el spread más arriba.
- **Las velas de 1 hora de TradingView van del minuto 2 al minuto 2** en
  Tickmill, y las del robot, en punto: la orden, el stop y la salida de la
  Ruptura pueden salir algo distintos (ver «Las horas de la Ruptura en
  TradingView no son las del robot»).
- **Las fechas de las noticias van cargadas en el script,** del 28-10-2026 al
  10-12-2027. Las de la Fed de 2027 son tentativas hasta la reunión anterior.
  Si la Fed o el BLS cambian una, o después del 10-12-2027, hay que cargarlas de
  nuevo (más arriba, «Cómo se cargan las fechas nuevas»).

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
