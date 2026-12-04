# Cómo sacarle más a Claude: los 8 consejos del video 6, aplicados a su trabajo

Guía del 02-12-2026. Sale del video 6 que Yesid pasó el 01-12-2026: unos 41
minutos de Andrés, un divulgador de finanzas personales de México, sobre cómo
usar Claude. Lo pidió así: «implementa todo lo que trae el video 6 para tener
estos consejos claros».

Cada consejo trae tres cosas:

- lo que dice el video;
- lo que ya está hecho en este trabajo;
- lo que le toca hacer a usted, con una plantilla lista para copiar.

Lo que va entre [corchetes] se cambia por el dato de cada caso.

**Si solo va a hacer una cosa** (el último consejo del video es escoger una y
hacerla en los próximos 10 minutos): pegue sus instrucciones personales, que
están en el consejo 8.

## Los ocho, de un vistazo

| Consejo | Lo que hace usted |
|---|---|
| 1. Pedir con cuatro partes | Rol, contexto, tarea y formato, con la plantilla |
| 2. Escoger el modelo | Haiku para lo rápido, Sonnet para el día a día, Opus para lo pesado |
| 3. Subir documentos e imágenes con contexto | Decir qué es, para qué sirve y qué tres cosas necesita |
| 4. Pedir herramientas (artefactos) | Usar el constructor de instrucciones |
| 5. Pedir archivos de Word, Excel y PowerPoint | Pedirlos con hojas, columnas, fórmulas y formato |
| 6. No creerle todo | Exigir la fuente de cada dato |
| 7. Proyectos | Crear uno para el oro; el trabajo del hospital ya viaja en la habilidad |
| 8. Instrucciones personales y memoria | Pegar el texto propuesto en Configuración → Tu Claude → Instrucciones |

## 1. Pedir con cuatro partes

**El video.** La misma pregunta da una respuesta genérica o una a la medida,
según cómo se pida. A «¿cómo salgo de mis deudas?» Claude contestó con consejos
que se encuentran en cualquier buscador. Con el rol, los números y el formato,
armó un plan mes a mes que liquidaba todo en el mes 13.

**Las cuatro partes:**

1. **Rol:** quién quiere que sea.
2. **Contexto:** los datos del caso.
3. **Tarea:** qué tiene que hacer, con un verbo.
4. **Formato:** cómo quiere la respuesta.

En este trabajo se le suma una quinta, que ya es regla suya: **no inventar**.

**Plantilla general:**

```
Rol: actúe como [quién: un auditor de cuentas médicas / un analista de cartera / un programador].
Contexto: [la entidad, la factura, los valores, las fechas, qué pasó y qué documentos le adjunto].
Tarea: [qué tiene que hacer, con un verbo: redacte, revise, compare, calcule].
Formato: [cómo lo quiero: una tabla con las columnas …, un Word con el membrete de SINAC, máximo 5 renglones].
Reglas: no invente datos. Lo que no esté en lo que le doy va entre [corchetes], y dígame de qué archivo, hoja, fila o página sale cada número.
```

**Ejemplo con una glosa suelta.** El Motor de Glosas ya lo hace con los
paquetes; esta plantilla sirve para un caso suelto en el chat.

```
Rol: actúe como auditor de cuentas médicas de una IPS que responde glosas a una EPS en Colombia.
Contexto: entidad [EPS]; factura [número]; glosa [código] por [el motivo que escribió la EPS]; valor glosado [valor]. Le adjunto [la historia clínica / el contrato / la autorización].
Tarea: redacte la respuesta a la glosa. Acéptela o no, según lo que digan los soportes.
Formato: un párrafo con los hechos, uno con los argumentos (la cláusula del contrato o la norma que aplique) y la conclusión con el valor que se acepta y el que no.
Reglas: no invente artículos, tarifas ni fechas. Lo que falte va entre [corchetes], y al final me dice qué faltó.
```

## 2. Escoger el modelo

**El video.** El menú que está junto al micrófono deja escoger el modelo antes
de escribir:

- **Haiku** es el más rápido, para cosas sencillas;
- **Sonnet** es el equilibrado: sirve para el 90 % del trabajo;
- **Opus** es para lo pesado: un documento largo o algo complicado.

Los más potentes tardan más y gastan más rápido el cupo de mensajes. Según el
video, escoger el modelo es del plan de pago.

| Para | Modelo | En su trabajo |
|---|---|---|
| Lo rápido | Haiku | Qué significa un código de glosa; resumir un correo; pasar una tabla a texto |
| El día a día | Sonnet | Redactar un oficio; analizar un Excel mediano; explicar una captura del oro |
| Lo pesado | Opus | Un contrato largo; cruzar varias hojas grandes; revisar el código del motor; algo con mucha plata en juego |

Va en la misma línea de lo que ya pidió para no gastar cupo de más: Claude
trabaja solo, sin agentes ni flujos de trabajo (G-38 del registro de
decisiones).

## 3. Subir documentos e imágenes con contexto

**El video.** Le subió el informe anual de FEMSA, 169 páginas en inglés, con
cuatro preguntas concretas, y Claude le contestó en español: vendieron 7,6 %
más pero ganaron 17,9 % menos, por el tipo de cambio. Con una gráfica de
inflación del INEGI le dijo qué era y qué quería saber. Claude no sabe qué es lo
importante para usted: hay que decírselo.

**Plantilla para un archivo:**

```
Le subo [qué es: la sábana de glosas de [EPS] de [mes]].
Es para [para qué: conciliar con DGH / saber cuánto se debe por edades].
Trabaje solo [la hoja … / las columnas …]; no toque lo demás.
Necesito tres cosas: 1) [..]; 2) [..]; 3) [..].
Si algo no se puede leer o no cuadra, dígamelo en una línea. Cada total, con las filas o la fórmula de donde sale.
```

**Plantilla para una captura de pantalla:**

```
Le subo una captura de [TradingView con el oro en velas de 1 hora / la pantalla de DGH / el portal de …], tomada a las [hora] de Bogotá.
Lo que se ve: [qué indicadores, qué ventana o qué factura].
Explíqueme, como si no supiera del tema: 1) qué muestra; 2) [lo que quiere saber]; 3) qué se puede concluir y qué no.
[Si es del oro:] no me diga si compro o vendo; eso lo decido yo.
```

Una captura sin texto obliga a Claude a adivinar qué le interesa. Una línea de
contexto basta.

*Sugerencia de Claude (no es decisión suya):* con datos de pacientes, suba solo
lo que el caso necesita.

## 4. Pedir herramientas (artefactos)

**El video.** Pidió una calculadora de interés compuesto y Claude se la
construyó. Funciona de verdad:

- se usa ahí mismo (100.000 pesos, 3.000 al mes, 30 años al 8 %);
- se le piden cambios sin empezar de cero: le agregó «empezar hoy contra
  empezar en 5 años»;
- se publica con un enlace para que otros la usen.

Según el video, esto funciona en el plan gratis.

**Lo que ya se hizo:** el **constructor de instrucciones**, una página que arma
la instrucción de cuatro partes con las plantillas de esta guía y la copia con
un botón. También trae la guía del modelo y la lista para revisar una respuesta.
Está en https://claude.ai/artifact/EVjcLMVK6H9GdsiGaRB8aB. Es privada: solo la
abre usted, o a quien usted se la comparta.

**Plantilla:**

```
Constrúyame una herramienta interactiva para [calcular / organizar / revisar …].
Lo que entra: [..]. Lo que sale: [..].
Que se pueda usar en el celular, y que no invente datos: si falta uno, que lo pida.
```

## 5. Pedir archivos de Word, Excel y PowerPoint

**El video.** Pidió un presupuesto mensual en Excel con las fórmulas puestas: una
hoja de presupuesto y otra de gastos diarios. Después lo pidió lleno con un
ejemplo realista, y lo convirtió en una presentación de 6 diapositivas para la
familia, sin volver a darle los datos.

**Lo que ya está fijado en este trabajo:**

- **Word:** los oficios, cartas, respuestas, informes y actas van con el
  membrete de SINAC, con la habilidad `oficios-sinac` (G-36). Los informes del
  oro: el del 26-11 fue sin membrete, y si vale para todos está pendiente de
  usted (P-272).
- **Excel:** el acta de conciliación de glosas va en el Excel de actas de SINAC,
  no en Word (MC-25).

**Plantilla para un Excel:**

```
Arme un Excel para [controlar … / llevar …].
Hojas: [nombre de cada una y para qué]. Columnas: [..].
Fórmulas: [totales, días entre dos fechas, semáforo de vencimiento].
Llénelo con 3 renglones de ejemplo marcados «EJEMPLO», para ver que las fórmulas funcionan.
```

**Plantilla para un oficio:**

```
Arme un oficio en Word con el membrete de SINAC.
Para: [entidad, dependencia y ciudad]. Asunto: [..].
Lo que tiene que decir: [..].
Firma: [nombre y cargo].
Lo que no le haya dado va entre [corchetes].
```

**Plantilla para una presentación:**

```
Convierta [esto] en una presentación de [6] diapositivas para [quién].
Sin tecnicismos y con una gráfica de [qué]. Al final, lo que tiene que hacer cada uno.
```

## 6. No creerle todo: pedir la fuente

**El video.** La IA se equivoca con la misma seguridad con que acierta; a eso
le llaman «alucinaciones». Es un asistente, no un experto: se le revisa el
trabajo.

Para lo importante está el modo **Investigación** (en el botón «+»): busca en
internet y arma la respuesta con fuentes. En la prueba del video revisó cerca de
300 fuentes en 7 minutos. Según el video, es del plan de pago.

La regla del video: **si no le da una fuente exacta que usted pueda abrir, no use
el dato.**

**Ya es regla en este trabajo** (los 12 mandamientos de `CLAUDE.md`):

- cada número se puede rastrear hasta su fuente (el 10);
- lo verificado no se mezcla con lo supuesto (el 3);
- se revisa contra la evidencia real, no contra la teoría que suena bien (el 2).

**Plantilla para investigar:**

```
Investigue [pregunta].
Use fuentes oficiales: [el Ministerio de Salud, la Superintendencia Nacional de Salud, la ADRES, el Diario Oficial …].
Cada dato con su fuente, el enlace y la fecha del documento. Si no encuentra la fuente oficial, dígalo; no lo complete de memoria.
Al final, una tabla: dato · fuente · enlace · fecha.
```

**Antes de usar una respuesta, revise:**

1. ¿Cada número dice de qué archivo, hoja, fila o página sale?
2. ¿Cada norma trae número, año, artículo y el enlace oficial? Ábralo.
3. ¿Algo suena demasiado seguro? Pregunte «¿de dónde sale esto?».
4. ¿Lo que faltaba quedó entre [corchetes], o lo rellenó?

## 7. Proyectos

**El video.** Un proyecto es una carpeta con instrucciones fijas y documentos de
contexto, para no volver a explicar quién es usted y de qué se habla. Se crea en
«+» → Proyectos → Nuevo proyecto, con el nombre y lo que se quiere lograr.
Después se llenan las «Instrucciones» y el contexto (los archivos). Con su
presupuesto adentro, a «¿cuánto puedo gastar en vacaciones?» le contestó con sus
propios números. Según el video, los proyectos son del plan de pago.

**Lo que ya está hecho:**

| Dónde | Lo que hace de proyecto |
|---|---|
| Claude Code (los chats de este repositorio) | `CLAUDE.md` son las instrucciones fijas, `docs/DECISIONES_DEL_AUDITOR.md` guarda sus decisiones y la bitácora es la memoria |
| claude.ai | La habilidad `contexto-cartera-hus` lleva el registro de decisiones, las guías de cada plataforma y la bitácora de los últimos 30 días (G-37). Hace de proyecto para todos los chats |

Cuando cambien las decisiones, la habilidad se arma de nuevo con
`tools\EMPAQUETAR_SKILLS_CLAUDE.cmd` (sesión normal de Windows) y se reemplaza
en claude.ai, en Configuración → Skills.

**Lo que falta: un proyecto para el oro.** La habilidad deja por fuera los
frentes personales, y el oro es uno de ellos. Para crearlo:

1. En claude.ai vaya a «+» → Proyectos → Nuevo proyecto. De nombre, «Oro
   (personal)»; de objetivo, «Analizar el oro con las reglas medidas, sin
   recomendaciones».
2. En «Instrucciones», pegue el texto de abajo.
3. En el contexto, suba `GUIA_BOT_ORO.md`, que está en
   `C:\motor-glosas\repo\docs\`.

**Instrucciones del proyecto del oro:**

```
Este proyecto es mi análisis personal del oro (XAUUSD) con Tickmill, TradingView y MetaTrader 5. No es trabajo del hospital.
- No me diga cuándo comprar ni vender: muéstreme lo que dicen las reglas medidas y yo decido.
- El robot de MetaTrader va solo en la cuenta demo. Plata real, solo con mi orden expresa.
- La cuenta de práctica tiene 7.000 USD.
- Cada número con su fuente: de qué archivo, vela u hora sale.
- Lo medido manda sobre lo que dicen los videos: GUIA_BOT_ORO.md dice qué se midió y qué dio.
- Los informes del oro van en Word [con / sin] el membrete de SINAC.
```

La última línea queda entre corchetes porque todavía no lo ha decidido
(P-272): borre la opción que no quiera.

## 8. Instrucciones personales y memoria

**El video.** En los ajustes están el nombre, cómo quiere que Claude lo llame,
la descripción de su trabajo y las «Instrucciones para Claude». En las
instrucciones se escriben tres cosas, una sola vez: a qué se dedica, cómo quiere
que le respondan y qué no quiere que Claude haga.

**Dónde está en su claude.ai** (captura de Yesid del 02-12-2026: su pantalla no
tiene «General», como la del video):

| Qué | Dónde |
|---|---|
| El nombre, cómo quiere que lo llame y su trabajo | Configuración → Cuenta → Perfil |
| Las instrucciones para Claude | Configuración → Tu Claude → Instrucciones (lo dice la ayuda de Anthropic) |
| La memoria | Configuración → Capacidades → Memoria (lo dicen guías de otras páginas: hay que verlo en su pantalla) |

**La memoria** guarda lo que va saliendo en las conversaciones:

- para guardar algo, escriba «recuerde que …»;
- para borrarlo, escriba «borre de su memoria que …»;
- en la memoria se ve qué quedó guardado, y ahí mismo se borra.

En su perfil, el 02-12, Claude lo llamaba «AUD SINAC SC» y su trabajo decía
«Ingeniero de software». Si la cuenta es solo suya, cambie el nombre por el suyo
y el trabajo por la opción que más se le parezca.

**Lo que ya tiene:** «Todo oficio, carta, respuesta, informe o acta que me
entregues va en Word con el membrete de SINAC (habilidad oficios-sinac). Lo que
no sepas va entre [corchetes].»

**El texto propuesto** sale de sus decisiones del registro (sección 1). Lo
redactó Claude; usted lo ajusta:

```
Soy Yesid, auditor de cuentas médicas y de Cartera de SINAC SC SAS para la E.S.E. Hospital Universitario de Santander (Bucaramanga). Trabajo glosas, devoluciones, notas crédito, conciliaciones, radicación y cartera con las EPS y la ADRES. Aparte, llevo un análisis personal del oro.

Cómo quiero que me responda:
- En español claro, de usted y sin tecnicismos.
- Primero la respuesta exacta a lo que pregunté; lo demás, solo si cambia lo que voy a hacer.
- Si pido dos o más cosas, hágalas todas.
- Soluciones, no problemas: nunca un «no se puede» sin la salida.
- Un valor que yo le doy (un código, una fecha, un número) se usa tal cual.
- Lo que no cuadre, dígamelo en una frase aunque no lo haya preguntado.
- Lo que tenga que pegar en otro lado, démelo en un recuadro listo para copiar.

Lo que no quiero:
- Que invente datos, códigos, tarifas, artículos ni fechas. Sin evidencia, diga «no existe evidencia suficiente»; lo que falte va entre [corchetes].
- Que decida por mí lo legal, lo clínico o lo de plata.
- Que me diga cuándo comprar o vender en el oro.
- Que me vuelva a preguntar lo que ya le expliqué.

Formato: todo oficio, carta, respuesta, informe o acta va en Word con el membrete de SINAC (habilidad oficios-sinac).
```

**De dónde sale cada renglón** (registro de decisiones):

| Renglón | Decisión |
|---|---|
| Español claro, de usted y sin tecnicismos | G-16 |
| Primero la respuesta exacta | G-15 |
| Si pido dos o más cosas, todas | G-18 |
| Soluciones, no problemas | G-17 |
| Un valor que doy se usa tal cual | G-19 |
| Lo que no cuadre, en una frase | G-21 |
| Lo que se pega, en un recuadro | G-54 |
| No inventar; [corchetes] | G-35 |
| Lo legal, clínico o de plata lo decide él | G-22 |
| No decir cuándo comprar o vender | G-47 |
| El membrete de SINAC | G-36 y su preferencia actual |

**La memoria en este repositorio.** Cuando usted escribe «guarde esto en su
memoria» en un chat de Claude Code, se anota en el registro de decisiones, con
su frase y la fecha (G-06). Así lo encuentra el chat siguiente.

## Plan de 10 minutos

El último consejo del video: no intente las ocho. Escoja una y hágala ya.

1. **Hoy:** pegue sus instrucciones personales (consejo 8). Son dos minutos.
2. **La próxima vez que suba una captura o un archivo,** agréguele una línea de
   contexto (consejo 3).
3. **Cuando un dato importe,** pregunte «¿de dónde sale?» (consejo 6).

---

*Fuente:* el video 6 del 01-12-2026, pasado a texto en el chat de ese día. Las
cifras de los ejemplos (FEMSA, el INEGI, la calculadora, la investigación) son
las que dice el video; no se verificaron aparte. Lo que es de este trabajo sale
de `CLAUDE.md` y de `docs/DECISIONES_DEL_AUDITOR.md`.
