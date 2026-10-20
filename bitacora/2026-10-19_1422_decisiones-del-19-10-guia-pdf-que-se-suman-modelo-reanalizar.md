### Las respuestas de Yesid a P-74…P-79 y su pedido P-80: la guía, los PDF que se suman, el modelo, re-analizar y preguntas a los PDF (19-10)

Yesid contestó una por una las preguntas que dejó abierto el rediseño de
«Analizar glosa», y pidió algo nuevo:

> P-74 - debe preguntar · P-75 - se suma · P-76 - se van pero si no pasan a
> grok · P-77 - si · P-78 - no · P-79 - debe respectar · P-80 - debe el motor
> tambien permitir en ese mismo consultas, ejemplo le subo un pdf y le
> pregunto en donde dice que se le realiza el procediendo y debe decir la
> fecha el medico y todo

- **Dónde quedó:** en `docs/DECISIONES_DEL_AUDITOR.md`, como MP-03 a MP-09,
  con su frase.
- **Ojo con el número:** ese mismo día otro chat abrió también una «P-74», la
  de las facturas viejas de COOSALUD en DGH. Esa sigue abierta en la sección
  7. La respuesta «debe preguntar» es de la guía, la única de las dos que
  pregunta eso.
- **Antes de tocar código**, cinco lectores mapearon el código de cada
  decisión (uno por pedido). Los mapas están en el scratchpad de la sesión.

**1. La guía pregunta la etapa y el valor aceptado (MP-03, «debe preguntar»).**

- Al tocar la flecha, después de la entidad, la factura y las fechas, pregunta
  la etapa y el valor aceptado, una vez por glosa. El encabezado dice «le
  confirmo la etapa y el valor aceptado»: no faltan, se confirman.
- **La etapa sugerida:**
  - si el texto dice ratificación, la opción sale marcada con «lo dice la
    glosa»;
  - la sugerencia sale de la misma regla del motor (`/analizar/preview`
    devuelve `etapa_sugerida`): «se mantiene la glosa», «insiste», «reitera»
    también cuentan;
  - la conciliación no se marca.
- **El valor:**
  - si el concepto está marcado «Aceptar» en la lista, el valor lo pone ese
    modo y no se pregunta;
  - cambiar la etapa o el valor desde su pastilla ya cuenta como contestado.
- **Plata, que venía de antes:** al cargar un concepto, el valor aceptado del
  anterior se quedaba en el campo. «Analizar todos» se lo mandaba a TODOS los
  conceptos, y el servidor cambiaba la defensa por una aceptación. Ahora cada
  concepto arranca en 0.
- Marcar «Aceptar» en el concepto que está en la caja se ve en la pastilla y
  se manda. Antes no cambiaba nada hasta volver a cargarlo.

**2. Los PDF subidos se SUMAN a los del servidor (MP-04, «se suma»).**

- Antes, con más de 1.000 letras subidas, la IA no leía nada del servidor de
  radicación. Ahora lee las dos cosas: primero lo subido, y después los del
  servidor, con su mismo tope de 5. Un archivo con el mismo nombre no se lee
  dos veces.
- **El corte del texto, arreglado.** Se cortaba desde el comienzo (12.000
  letras en una glosa simple), así que con un PDF subido grande lo del
  servidor nunca llegaba aunque se «sumara».
  - Ahora, si hay PDF subidos, el servidor se queda con hasta el 40 % del
    cupo. Ese reparto lo propuso Claude.
  - Sin PDF subidos el corte es el de siempre.
- La pantalla lo dice: «Lo que subió se suma a los N soportes del servidor».

**3. Claude en los casos complejos (MP-05, «se van pero si no pasan a
grok»).** El motor ya hacía eso. Solo cambió el texto que ve el
administrador. Es la excepción al «no se paga IA» (G-24) que dejó Yesid: el
día que Sistemas abra Anthropic y haya clave, eso cuesta.

**4. «Automático» o «Pensar a fondo», y el modelo (MP-06, «si»).**

- **Quién escoge qué** (lo propuso Claude, por la regla del 06-10):
  - el gestor escoge en el menú «Automático» o «Pensar a fondo», sin nombres
    de proveedor;
  - el administrador ve además los modelos de la cadena de Groq que estén
    disponibles y puede poner uno primero (el resto queda de respaldo).
- **Qué hace «Pensar a fondo»:**
  - le pide a la IA que razone más en la llamada principal; las llamadas
    cortas (autocrítica, refinamiento, chequeo) siguen igual;
  - nunca manda el caso a Claude, que se paga;
  - vale para un análisis y vuelve solo a «Automático»; «Analizar todos» no
    lo usa (lo propuso Claude, para que el cupo no se gaste sin que nadie lo
    note).
- **Por dónde viaja:** por `extra_body`, porque la versión instalada de Groq
  (0.13.1) no acepta `reasoning_effort` como argumento.
- **Lo de siempre no cambia:** «Automático» manda lo mismo que antes y usa la
  misma clave de caché.

**5. «Seguir sin la factura» (MP-07, «no»).** Quedó como estaba; la pastilla
ya lo decía.

**6. Re-analizar respeta el «Aceptar» (MP-08, «debe respetar»).**

- **Qué cambió en la caja:**
  - al abrir una glosa de Mis glosas, la pastilla trae su valor aceptado
    guardado (antes decía $0);
  - se puede cambiar el valor desde la pastilla;
  - la flecha pregunta el valor una vez y lo manda con el modo marcado y el
    tono.
- **Qué hace el servidor:**
  - la plata sale con la misma regla de `/analizar` (`_plata_del_escrito`):
    el valor aceptado, el estado, el código y el papel de aceptación;
  - guarda el valor, el estado y el código, y en el registro de auditoría
    queda el valor de antes y el de después.
- **Lo que se niega, con un mensaje claro** (lo propuso Claude, para no
  adivinar con plata):
  - aceptar en bloque una glosa con varios conceptos (cada uno tiene su
    valor: se escoge el concepto en la lista);
  - una «Aceptar parcial» sin valor, o con un valor igual o mayor al objetado;
  - cambiar lo aceptado si ya hay nota crédito o si la EPS ya decidió
    (levantada, ratificada, conciliada).
- **Lo que venía de antes y se arregló:**
  - la flecha nunca llegaba a re-analizar con la caja vacía, porque exigía
    15 letras de texto; el re-análisis usa el texto guardado;
  - «Aceptar 100 %» por `/analizar` dejaba la fila con «aceptado $0» y
    RE9702, aunque el papel aceptara todo; ahora la base dice lo mismo que el
    papel;
  - el panel viejo «Reanalizar» de la ventana de la glosa ofrecía «Aceptar
    parcial» sin pedir cuánto y salía «SE RECONOCE LA SUMA DE $0»; ahora lo
    pregunta.

**7. Preguntas a los PDF (MP-09, P-80).**

- **Cómo se usa:** en la misma caja se sube el PDF con «+» (o se usa lo del
  servidor de radicación de esa factura) y se escribe la pregunta, por
  ejemplo «¿en dónde dice que se le realizó el procedimiento, la fecha y el
  médico?». La flecha contesta en una tarjeta: el archivo, la página, la
  fecha, el médico y la cita, y un botón «Ver la página».
- **Qué es pregunta:** signos de pregunta o palabras como «dónde», «quién»,
  «cuándo», «necesito saber»… Un texto con código de glosa es glosa. Si el
  motor duda, en el «+» está «Preguntarle a los PDF».
- **No inventa:**
  - cada cita se busca en el texto de la página que se nombra; si no está,
    se descarta y la tarjeta lo dice;
  - «No aparece» solo si se leyó todo; si quedaron páginas sin leer que
    podían tenerlo, dice «No se leyó todo» y cuáles;
  - si la cita está, pero justo antes dice «no», «se solicita» o
    «pendiente», sale «Para revisar a ojo»;
  - la fecha, el médico y la cita salen tal como están escritos.
- **La glosa no se pierde:** vaciar la caja o escribir una pregunta ya no
  borra la entidad, la factura, las fechas, los PDF ni la glosa abierta. La
  pregunta no toca el dictamen.
- **Rápido con PDF grandes:** uno de 12.000 páginas pasó de 75,7 s a 7,9 s, y
  el motor no se queda quieto mientras abre el índice del servidor.

**8. La revisión en contra.** Dos revisiones buscaron defectos en todo lo de
arriba: 38 hallazgos confirmados en lo de MP-03 a MP-08 y 22 en las
preguntas a los PDF. Cada
uno se comprobó contra el código antes de arreglarlo. Lo más grave era de
plata, y quedó así:

- **El freno de la nota crédito y del veredicto de la EPS** solo frenaba al
  SUBIR lo aceptado: con la pastilla en 0, una glosa con la nota NC-77 por
  $100.000 quedaba en $0 y RE9901. Ahora frena subir y bajar.
- **«Analizar todos»** sobre una glosa ya guardada (sin conceptos) le borraba
  lo aceptado, con la nota crédito puesta, y una LEVANTADA quedaba
  RESPONDIDA. Ahora aplica el mismo freno y no pisa el veredicto.
- **El modo manda:** con «Aceptar 100 %» marcado, la cifra escondida del
  campo «Valor aceptado» ganaba y salía una parcial con otra cifra.
- **Sin valor objetado no se acepta:** «Aceptar parcial» se volvía una
  aceptación TOTAL, y «Aceptar 100 %» quedaba con $0 y RE9702. Ahora el motor
  dice que falta el objetado y no guarda nada.
- **Un cero de más:** se podía aceptar $8.040.000 de una glosa de $804.000.
  Re-analizar lo niega; un análisis nuevo queda NO LISTO.
- **Varias causales pegadas** (TA0801 + SO0801): «Aceptar 100 %» guardaba una
  cifra y el papel aceptaba otra, nombrando solo la TA0801. Ahora no se
  acepta en bloque.
- **El papel de aceptación salía mutilado:** «ESE HUS ACEPTA LA GLOSA
  APLICADA BAJO POR $ 804.000». Se arregló la plantilla («…LA GLOSA AU0601
  POR…»), sin agregar otra red.
- **«Auditoría previa»** del panel viejo cerraba la glosa (RESPONDIDA +
  RE9901) y, en una aceptada, cambiaba el diagnóstico por la tabla de
  aceptación. Ahora solo cambia el papel.
- **La marca «ACEPTADA»** del cambio manual de estado se tomaba como decisión
  de la EPS y no dejaba ponerle el valor.
- **«Pensar a fondo»** no llegaba al re-análisis y quedaba prendido para el
  análisis siguiente. Ahora llega, y vuelve a «Automático» solo cuando el
  análisis salió.
- **Lo demás de la IA:** escoger el modelo que ya va primero no gasta cupo de
  más; en un caso complejo, «a fondo» no obliga a pagar otra llamada; el
  texto del administrador vuelve a decir que Claude entra de respaldo si Groq
  no responde (eso cuesta).
- **La etapa:** «LA EPS RATIFICÓ LA GLOSA» salía como respuesta inicial.
- **La pantalla manda lo que dicen las pastillas:**
  - con «Aceptar 100 %» o «Aceptar parcial» ya no viaja la cifra escondida
    del campo «Valor aceptado»;
  - pegar otro concepto en una glosa abierta arrastraba el valor aceptado de
    esa glosa;
  - después de un error al re-analizar, la flecha ya no rehacía la glosa;
    ahora la glosa sigue abierta, y si el motor se niega (422) no se ofrece
    «Volver a intentar» con otra cosa: se corrige y se vuelve a tocar la
    flecha;
  - los demás botones de re-analizar mandaban siempre «defender»;
  - el panel viejo «Defender» sobre una glosa aceptada pregunta «¿Defender
    todo ($ 0) o mantener los $ X aceptados?»;
  - una glosa ya guardada cargada desde la lista arrancaba en $0 y «Analizar
    todos» le borraba lo aceptado;
  - con la glosa abierta, un PDF subido con «+» no se lee al re-analizar, y
    ahora la flecha lo dice antes de seguir;
  - el modelo de la IA ya no se le muestra al gestor al abrir una glosa;
  - el menú «Automático» se usa con el teclado, y en el celular el botón dice
    «A fondo».
- **Los PDF que se suman (MP-04):**
  - el mapa de folios y la lista de soportes se cobraban del cupo de lo
    subido, y la orden médica del gestor podía no llegar a la IA. Con el
    mismo caso de la revisión, ahora llega entera en los 6 escenarios (antes,
    en uno llegaba vacía);
  - con un PDF subido, si la lectura de un escaneado del servidor se cortaba
    por red la glosa quedaba detenida. Ahora tiene 60 segundos y sigue sin ese
    documento, diciéndolo. Lo que pide la causal se lee siempre (también
    escaneado, y eso se paga: P-87), salvo que lo subido ya sea de ese tipo;
  - una copia renombrada («HC (1).pdf», en mayúsculas o con el mismo texto)
    se leía dos veces;
  - la lista de soportes que recibe la IA («son estos N, ni uno más») dejaba
    por fuera lo que subió el gestor.

**9. La segunda revisión en contra (19/20-10).** Los arreglos de arriba
también son código nuevo, así que otra revisión los buscó en contra: 31
hallazgos, 30 confirmados. Quedaron así:

- **Plata (8):**
  - con nota crédito, re-analizar le cambiaba el estado y le quitaba el sello
    «ACEPTADA» que puso la nota; ahora solo cambia el papel;
  - un análisis nuevo (no solo re-analizar) niega aceptar sin valor objetado,
    «Aceptar parcial» sin cifra, más de lo objetado y aceptar en una glosa de
    varias causales. Antes quedaba NO LISTO en pantalla, pero la base guardaba
    la cifra. Cuando se puede, lo niega antes de llamar a la IA;
  - el mensaje dice qué glosa guardada lo frenó;
  - «Pensar a fondo» en un caso complejo salía de lo guardado de «Automático»
    cuando la red le cortaba a Claude.
- **Pantalla (9):**
  - si re-analizar fallaba, la página reabría la glosa vieja aunque el
    gestor ya estuviera en otra;
  - 450.000 escrito en «Valor aceptado» viajaba como $450; ahora todo se lee
    con el mismo lector de pesos, y una cifra que no se deja leer se pregunta;
  - «Volver a intentar» mandaba la cifra vieja;
  - «Pensar a fondo» volvía a «Automático» antes de saber si el análisis
    salió;
  - el modelo del administrador ahora también va en «Analizar todos».
- **Preguntas a los PDF (8):** «NO REALIZADA, se cancela» salía «Comprobado»;
  «No aparece» salía aunque quedaran PDF o páginas sin leer; la tarjeta decía
  «la fecha no aparece» cuando la página sí la traía; «FL 500 cc» salía como
  folio; un PDF con clave salía como escaneado.
- **PDF que se suman (5):** con un PDF corto subido, la historia clínica
  escaneada del servidor ya no llegaba a la IA y el motor borraba «LA HISTORIA
  CLÍNICA» del escrito con un aviso falso; un extracto se tomaba por copia; un
  « (1)» con otro texto también; el aviso prometía que no se pagaba lectura.

**10. La tercera revisión en contra (20-10).** Una tercera ronda revisó solo
lo que cambió en la segunda: 25 hallazgos, 24 confirmados (dos repetidos).
Quedaron así:

- **Plata (3):** re-analizar todavía aceptaba en bloque una glosa de dos
  causales escritas como las manda COOSALUD («TA 08 01 … SO 08 01 …») o en
  minúsculas, porque contaba las causales distinto que «Analizar». Ahora hay
  una sola forma de contarlas. El freno de la nota crédito va antes de leer
  los PDF del servidor y del auditor forense, y lo aceptado de más se niega
  antes de llamar a la IA.
- **Pantalla (4):** la guía ya no deja pasar lo aceptado de más en un análisis
  nuevo; el dictamen rehecho no se queda viejo en la tarjeta si el gestor ya
  pasó a otro concepto; un valor como 512,40 que viene de la base se puede
  leer y mandar.
- **Preguntas a los PDF (10):** una página de texto con una imagen grande ya
  no se toma por escaneada; «Complicaciones: No» en el renglón de abajo ya no
  tumba la cita; «SIN REALIZAR» sí la pone en duda; el CUV del servidor ya no
  cuenta como documento sin leer; la tarjeta nombra todos los documentos que
  faltaron; una página girada se mide bien; la fecha con el mes primero
  («julio 12 de 2026») se reconoce.
- **PDF que se suman (7):** el motor ya no da por anexada la historia
  clínica solo porque haya una hoja de medicamentos o una orden; la factura
  sacada del texto llega a la búsqueda de soportes; «historia clinica
  538275.pdf» subida cuenta como historia; el mismo escaneado subido con otro
  nombre no se paga dos veces; los avisos a la IA ya no dicen nada falso.

**11. La cuarta revisión en contra (20-10).** Solo buscó defectos de
severidad alta o media en lo que cambió en la tercera: 9 confirmados (2 altos).
Quedaron así:

- **Plata:** una glosa clonada (o guardada con lo objetado en $0)
  re-analizada con «Aceptar» quedaba con $804.000 aceptados y $0 objetados, y
  así salía en el Excel del DGH. Ahora se guarda también lo objetado. Las
  glosas guardadas en $0 cuyo texto trae la cifra (GL-4961) ya se pueden
  aceptar al re-analizar, igual que en «Analizar».
- **La factura sacada del texto:** con el campo vacío, el motor podía tomar
  un CUPS o la factura que nombra la entidad en una FA2702, y esa factura
  equivocada salía en el encabezado del escrito, en la relación de soportes y
  en la fecha del servicio. Ahora solo cuenta la factura de la fila; una
  rotulada en el texto deja el escrito NO LISTO y no se guarda en la fila
  hasta que el gestor la confirme. La guía ofrece la misma.
- **Pantalla:** el tope de la guía usa la misma cifra que el motor (con
  varios renglones y su total, el total); «Dato por dato» ya no frena el
  valor con lo objetado de la glosa anterior.
- **Preguntas a los PDF:** «Estado: CANCELADA» junto a la cita vuelve a
  ponerla en duda y «Conversión: No» encima ya no la tumba; un sello
  vertical, una firma electrónica en el margen o una marca de agua ya no
  hacen pasar un escaneado por texto.

**12. La quinta revisión en contra (20-10).** Solo buscó defectos de
severidad alta en lo que cambió en la cuarta: 2 confirmados, los dos
arreglados.

- **El lote rehacía al revés una glosa aceptada.** En «Generar respuestas en
  lote», con la casilla «Regenerar aunque ya tengan dictamen», una glosa
  ACEPTADA al 100 % quedaba con un papel de defensa («RE9901 GLOSA NO
  ACEPTADA… SE SOLICITA EL LEVANTAMIENTO TOTAL»). La base y el Excel del DGH
  seguían en RE9702 con los $804.000 aceptados: el papel que se radica decía
  lo contrario de la plata. Ahora el lote arma el papel con la misma regla de
  la plata que re-analizar, con lo que está guardado, y no toca la plata, el
  estado ni el código. La aceptada sigue aceptando, la parcial su parte y la
  defensa defendiendo. El defecto venía de antes de este frente: las rondas
  anteriores arreglaron «Analizar todos», que es otro camino.
- **Confirmar la factura dejaba la glosa dos veces.** Cuando la factura sale
  del texto (rotulada «FACTURA…», sin HUS) el escrito queda NO LISTO y la fila
  se guarda sin factura. Al hacer lo que pide el aviso (escribir la factura en
  el campo y volver a analizar), o al repetir el análisis, el motor no
  encontraba esa fila y creaba otra: la misma glosa quedaba dos veces, la
  plata se contaba doble y el Excel del DGH llevaba un renglón sin factura.
  Ahora se reutiliza la fila sin factura del mismo código, etapa, CUPS y texto,
  y se le escribe la factura confirmada. Este defecto lo había metido la cuarta
  ronda.

**13. La sexta revisión en contra (20-10).** Buscó solo defectos de
severidad alta en lo que cambió en la quinta y en todo camino de la pantalla
que vuelve a escribir el papel de una glosa guardada. Confirmó 5 (4 altos) y
quedaron todos arreglados:

- **El lote cortaba los centavos.** Una glosa aceptada al 100 % por
  $40.659,50 salía del lote con un papel de aceptación parcial («RE9801 … LA
  DIFERENCIA DE $0 NO ES ACEPTADA») y la base en RE9702. Ahora lo aceptado le
  llega con los centavos, como en re-analizar.
- **Dos glosas sin factura quedaban en una sola fila.** El arreglo de la
  quinta reutilizaba cualquier fila sin factura del mismo texto, y con un texto
  de plantilla (GL-4961) la segunda glosa le pisaba la plata, el estado, el
  código y el radicado a la primera. Ahora solo se reutiliza si el texto nombra
  una factura y es la de este análisis; si no, sale una fila nueva, como
  antes. Volver a pegar sin factura una glosa ya guardada con la suya usa esa
  misma fila. En la FA2702 sin HUS, si el gestor escribe una factura distinta
  de la que nombra el texto, no se juntan: la pantalla avisa que ya hay una
  glosa sin factura con ese texto y trae el botón para abrirla (P-90).
- **Restaurar una versión cambiaba el papel sin mirar la plata.** «📜
  Versiones → Restaurar» dejaba una glosa aceptada con un papel que dice «NO
  ACEPTA… LEVANTAMIENTO TOTAL», o al revés, y así salía al Excel del DGH.
  Ahora solo se restaura si la versión dice la misma plata que la base (el
  mismo código y la misma cifra). Si no, sale «No se restauró», con las dos
  platas, y la recomendación de usar «Re-analizar» (P-91).
- **Volver a subir la recepción pisaba lo ya contestado.** Con una celda
  corregida (el valor o la FECHA RECEPCION), una glosa aceptada quedaba con lo
  aceptado en $0 y la IA de la importación la contestaba como defensa. Ahora
  una glosa ya trabajada solo recibe los datos de la recepción (fechas,
  gestor, radicado, días). Si la entidad cambió el valor, se conserva el
  guardado y la pantalla de Importar recepción lo avisa con las dos cifras
  (P-92). El motor anota ahora por cuál hoja entró cada glosa, para no pisar
  una ratificada al volver a subir la misma hoja R (P-93). Esto venía de antes
  de este frente. El propio motor promete que volver a subir el archivo «no
  pisa lo ya contestado».
- **El control completo salió ROJO una vez por las pruebas, no por el
  motor.** El tope de 60 análisis por minuto no se borraba entre pruebas, y
  con las nuevas un mismo proceso pasaba de 60. Ahora cada prueba empieza en
  cero. Después, VERDE con 21.672 pruebas.

Nada de esto llegó al PC: el PR #986 sigue sin fusionar, así que en la base de
cartera no quedó ninguna fila juntada ni duplicada por la quinta revisión.

**14. La séptima revisión en contra (20-10).** Buscó solo defectos de
severidad alta en lo que cambió en la sexta. Confirmó 3 (uno alto, uno medio y
uno bajo). El verificador descartó un cuarto porque ya estaba anotado como
pregunta, pero era real y también se arregló:

- **Re-analizar le quitaba la extemporaneidad a una glosa.** Una glosa
  analizada con sus fechas en el formulario salía RE9502 («ACEPTACIÓN
  TÁCITA»). Al re-analizarla, o al regenerarla en el lote, pasaba a RE9901
  en la base, en el escrito y en el Excel del DGH. La causa: «Analizar glosa»
  guardaba la fecha de recepción pero no la de radicación. Ahora guarda las
  dos, también por la importación masiva. Si la glosa ya tenía una fecha de
  radicación (la que trae la importación de recepción), se conserva y la caja
  «Revise» avisa del choque (P-94).
- **El escrito no decía cuánto se acepta cuando la cifra era exactamente
  $100.000 o $1.000.000.** Una limpieza vieja del motor cambiaba esa cifra,
  aunque la hubiera escrito el propio motor, por «EL VALOR OBJETADO CONSIGNADO
  EN EL EXPEDIENTE»: «SE RECONOCE COMO PROCEDENTE LA SUMA DE EL VALOR
  OBJETADO…». Le pasaba a «Aceptar parcial» y a «Aceptar 100 %», en el
  párrafo y en el cuadro, y nada lo frenaba. Ahora esa limpieza recibe las
  cifras de la glosa y las que escribió el motor, y las respeta. Una cifra
  inventada por la IA se sigue cambiando.
- **Restaurar versiones:** ya se puede restaurar una glosa informativa de $0
  y una importada que la IA contestó con un código distinto de RE9901.

Lo que cambia y se nota:

- El tablero de Vencimientos cuenta el plazo desde que el hospital recibió la
  glosa, como dice CO-03, y no desde la radicación de la factura. Sigue con
  20 días hábiles; CO-03 dice 15 (P-95).
- En el lote con «Regenerar», si el escrito nuevo saldría con otro código que
  el guardado, no se cambia: la glosa sale en «Detalle de fallos» para
  rehacerla con «Re-analizar» (P-96).
- En el Excel del DGH, la columna FacturaCartera.Fecha de las glosas
  analizadas a mano sale con la fecha de radicación que escribió el gestor. Antes
  salía la fecha en que se creó la fila en el motor.

Control completo VERDE con 21.744 pruebas.

**15. La octava revisión en contra (20-10).** Buscó solo defectos de severidad
alta en lo que cambió en la séptima. Confirmó 2:

- **Alto, arreglado: la cifra que sale de una cuenta.** Con 2 días de la
  incubadora 120B01 a $500.000 (el precio real del papel c22 de la
  HUS0000549506), el escrito decía «TOTALIZANDO EL VALOR OBJETADO CONSIGNADO
  EN EL EXPEDIENTE» y «EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO (EL VALOR
  OBJETADO…)». Es decir, afirmaba que lo facturado era lo objetado ($440.200),
  cuando era $1.000.000. La misma limpieza vieja de la séptima borraba los
  $1.000.000 y $100.000 redondos aunque salieran de una cuenta con las cifras
  de la glosa. Ahora también respeta esas cuentas, con la misma regla del 07-10
  que ya usaba la otra red. Un $1.000.000 que no sale de ninguna cuenta se
  sigue cambiando.
- **Medio, para Yesid (P-95):** una glosa analizada con solo «F. Radicación»,
  sin la fecha de recepción, sale CRÍTICA en el tablero de Vencimientos antes
  de tiempo, porque cuenta desde la radicación. Avisa de más, del lado
  prudente. La otra salida sería no avisar nunca. No se tocó.

Control completo VERDE con 21.748 pruebas.

**16. La novena revisión en contra (20-10).** Hizo un barrido de las cifras
que el motor pone en el escrito. Confirmó 3 defectos altos y uno medio, que
venían de antes de este frente, y todos tenían la misma causa: las dos
limpiezas de cifras solo conocían la cuenta de tarifa del motor, no los demás
textos que el motor arma. Las cifras de esos textos se cambiaban por «EL VALOR
OBJETADO CONSIGNADO EN EL EXPEDIENTE»:

- **la liquidación SOAT de una cirugía** que el motor le da a la IA con la
  orden de escribirla: el papel decía «180,12 UVB × $12.110 = EL VALOR
  OBJETADO…», es decir, que el total SOAT ($2.181.300) era lo objetado
  ($300.000);
- **el precio del Anexo No. 9** del material de osteosíntesis: «CUYO PRECIO
  DE VENTA UNITARIO ES DEL VALOR OBJETADO…»;
- **el párrafo de la partición por dosis**: no decía cuánto se acepta;
- (medio) con la plata escrita con centavos («2.800,00»), las cuentas se
  armaban con los centavos pegados.

Ahora las dos limpiezas reciben esos textos del motor y arman las cuentas sin
los centavos. Una cifra inventada por la IA se sigue cambiando.

**La plata de la partición por dosis (P-97).** El papel aceptaba una parte
(por ejemplo 3 de 18 dosis, $330.000) con RE9801, pero la base guardaba $0
aceptados. No hay decisión de Yesid sobre guardar esa plata. Mientras decide,
el escrito queda NO LISTO con la cifra, y «Aplicar recomendación» la escribe
en «Valor aceptado».

Quedan como preguntas: P-97 (la partición por dosis), P-98 (si el Excel del DGH
deja por fuera las glosas NO LISTO) y P-99 (el párrafo del Anexo No. 9 cuando
hay un contrato SOAT −X %). Control completo VERDE con 21.803 pruebas.

**El PR #986 se fusionó el 20-10 con todo lo anterior** (hasta la novena
revisión, `045ca52f`). Lo que sigue va en un PR nuevo.

**17. La décima revisión en contra (20-10), después de la fusión.** Confirmó 2
defectos altos. Además se arregló lo que había quedado abierto del −X % de las
cirugías:

- **Partición por dosis falsa.** Cuando la IA defendía el 100 % y contaba el
  kardex por partes («3 DOSIS ADMINISTRADAS POR DÍA DURANTE 6 DÍAS, PARA UN
  TOTAL DE 18»), el motor tomaba el 3 como el total probado. El escrito decía
  «ACEPTA PARCIALMENTE… $1.650.000», y el freno de la novena revisión
  recomendaba aceptar esa plata con un botón. Ese freno lo había empeorado.
  Ahora el motor lee todas las cifras de dosis del escrito (módulo nuevo
  `dosis_del_escrito.py`). Si las cifras dan el total (una suma, un producto
  o un total escrito), no parte. Si hay una sola cifra que es el total
  probado, parte como antes (15 de 18 sigue aceptando $330.000). Si no se
  puede saber sin adivinar, queda NO LISTO, sin plata y sin RE9801 (P-102).
- **El SMDLV 2026 ($58.375).** El motor se lo enseña a la IA, pero la lista
  de cifras que nunca se cambian no lo tenía. El escrito y el Excel del DGH
  decían «8,56 SMDLV × EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE». Ahora
  la lista toma la UVB y el SMDLV de `uvb.py`. Las etiquetas «2026» que no
  cuadran ($47.450 y $1.423.500) no se tocaron (P-100).
- **El −X % de una cirugía.** Si el contrato que regía ese día trae un
  porcentaje claro y único, el motor da por buena la cuenta a la centena (su
  regla del 05-10). Ahora también le pide a la IA que la lleve a la centena.
  Si, aun así, una cifra de la cuenta SOAT se cambió o no tiene de dónde
  salir, el escrito queda NO LISTO con un aviso. Esto vale solo en las glosas
  con la liquidación SOAT (P-103).

Control completo VERDE en `b7902d05`: 22.133 pruebas pasan y 80 se saltan. El
20-10 se entregó además a Yesid el informe en Word del trabajo de estos dos días
(`docs/INFORME_TRABAJO_19_20_OCT_2026.docx`). Recomienda no lanzar más revisiones
amplias y pasar a casos reales en el PC.

**Comprobado en el navegador** (Chromium) con el motor de prueba. Después de
la revisión, los agentes repitieron en Chromium cada escenario: el 422 y el
reintento con la misma plata, «Aceptar 100 %» en la glosa abierta (sale
`{"modo_respuesta":"aceptar_total"}` sin valor), la fila «g» aceptada que
carga con $804.000, el aviso de lo aceptado mayor que lo objetado, el menú
con el teclado y el botón a 390 px; y en las preguntas a los PDF, todos los
escenarios de la revisión, también a 390 px en claro y oscuro. Antes de la
revisión:

- una glosa que dice «se mantiene la glosa»:
  - la guía preguntó la etapa con «Ratificación · lo dice la glosa» marcada,
    y después el valor;
  - el envío llevó la etapa RATIFICACION y `modo_ia=profundo`;
  - el botón volvió solo a «Automático»;
- con la glosa #1 abierta, la guía preguntó el valor y salió
  `/glosas/1/reanalizar` con `valor_aceptado: "85000"`.

#### PENDIENTE

- **Preguntas nuevas para Yesid** (sección 7 del registro, «Analizar glosa»):
  - **P-83:** ¿las ACEPTADAS y PARCIALMENTE ACEPTADAS van en el Excel del
    DGH? Hoy no salen (solo RESPONDIDAS y LEVANTADAS). Mientras tanto, se
    filtra el Historial por ese estado antes de descargarlo.
  - **P-84:** ¿se puede aceptar al contestar una glosa ratificada? Hoy está
    frenado.
  - **P-85:** con «Pensar a fondo», ¿Claude puede entrar de respaldo? Es
    plata.
  - **P-86:** ¿las preguntas a los PDF pueden buscar con otras palabras
    (vacuna → toxoide)?
  - **P-87:** con un PDF subido, ¿se paga la lectura de los escaneados del
    servidor? Hoy sí se lee lo que pide la causal, y el auditor forense manda
    aparte hasta 5 PDF del servidor a Anthropic o Gemini. Es plata.
- **Propuestas de Claude que Yesid puede cambiar:**
  - MP-06: quién escoge el modelo, y que «Pensar a fondo» valga para un solo
    análisis;
  - MP-04: el reparto del 40 % del cupo, y que el mapa de folios no pase de
    un tercio;
  - MP-08: lo que se niega (varios conceptos o causales, sin objetado, más de
    lo objetado, nota crédito, veredicto de la EPS);
  - MP-01: vaciar la caja ya no es «otra glosa».
- **Las preguntas a los PDF (MP-09) todavía no se probaron con un PDF real**
  del hospital: solo con PDF armados a propósito.
- **Preguntas a los PDF, lo que no se resolvió:**
  - una pregunta sin signos ni palabra de pregunta («la fecha de la cirugía y
    el médico que operó») se toma por glosa: para eso está «+» → «Preguntarle
    a los PDF»;
  - la fecha se comprueba escrita, pero no a qué evento corresponde (la de
    ingreso puede salir como la de la cirugía);
  - un «NO» en medio de la cita no se detecta.
- **El valor objetado de una glosa con varias causales** que guarda el motor
  es el del código mayor, no la suma (venía de antes; lo vio la revisión).
- **De la segunda revisión, sin tocar** (venían de antes o piden decisión):
  - registrar una nota crédito sube a ACEPTADA una glosa aceptada en parte, y
    deja guardar una nota por otro valor sin avisar;
  - una fila vieja con lo aceptado mayor que $0 y sin objetado en ninguna
    parte, re-analizada sin tocar la plata, sigue ACEPTADA con RE9702;
  - «Historia clinica paciente.pdf» subida no cuenta como historia clínica
    (el índice clasifica por el comienzo del nombre): se paga la lectura de la
    del servidor;
  - la factura que el motor rescata del texto no le llega a la búsqueda de
    soportes;
  - la lectura de un escaneado del servidor puede tardar hasta 60 segundos
    sin avisar en la espera;
  - el auditor forense manda 5 PDF subidos a Anthropic y la lista entera (hasta
    10) a Gemini;
  - de la tercera revisión: una nota corta (5 o 6 renglones) o una figura con
    un pie corto todavía se toman por escaneadas (lado seguro: «revíselas a
    ojo»); «egresa sin colecistectomía» no se reconoce como duda; una página
    que no cabe en el cupo queda sin ver; si la factura sacada del texto no es
    la de la fila, el aviso dice «el campo dice X» aunque el campo esté vacío;
    un «FACTURA … CON SOPORTES.pdf» subido cuenta como factura (P-87);
  - **P-88:** ¿una hoja de medicamentos o una orden leídas bastan para decir
    «se anexa la historia clínica»? Hoy no;
  - **P-89:** si lo objetado guardado y el del texto no coinciden, ¿cuál
    manda? Hoy, el guardado. Es plata;
  - **P-90 a P-93** (sexta revisión, todas de plata): la FA2702 sin HUS (¿se
    junta la fila sin factura con la buena?), restaurar una versión (¿basta
    con la misma plata?, ¿se frena también la defensa con otro objetado?), el
    valor que cambia la entidad al volver a subir la recepción (¿manda el
    guardado o el del archivo?) y la inicial contestada que llega en la hoja
    R con el mismo consecutivo (¿es la ratificación o la misma glosa?);
  - **P-100 a P-104** (décima revisión): el salario mínimo 2026, la partición
    por dosis solo en SO, las dosis en duda, el −X % de la cirugía y la cuenta
    del SMDLV en el escrito;
  - **P-97 a P-99** (novena revisión): la partición por dosis, el Excel del
    DGH con las glosas NO LISTO y el Anexo No. 9 con un contrato SOAT −X %;
  - de la novena revisión, de redacción: cuando la limpieza cambia un
    $100.000,00 inventado deja «,00» pegado a la frase neutra; la de la Ronda
    13 se lleva el punto que cierra la oración; «DE EL VALOR» no siempre se
    contrae;
  - **P-94 a P-96** (séptima revisión): cuál fecha de radicación manda
    cuando choca la del formulario con la guardada (y si se buscan las glosas
    analizadas a mano antes del 20-10, que no la tienen), el plazo del
    tablero de Vencimientos (¿15 o 20 días hábiles?) y el lote con
    «Regenerar» cuando cambiaría el código;
  - la limpieza de cifras inventadas de la Ronda 13 no corre en los textos
    fijos que arma el motor: se cae sin avisar, porque busca las cláusulas
    del contrato, que solo existen cuando escribe la IA. Hoy no hace daño,
    pero si un texto fijo llevara una cifra inventada, nadie la cambiaría;
  - de la cuarta revisión: con cifras distintas y «Defender», el papel
    discute la cifra del texto y la fila dice otra (venía de antes); una HUS
    nombrada a mitad del texto ya no se rescata ni se ofrece («Glosa de la
    factura HUS…»): el gestor la escribe; «HUS 538275» con espacio tampoco;
  - en las preguntas a los PDF, «Dr. Pérez» sale «no está escrito así» aunque
    la página diga DR. JUAN CARLOS PEREZ GOMEZ; la DQX del servidor queda de
    sexta y no se lee (la respuesta lo dice); la regla de la página escaneada
    no se midió con un escaneado real del HUS.
- **Lo que no se tocó, venía de antes:**
  - re-analizar no lee los PDF ni los soportes del servidor: rehace con el
    texto guardado;
  - los frenos que dicen «el documento está en el expediente» leen todo el
    texto de los soportes, no solo lo que le cupo a la IA.

#### LO QUE SIGUE

- **En el PC, después del autodespliegue:**
  - analizar una glosa que diga «ratifica» o «ratificó»;
  - abrir una de Mis glosas, poner el valor aceptado y re-analizar;
  - marcar «Aceptar 100 %» en una glosa abierta y re-analizar;
  - en Mis glosas, «Generar respuestas en lote» con «Regenerar aunque ya
    tengan dictamen» sobre una glosa aceptada: el papel debe seguir diciendo
    la aceptación;
  - pegar una glosa con «FACTURA …» en el texto y el campo vacío, escribir la
    factura y volver a analizar: en el Historial debe quedar una sola fila;
  - en una glosa re-analizada con otro modo, «📜 Versiones → Restaurar» la
    versión de antes: debe salir «No se restauró» con las dos platas;
  - volver a subir por «Importar recepción» un archivo con una glosa ya
    contestada y otra FECHA RECEPCION: la glosa conserva su respuesta y la
    pantalla dice que solo se corrigió lo de la recepción;
  - analizar una glosa extemporánea con las fechas en el formulario y
    re-analizarla: debe seguir en RE9502;
  - «Aceptar parcial» de $100.000: el escrito debe decir «$100.000»;
  - una TA con unidades cuyo total sea redondo (por ejemplo 2 × $500.000): el
    escrito debe decir «TOTALIZANDO $ 1.000.000»;
  - una glosa de dosis donde la IA defienda el total contando por día: no debe
    salir «ACEPTA PARCIALMENTE»;
  - una cirugía de FAMISANAR con contrato −5 %: el escrito debe traer la
    cuenta del −5 % a la centena;
  - subir un PDF con una factura que tenga soportes en el servidor;
  - subir una historia clínica real y preguntarle dónde dice que se hizo el
    procedimiento, la fecha y el médico.
- **Contestar P-83 a P-86.** (P-80, P-81 y P-82 de la sección 7 son de AXA
  y SALUD TOTAL, de otros chats.)

#### CHANGELOG

- `static/index.html`:
  - la guía:
    - `paQueFalta` pide `etapa` y `valor`;
    - nuevas `paGuiaEncabezado`, `paYaContestado` y `paEtapaDelTexto` (con
      `PA_ETAPA_SUGERIDA`);
    - el control de la etapa marca la sugerida;
    - `paEnviar` manda `modo` y, con la glosa abierta, pregunta solo el valor;
  - los conceptos:
    - `cargarConceptoDeFactura` pone el valor en 0 y guarda
      `_conceptoClaveActual`;
    - `paSincronizarModo`, llamada desde `setModoConcepto` y
      `setValorParcial`;
  - re-analizar:
    - `reanalizarConIA(glosaId, yaConfirmado, plata)`;
    - `analizar()` atiende la glosa abierta antes de pedir 15 letras;
    - `responderGlosa` llena `#f-valacp`;
    - las pastillas de la glosa abierta dejan cambiar el valor y muestran el
      modo;
    - `aplicarReanalizar` pide cuánto en la parcial;
  - el modelo: `PA_IA`, `paIAEscoger`, `paIAReflejar`, el menú en
    `paModeloHTML`, y `analizar()` manda `modo_ia` y `modelo_groq`;
  - el aviso de los PDF dice que se suman.
- `app/api/routers/analizar.py`:
  - `_plata_del_escrito` (el tramo de plata, compartido con re-analizar); en
    «Aceptar 100 %», `val_ac = val_obj`;
  - `_extraer_soportes_del_servidor` ya no se apaga con lo subido y no repite
    archivos;
  - `/analizar/preview` devuelve `etapa_sugerida`;
  - `_fijar_preferencia_ia`, y `modo_ia` y `modelo_groq` en las dos rutas.
- `app/api/routers/glosas.py`:
  - `ReanalizarRequest` con `valor_aceptado` y `valor_aceptado_parcial`;
  - nuevas `_frenar_plata_del_reanalisis`, `_estado_tras_reanalizar` y
    `_pesos_para_el_input`;
  - guarda el valor, el estado y el código, y registra el antes y el después.
- `app/services/glosa_ia_prompts.py`: `recortar_soportes_con_reparto`
  (después de la revisión: deja aparte el mapa y la lista, corta en fin de
  renglón sin partir un rótulo; `_cortar_sin_partir_rotulos` y
  `_recortar_el_mapa`).
- `app/api/routers/analizar.py`, después de la revisión: `_clave_del_nombre`,
  `_huella_del_texto` y `_documentos_subidos`; `_extraer_soportes_del_servidor`
  no lee escaneados si lo subido trae texto; `_inventario_de_soportes` recibe
  `adjuntados`.
- `app/services/preferencia_ia.py` (nuevo): `ContextVar` de lo escogido.
- `app/services/glosa_service.py`:
  - `_modelos_groq` pone primero el modelo escogido;
  - `_llamar_groq_con_retry` manda `extra_body` con «pensar a fondo» y sigue
    sin él si la API lo rechaza;
  - la clave de la caché lo distingue.
- `app/services/estado_ia_modelos.py`: el texto de Claude para el
  administrador (MP-05), que vuelve a decir que entra de respaldo.
- P-80:
  - `app/services/consulta_soportes.py` (nuevo): lee el PDF página por página
    (PyMuPDF), escoge las páginas que nombran lo preguntado, le pregunta a
    Groq en JSON y comprueba cada cita contra el texto de su página. Estados
    `encontrado`, `no_aparece`, `incompleto`, `para_revisar` y
    `sin_respuesta`; listas `para_revisar`, `sin_comprobar`,
    `paginas_por_fuera`, `paginas_recortadas` y `paginas_sin_leer`.
  - `app/api/routers/consulta_soportes.py` (nuevo): `POST /consultas/soportes`.
  - `static/index.html`: `paDebePreguntar`, `paPreguntarALosSoportes`, la
    tarjeta de la respuesta, el modo «Preguntarle a los PDF» del «+», y
    `paDecidirGlosaEscrita` (vaciar la caja ya no es otra glosa).
- Revisión en contra (pantalla, `static/index.html`): nuevas
  `paPlataDeLaGlosaAbierta`, `paModoDeLaFila`, `paSaltadosDelTexto`,
  `paEtapaSugeridaLlego`, `paObjetadoConocido`, `paPdfQueNoSeLee` y
  `paAvisarPdfDeLaAbierta`; cambian `reanalizarConIA` (manda la plata de las
  pastillas, `modo_ia` y `modelo_groq`), `_errorEnResultado` (sin reintento en
  un 422), `analizar` (no suelta la glosa abierta; vuelve a «Automático»
  después del 202), `aplicarReanalizar(loAceptado)`, `cargarConceptoDeFactura`
  (filas «g» con su valor), `_correrLote`, `paGuiaRender` (foco),
  `paEtapaDelTexto` (la misma regla del servidor), `paIAEscoger`,
  `paIAReflejar` y `paModeloEstado`.
- Revisión en contra (plata, servidor):
  - `glosas.py`: `_veredicto_de_la_eps`, `freno_de_lo_ya_cerrado` (sube y
    baja), `_objetado_de_la_glosa`; `_frenar_plata_del_reanalisis` niega
    varias causales, sin objetado y más de lo objetado; «auditoria_previa»
    solo cambia el papel; `ReanalizarRequest` con `modo_ia` y `modelo_groq`;
    se quita el sello `decision_eps='ACEPTADA'` si la glosa deja de estarlo.
  - `analizar.py`: en `_plata_del_escrito` el modo manda, 422 sin objetado y
    NO LISTO si lo aceptado pasa lo objetado o hay varias causales con
    «Aceptar 100 %»; el anti-duplicado aplica `freno_de_lo_ya_cerrado` y no
    pisa el veredicto.
  - `glosa_service.py`: plantillas `generar_texto_aceptacion_total` y
    `_parcial` con «LA GLOSA {cod}»; la clave de la caché solo lleva lo
    escogido si el primer intento es Groq.
  - `preferencia_ia.py`: escoger el principal es lo de siempre.
  - `reglas_casos_fno.py`: `RATIFIC\w*`.
- Quinta revisión en contra:
  - `glosas.py`: `generar_lote` arma el papel con `_plata_del_escrito` (lo
    guardado, `frenar_lo_pedido=False`) y no toca la plata; el código, si
    faltaba, sale del `tipo_final`;
  - `analizar.py`: `fila_que_se_puede_reutilizar` recibe el texto y
    reutiliza la fila sin factura del mismo código, etapa, CUPS y texto; la
    rama de actualizar le escribe la factura confirmada.
- Sexta revisión en contra:
  - `glosas.py`: el lote arma lo aceptado con `_pesos_para_el_input`;
  - `analizar.py`: `fila_que_se_puede_reutilizar(…, factura_por_confirmar)`,
    `_filas_del_mismo_servicio`, `_fila_con_la_misma_factura` y
    `glosa_sin_factura_del_mismo_texto` (campo nuevo
    `GlosaResult.glosa_sin_factura_del_mismo_texto`, modelo
    `GlosaGuardadaSinFactura`); en pantalla,
    `pintarGlosaSinFacturaDelMismoTexto`;
  - `app/services/plata_de_la_version.py` (nuevo) y `versiones.py`
    (`restaurar` contesta 409 si la versión dice otra plata);
    `restaurarVersion` muestra «No se restauró»;
  - `recepcion_service.py`: `glosa_ya_trabajada`, `DATOS_DE_LA_RECEPCION`,
    `contestadas_para_revisar`; columna nueva `etapa_recepcion` en
    `GlosaRecord` (se agrega sola por `_HISTORIAL_MISSING_COLUMNS`);
    `auto_responder_service.py` no trabaja una glosa con una decisión tomada;
    `static/importar-recepcion.html`, `htmlContestadasParaRevisar`;
  - `tests/conftest.py`: `_limite_de_analisis_en_cero`.
- Séptima revisión en contra:
  - `glosa_repository.py`: `crear` recibe `fecha_radicacion_factura`;
    `analizar.py` la guarda (en el anti-duplicado, solo si falta) y
    `aviso_de_choque_de_radicacion`;
  - `glosas.py`: la importación masiva guarda la fecha y el código del papel;
    el lote no cambia el escrito si el código saldría distinto;
  - `vencimiento_dinamico.py`: `dias_restantes_de` cuenta desde la recepción;
  - `glosa_service.py`: `_neutralizar_alucinaciones_prompt` recibe
    `cifras_legitimas` (el texto de la glosa, el objetado, el facturado, el
    pactado, lo aceptado, la diferencia y el texto fijo del motor);
  - `plata_de_la_version.py`: sin código guardado se compara con el del papel
    vigente; la informativa RE9701 se lee como $0.
- Décima revisión en contra: `app/services/dosis_del_escrito.py` (nuevo,
  `leer_dosis`); `glosa_service.py`, la partición usa `leer_dosis`, los frenos
  `motivo_dosis_en_duda` / `recuadro_dosis_en_duda` y
  `recuadro_cifra_soat_cambiada`, `_DIGITOS_CONSTANTES_LEGITIMOS` toma la UVB y
  el SMDLV de `uvb.py`, el −X % a la centena con `porcentaje_soat_claro`;
  `marcas_de_bloqueo.py`, dos marcas nuevas; el prompt pide el pactado a la
  centena.
- Novena revisión en contra: `glosa_service.py`, `_textos_del_motor`
  (`ctx_oficial`, `_parr_maos`, `_parr_dosis`) en las dos listas de cifras
  legítimas, `_montos_sin_centavos` para las cuentas, la Ronda 13 compara
  también sin centavos; `motivo_dosis_sin_confirmar` y
  `recuadro_dosis_sin_confirmar`; `marcas_de_bloqueo.py`, la marca de la
  partición sin confirmar.
- Octava revisión en contra: `glosa_service.py`, la llamada a
  `_neutralizar_alucinaciones_prompt` recibe además las cifras de
  `_cifras_de_las_cuentas`.
- `docs/DECISIONES_DEL_AUDITOR.md`: MP-03 a MP-09; sin P-74…P-79 de
  «Analizar glosa» en la sección 7.
- Pruebas:
  - nuevas:
    - `tests/test_api/test_reanalizar_respeta_el_aceptar.py`;
    - `tests/test_api/test_los_pdf_subidos_se_suman.py`;
    - `tests/test_api/test_preview_dice_la_etapa.py`;
    - `tests/test_services/test_pensar_a_fondo_y_el_modelo.py`;
  - en `tests/test_frontend/test_analizar_como_claude.py`, las de la guía, la
    glosa abierta y el modelo, reescritas según las decisiones;
  - ajustada `test_todo_se_lee_y_se_entra_sin_estorbos.py`, por la firma
    nueva de `reanalizarConIA`;
  - P-80: `tests/test_services/test_consulta_soportes.py`,
    `tests/test_api/test_consulta_soportes_ruta.py` y
    `tests/test_frontend/test_preguntas_a_los_pdf.py`;
  - décima revisión: `tests/test_api/test_revision_j_dosis.py`,
    `tests/test_api/test_revision_j_smdlv.py` y las del −X % (nuevas), y más
    casos en `tests/test_services/test_particion_por_dosis.py`;
  - novena revisión: `tests/test_api/test_revision_i_listas.py` y
    `tests/test_api/test_revision_i_dosis.py` (nuevas);
  - octava revisión: `tests/test_api/test_revision_h_cifra.py` (nueva);
  - séptima revisión: `tests/test_api/test_revision_g_fecha.py` y
    `tests/test_api/test_revision_g_cifra.py` (nuevas), y más casos en
    `test_restaurar_version_no_cambia_la_plata.py`,
    `tests/test_services/test_vencimiento_dinamico.py` y
    `test_revisado_separa_lo_que_pide_actuar.py`;
  - sexta revisión: `tests/test_api/test_revision_f_fila.py`,
    `tests/test_api/test_restaurar_version_no_cambia_la_plata.py`,
    `tests/test_api/test_revision_f_reimportar_recepcion.py`,
    `tests/test_frontend/test_revision_f_pantalla.py` y
    `tests/test_frontend/test_restaurar_version_dice_por_que_no.py` (nuevas),
    y más casos en `test_revision_d_factura.py` y `test_revision_e_lote.py`;
  - quinta revisión: `tests/test_api/test_revision_e_lote.py` (nueva) y la
    clase `TestConfirmarLaFacturaNoDuplicaLaGlosa` en
    `tests/test_api/test_revision_d_factura.py`;
  - cuarta revisión: `tests/test_api/test_revision_d_plata.py`,
    `tests/test_api/test_revision_d_factura.py`,
    `tests/test_frontend/test_revision_d_pantalla.py`, y más casos en los de
    P-80 y de la vista previa;
  - tercera revisión: `tests/test_api/test_revision_c_plata.py`,
    `tests/test_api/test_revision_c_soportes.py`,
    `tests/test_frontend/test_revision_c_pantalla.py`, y más casos en los de
    P-80;
  - segunda revisión: `tests/test_api/test_revision_b_plata.py`,
    `tests/test_api/test_revision_b_soportes.py`,
    `tests/test_frontend/test_revision_b_pantalla.py`, y más casos en los de
    P-80;
  - revisión en contra: `tests/test_frontend/test_revision_pantalla_1910.py`
    (nueva, 76 pruebas de la pantalla), `tests/test_api/test_analizar_no_pisa_lo_cerrado.py`
    (nueva, corre el motor de verdad con la IA fija) y más casos en
    `test_reanalizar_respeta_el_aceptar.py`,
    `test_pensar_a_fondo_y_el_modelo.py` y `test_preview_dice_la_etapa.py`.
