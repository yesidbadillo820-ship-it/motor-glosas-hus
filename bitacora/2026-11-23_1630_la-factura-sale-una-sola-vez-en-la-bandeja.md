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
- Las que ya salían aparte se ocultan la próxima vez que se analice su concepto.
  No se borra ninguna, y cada una queda en «Auditoría». Para ocultarse, una
  glosa tiene que cumplir todo esto:
  - ser de la misma factura y tener el mismo código;
  - ser de la misma vuelta: una respuesta a la ratificación no se junta con una
    primera respuesta;
  - tener el mismo texto o el mismo valor del concepto.
  - Si varios conceptos tienen el mismo código y el mismo valor, no se sabe de
    cuál era cada vieja. Se ocultan cuando todos ya tienen su respuesta nueva:
    ahí sobran, sean de cuál sean.
  - La que ya se radicó en la EPS no se toca.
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

**El piloto de la herramienta (23-11, 16:35).** Yesid corrió `--piloto`. La
GL-2696 le pasó su respuesta al concepto 1418969 de la GL-1855 (factura
HUS0000541592) y dejó de contarse aparte. Quedan 2.260 ($ 504.317.633) para
`--arreglar`.

**La consulta de la HUS0000574652 en el PC (23-11, solo leyendo).** Trajo esto:

| Glosa | Estado | Etapa | Entidad guardada | Código | Valor |
|---|---|---|---|---|---|
| #9444 (la del libro) | RESPONDIDA | RESPUESTA A GLOSA | SURA EPS | CL0101 | $ 263.500 |
| #9475 y #9477 | RESPONDIDA | INICIAL | SURA EPS | CL0101 | $ 210.100 |
| #9533 | RESPONDIDA | RESPUESTA | SURA EPS | CL0101 | $ 210.100 |
| #9534 y #9535 | RESPONDIDA | RESPUESTA | SURA EPS | CL0801 | $ 26.700 |

- El tercero de la #9444 es SEGUROS DE VIDA SURAMERICANA S.A., con NIT 890903790
  y plan U220371.
- Sus tres conceptos son CL0101 por $210.100 y dos CL0801 por $26.700. Las dos
  VDRL tienen el mismo código y el mismo valor.
- Ningún motivo de la entidad nombra «SURA». Por eso la entidad del escrito no
  salió del texto, sino de la entidad guardada.

**Tres arreglos más, por esa consulta:**
- **Las gemelas.** Con la regla del mismo texto, la #9534 y la #9535 habrían
  seguido a la vista. Ahora se ocultan cuando las dos VDRL tienen su respuesta
  nueva. La #9475 y la #9477 se ocultan por su valor, porque ningún otro concepto
  tiene CL0101 por $210.100.
  - Hay una prueba con estas seis glosas: tras «Analizar todos», en la bandeja
    queda solo la del libro.
- **La entidad.** La #9444 entró antes del 17-11. Ese día se arregló que la
  importación confundiera «SURA» con «SURAMERICANA», pero las que ya estaban
  quedaron como «SURA EPS».
  - `tools/aseguradora_guardada_como_eps.py` les pone el nombre de su tercero.
    Solo toca las que tienen un tercero de aseguradora: su nombre dice SEGUROS,
    ARL, SOAT o RIESGOS.
    - Sin opciones solo lee. Con `--piloto` hace una, con `--arreglar` todas, y
      `--deshacer` lo devuelve.
  - El motor reconoce SEGUROS DE VIDA SURAMERICANA como ARL.
  - Al abrir una glosa, Analizar ya no escoge la primera entidad «que esté
    dentro» del nombre. Usa la regla de la caja de conceptos: primero el nombre
    exacto.
- **La etapa.** RESPUESTA se mostraba como «Segunda respuesta» y es la de
  siempre: el motor la llama «RESPUESTA A GLOSA» y la trata como la primera.
  Ahora dice «Respuesta a la glosa».

**En el PC, después de fusionar (23-11, 17:18).** Yesid fusionó el #1258, corrió
el autodespliegue y luego las dos herramientas.

La de la aseguradora, primero solo leyendo:

| Glosas guardadas como «SURA EPS» | Cuántas | Plata |
|---|---|---|
| Quedan como SEGUROS DE VIDA SURAMERICANA S.A. (la ARL) | 10 | |
| Quedan como SEGUROS GENERALES SURAMERICANA S. A. (el SOAT) | 4 | |
| En total | 14 | $ 21.882.918 |

- **El piloto:** la GL-1806 (factura HUS0000539419) quedó «SEGUROS DE VIDA
  SURAMERICANA S.A.». Faltan 13 para `--arreglar`.
- El SOAT queda con el nombre de su tercero, sin «SOAT UVB», que es como lo
  importa el libro desde el 17-11. El motor lo trata como aseguradora (SEGUROS) y
  ya no como la EPS.

La de PN-62, con `--arreglar`:
- 2.260 glosas del concepto dejaron de contarse aparte, por $ 504.317.633.
- 2.141 respuestas pasaron a su concepto.
- Quedan 5 que no se tocan: 4 son de otra factura que su concepto y 1 tiene otro
  código.
- Las glosas viejas de SURA no estaban ahí, porque no traen el número del
  concepto. Se ocultan al volver a analizar la factura.

#### PENDIENTE
- **Lo que sigue en el PC:**
  1. Mirar la GL-1806 en Analizar. La entidad debe salir con su nombre nuevo.
     Luego, `tools\aseguradora_guardada_como_eps.py --arreglar` para las otras 13,
     entre ellas la #9444.
  2. Volver a analizar la HUS0000574652 con «Analizar todos». En la bandeja debe
     quedar solo la #9444, a nombre de SEGUROS DE VIDA SURAMERICANA y con la
     etapa «Respuesta a la glosa».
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
- Falta saber por dónde radica Cartera a SURA ARL (portal o correo), para
  anotarlo en el registro.

#### LO QUE SIGUE
- Lo que dejó la misma factura y todavía no se arregla:
  - el control de calidad validó un «protocolo» que el escrito no nombra;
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
- Por la consulta del PC:
  - `las_que_ya_lo_contestaban()` toma también el mismo valor, con la misma
    vuelta, y con los conceptos gemelos espera a que todos tengan su respuesta;
  - `app/services/aseguradora_guardada_como_eps.py` y
    `tools/aseguradora_guardada_como_eps.py` (nuevos);
  - `glosa_ia_prompts._TOKENS_ARL_CANONICAS` lleva SEGUROS DE VIDA SURAMERICANA;
  - `registro_actividad.NOMBRE_DE_LA_ACCION`: las acciones nuevas, en claro;
  - `static/index.html`:
    - `responderGlosa` escoge la entidad con `seleccionarEntidadEnDesplegable`;
    - la etapa RESPUESTA se llama «Respuesta a la glosa».
- Pruebas:
  - `tests/test_services/test_la_factura_sale_una_vez.py` (38) y
    `tests/test_services/test_aseguradora_guardada_como_eps.py` (21);
  - el índice nuevo, en `tests/test_core/test_indices_historial.py`;
  - `tests/test_frontend/test_revision_c_pantalla.py` carga la función de la
    entidad, que ahora usa `responderGlosa`.
