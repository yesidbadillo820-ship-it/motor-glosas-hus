### MP-13 · «Analizar glosa» nombra el soporte con su archivo y su página (27-10)

**Por qué.** El arreglo de P-117 (el soporte se nombra con el archivo y la página del PDF donde está) solo estaba en el bot del lote del Dispensario. Yesid, 27-10-2026: «sí, también quiero que la pantalla nombre el archivo y la página». Ese mismo día decidió las dos preguntas que dejó el diseño:
- un PDF subido con el «+» que no está en Y:: «Solo se nombra lo de Y:»;
- la epicrisis que es una página titulada EPICRISIS dentro del HEV, sin archivo EPI: «Se quita, pero queda para revisar».

Quedó en MP-13 de `docs/DECISIONES_DEL_AUDITOR.md` (sección 5.8).

**Lo que hace ahora «Analizar glosa».**
- **Lee los PDF radicados de la factura en Y:**, los mismos que conoce el buscador de soportes, y busca en qué página está el documento que pide la glosa. Lo hace con la misma búsqueda del bot (el título del documento y el CUPS de la glosa; si no, el tipo de archivo de la Res. 2284/2023).
- **El escrito lo nombra** con la frase de P-117, por ejemplo: «LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS549506.PDF, PÁGINA 7, DE LOS SOPORTES RADICADOS CON LA FACTURA.». La IA recibe la frase lista; si no la escribe, el motor la pone antes de la petición, y si ya está no la repite.
- **Lo que no halla, lo ofrece** con la frase de MG-02 («EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS.»), y deja la nota «Revise … antes de radicar» con el porqué: la factura no tiene PDF en el servidor, los PDF son escaneados, el buscador se está armando, o se acabó el tiempo de lectura.
- **Ya no sale la frase vieja del 03-09** («EL SOPORTE REQUERIDO SE ENCUENTRA ÍNTEGRAMENTE VISIBLE … ARCHIVO ADJUNTO …»): decía «adjunto» sin que nada se adjuntara, y su folio salía como inventado en la revisión de citas, con lo que el escrito quedaba NO LISTO (comprobado en la versión anterior: «Folio 3» como FOLIO INVENTADO de severidad ALTA y «Un hallazgo GRAVE en la revisión de citas»). Se cambió una red por otra: no se sumó ninguna.
- **La página que halló el motor no sale como «folio inventado»**: la revisión de citas la toma como leída.
- **La frase del motor no tapa el freno «Responde a otra cosa».** La batería entera lo mostró: como la frase trae las palabras de la objeción («… LA EPICRISIS»), un escrito de la IA que se iba por otro lado salía LISTO. Ahora ese freno lee el escrito sin la frase que puso el motor (si la escribió la IA, sí cuenta).
- **Lo subido con el «+» no se nombra** con archivo y página (decisión de Yesid). El motor lo sigue leyendo para analizar, como siempre.
- **La epicrisis dentro del HEV:** el escrito la nombra en esa página, sin el «⛔ NO RADICAR TODAVÍA … hace falta la epicrisis», y queda la nota «Revise» para abrir esa página y comprobar que es la epicrisis de esa atención antes de radicar. Dos cosas las propuso Claude y quedaron marcadas así en DECISIONES: el panel de soportes tampoco dice que falta (para no contradecir el escrito), y vale solo dentro del HEV, que es lo que Yesid decidió. Si la página está en otro archivo (un resultado, una descripción quirúrgica), salen las dos cosas y el auditor decide (P-127).
- **En pantalla**, dentro de la tarjeta «📎 Los soportes de esta glosa» y antes del escrito, sale el bloque nuevo **«Lo que el escrito cita»**: un renglón por documento, «Citado» con el archivo y la página, o «Para revisar» si no se halló, y al pie en cuántos PDF se buscó y cuántos son escaneados. No se imprime: es trabajo interno, como «Revise». Se lee igual en modo oscuro (contraste mínimo medido 4,56 a 1).
- **El bot del Dispensario sigue dando lo mismo.** La búsqueda pasó a vivir en el motor y el bot la usa desde ahí. Se comparó la versión vieja con la nueva en 180.000 casos armados al azar: iguales. Sus pruebas pasan sin tocarlas.

**Cuánto cuesta leer Y:.** Se lee solo si la glosa pide un documento, con topes: hasta 25 PDF, ninguno de más de 15 MB y 10 segundos. Las glosas de la misma factura usan lo ya leído. Medido en el contenedor, en disco local (aquí no hay \\Prime): 25 PDF de prueba hechos a propósito, de 1 a 150 páginas (865 en total, 29,3 MB; el más grande de 11 MB; cinco con una imagen por página, como un escaneado con texto, y dos escaneados sin texto), tres corridas:
- la primera lectura tardó 1,85, 1,91 y 2,10 segundos; con el tope de 10 s del motor se leyeron los 25;
- la segunda (otra glosa de la misma factura) salió de la memoria en 0,9 milisegundos, igual a la primera;
- memoria: lo que queda guardado para esos 25 son unos 3,6 MB de texto; mientras lee, el proceso sube de 54 a unos 90 MB y el pico de Python es de 14 MB. *(Corregido el 28-10: aquí decía que con historias clínicas largas serían «unas decenas de MB». Eran unos 350 MB. Ahora la memoria tiene un tope de 64 MB; ver la revisión en contra, abajo.)*

En \\Prime falta medirlo: el registro del motor lo dice en cada glosa («[SOPORTES-PAGINAS] factura …: N PDF, N leídos, K sin texto, S s»). Si estorba, se apaga con `GLOSA_NOMBRAR_SOPORTES=0`.

**Vale para todo lo que analiza el motor:** la pantalla, el masivo y los lotes web. Es el mismo motor y la misma frase.

**Comprobado:**
- con 68 pruebas nuevas, con PDF de prueba hechos a propósito y la IA simulada: la página correcta, el CUPS que desempata, el DQX, la hoja de gasto, el escaneado, los topes, la caché, el buscador armándose, la red caída, la epicrisis dentro del HEV (y que en otro archivo no quita el «NO RADICAR»), lo subido con el «+», sin factura, el interruptor apagado, el texto fijo y dos glosas a la vez sin cruzarse. Corridas contra la versión anterior, 80 de las 83 (las 68 nuevas y las 15 reescritas de folios) fallan; las 3 que pasan son las que vigilan que nada cambie donde no debe (sin el dato la tarjeta queda igual, el remate de siempre, el módulo liviano para el bot);
- el bot da lo mismo: 180.000 casos al azar (cuatro semillas) dieron el mismo resultado en la versión vieja y en la nueva, comparando lo hallado, la oración, lo no hallado, el aviso y la regla del tipo de archivo;
- con la pantalla abierta en un navegador de verdad, con el motor de prueba y una SO0101 de una factura inventada: el escrito trae «LA EPICRISIS OBRA EN EL ARCHIVO EPI_…PDF, PÁGINA 7 …», sin la frase vieja y sin «NO RADICAR»; el bloque dice «Citado» con el archivo y la página, y al pie «Se buscó en 3 PDF … 1 es escaneado»; el remate verde dice que el escrito ya lo nombra; contraste mínimo 4,56 a 1 en claro y en oscuro, sin fallas; al imprimir el bloque no sale;
- con la batería entera: 23.102 pruebas en verde y 55 saltadas, ninguna fallida, en 7 min 30 s (8 procesos, en el contenedor); el formato y los errores de todo el repositorio, limpios; el juego dorado (297), igual y sin tocarlo.

**Falta el caso real** (mandamiento 12).

#### PENDIENTE
- **P-124 a P-127** en la sección 7 de `docs/DECISIONES_DEL_AUDITOR.md`, las cuatro «lo propuso Claude»: qué documentos busca la pantalla, cuánto se lee de Y: en cada glosa, qué hacer con un soporte que está en Y: con su propio archivo pero escaneado, y la epicrisis hallada dentro de un archivo que no es el HEV.
- **Lo que no cuadra (se le avisa a Yesid):** con un EPI escaneado, el escrito ofrece la epicrisis («PONE A DISPOSICIÓN») mientras la «Relación de soportes aportados» la lista como aportada. Es lo que manda P-117 (sin página, MG-02), y es P-126.
- **Riesgos que solo se ven con el caso real:**
  - cuánto tarda leer de \\Prime;
  - si en los PDF del HUS el título de cada documento abre su renglón (ver la revisión del 28-10, abajo). Si no lo abre, la pantalla no lo nombra y lo ofrece: nombra menos que el bot, pero no afirma de más;
  - se busca lo que la glosa nombra, aunque sea de paso: una glosa que diga «PRESCRIPCIÓN» hace buscar la orden médica (es uno de sus títulos en el catálogo del bot).
- **«Mis glosas» y «Re-analizar»** muestran solo el escrito guardado: ahí se ve la frase, pero no el bloque ni la nota «Revise». Guardarlo es otro cambio.

#### REVISIÓN EN CONTRA (28-10)

Tres revisores leyeron el cambio buscando qué falla. Encontraron 16 cosas, y se arreglaron todas, cada una con una prueba que primero falló. Lo que cambió:

**Lo que dice el escrito.**
- **Una nota que nombra el documento de paso ya no se cita como el documento.** La evolución «SE DA EGRESO. SE ENTREGA EPICRISIS Y FORMULA MEDICA» salía como «LA EPICRISIS OBRA EN EL ARCHIVO HEV_…, PÁGINA 3» y, con eso, se quitaba el «⛔ NO RADICAR». Pasaba lo mismo con «PACIENTE FIRMA CONSENTIMIENTO INFORMADO», «SE DILIGENCIA MIPRES» y «SEGUN ORDEN MEDICA». Ahora la pantalla cuenta solo la página donde el nombre del documento abre un renglón, que es como se titula en el HUS. Si solo hay una mención, va la frase de MG-02, la nota «Revise» y el «NO RADICAR» se queda. Lo que decidió Yesid el 27-10 («Se quita, pero queda para revisar») era para la página **titulada** EPICRISIS dentro del HEV, y así queda.
- **Con el EPI y el HEV en Y:, se nombra el EPI.** Antes ganaba el HEV, porque va primero en el índice. Ahora cada documento se busca primero en su propio archivo (el EPI para la epicrisis; el DQX, el PDX, el HAM y el OPF para los del bot), y solo si ahí no está, en los demás.
- **La historia clínica se nombra solo en el HEV.** Antes salía «LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO OPF_…», porque cada hoja del HUS trae ese encabezado. Sin HEV, se ofrece con la frase de MG-02.
- **El párrafo del MIPRES ya no contradice la frase nueva.** Antes decía «APORTARÁ EL FORMATO MIPRES» o «OBRA ENTRE LOS SOPORTES DE ESTA RESPUESTA», y en el mismo escrito salía la frase con el archivo y la página, o la de «PONE A DISPOSICIÓN». Ahora usa la misma oración. Fue con un dato, sin red nueva.
- **Si la IA cambia un poco la oración, no sale dos veces.** Por ejemplo, con espacios en vez de guiones bajos, con «PÁG. 7» o con «EN EL FOLIO 7 DEL ARCHIVO …». Con otra página sí se pone la buena.
- **Una frase de la IA con la forma «… OBRA EN EL ARCHIVO X, PÁGINA n, DE LOS SOPORTES RADICADOS CON LA FACTURA» se quita si el motor no la halló así en Y:.** Pasaba, por ejemplo, con el PDF subido con el «+». Queda la nota «Revise». Así se cumple «Solo se nombra lo de Y:» también con lo que escribe la IA.

**Lo que ve el auditor.**
- El remate verde «El escrito ya lo nombra con su archivo y su página» sale solo cuando lo nombrado es lo que exige la causal. Antes salía con cualquier cita, también con la historia clínica cuando la causal pedía la epicrisis y el escrito la ofrecía.
- La epicrisis hallada dentro del HEV sale en «Para revisar», con el archivo y la página y el texto «compruebe que es la epicrisis de esta atención». En el remate va en azul, no en el verde de «está el soporte». En las correcciones va a «Revise», no a «Revisado».
- Con el buscador armándose, el servidor caído o el tiempo agotado, el renglón dice «no se pudo buscar todavía». Antes decía «no se halló en los PDF radicados», sin haber leído ninguno.

**Que leer Y: no frene al motor.** Todo medido en el contenedor, con un share lento simulado:
- la lectura va en un lector propio de 2 hilos y lee cada archivo por bloques de 1 MB, mirando el reloj. Ocho SO con un PDF de 40 s ya no frenan a una TA que no pide soportes: tarda 0,2 s, antes 23 s;
- en el masivo, la fila vuelve al tope: 17 s, antes 30 s. Si los dos lectores siguen ocupados después de su plazo (el share no contesta), la glosa siguiente no espera en la fila;
- cinco glosas de la misma factura a la vez leen cada PDF una vez: 25 lecturas, antes 100. Las cinco terminan; antes ninguna;
- la memoria tiene un tope de 64 MB (`GLOSA_NOMBRAR_SOPORTES_CACHE_MB`), no de 64 archivos. Un lote que alterna tres facturas de 25 PDF hace 75 lecturas, antes 300. Con 16 historias largas quedan 60 MB vivos, antes 87 MB (y unos 350 MB con 64);
- la extemporánea y la ratificada de texto fijo no leen Y:: 0,3 s, antes 3,9 s.

**El bot del Dispensario da lo mismo.** Sus pruebas pasan sin tocarlas. Además, con 40 PDF armados de verdad y 1.500 combinaciones por plantilla, en dos semillas, da el mismo resultado antes y después del arreglo. Y en 180.000 casos al azar da lo mismo que la versión de antes de MP-13.

#### LO QUE SIGUE
- **El caso real.** En el PC, después de fusionar, en sesión normal:
  ```
  cd C:\motor-glosas\repo
  .\tools\autodeploy_motor_local.cmd YA
  ```
  Luego, en «Analizar glosa», se analiza una glosa SO del lote del 26-10 que el bot ya citó (hoja SOPORTES CITADOS de `REVISION_SOPORTES_26OCT_B`). Debe citar el mismo archivo y la misma página que el bot. Hay que fijarse en que no salga «Un hallazgo GRAVE en la revisión de citas» y en los segundos de `[SOPORTES-PAGINAS]` en el registro. El papel que salga se graba con `tools/grabar_caso_real.py --salida "D:\…\caso.json"` (fuera de `C:\motor-glosas\repo`).
- Pasar P-124, P-125, P-126 y P-127 a Yesid, una vez.

#### CHANGELOG
- `app/services/ubicacion_soportes.py`: recibe la búsqueda de P-117, con el mismo texto y la misma lógica (`TERMINOS_DE_LOS_DOCUMENTOS`, `PREFIJOS_DE_LOS_DOCUMENTOS`, `SOPORTE_GENERICO`, `ubicar_en_los_pdf`, `vale_por_el_archivo`, `como_se_hallo`, `leer_pdfs`, las oraciones). El catálogo del bot va por defecto. Nuevo para la pantalla: `DOCUMENTOS_DE_LA_PANTALLA` (13), `documentos_que_busca_la_pantalla`, `hay_que_buscar`, `leer_los_radicados` (topes por entorno `GLOSA_NOMBRAR_SOPORTES_MAX_PDF` y `GLOSA_NOMBRAR_SOPORTES_SEGUNDOS`, caché `lru_cache(64)` solo en memoria, un candado para PyMuPDF), `ubicar_para_la_pantalla`, `instruccion_para_la_ia`, `paginas_como_evidencia`, `con_las_citas`, `lo_que_suple` y `nota_de_lo_que_suple`. Se retiran `TERMINOS_POR_DOCUMENTO`, `ubicar_documentos`, `parrafo_ubicacion_soportes` y `documentos_que_pide_la_glosa` (V2, 03-09). El módulo sigue sin importar pydantic ni el motor web arriba (una prueba lo vigila).
- `tools/glosas_dispensario/glosa_motor.py` y `ubicar_pruebas.py`: importan la búsqueda de `app/services`; `ubicar_pruebas()` es un envoltorio. Lo propio de las plantillas se queda en `tools/`.
- `app/services/glosa_service.py`: lee los PDF de Y: al comienzo de `analizar`, antes del primer `self.` (hilo aparte, `wait_for` con el tope + 5 s); guarda el CUPS de la glosa antes del respaldo de DGH; en la rama de la IA, el dato a la IA y la página a `_evidencia_leida`; reemplaza el bloque «EL FOLIO EXACTO» (V2) por `con_las_citas` (con `_antes_de_la_peticion`); la epicrisis dentro del HEV quita el «NO RADICAR» y deja la nota (`_falta_el_soporte_de_la_causal(..., suplidos=)`; `lo_que_suple` solo acepta un archivo que empiece por «HEV_» o «HEV », como lo clasifica el índice); llena `soportes_citados`.
- `app/models/schemas.py`: `SoporteCitado`, `SoportesCitados` y `GlosaResult.soportes_citados`.
- `app/api/routers/analizar.py`: `_evidencia_de_los_soportes(..., suplidos=)`, para que el panel no diga «Falta la epicrisis» cuando el escrito la nombra dentro del HEV.
- `app/services/grabadora_glosas.py`: `GLOSA_NOMBRAR_SOPORTES` en `BANDERAS`.
- `static/index.html`: `renderSoportesCitados` (bloque «Lo que el escrito cita», `no-print`, solo variables de color), `renderEvidenciaSoportes(ev, sc)` (sin el panel de siempre, una tarjeta mínima que tampoco se imprime) y el remate verde.
- `glosa_service`: el freno «EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ» lee el argumento sin `_parrafo_de_citas` (`ubicacion_soportes.parrafo_que_agrega` y `sin_el_parrafo`).
- Pruebas: nuevas `tests/test_services/test_la_pantalla_nombra_el_soporte_con_su_pagina.py` (51), `tests/test_frontend/test_la_pantalla_dice_donde_esta_el_soporte.py` (12) y `tests/test_tools/test_el_bot_y_la_pantalla_buscan_igual.py` (5); reescrita `tests/test_services/test_folios_reales_en_pdf.py` (de la frase V2 a la de P-117); en `test_el_auditor_ve_que_soporte_le_falta.py` solo cambió la cadena que busca el llamado; en `test_el_dictamen_no_inventa_folios.py` la guardiana «la evidencia se arma en un solo lugar» ahora admite una sola suma más, la de `paginas_como_evidencia` (la página que ubicó el motor), y nada más. Las del bot y el juego dorado no se tocaron.
- Documentos: `docs/DECISIONES_DEL_AUDITOR.md` (MP-13 y P-124 a P-127), `docs/PLAN_MOTOR_OCTUBRE_2026.md` y `docs/ENTREGA_MODULO_GLOSAS_DISPENSARIO_SIMED.md`.
- Batería entera en la copia aislada: `pytest -x -q -n 8` → 23.102 passed, 55 skipped, 0 failed (449,9 s). `ruff format --check .` y `ruff check . --select F,W6`, limpios.
- Revisión en contra (28-10):
  - `ubicacion_soportes.py`:
    - `paginas_con_renglones`, y `primera_pagina(…, como_titulo=)`;
    - `ubicar_en_los_pdf(…, como_titulo=, propios=, solo_en_los_propios=)`, con valores por defecto que dejan al bot igual;
    - `ARCHIVOS_PROPIOS_DE_LA_PANTALLA`, `SOLO_EN_SU_ARCHIVO`, `TIPO_DEL_INDICE` y `es_del_tipo`;
    - las citas llevan `tipo` y `para_revisar`;
    - `con_las_citas`: comparación tolerante (`_ya_lo_nombra`), quita las frases de P-117 que no son un hallazgo de Y: (`_sin_las_que_no_son_de_y`), `nota_para_revisar` y la nota «No se pudo buscar» (`no_se_busco`);
    - `cita_de`;
    - la lectura: `leer_sin_estorbar` (lector `ThreadPoolExecutor(2)`, `MARGEN_DE_ESPERA`, sin espera si los lectores están colgados), `_leer_bytes` por bloques con `SeAcaboElTiempo`, lecturas en curso juntas (`_EN_CURSO`) y caché LRU con tope en MB (`bytes_en_cache`). Se retira el `lru_cache(64)`.
  - `glosa_service.py`: `leer_sin_estorbar` en vez de `asyncio.to_thread`; `_va_por_texto_fijo_de_seguro` y `_etapa_y_ratificacion` (sale de `analizar` sin cambiar la cuenta); la red del MIPRES recibe la cita de Y:; la nota de la epicrisis dentro del HEV va una sola vez.
  - `reglas_casos_fno.parrafo_mipres(…, oracion=, hallado=)`; sin ellos, igual que antes.
  - `schemas.SoporteCitado`: `tipo` y `para_revisar`.
  - `static/index.html`: `yaCitado` por el tipo que exige la causal; la epicrisis dentro del HEV en «Para revisar» y en el remate azul; «no se pudo buscar todavía».
  - Pruebas nuevas: `tests/test_services/test_la_pantalla_no_cita_una_mencion.py` y `tests/test_services/test_la_lectura_de_y_no_estorba.py`, más 3 casos en la de Node. En `test_la_pantalla_nombra_el_soporte_con_su_pagina.py` se ajustaron los ayudantes a la lectura nueva: las páginas con renglones, los dobles que aceptan el plazo y el reloj simulado del tope de tiempo. Corridas contra la versión de antes del arreglo (el commit de MP-13), fallan 44 de las 49 nuevas o cambiadas. Las 5 que pasan son las que vigilan que nada cambie donde no debe: el bot, la red del MIPRES sin el dato, la glosa de término y la ratificada de una aseguradora, que sí leen Y:, y el remate con la epicrisis citada. Las del bot y el juego dorado no se tocaron.
  - Batería entera tras la revisión, en la copia aislada: `pytest -q -n 8` → 23.150 passed, 55 skipped, 0 failed (483,8 s). `ruff format --check .` y `ruff check . --select F,W6`, limpios. El juego dorado, igual y sin tocarlo.
  - En el navegador, con el motor de prueba: con el EPI escaneado, el remate ya no dice «ya lo nombra»; la epicrisis dentro del HEV sale en «Para revisar» con el remate azul; con el buscador armándose, «no se pudo buscar todavía». Sin errores en la página, en escritorio y en celular.
