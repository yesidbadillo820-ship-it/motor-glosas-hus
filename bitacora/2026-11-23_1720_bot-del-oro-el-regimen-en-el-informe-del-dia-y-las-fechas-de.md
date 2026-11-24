### bot del oro: el régimen en el informe del día y las fechas de verano de Yahoo (23-11)

**Lo que pidió Yesid.** «sí, ponga el régimen del oro en el informe del día»
(23-11-2026). Era la idea que quedó pendiente del análisis de los videos: el
curso «Manual del trader uniactivo XAUUSD» lee el oro en tres regímenes
(expansión, normalización y transición) antes de buscar una entrada.

**Lo que se hizo.** El informe del día trae ahora el régimen del oro:

- en la consola (RÉGIMEN DEL ORO, después de la tendencia);
- en la página, en «Hoy», antes de las posibles entradas, con una barra de tres
  tercios y la marca del día;
- en lo que recibe la IA (primer párrafo de la lectura) y en la lectura por
  reglas;
- con su ficha nueva, M05, con las palabras del curso y el minuto del video.

El autor del curso lee los regímenes a ojo, y lo advierte: su gráfico «no es
100 % objetivo». El bot los mide con una cuenta sobre el último mes:

- cuánto recorrió el oro sumando cada día;
- cuánto avanzó en neto;
- qué parte del recorrido fue avance neto (la eficiencia de Kaufman).

Los cortes no se inventaron: son los tercios de la historia del oro desde el
año 2000. Al lado va, medido igual que «días como hoy», qué pasó en el mes
siguiente a los días del mismo régimen, contra un día cualquiera.

**Lo que dio con los datos reales** (Yahoo, del 30-08-2000 al 20-11-2026):

- Hoy el oro está en **expansión, a la baja**. En el último mes bajó 545 USD
  en neto (−13,42 %), y el 42,9 % de lo que recorrió fue avance neto. Lo que
  recorrió en el mes (1.269,60 USD, el 36 % del precio) es más que en el 97 %
  de los días desde el año 2000.
- En la historia, **ningún régimen anticipó el mes siguiente**. Después de la
  expansión, el oro siguió en la misma dirección el 47,7 % de las veces; después
  de un día cualquiera, el 50,1 %. El mes siguiente fue igual de eficiente que
  cualquiera (22,8 % contra 23,4 %). Con la normalización pasó lo mismo. En la
  transición hay pocos episodios para concluir.
- El régimen dura poco: una racha de expansión dura 3 sesiones (mediana). Las
  «fases de semanas o meses» se ven en el gráfico hacia atrás, pero no se
  sostienen hacia adelante.

Por eso el informe lo dice así: el régimen «describe el último mes, no el que
viene».

**El ejemplo del propio curso (caso real, mandamiento 12).** El autor mostró en
diciembre de 2025 una normalización, una expansión y una transición «en el
momento actual». El bot, día por día y sin mirar el futuro:

- coincide en la normalización de mayo a agosto de 2025;
- coincide en la expansión de septiembre y octubre;
- no coincide en la transición. El 23-12-2025 dice expansión: ese mes el oro
  había subido 10,45 % casi en línea recta. Marca transición el 29 y el 30 de
  diciembre.

El autor compara con la expansión anterior; el bot compara el último mes con 26
años de historia.

**El cupo de la IA.** La lectura del día ya usaba 6.210 tokens de entrada.
Groq da gratis 8.000 por minuto, contando los 1.400 que se reservan para la
respuesta. Con el régimen completo se pasaba (8.267) y la IA no habría
contestado: se contó con el mismo contador de tokens de esos modelos. A la IA
le llega ahora una sola línea, con el régimen, su eficiencia, los cortes y la
conclusión, y la lectura queda en 7.726. El detalle sigue en la consola y en la
página.

**Lo que no cuadraba y se arregló.** Al revisar los datos aparecieron 800
sesiones del oro con fecha de domingo. La causa: Yahoo marca cada vela a la
medianoche de Nueva York y el bot usaba todo el año la hora de invierno. Así, de
marzo a noviembre:

- cada vela salía con la fecha del día anterior;
- la sesión abierta entraba a las cuentas como si hubiera cerrado.

Ahora se usa la hora de la bolsa, con su horario de verano. Los precios no
cambian. Se recuperó además la sesión del 04-07-2025, que se perdía. Los
informes que ya se armaron, todos de noviembre, no tuvieron el problema de la
sesión abierta.

Nada de esto es una orden de comprar o vender: es plata, y es decisión de
Yesid (G-47).

#### PENDIENTE

- Que Yesid corra `py -m mercados.oro analizar` en el PC cuando este cambio
  esté fusionado y el autodespliegue lo haya bajado. Debe salir la sección
  RÉGIMEN DEL ORO y, en la página, la tarjeta del régimen en «Hoy».
- Queda cerrado el pendiente del análisis de los videos (bitácora del 23-11,
  16:10): el régimen ya está en el informe del día.
- Ojo con el cupo de la IA: la lectura del día quedó en 7.726 de los 8.000
  tokens por minuto. Si un día la lectura sale «por reglas» con «Groq no
  respondió… 413» o «Request too large», hay que recortar lo que se le manda.
  Lo que más pesa son las fichas, unos 2.200 tokens.

#### LO QUE SIGUE

- Si Yesid quiere, se puede medir el régimen con otra ventana (dos semanas o
  tres meses). La exploración del 23-11 con 20, 40 y 60 sesiones dio lo mismo:
  ninguno anticipó el mes siguiente.

#### CHANGELOG

- `mercados/oro/regimen.py` (nuevo):
  - `eficiencias()`: la proporción del recorrido que fue avance neto, día por
    día (Kaufman, 21 sesiones);
  - `clasificar()`: los tercios de la historia;
  - `despues()`: el mes siguiente, contra un día cualquiera, por episodios y
    con la corrección por dos preguntas;
  - `conclusion()`: la frase que sale de los veredictos;
  - `de_hoy()`: todo junto, o el motivo si no hay historia (hacen falta 522
    sesiones).
- `analisis.foto()`: la clave `regimen`.
- `informe.py`:
  - `frase_regimen()`, `frase_racha()`, `frase_despues()` y `texto_regimen()`
    (consola);
  - `lineas_de_regimen()`: una sola línea corta para la IA, por el cupo de
    Groq. Por la misma razón, `fichas_de_la_foto()` no manda la ficha M05 con
    la lectura;
  - el párrafo «Régimen.» en la lectura por reglas.
- `ia.TAREA_LECTURA`: el primer párrafo pide el régimen y si anticipó algo.
- `plantilla_oro.html`: `tarjetaRegimen()` y `termometro()` en «Hoy», antes de
  las posibles entradas.
- `conocimiento.json`: la ficha M05 (curso de Enigmatic Trading, min. 19:24 a
  22:07 y 27:39 a 28:45), con `medida: regimen`.
- `fuentes.py`: `zona_de_la_bolsa()`; `velas_de_yahoo()` saca la fecha con la
  zona de la bolsa (America/New_York) y su horario de verano. Si la zona no
  existe, avisa y usa el desfase de antes.
- Pruebas:
  - `tests/test_mercados/test_oro_regimen.py` (nuevo, 21). Cubren las cuentas a
    lápiz, los cortes, la falta de historia, la cuenta a mano de lo que vino
    después, la auditoría en paseos al azar (no inventa), el control con
    tendencias que sí duran (lo encuentra) y el tamaño de lo que va a la IA;
  - 3 más en `test_oro_fuentes.py` (fechas de verano, sesión abierta en verano y
    zona desconocida);
  - ajustes en `test_oro_cli_y_web.py` y `test_oro_conocimiento.py`.
- `docs/GUIA_BOT_ORO.md`:
  - sección 4 (las fechas de verano);
  - sección 5 (cómo se lee el régimen);
  - sección 12 nueva (lo que dio con los datos reales);
  - «Lo que todavía no hace» pasa a ser la 13;
  - ya son 51 fichas.
