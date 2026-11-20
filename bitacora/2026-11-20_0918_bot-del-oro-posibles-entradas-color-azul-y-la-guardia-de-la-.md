### Bot del oro: las posibles entradas, el color azul y la guardia de la IA (20-11)

**Lo que pidió Yesid.** Corrió el bot por segunda vez en el PC de cartera (20-11,
8:47 a. m.) y escribió: «otra vez el mismo y sin informes de posibles entradas ni
nada y cambiale el color». La IA ya funcionó (gpt-oss-120b, el arreglo del 403
sirvió), pero el informe no mostraba ninguna entrada, y la guardia le borró tres
frases que estaban bien.

**Las posibles entradas.** El informe trae ahora una pestaña «Entradas», de
segunda al lado de «Hoy», y en «Hoy» un botón que lleva a ella. También sale en
la consola y la IA la comenta en su cuarto párrafo. Se aplican al último cierre
las mismas tres reglas de las guías que el bot mide en la historia (retroceso a
la media, ruptura de 20 sesiones, RSI con MACD). De cada una se dice: qué lado
busca hoy y por qué, la lista de chequeo con ✓ o ✗, **qué le falta, con el nivel
exacto**, los niveles que pondría (stop, objetivo, riesgo por onza y la cuenta
que hace falta para que sea el 1 %) y cuántas veces, de cada 100, el precio tocó
primero el objetivo que el stop en la historia, contra entrar cualquier día. Y
debajo, qué pasó después de días como hoy.

Con los datos del 19-11 (cierre 3.685,50):

- **Hoy no se cumple ninguna de las tres.** El retroceso (venta, la tendencia es
  bajista) espera que el precio suba a tocar la media de 20 (3.952,77). La
  ruptura (venta) no vende con el RSI en 27, en sobreventa. La de RSI y MACD
  (compra) espera que el MACD (−98,31) cruce por encima de su señal (−72,87); si
  se cumpliera hoy, su stop iría a 3.543,17 y el objetivo a 3.970,17, con un
  riesgo de 142,33 USD por onza (hace falta una cuenta de 14.233 USD para que eso
  sea el 1 %).
- **En la historia**, las ventas del retroceso tocaron primero el objetivo el
  30,9 % de las veces, contra 29,6 % de vender cualquier día: lo mismo. Las de la
  ruptura, el 20,8 % contra 29,6 %: menos, pero con 53 casos el margen (12,0 % a
  33,5 %) alcanza a lo normal. Las compras de RSI y MACD son solo 8 casos: muy
  pocos para concluir. La medición de cada estrategia completa da «no se
  distingue del azar» (retroceso y ruptura) y «muestra insuficiente» (RSI y MACD).
- **Días como hoy** (RSI de 27 y precio bajo la media de 190): 26 episodios desde
  2001. A 20 sesiones el oro subió en promedio 1,88 %, contra 0,91 % de un día
  cualquiera, pero el margen (−0,17 % a +3,93 %) incluye lo normal: MUESTRA
  INSUFICIENTE.

Ninguna es una recomendación: el aviso de la pestaña lo dice, y repite el
veredicto que de verdad dio la medición (si algún día una regla le gana a entrar
cualquier día, lo dirá con su nombre). Una prueba recorre la historia día por
día y comprueba que «se cumple hoy» coincide con la señal que se mide.

**El color.** La página pasó del crema y dorado a **azul noche**. El botón
«Claro / oscuro» pasa a un claro azulado. La preferencia se guarda con otro nombre,
para que quien había escogido el claro viejo vea la página nueva en azul.

**La guardia de la IA.** La IA escribió los miles con un espacio angosto
(«3 685,50») y las fechas con un guion que no se corta («19‑11‑2026»). La guardia
no reconocía esa tipografía y borró tres frases buenas: el precio del día, la
caída de 30,70 % desde el cierre más alto y la cifra de los fondos especulativos
(112.341 contratos). Ahora cada frase se revisa con la tipografía normal y se
muestra tal como la escribió la IA. Las tres frases de ese día quedaron como
prueba fija, con otra que comprueba que una cifra inventada con la misma
tipografía se sigue borrando. Se comprobó también con la página que subió Yesid:
con el arreglo, la guardia ya no borra ninguna de las tres. Además, la consola ya
no muestra los `**` de negrita que pone la IA, y la página los muestra en negrita.

**Lo que se vio de paso.** Las estrategias medidas se llamaban «Ruptura del techo
de 20 sesiones» y «RSI en sobreventa y cruce del MACD», pero se medían comprando
y vendiendo. Ahora se llaman «Ruptura del techo o del piso…» y «RSI en
sobreventa o sobrecompra…», y la regla dice el RSI de cada lado.

#### PENDIENTE

- La prueba de verdad del cuarto párrafo de la IA (las posibles entradas) es la
  próxima corrida en el PC: aquí no hay clave de Groq. El pedido a Groq creció de
  unos 5.000 a unos 6.200 tokens; sigue por debajo del cupo gratis de 8.000 por
  minuto, pero si aparece «429, se acabó el cupo gratis del minuto», la salida es
  acortar las fichas de la lectura.
- El «planificador» (que Yesid escriba su entrada, su stop y su objetivo y el bot
  le diga cuántas veces se tocó primero el objetivo en la historia) sigue
  propuesto, sin confirmar.

#### LO QUE SIGUE

- Cuando se fusione, correr `C:\motor-glosas\repo\tools\ORO.cmd` (sesión normal,
  sin elevación) y abrir la pestaña «Entradas». La lectura debe decir «(IA:
  openai/gpt-oss-120b)» y la guardia no debe borrar frases por la tipografía.

#### CHANGELOG

- `mercados/oro/planes.py` (nuevo): las posibles entradas del día. `condiciones()`
  con los mismos umbrales que `estrategias.py`, `evaluar()` (lado, lista de
  chequeo, lo que falta, niveles e historia por lado), `dias_como_hoy()` (por
  episodios, con Bonferroni por los 3 plazos), `veredicto()` y `aviso()` sacados
  de la medición, y `de_hoy()`.
- `mercados/oro/estrategias.py`: los umbrales del RSI como constantes
  (`RSI_SOBREVENTA`, `RSI_RUPTURA_COMPRA`…), `cruce_macd()` a nivel de módulo, la
  base por lado guarda las operaciones y `resumen()` trae `por_lado` (casos,
  resultado medio y % que tocó primero el objetivo, de la regla y de la base).
  Nombres y reglas de la ruptura y de RSI con MACD, con los dos lados.
- `mercados/oro/ia.py`: `normalizar()` (miles con espacio angosto a punto, guiones
  U+2010 a U+2012 a guion, espacios raros a espacio) antes de revisar cifras,
  fechas y órdenes; `TAREA_LECTURA` con cinco párrafos (el cuarto, las posibles
  entradas, sin recomendar ninguna) y sin títulos ni negritas.
- `mercados/oro/analisis.py` y `cli.py`: `foto(datos, ahora, medicion)` trae
  `entradas`; `analizar`, `exportar` y `preguntar` miden antes de armar la foto.
- `mercados/oro/informe.py`: sección POSIBLES ENTRADAS HOY en la consola, líneas
  para la IA, párrafo en la lectura por reglas, `para_consola()` (sin `**` ni
  tipografía rara) y las fichas E01, E02, E04 y A13 cuando hay entradas.
- `mercados/oro/plantilla_oro.html` y `web.py`: paleta azul noche por defecto con
  claro opcional (`theme-color` y manifiesto en `#0b1220`), pestaña «Entradas»
  con lista de chequeo, recta de niveles y barras de «tocó primero el objetivo»,
  negritas de la IA (después de escapar el texto) y el botón de «Hoy».
- Pruebas: `test_oro_planes.py` (nuevo, 19, entre ellas la coherencia día por día
  con la señal medida en tres series y la cuenta a mano de «días como hoy»),
  `test_oro_ia.py` (las tres frases reales del 20-11 y sus contrapruebas) y
  `test_oro_cli_y_web.py` (seis pestañas, el color y las entradas en la consola,
  la IA y la lectura por reglas).
- `docs/GUIA_BOT_ORO.md`: la pestaña «Entradas», los colores y la tipografía de
  la IA.
