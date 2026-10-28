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
- **La epicrisis dentro del HEV:** el escrito la nombra en esa página, sin el «⛔ NO RADICAR TODAVÍA … hace falta la epicrisis», y queda la nota «Revise» para abrir esa página y comprobar que es la epicrisis de esa atención antes de radicar. *(Ya no: desde la simplificación del 28-10, abajo, esa hoja es una pista en la pantalla y el «NO RADICAR» se queda.)* Dos cosas las propuso Claude y quedaron marcadas así en DECISIONES: el panel de soportes tampoco dice que falta (para no contradecir el escrito), y vale solo dentro del HEV, que es lo que Yesid decidió. Si la página está en otro archivo (un resultado, una descripción quirúrgica), salen las dos cosas y el auditor decide (P-127).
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

**Cambio de número (28-10).** La primera pregunta de este frente se llamaba P-124, pero ese número ya lo tenía SEGUROS MUNDIAL, de otro chat fusionado el mismo día. Pasó a ser **P-130**; P-125 a P-129 no cambian.

#### PENDIENTE
- **P-125 a P-127 y P-130** en la sección 7 de `docs/DECISIONES_DEL_AUDITOR.md`, las cuatro «lo propuso Claude»: qué documentos busca la pantalla, cuánto se lee de Y: en cada glosa, qué hacer con un soporte que está en Y: con su propio archivo pero escaneado, y la epicrisis hallada dentro de un archivo que no es el HEV.
- **P-128 y P-129** (cuarta revisión del 28-10): si se frena la ubicación que escribe la IA en una glosa que no busca en Y:, y si el folio del mapa del auditor forense sigue sin frenar, como quedó.
- **Lo que no cuadra (se le avisa a Yesid):** con un EPI escaneado, el escrito ofrece la epicrisis («PONE A DISPOSICIÓN») mientras la «Relación de soportes aportados» la lista como aportada. Es lo que manda P-117 (sin página, MG-02), y es P-126.
- **Riesgos que solo se ven con el caso real:**
  - cuánto tarda leer de \\Prime;
  - cuántas veces, fuera de su archivo propio, el título y el CUPS no van en la misma página (un consentimiento o un MIPRES dentro del HEV). Ahí la pantalla no lo nombra y lo ofrece: nombra menos que el bot, pero no afirma de más (ver la simplificación del 28-10, abajo);
  - cuántas veces la IA escribe una página o un folio que no es de Y: en una frase que habla de un soporte. Ahí el escrito queda NO LISTO aunque la frase sea de otra cosa; el texto no cambia, y el auditor la mira;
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

#### SEGUNDA REVISIÓN EN CONTRA (28-10)

Dos revisores más leyeron el arreglo buscando qué falla, con PDF armados de verdad y el motor completo con la IA simulada. Encontraron 9 cosas, y se arreglaron todas, cada una con su prueba (tomadas de sus mismas sondas), que primero falló.

**Lo que dice el escrito.**
- **Una nota escrita como párrafo ya no se cita como el documento.** El PDF parte el párrafo por el ancho de la caja, y en 32 de 225 combinaciones de ancho y letra «EPICRISIS» quedaba al comienzo de un renglón («… SE ENTREGA» / «EPICRISIS, FORMULA MEDICA …»). El escrito decía entonces «LA EPICRISIS OBRA EN EL ARCHIVO HEV_…, PÁGINA 3» y se quitaba el «⛔ NO RADICAR». Ahora la pantalla lee cómo está armada la página: un renglón que sigue la frase de arriba se le junta, y solo cuenta un renglón que es el título. Con las mismas 225 combinaciones, sale 0.
- **Un campo no es un título.** Ya no se citan «EPICRISIS: PENDIENTE POR REALIZAR», «CONSENTIMIENTO INFORMADO: NO FIRMADO, FAMILIAR AUSENTE», «MIPRES: PENDIENTE DE DILIGENCIAR» ni «MIPRES No. 2026…» (el número del MIPRES en la fórmula no es el formato). Van con la frase de MG-02 y la nota «Revise».
- **Los títulos de verdad que se bloqueaban, ahora sí se nombran:** partidos en dos renglones («DESCRIPCION» / «QUIRURGICA»), «HISTORIA CLINICA - EPICRISIS», «1. EPICRISIS», «EPICRISIS DE EGRESO» o un título en negrilla.
- **El MIPRES hallado en otro archivo va «para revisar».** El índice no tiene un archivo propio para el MIPRES. Si el motor halla una hoja titulada MIPRES en el OPF, el escrito la nombra, pero el párrafo del MIPRES ya no termina en «POR LO ANTERIOR, SE SOLICITA LEVANTAR LA GLOSA». La nota «Revise» pide mirar esa hoja antes de radicar. En pantalla sale «Para revisar», sin decir «historia clínica». Lo propuso Claude; decide Yesid.
- **La frase de la IA se corrige solo en su tramo.** Antes, al quitar una frase de la IA con un archivo o una página equivocados, se iba la oración entera: «… ARTÍCULO 2.5.3.4.2.4 DEL DECRETO 780 DE 2016, LA EPICRISIS OBRA EN …» quedaba «… ARTÍCULO 2.5.3.4.2.», que es otro artículo, y se perdía el fundamento de la Ley 1438 y la Res. 2284. Ahora el tramo equivocado («LA EPICRISIS OBRA EN … FACTURA.») se cambia en su sitio por la oración del motor; si el motor no halló ese documento, se quita solo ese tramo. Lo que va antes no se toca. Una cita correcta con el nombre entre comillas o con guiones ya no se borra.
- **«Solo se nombra lo de Y:» se juzga por el archivo.** Ya no pasan «PÁGINAS 3 Y 4», «PÁGINA N.° 3», la frase sin «DE LOS SOPORTES RADICADOS CON LA FACTURA» ni «FOLIO 3 DEL ARCHIVO» con el PDF subido con el «+». Si el escrito nombra con página un archivo que no está en Y: sin decir que algo «obra» ahí, va a «Revise».
- **El «NO RADICAR» se quita solo si el escrito final dice que la epicrisis obra en esa hoja.** Nombrar la hoja del HEV para otra cosa («TAL COMO CONSTA EN EL ARCHIVO HEV_…, PÁGINA 4, EL PACIENTE EGRESÓ…») ya no basta. Si alguna corrección de más adelante se llevara la oración, el «NO RADICAR» se queda. El panel de soportes usa la misma regla.
- **El freno «EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ» ya no se calla** cuando se quita una frase de la IA: lee el escrito sin lo que de verdad puso el motor.

**Que las últimas glosas del masivo también lean Y:.** Con 2 hilos y los 10 segundos contando mientras la glosa esperaba turno, el masivo con 8 filas a la vez dejaba 4 de 8 glosas leyendo 0, 10 u 11 de sus 25 PDF, y ofrecían una epicrisis que sí estaba. Ahora:
- el lector tiene 8 hilos, y lo leído que está en memoria a la vez tiene un tope de 64 MB;
- los 10 segundos empiezan cuando arranca la lectura de esa glosa, y la espera en la fila tiene un tope aparte de 10 segundos;
- un error de tiempo del servidor en un PDF ya no deja sin leer los demás a la glosa que esperaba esa misma lectura.

Leer cómo está armada cada página cuesta más. Los mismos 25 PDF de prueba de arriba (865 páginas) pasan de 1,7–1,8 s a 2,8–3,2 s, en disco local y dentro del tope de 10 s.

Medido con la sonda del revisor (25 PDF a 0,15 s cada uno): 8 filas a la vez, 8 de 8 leen sus 25 PDF en 6,3 s; con 6 filas, 6 de 6; con «generar-lote», 5 de 5. Con el servidor sin contestar, cada fila termina en 3,6 a 4,6 s. Quedan 8 hilos del lector, ninguno de más.

**El bot del Dispensario da exactamente lo mismo.** La regla nueva es solo de la pantalla. Con el corpus del revisor (220 PDF y 50.382 casos), la salida es idéntica byte a byte a la de antes de MP-13. Sus pruebas pasan sin tocarlas.

#### SIMPLIFICACIÓN DEL 28-10

**Por qué.** Hubo tres rondas de revisión en contra, y en las tres apareció lo mismo. Adivinar si un renglón es el **título** de un documento, en una hoja que no trae el CUPS, falla:
- una lista de documentos entregados («PLAN:» / «2. EPICRISIS»);
- una nota partida en renglones («… FAMILIAR LLEVA» / «EPICRISIS»);
- un campo («EPICRISIS: PENDIENTE»).

Además, leer cómo está armada cada página costaba 2,5 veces más. Y corregir dentro del escrito la frase de ubicación que escribió la IA borró la petición de levantar la glosa y una norma (la Ley 1438, el artículo 2.5.3.4.2.4). Claude se lo mostró a Yesid, y él decidió dos cosas el 28-10 (quedaron en MP-13 de `docs/DECISIONES_DEL_AUDITOR.md`):
- **«Solo lo seguro».** Un documento se nombra con su archivo y su página en solo dos casos:
  - si está en **su propio archivo** de la Res. 2284: la epicrisis en el EPI, la descripción quirúrgica en el DQX, el resultado en el PDX, la orden en el OPF, la administración en el HAM y la historia clínica en el HEV;
  - si su **título está en la misma página que el CUPS** de la glosa, que es la regla del bot del Dispensario.
- **«Frenar, no corregir».** Si la IA escribe una ubicación que el motor no halló en Y:, el motor no toca el texto. El escrito queda NO LISTO, con la frase señalada, y el auditor la corrige.

**Lo que hace ahora «Analizar glosa».**
- **Lee los PDF igual que el bot**, el texto de cada página sin más. Se quitó todo lo que trataba de reconocer el título de una hoja.
- **Lo que tiene archivo propio se nombra ahí.** La página que se cita, en este orden (lo propuso Claude):
  - la que trae el título del documento y el CUPS de la glosa;
  - si no hay, la primera que trae el título: dentro de su propio archivo, el título no puede ser la mención de otro documento;
  - si ninguna trae el título, la que nombra el CUPS, como en el bot;
  - si tampoco, la **página 1**, porque el archivo entero es ese documento.

  Un archivo propio escaneado sigue sin dar página (P-126).
- **Lo que no tiene archivo propio** (el consentimiento, el MIPRES, el récord de anestesia, las notas de enfermería, la hoja de gasto…) se nombra solo si su título y el CUPS están en la misma página. Si no, va la frase de MG-02 («EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD …») y la nota «Revise».
- **La epicrisis que solo está como hoja dentro del HEV ya no se nombra en el escrito**, aunque la hoja traiga el CUPS. El escrito la ofrece, el «⛔ NO RADICAR TODAVÍA … hace falta la epicrisis» se queda, y en la pantalla sale como **pista**. En «Lo que el escrito cita» dice «Puede estar en HEV_…, páginas 3 y 4 (una hoja de la historia clínica): revíselas». La nota «Revise» dice lo mismo. Son las páginas del HEV que traen la palabra, hasta 5, sin adivinar cuál es el título. El panel de soportes vuelve a decir que falta la epicrisis, igual que el escrito.
- **Una epicrisis en otro archivo** (un PDX, un DQX), sin EPI, se nombra solo con el título y el CUPS en la misma página, y el «NO RADICAR» se queda (P-127).
- **Ya no hay citas «para revisar».** Lo que se nombra es seguro, y el MIPRES «para revisar» de la segunda revisión se quitó.
- **La frase de ubicación que escribe la IA no se toca.** Si da un archivo, una página o un folio que el motor no halló en Y:, la frase se queda tal cual, con su petición y sus normas. El motor pone su propia oración, como siempre. El escrito queda **NO LISTO** con el aviso «⛔ CONFIRME ESTE DATO ANTES DE RADICAR: la IA escribió una ubicación que el motor no halló…», que no va en el papel. La nota «Revise: la IA escribió una ubicación que el motor no halló en Y: «…»» dice qué halló el motor. Es el freno que ya existía para un dato que el motor no pudo confirmar: no se agregó ninguna marca ni ninguna red. Se retiró la que cambiaba la frase en su sitio.
- La frase de la IA se juzga por **el archivo y la página juntos**, y por el documento que nombra justo antes. Así frenan, por ejemplo:
  - «LA EPICRISIS OBRA EN SOPORTES.PDF, PÁGINA 3» (sin la palabra «archivo»);
  - «… SE ENCUENTRA EN EL ARCHIVO EPI_…, PÁGINA 5» (otra página);
  - «LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO EPI_…, PÁGINA 1» (otro documento en esa página).

  La oración del motor escrita con otros espacios, «PÁG. 1» o «FOLIO 1 DEL ARCHIVO» no frena. Un folio sin archivo cuenta solo si la frase habla de un soporte («A FOLIO 25 DE LA HISTORIA CLÍNICA» frena; «EL FOLIO 2 DE SU COMUNICACIÓN», de la entidad, no).
- Se conserva de la segunda revisión:
  - el lector de Y: con su plazo y su tope de memoria;
  - «ya lo nombra», que exige el documento en la misma frase;
  - el freno «EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ», que lee el escrito sin lo que puso el motor.

**Leer Y: vuelve a costar lo de antes.** Medido en el contenedor, en disco local, en la misma corrida:
- abrir 25 PDF de prueba (1.542 páginas) tarda 2,8 s; con la estructura de la página tardaba 6,1 s;
- leer los PDF radicados de una factura de 25 PDF (1.392 páginas, 20,8 MB) tarda 3,3 a 3,8 s; antes, 7,8 a 8,2 s.

**El lector pasa de 8 hilos a 4.** Con PDF de tamaño real (22 PDF y 802 páginas por factura), 8 hilos repartían PyMuPDF entre 8 glosas, y en el masivo de 8 filas ninguna terminaba. Con 2, las últimas se quedaban en la fila. Con 4, el masivo de 4, 5 y 8 filas lee todos sus PDF, con el share normal y con uno de 0,15 s por PDF (la tabla está en P-125). Con el share colgado, la glosa que espera turno ya no espera los 10 s de la fila: en cuanto todos los lectores pasan su plazo, se va (cada fila, 3,6 a 4,2 s).

**El bot del Dispensario da lo mismo, byte a byte.** Son 50.382 casos sobre 220 PDF (la huella sha1 es la misma de antes de MP-13, 346ca688…). Su búsqueda volvió al código del 27-10, sin los cambios de la pantalla: son las mismas 16 funciones, letra por letra.

**Comprobado:**
- con 70 pruebas nuevas, con PDF de prueba armados de verdad y casos tomados de las sondas de la tercera revisión. En la copia de la versión anterior fallan 62 de las 70; las 8 que pasan vigilan lo que no debe cambiar (el EPI escaneado, el bot, el freno «no habla de lo que la entidad pidió», la oración del motor escrita por la IA). De los seis archivos de pruebas nuevos o cambiados fallan allá 85 de 208;
- con el motor completo y la IA simulada:
  - la lista «2. EPICRISIS» del HEV ya no se cita, y el «NO RADICAR» se queda;
  - con el EPI, se nombra el EPI;
  - con R4 y R4b, la petición, la Ley 1438 y el artículo 2.5.3.4.2.4 quedan en el escrito, que sale NO LISTO;
- con la batería entera: 23.232 pruebas en verde y 55 saltadas, ninguna fallida, en 12 min 38 s (8 procesos, con el contenedor compartido); el formato y los errores de todo el repositorio, limpios; el juego dorado (297), igual y sin tocarlo.

#### CUARTA REVISIÓN EN CONTRA (28-10)

Dos revisores leyeron la simplificación buscando qué falla, y probaron cada caso con el motor completo y la IA simulada. Encontraron 7 cosas. Se comprobaron todas y se arreglaron 6, cada una con su prueba. Se respetaron las dos reglas de Yesid: no se adivina ningún título y no se toca el texto de la IA.

**Frases inventadas que salían LISTO, y ahora frenan.**
- **El documento con una coma de por medio.** «LA DESCRIPCIÓN QUIRÚRGICA, QUE OBRA EN EL ARCHIVO EPI_…, PÁGINA 1, …» pasaba, porque el freno solo miraba lo que iba después de la última coma. También pasaban «LA EPICRISIS, QUE HACE PARTE DE LA HISTORIA CLÍNICA, OBRA EN EL ARCHIVO HEV_…, PÁGINA 1» y «EN EL ARCHIVO HEV_…, PÁGINA 1, OBRAN LA HISTORIA CLÍNICA Y LA EPICRISIS». Así el escrito decía que la epicrisis estaba en el HEV, que es justo lo que Yesid no quiere. Ahora el freno busca el documento primero en el pedazo justo antes de la ubicación; si ahí no hay ninguno, en todo lo de antes, y si tampoco, en lo de después (lo propuso Claude). No se quitó del todo el corte en la coma, porque así frenaría la frase buena que abre con lo que pidió la entidad: «RESPECTO DE LA HISTORIA CLÍNICA Y LA EPICRISIS, LA EPICRISIS OBRA EN EL ARCHIVO EPI_…, PÁGINA 1».
- **La página abreviada.** «FLS. 2 A 3», «PÁGS. 2 Y 3», «FOLS. 3», «PAGS. 3», «FL. 3» y «PÁGINA NÚMERO 3» no se reconocían. Ahora el freno usa las mismas palabras que el revisor de citas, más «PÁG» sin punto y «FOLS.». Si la IA escribe la página que sí halló el motor con esas formas («FLS. 1»), no frena y el motor no repite su frase.
- **La sección de un código adicional.** Cuando la glosa trae dos códigos, la sección del segundo la escribe otra llamada a la IA, y su frase no pasaba por el freno. Ahora pasa, juzgada contra lo que el motor halló para el código principal y para ese código, con el CUPS de su pedazo. Solo se mira la sección: la «RELACIÓN DE SOPORTES APORTADOS» nombra los PDF y frenaría sin razón.

**Respuestas buenas que salían NO LISTO, y ya no.**
- **El folio del mapa del auditor forense.** La regla del prompt le pide a la IA citar el folio que trae ese mapa, por ejemplo «… EN LA DESCRIPCIÓN QUIRÚRGICA, FOLIO 47, …». El mapa lo arma el motor leyendo los PDF de Y:, pero el freno lo tomaba por una ubicación inventada, y dejaba NO LISTO la defensa que Yesid pidió el 27-08. Pasaba en toda glosa de soportes y en las de pertinencia que nombran la historia clínica. Ahora un folio **sin archivo** que está en ese mapa no frena. Con el archivo se juzga como siempre. El mapa que arma Groq con el texto no cuenta. Esto cruza dos reglas (la del prompt y «Frenar, no corregir»): lo propuso Claude y quedó para que Yesid lo confirme (P-129).
- **El HEV nombrado como la historia clínica.** El bloque «EL SOPORTE QUE LE PIDEN YA ESTÁ EN EL EXPEDIENTE — NÓMBRELO» le pide a la IA nombrar el archivo, y la IA escribía «LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO HEV_…». El freno la paraba. Ahora un archivo sin página vale también para el documento cuyo archivo propio es ese: la historia clínica en el HEV, la epicrisis en el EPI. Es la regla (a) de «Solo lo seguro». «LA EPICRISIS OBRA EN EL ARCHIVO HEV_…» y «LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO HEV_…» siguen frenando.

**La fila del lector.** La glosa que esperaba turno se iba a los 10 s, lo mismo que dura la lectura de las que iban adelante. Con un servidor lento (0,45 s por PDF), las filas 5.ª a 8.ª del masivo no leían nada y ofrecían un soporte que sí estaba en Y:. Ahora espera una vuelta entera de los lectores, 16 s (lo propuso Claude). Si el servidor no contesta, no espera. Medido con 25 PDF por factura y el servidor lento simulado: antes leían [21, 21, 21, 21, 0, 0, 0, 0] PDF; ahora 21 en las 8. El costo: con ese servidor lento, el lote de 8 tarda 20 s en vez de 10 s. Con el servidor normal no cambia nada (8 de 8 completas, igual que antes, también con PDF de tamaño real).

**Lo que no se arregló, y por qué.**
- **Una glosa que no busca en Y:** (por ejemplo, una CL de estancia) puede traer «LA EPICRISIS OBRA EN EL ARCHIVO HEV_…, PÁGINA 2, …», y sale LISTO. Frenar ahí cambia hasta dónde llega «Frenar, no corregir», y en una CL es normal citar folios de la historia. Eso lo decide Yesid (P-128). Mientras tanto queda como antes.

**El bot del Dispensario no cambió.** Sus 16 funciones son letra por letra las de antes, y 180.000 casos al azar dan lo mismo que el bot de antes de MP-13.

**Comprobado:**
- con 38 pruebas nuevas: 36 en `test_la_pantalla_nombra_solo_lo_seguro.py` (6 con el motor completo y la IA simulada) y 2 en `test_la_lectura_de_y_no_estorba.py`. En la copia de la versión anterior fallan 25 de las 38; las 13 que pasan vigilan lo que no debe cambiar (la frase buena sigue sin frenar, «PÁG 3» que ya se reconocía, el HEV con otro documento sigue frenando, la sección que nombra lo que halló su código);
- las sondas de los dos revisores, corridas otra vez: las de M1, M2 y M3, la del multi-código, la del folio forense y la del HEV que pide nombrar el bloque «NÓMBRELO» dan lo que pidieron;
- con la batería entera: seguía corriendo al hacer el commit (registro en /tmp/claude-0/-home-user-motor-glosas-hus/f7600728-984d-52f4-a29a-9a155772437a/scratchpad/mp13/simple/fix4/bateria.log); antes, formato, errores, juego dorado (297) y los 7 archivos de MP-13 y multi-código (274 pruebas) en verde.

#### LO QUE SIGUE
- **El caso real.** En el PC, después de fusionar, en sesión normal:
  ```
  cd C:\motor-glosas\repo
  .\tools\autodeploy_motor_local.cmd YA
  ```
  Luego, en «Analizar glosa», se analiza una glosa SO del lote del 26-10 que el bot ya citó (hoja SOPORTES CITADOS de `REVISION_SOPORTES_26OCT_B`). Debe citar el mismo archivo y la misma página que el bot. Hay que fijarse en que no salga «Un hallazgo GRAVE en la revisión de citas» y en los segundos de `[SOPORTES-PAGINAS]` en el registro. El papel que salga se graba con `tools/grabar_caso_real.py --salida "D:\…\caso.json"` (fuera de `C:\motor-glosas\repo`).
- En el caso real, mirar también una SO de epicrisis con la factura sin EPI: el escrito la ofrece, queda el «NO RADICAR» y la pantalla dice en qué páginas del HEV puede estar.
- Pasar P-125 a P-130 a Yesid, una vez. P-128 (el freno en una glosa que no busca en Y:) y P-129 (el folio del mapa forense) son de la cuarta revisión del 28-10.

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
- Documentos: `docs/DECISIONES_DEL_AUDITOR.md` (MP-13, P-125 a P-127 y P-130), `docs/PLAN_MOTOR_OCTUBRE_2026.md` y `docs/ENTREGA_MODULO_GLOSAS_DISPENSARIO_SIMED.md`.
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
- Segunda revisión en contra (28-10):
  - `ubicacion_soportes.py`:
    - `paginas_con_renglones` lee `get_text("dict")` (`_renglones_de`) y junta el renglón que sigue el párrafo (`_sigue_el_parrafo`, `_queda_abierto`). Sin los saltos, el texto es el mismo de `paginas_planas` (2.901 páginas comparadas);
    - `_lo_titula` y `_es_titulo` reemplazan a `_abre_un_renglon`;
    - `_para_revisar` (la epicrisis del HEV y el MIPRES fuera de un archivo propio) y `nota_para_revisar` según el caso;
    - `_corregir_las_frases` reemplaza a `_sin_las_que_no_son_de_y` y a `_RE_FRASE_P117`. Se apoya en `_fin_de_frase`, `_inicio_de_frase`, `_inicio_del_sujeto`, `_cambiar_tramo` y `_otros_archivos`;
    - `_archivo_comparable` y `_comparable` igualan comillas, guiones y guion bajo;
    - `_ya_lo_nombra` exige el documento en la misma frase;
    - `poner_las_citas` devuelve lo que puso el motor. `con_las_citas` queda igual por fuera;
    - `sin_el_parrafo` acepta una lista, y `lo_que_suple(…, escrito=)`;
    - `leer_los_radicados` y `ubicar_para_la_pantalla` llevan los nombres de los PDF de Y: (`nombres`, `archivos_en_y`);
    - el lector: `HILOS_DEL_LECTOR = 8`, `ESPERA_EN_LA_FILA` (`GLOSA_NOMBRAR_SOPORTES_FILA_SEGUNDOS`), `TOPE_EN_VUELO_MB` (`GLOSA_NOMBRAR_SOPORTES_VUELO_MB`, `bytes_en_vuelo`). El plazo empieza en `_leer_en_el_lector`, y el `TimeoutError` del share en una lectura compartida sube como `OSError`.
  - `glosa_service.py`: `poner_las_citas` en vez de `parrafo_que_agrega` + `con_las_citas` (el freno lee el escrito sin lo puesto); `lo_que_suple(…, escrito=dictamen)` antes de quitar el «NO RADICAR»; la red del MIPRES recibe `para_revisar`. No se agregó ninguna red.
  - `reglas_casos_fno.parrafo_mipres(…, para_revisar=)`: sin él, igual que antes.
  - `analizar.py`: el panel usa `lo_que_suple(…, escrito=resultado.dictamen)`.
  - `static/index.html`: el renglón «Para revisar» dice «Hallado en otro archivo» si no es el HEV.
  - Pruebas nuevas: `tests/test_services/test_la_pantalla_distingue_el_titulo_de_la_mencion.py` y `tests/test_services/test_la_frase_de_la_ia_se_corrige_en_su_sitio.py`, más 6 en `test_la_lectura_de_y_no_estorba.py` y 1 en la de Node. Contra el commit anterior fallan 49 de las 97 nuevas o cambiadas. Las que pasan vigilan lo que no debe cambiar: los 32 anchos en que la regla vieja ya acertaba, el bot, el texto igual al de siempre, los títulos que ya se hallaban y las pruebas que solo se adaptaron.
  - Pruebas cambiadas, con su razón escrita en la prueba:
    - en `test_folios_reales_en_pdf.py`, la hoja «MIPRES No 123» pasa a ser una hoja titulada MIPRES (el número de la fórmula ya no se cita);
    - en `test_la_lectura_de_y_no_estorba.py`, «los lectores colgados» ocupa los 8 hilos, y el masivo con el share caído calienta el motor antes de medir (el primer análisis de cada proceso tardaba 13 s con 8 procesos en 4 núcleos).
  - Las del bot y el juego dorado no se tocaron.
  - Batería entera en la copia aislada: `pytest -q -n 8` → 23.243 passed, 55 skipped, 0 failed (444 s). `ruff format --check .` y `ruff check . --select F,W6`, limpios. El juego dorado, igual y sin tocarlo.
- Simplificación del 28-10 (Yesid: «Solo lo seguro» y «Frenar, no corregir»):
  - `ubicacion_soportes.py`:
    - se retiran `paginas_con_renglones`, `_renglones_de`, `_sigue_el_parrafo`, `_queda_abierto`, `_calificativo_corto`, `_es_titulo`, `_lo_titula`, `_plana` y `como_titulo`;
    - `primera_pagina`, `ubicar_en_los_pdf`, `_en_su_archivo` y `_titulos_de` vuelven, letra por letra, al código del 27-10 (1a50b038);
    - la pantalla lee con `paginas_planas`;
    - nuevo `ubicar_lo_seguro` (`_de_su_archivo`, `_por_titulo`, `_por_su_archivo`, `_los_demas`), `pista_en_el_hev` y `texto_de_la_pista`. Las citas llevan `pista` en vez de `para_revisar`, y `como_se_hallo` dice «se cita la página 1» si es el caso;
    - se retiran `_corregir_las_frases`, `_cambiar_tramo`, `_inicio_del_sujeto`, `_otros_archivos`, `_para_revisar`, `nota_para_revisar`, `lo_que_suple` y `nota_de_lo_que_suple`;
    - nuevos `ubicaciones_sin_hallar` (con `_archivos_nombrados`, `_el_mas_cercano`, `_lo_que_nombra_antes` y `_habla_de_un_soporte`), `nota_de_ubicacion_sin_hallar`, `aviso_de_ubicaciones` y `siguen_en_el_escrito`;
    - `HILOS_DEL_LECTOR = 4`, y `_lectores_colgados`, que también se mira mientras la glosa espera turno.
  - `glosa_service.py`: se retira el bloque que quitaba el «NO RADICAR» con la hoja del HEV, y el parámetro `suplidos` de `_falta_el_soporte_de_la_causal`. Se anotan las ubicaciones de la IA antes de `poner_las_citas`, y al final se pone el aviso «⛔ CONFIRME ESTE DATO ANTES DE RADICAR» si siguen en el escrito. Usa la marca que ya existía en `marcas_de_bloqueo`: no hay marca nueva ni red nueva.
  - `reglas_casos_fno.parrafo_mipres`: sin `para_revisar`, como en ccc56745.
  - `analizar.py`: `_evidencia_de_los_soportes` sin `suplidos`, como antes de MP-13.
  - `schemas.py`: `PistaDelSoporte`; `SoporteCitado.pista` en lugar de `para_revisar`.
  - `static/index.html`: `renderPistaDelSoporte`; se quitan el renglón «Para revisar» de lo hallado y el remate azul de la epicrisis del HEV.
  - Pruebas:
    - nueva `tests/test_services/test_la_pantalla_nombra_solo_lo_seguro.py`;
    - se retiran `test_la_pantalla_distingue_el_titulo_de_la_mencion.py` y `test_la_frase_de_la_ia_se_corrige_en_su_sitio.py`: eran de la regla del renglón y de la corrección en su sitio, y lo que valía de la segunda pasó a la nueva;
    - se ajustaron a las dos decisiones `test_la_pantalla_nombra_el_soporte_con_su_pagina.py`, `test_la_pantalla_no_cita_una_mencion.py`, `test_folios_reales_en_pdf.py` (los PDF de prueba llevan el CUPS), `test_la_pantalla_dice_donde_esta_el_soporte.py` y `test_la_lectura_de_y_no_estorba.py` (una prueba nueva: la fila con el share colgado).
  - Contra ec092164 fallan 62 de las 70 pruebas nuevas y 85 de las 208 de los seis archivos nuevos o cambiados. Las que pasan vigilan lo que no debe cambiar. Las del bot y el juego dorado no se tocaron.
  - Batería entera en la copia aislada: `pytest -p no:cacheprovider -q -n 8` → 23.232 passed, 55 skipped, 0 failed (758 s). `ruff format --check .` y `ruff check . --select F,W6`, limpios. El juego dorado, 297, igual.
- Cuarta revisión en contra (28-10):
  - `ubicacion_soportes.py`:
    - `_lo_que_nombra` reemplaza a `_lo_que_nombra_antes`: el pedazo desde la última coma; si no nombra ningún documento, todo lo de antes, hasta la ubicación anterior de la frase; si tampoco, lo de después (`_documentos_en`, `cortes`);
    - `_RE_PAGINA` y `_PAGINA_N` con `_PALABRA_PAGINA` (la `_PALABRA_FOLIO` de `extractor_folios`, más «PÁG» sin punto y «FOLS.») y `_NUMERO_DE` («NÚMERO»); `_RE_ARCHIVO` corta también en «PÁGS», «FLS» y «FOLS»; `_ABREVIATURAS` suma PAGS, FL, FLS, FOL, FOLS, NOS y NROS;
    - un archivo sin página vale para su documento propio (`_propios_del_archivo`, con `ARCHIVOS_PROPIOS_DE_LA_PANTALLA` y `es_del_tipo`);
    - `folios_del_forense` y `ubicaciones_sin_hallar(…, folios_forense=)`, también en `poner_las_citas`: un folio sin archivo del mapa forense no frena (P-129);
    - `para_el_freno` y `texto_del_html`, para juzgar las secciones del multi-código;
    - `espera_en_la_fila()`: por defecto, el plazo, el margen y `VUELTA_DE_MAS` (1 s). Se retira la constante `ESPERA_EN_LA_FILA`.
  - `multi_codigo.py`: `cups_del_tramo` sale de `_generar_seccion_codigo`, igual que estaba, para que el freno use el mismo CUPS de la sección.
  - `glosa_service.py`: el freno del principal recibe los folios del mapa forense (`_evidencia_leida`); cada sección adicional pasa por `ubicaciones_sin_hallar` con `para_el_freno(_ubicacion, <la de cada código>)`, y sus frases se suman a `_ubicaciones_de_la_ia` y sus notas a `_correcciones_previas`. El freno del final es el mismo: no hay red nueva.
  - Pruebas: 36 nuevas en `tests/test_services/test_la_pantalla_nombra_solo_lo_seguro.py` (sección 6) y 2 en `tests/test_services/test_la_lectura_de_y_no_estorba.py` (`TestLaFilaAlcanzaUnaVuelta`). Contra c293ae6a fallan 25 de las 38. No se cambió ninguna prueba anterior.
  - Documentos: `docs/DECISIONES_DEL_AUDITOR.md` (MP-13, P-125, P-128 y P-129).
  - Batería entera en la copia aislada: seguía corriendo al hacer el commit (registro en /tmp/claude-0/-home-user-motor-glosas-hus/f7600728-984d-52f4-a29a-9a155772437a/scratchpad/mp13/simple/fix4/bateria.log); antes, formato, errores, juego dorado (297) y los 7 archivos de MP-13 y multi-código (274 pruebas) en verde
