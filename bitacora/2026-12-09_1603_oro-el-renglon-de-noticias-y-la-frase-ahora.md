### Oro: el renglón de noticias y la frase «Ahora» del tablero (09-12)

**Lo que pidió Yesid** (09-12, en la tarde, después de la Fed): «si agregue el renglon de noticias y la
frase». Contestaba a lo que se le propuso (nota de las 15:09):

- un renglón con la próxima noticia y cuánto falta, con las fechas oficiales de la Fed y del BLS;
- arriba del tablero, una frase con lo que pasa ahora;
- todo en un solo script, probado en el banco (G-72);
- que el script deje de entrar antes de una noticia es decisión suya, y antes se mide en 17 años. Por
  eso la estrategia no se tocó.

**Lo que se hizo.**

- Las fechas salen de los calendarios oficiales, bajados el 09-12:

  | Noticia | Fechas cargadas | Hora de Nueva York |
  |---|---|---|
  | Fed (tasas) | 10, del 28-10-2026 al 17-11-2027 (las de 2027 son tentativas) | 14:00 |
  | IPC (inflación) | 14, del 10-11-2026 al 10-12-2027 | 8:30 |
  | Empleo de EE. UU. | 14, del 06-11-2026 al 03-12-2027 | 8:30 |

  El empleo no siempre sale el primer viernes: el 08-01-2027 y el 08-10-2027 sale el segundo.
- El tablero «Ahora» del script:
  - arriba va la frase. A las 13:55 de hoy decía «Ahora: nada · Fed en 5 min · Noche a las 19:00»;
  - después de «Noche» va el renglón «Próxima noticia», por ejemplo «IPC (inflación) mañana 08:30 · en
    17 h 29 min»;
  - durante la hora siguiente a la noticia, ese renglón dice «Última noticia», por ejemplo «Fed (tasas)
    salió 14:00 · hace 7 min»;
  - los dos van en ámbar desde una hora antes de la noticia hasta una hora después.
- En el gráfico hay una línea ámbar a la hora de cada noticia de hoy, con su nombre. Reemplaza la del
  «empleo de EE. UU. (probable)», que salía todos los primeros viernes. Se apaga en «6 · El mapa» →
  «Noticias».
- La estrategia, el Probador y las órdenes quedan iguales.
- Lo comprobado:
  - el banco del script tiene 65 pruebas, todas en verde;
  - se revisaron los 41.930 minutos reales del 27-10 al 09-12, con 3 ajustes. En ninguno pasa de 54
    caracteres un renglón de la frase, de 48 uno del tablero ni de 46 una etiqueta;
  - la frase fue de dos renglones en 4.045 de esos minutos, casi siempre con la orden de la Ruptura
    puesta;
  - se probaron 5 minutos reales: la Fed de hoy, antes y después; el empleo del 04-12; el IPC del 10-11, y
    la víspera de la Fed;
  - las fechas son las mismas en el script y en la copia de Python, y cada una cae en su día y a su hora;
  - el banco ve el error puesto a propósito: la frase sin el segundo renglón;
  - con el código anterior, las pruebas nuevas fallan (G-68);
  - el script compila en TradingView sin errores ni avisos, y sin mandar datos personales;
  - la verificación completa (`bash scripts/verificar.sh`) salió en ROJO la primera vez:
    - 4 pruebas de `tests/test_mercados/test_oro_mapa.py` buscaban las filas del tablero por su número;
    - con la frase y la noticia, «Lote» pasó a la fila 5, «Ruptura (1 h)» a la 7 y «Próxima hora» a la
      11;
    - ahora buscan la fila por su nombre y revisan que su ayuda vaya en esa misma fila;
  - la segunda vez salió VERDE: 38.921 pruebas, en 20 minutos.
- De paso se corrigió la ayuda de la frase. Decía «la que salió hace menos de una hora», y en el minuto 60
  todavía la muestra («hace 1 h 0 min»). Ahora dice «una hora o menos».
- Quedó en la guía (`docs/GUIA_BOT_ORO.md`):
  - en la sección 19, «Las noticias y la frase «Ahora»», con cómo se cargan las fechas nuevas;
  - y en la sección 13.

#### PENDIENTE

- Que Yesid copie el script nuevo en TradingView: los pasos están en la respuesta del chat y en la guía
  (sección 19, «Cómo se pone»).
- Mañana 10-12 a las 08:30 sale el IPC. Si Yesid manda la foto, se compara con el banco, y lo que haya que
  arreglar va en el PR que esté abierto (G-72).
- Las fechas nuevas se cargan antes del 10-12-2027, o antes si la Fed o el BLS cambian una (guía,
  sección 19).
- Que el script deje de entrar antes de una noticia sigue siendo decisión de Yesid. Si la quiere, antes se
  mide en 17 años.
- Siguen los pendientes de la nota de las 15:09:
  - el bot que conoce (nombre o enlace);
  - los archivos de OroBot en la cuenta demo.

#### LO QUE SIGUE

- Con la foto del IPC de mañana, grabar el caso real en el banco.
- Con el nombre del bot, medirlo.

#### CHANGELOG

- `mercados/oro/tradingview/mapa.py`:
  - las 38 fechas (`NOTICIAS`);
  - `noticia_del_tablero`, `noticias_de_hoy`, `_fila_noticia`, `_noticia_en_frase`, `_proxima_noche` y
    `_frase`;
  - `Ajustes.ver_noticias` y `Mapa.frase`;
  - el tablero lleva el renglón de la noticia;
  - `revisar` mide cada renglón de la frase (`ANCHO_FRASE` = 54);
  - las etiquetas de la hora salen de las noticias de hoy, no del primer viernes.
- `mercados/oro/tradingview/oro_pro_estrategia.pine`:
  - sección 7.8: las fechas y las funciones, iguales a las de Python;
  - la entrada «Noticias» del grupo 6;
  - la línea del mapa con su nota;
  - el tablero de 15 renglones: la frase arriba y la noticia en el renglón 9.
- `mercados/oro/tradingview/compilados.json`: la huella del script compilado.
- `tests/test_mercados/test_oro_banco_script.py`:
  - textos, ajustes, constantes y fechas iguales en el script y en Python;
  - las fechas oficiales;
  - el renglón y la frase en los bordes, incluido el cambio de hora del 01-11;
  - los 5 minutos reales;
  - el error puesto a propósito;
  - las fotos, con los renglones corridos.
- `tests/test_mercados/test_oro_mapa.py`: `_fila_del_tablero` busca la fila del tablero por su nombre, y
  las 4 pruebas que tenían el número de fila escrito revisan que la ayuda vaya en la misma fila.
- `docs/GUIA_BOT_ORO.md`: secciones 13 y 19.
- Rama nueva `claude/oro-noticias-179685026216224`: la del PR #1471 ya estaba fusionada, y el servidor no
  deja forzar el push.
