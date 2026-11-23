### La factura sale una sola vez en la bandeja (23-11) (Claude Code)

**De dónde salió.** Era la primera factura en vivo: la HUS0000574652, de SURA ARL,
por $263.500, con tres conceptos del DGH. Salía tres veces en la bandeja:
- la #9444, que es la glosa del libro;
- la #9475 y la #9477, que había creado «Analizar».

El análisis del lote creó otras tres: GL-9533, GL-9534 y GL-9535. Yesid dijo:
«corregir porque me sale tres veces en la bandeja deberia ser una sola asi yo la
hubiese reanalizado mil veces asi la hubiera subido por error 10 veces el motor
debe reconocer la factura no duplicarla y siempre dejar el concepto mas
reciente». Quedó como PN-82.

**Por qué pasaba.** El concepto se escoge en la caja «Conceptos vinculados a esta
factura».
- Desde el 17-09, el motor no reutilizaba ninguna fila cuando se escogía un
  concepto. Fue para no juntar dos renglones iguales, como las cuatro bolsas de
  dextrosa de la HUS0000549506.
- Pero tampoco guardaba de qué concepto era la respuesta. Cada análisis creaba
  una glosa nueva, que se contaba aparte de la del libro, y el concepto se
  quedaba sin su respuesta.
- PN-62 (20-11) dejó escrito que las nuevas seguían quedando aparte.

**Qué se hizo** (rama `claude/fix-import-audit-issues-xRJw7`):
- La glosa que guarda la respuesta de un concepto ahora dice cuál concepto
  contesta. Volver a analizar ese concepto, 1 o 1.000 veces, reescribe esa misma
  glosa. Esa glosa queda oculta: la que sale en la bandeja es la del libro, una
  sola vez.
- El escrito pasa al concepto, siempre el más reciente. También cuando después
  se re-analiza, se edita a mano, se refina o se restaura una versión.
- Las que ya salían aparte, del mismo concepto y con el mismo texto, se ocultan
  la próxima vez que se analice ese concepto. No se borra ninguna, y cada una
  queda en «Auditoría».
  - Si dos conceptos de la factura tienen los mismos datos, no se adivina de
    cuál era la vieja: queda como está.
  - La que ya se radicó en la EPS tampoco se toca.
- La glosa del libro queda al día:
  - pasa a RESPONDIDA cuando todos sus conceptos tienen respuesta;
  - queda LISTA solo si todos están listos;
  - si a uno le falta la respuesta, queda NO LISTA y la ficha dice cuál.
  - No se tocan su plata, ni la que tiene decisión de la EPS, nota crédito o
    está ratificada.
- Un renglón del DGH pegado en «Analizar glosa», cuya segunda columna es el
  número de un concepto guardado, cuenta como ese concepto (con las reglas de
  PN-61).
- **Los PDF.**
  - El PDF radicable de la ficha de la glosa del libro trae todos sus conceptos,
    como el consolidado del lote. Antes daba error, porque esa glosa no tenía
    escrito propio.
  - Los dos salen con la entidad, la factura y el radicado de la glosa del libro,
    y no con lo que tenía escogido el desplegable de Analizar.
- **Un defecto que salió de paso, en la portada del PDF consolidado.** La
  portada ponía la propia glosa del libro entre «los conceptos que este documento
  no responde», por los $263.500 completos, y ponía también las copias
  repetidas. Al lado dice: «Lo que no se contesta la entidad lo da por aceptado».
  Ahora cuentan los conceptos, y solo sale el que de verdad no va.
- La pantalla de Analizar lo dice en el resultado y en el lote: «Quedó en la glosa
  #… de la factura, en su concepto N de M».

**La herramienta de PN-62, corrida por Yesid el 23-11 a las 15:53, solo
leyendo.** Salió en el PC, en
`C:\Users\cartera\Documents\CONCEPTO_EN_SU_GLOSA_DEL_LIBRO_23112026_1553.xlsx`:

| Lo que contó | Cuántas | Plata |
|---|---|---|
| Glosas del concepto contadas aparte | 2.261 | $ 504.318.733 |
| · su respuesta pasa a su concepto | 2.142 | |
| · el mismo concepto, contestado otra vez | 119 | |
| · su glosa del libro ya está cerrada | 5 | |
| Sus glosas del libro (las que cuentan) | 424 | $ 737.717.918 |
| No se tocan (van a la lista) | 5 | |
| · tienen otra factura que su concepto | 4 | |
| · el concepto del DGH tiene otro código | 1 | |

Esas 2.261 son renglones del DGH pegados (con el número del concepto). **Las
que se crearon desde la caja de conceptos, como las de SURA, no traen ese número
y la herramienta no las ve.** Esas se ocultan cuando se vuelve a analizar su
concepto. Cuántas hay en la base, no se ha contado.

#### PENDIENTE
- **Que Yesid fusione el PR** y el motor se actualice.
  - Después se vuelve a analizar la HUS0000574652, concepto por concepto o con
    «Analizar todos».
  - En la bandeja debe quedar solo la #9444, con sus tres conceptos.
- **Correr la herramienta de PN-62 con `--piloto` y después con `--arreglar`**,
  cuando Yesid lo ordene. Pasa las 2.142 respuestas a su concepto y deja de
  contar aparte $ 504 millones.
- **No radicar el PDF consolidado que se bajó hoy de la HUS0000574652.** Su
  portada dice que no responde la glosa #9444 por $263.500.
- Contar, solo leyendo, cuántas glosas creadas desde la caja de conceptos siguen
  aparte (sin el número del concepto en el texto).
- La salida del robot de notas del acta 918 (NCDGH338297 SIN_CONFIRMACION,
  NCDGH338298 TIMEOUT, NCDGH338299 YA_PROCESADA) llegó a este chat. Es del chat
  del acta 918. Antes de volver a correr la 338297, hay que mirarla en el SIMED,
  para no subirla dos veces.
- Si en un concepto se acepta plata, la glosa del libro todavía no la suma. Ya
  era así antes: no lo cambia este arreglo.

#### LO QUE SIGUE
- Los arreglos del motor que dejó la misma factura:
  - la entidad sale «SURA EPS» en el escrito y no la ARL de la glosa del libro;
  - la etapa sale «Segunda respuesta» en una primera objeción;
  - el control de calidad validó un «protocolo» sin nombre;
  - el escrito cita la Ley 23 de 1981, art. 17, que el motor no tiene cargada.
- La factura HUS0000574652: escritos corregidos y radicada a más tardar el
  27-11, según la hoja de Cartera.

#### CHANGELOG
- `app/models/db.py` y `app/main.py`: la columna `historial.responde_concepto_id`
  y su índice `ix_historial_responde_concepto`. El arranque los crea en la base
  que ya existe.
- `app/services/respuesta_del_concepto.py` (nuevo):
  - busca el concepto del análisis, la glosa que ya lo contesta y las que lo
    contestaban aparte;
  - `entregar()` deja el escrito en el concepto, oculta la glosa y pone al día la
    glosa del libro;
  - arma los PDF de la glosa del libro;
  - `faltantes_del_consolidado()`;
  - el oyente de la sesión (`before_flush` y `after_flush_postexec`), que lleva
    al concepto cualquier cambio del escrito y no deja que esa glosa vuelva a la
    vista.
- `app/api/routers/analizar.py` (`_persistir_y_responder`): con el concepto,
  reescribe la glosa que lo contesta o crea una ya enlazada, y llama a
  `entregar()`. El resultado trae `glosa_del_libro`.
- `app/api/routers/glosas.py`:
  - el consolidado usa `faltantes_del_consolidado` y los datos de la glosa del
    libro;
  - `/{id}/dictamen.pdf` de una glosa del libro sale con todos sus conceptos.
- `app/services/bandeja_glosas.py` (`_escrito_guardado`): manda lo de los
  conceptos si es más nuevo que el escrito propio.
- `app/services/concepto_en_su_glosa_del_libro.py` (PN-62): `unir()` enlaza y
  `deshacer()` suelta.
- `app/repositories/glosa_repository.py` (`crear`): recibe el concepto.
- `app/models/schemas.py`: `GlosaDelLibro`, y `GlosaResult.glosa_del_libro`.
- `static/index.html` (`pintarGlosaDelLibro`, la nota del lote) y
  `static/v2/v2-bandeja.js` (el origen «CONCEPTOS» del veredicto).
- Pruebas:
  - `tests/test_services/test_la_factura_sale_una_vez.py`, con 35 pruebas;
  - el índice nuevo, en `tests/test_core/test_indices_historial.py`.
