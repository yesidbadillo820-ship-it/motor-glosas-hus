### G-73 grupo R, lote 8: el rótulo sin fecha de recepción y el aviso de la etapa (09-12)

Del grupo R del informe, Yesid escribió el 09-12-2026: «R: de acuerdo con las 54. Hágalas
con su prueba y en PR en borrador». El primer lote dio 23 por cerrados sin obra, porque
dicen «se queda así». Al repasarlos contra el código, dos de ellos sí piden algo que la
pantalla no tenía:
- P-95: «se queda así, con el rótulo "sin fecha de recepción"»;
- P-105: «se queda así, con un aviso de que se tomó como ratificación».

Este lote hace esos dos. Los otros 21 siguen cerrados como están. Rama
`opencode/g73-grupo-r-lote-8`, PR en borrador contra `motor-glosas`.

**P-95 · Vencimientos dice cuándo el plazo no se contó desde la recepción.** Una glosa
que no tiene fecha de recepción pero sí la de radicación de la factura se sigue contando
desde la radicación. Es el lado prudente: puede salir crítica antes de tiempo, nunca
tarde. La cuenta no cambia. Lo nuevo es que el tablero lo dice:
- debajo de la fecha de la tabla sale el rótulo «sin fecha de recepción»;
- al pasar el mouse dice de dónde se contó el plazo y pide completar la fecha;
- sale en la pantalla de siempre y en «Lo que vence» de la página nueva;
- sale también en la que no tiene ninguna fecha y se contó con el plazo guardado.

Al ponerle la fecha de recepción, el plazo cuenta desde ahí y el rótulo se quita. El dato
sale de la misma regla que cuenta los días (`desde_donde_se_conto`, junto a
`dias_restantes_de`), y una prueba amarra las dos para que no se separen.

**P-105 · El resultado avisa cuando el texto mandó otra etapa que la marcada.** Si se
marca «Inicial» y el texto dice «RATIFICA», «MANTIENE LA GLOSA» o «RESPUESTA A
CONCILIACIÓN», sigue mandando el texto (Caso Q). El letrero de la cabecera ya decía
«⚠️ ETAPA: RATIFICACIÓN DETECTADA». Ahora agrega «se tomó como ratificación, aunque se
marcó «Inicial»». Al pasar el mouse explica por qué, y dice que si no lo es se corrija el
texto y se vuelva a analizar.
- La etapa marcada se guarda con el resultado solo en la página. El servidor no la
  devuelve, así que el contrato congelado de «Analizar» no cambia.
- Como la pantalla trae «Inicial» por defecto, el aviso sale también cuando nadie la
  escogió. Igual es cierto: el motor no la tomó como inicial.
- Con la etapa marcada como «Ratificación», el letrero es el de siempre.

Ninguno de los dos es una red: no tocan el texto de ningún escrito. La guía de uso dice
las dos cosas: el capítulo 4.8, Vencimientos, y la tabla del resultado de «Analizar
glosa».

**Lo que no cuadraba, visto de paso.** La guía (4.8) decía «las glosas sin fecha de
recepción no tienen plazo». Desde el 20-10 el motor las cuenta desde la radicación de la
factura cuando la tiene. Quedó escrito como es: sin plazo quedan solo las que no tienen
ninguna de las dos fechas ni el plazo que guardó el análisis.

#### PENDIENTE
- Verlo en el PC con una glosa real sin fecha de recepción. El rótulo sale solo en
  Vencimientos, y en la pantalla que abre la glosa no.

#### LO QUE SIGUE
- Los lotes del G-73 que esperan su batería: E1, E2, E3, R4, R5, R6, R7 y este R8.

#### CHANGELOG
- `app/services/vencimiento_dinamico.py`:
  - `desde_donde_se_conto(glosa)`, que da «recepcion», «radicacion» o «guardado»;
  - sus tres constantes.
- `app/services/motor_vencimientos.py`: `GlosaEnRiesgo.como_dict()` trae
  `plazo_contado_desde`.
- `static/index.html`:
  - `vencRotuloDelPlazo(g)` en la celda de la fecha de `vencPintarTabla`, con el estilo
    `.venc-sin-recep`;
  - `_avisoDeLaEtapa(d)` en `pintarCabeceraResultado`;
  - `analizar()` guarda `d._etapa_marcada` del formulario antes de pintar.
- `static/v2/v2-pantallas.js`: `rotuloDelPlazo(g)` en `celdaVence`.
- `static/v2/v2.css`: `.pl-sin-recep`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: el capítulo 4.8 y la fila «Defensa técnica».
- Pruebas nuevas:
  - `tests/test_services/test_sin_fecha_de_recepcion_lo_dice_vencimientos.py`;
  - `tests/test_api/test_el_aviso_de_la_etapa_que_se_marco.py`.
- Pruebas ajustadas: la primera batería completa salió ROJA, con 10 fallas de este lote.
  Tres pruebas corren en Node la cabecera del resultado (`pintarCabeceraResultado`) o la
  celda de Vencimientos (`celdaVence`). Copian solo esas funciones, y ahora las dos
  llaman a una función de ayuda nueva (`_avisoDeLaEtapa`, `rotuloDelPlazo`) que no iba en
  la copia: «is not defined». Ahora la copian también. Las pruebas son:
  - `test_la_cabecera_dice_que_es_cada_dato.py` (5);
  - `test_un_concepto_no_contesta_la_glosa_de_otro.py` (1);
  - `test_lo_que_salio_en_la_prueba_de_radicacion_y_plazos.py` (4).
- La segunda batería salió ROJA con 1 falla que no es del lote:
  `test_glosin_el_robotcito.py`. El saludo de DAN va con la hora de Bogotá
  (`copy_calido.saludo_por_hora`), y de 0 a 5 de la mañana dice «¡Trabajando temprano».
  La prueba aceptaba solo «Buenos días», «Buenas tardes» y «Buenas noches», así que
  fallaba en cualquier rama que corriera la batería de 0 a 5 de Bogotá; esta corrió a las
  00:0x. Ahora acepta los cuatro saludos. El mismo arreglo va en E5 y E6, que corren a
  esta hora, y se fusiona sin choque porque es idéntico.
