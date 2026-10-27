### El contrato que confirmó coordinación ya entra al dictamen, y el motor ve cuando lo cobrado es menor que lo pactado (26-10)

**Por qué.** Yesid corrió la glosa GL-6763 de ASMET SALUD: «se glosa mayor valor cobrado en radiografía de cadera, se cobra $50.000 y está pactado en $80.000». Coordinación ya había confirmado el contrato de ASMET en «Contratos y tarifas», pero el dictamen:
- decía «SIN CONTRATO PACTADO» y le afirmaba a la EPS que no existe contrato;
- no vio que, según la propia glosa, lo cobrado está por debajo de lo pactado, y que entonces no hay mayor valor cobrado.

Escogió «Pieza 3a ya». Ese mismo día decidió, entre las opciones que le dio Claude (todo en `docs/DECISIONES_DEL_AUDITOR.md`, MG-13):
- una glosa de tarifa de una EPS con contrato confirmado va **como EPS con contrato**: sin el texto fijo de «sin contrato», sin RE9602 y sin el dictamen directo;
- el papel dice **«EL CONTRATO SUSCRITO ENTRE LA ESE HUS Y <EPS>»**; el archivo, el año y quién lo confirmó van solo en la pantalla del auditor;
- **manda la malla**: el share cuenta solo cuando la malla, el catálogo y la tabla de contratos no conocen a la EPS.

**Cómo se hizo.** Antes de tocar nada, 4 lectores hicieron el mapa del motor:
- de dónde sale el contrato;
- cómo se leen los valores;
- de dónde sale el renglón raro de la pantalla;
- qué pruebas y reglas protegen todo eso.

El contrato no sale de un solo lugar. Hay una ficha (`get_contrato`) y además tres preguntas de «¿hay contrato?» que miran solo la malla. Por eso se cambió en todas, y como un **dato**, no como otra regla de texto:
- **La ficha:** para ASMET dice «CONTRATO SUSCRITO ENTRE LA ESE HUS Y ASMET SALUD», con la marca «texto no leído». No afirma ninguna tarifa, ni SOAT pleno ni porcentajes, y el factor queda en 1,00.
- **Lo que recibe la IA:** una nota que le prohíbe negar el contrato y citar cláusulas, porcentajes, valores o fechas que el motor no ha leído. La calculadora de tarifa ya no le dice «sin contrato pactado: SOAT pleno».
- **El motor:**
  - la glosa TA ya no sale con el texto fijo de «sin contrato» ni con RE9602;
  - el dictamen directo queda apagado para estos casos;
  - el párrafo de tarifa que arma el motor no afirma la tarifa;
  - no se dice que el contrato que cita la EPS es «ajeno».
- **El freno:** si el escrito dice «no existe contrato» o «SOAT pleno» para una EPS con contrato confirmado, el dictamen queda NO LISTO.
- **Lo cobrado y lo pactado:** el motor lee las dos cifras de la propia glosa, por su etiqueta. Si es una glosa de «mayor valor» y lo cobrado no supera lo pactado, ese es el **punto 1, el argumento principal**. La IA lo cita como palabras de la entidad. No se afirma nada si hay más de una cifra de una clase o si la glosa habla de unidades (regla de Yesid del 05-10, GL-4919).
- **La pantalla del auditor:**
  - el panel «Lo que el motor leyó» muestra el contrato y el tarifario confirmados, con el archivo, el año y quién los confirmó;
  - muestra también «Cobrado / Pactado (según la glosa)» y si la glosa se contradice;
  - sin contrato, dice «Tarifa aplicada» y no «Tarifa pactada».
- **El renglón raro de la captura** («DEFENSA TÉCNICA: PACIENTE NO IDENTIFICADO EN LOS SOPORTES», «N/A», «Fechas no ingresadas» en verde, «$ 50.000») era la cabecera del resultado, con los datos sin nombre. Ahora dice:
  - «Sin código de glosa»;
  - «Términos: …», con el color que manda el motor;
  - «Valor objetado: …»;
  - «Paciente: no identificado en los soportes».
- **De paso:**
  - la vista previa leía «$50.000,00» como $5.000.000; ya no;
  - el grabador de casos reales tomaba «PACIENTE NO IDENTIFICADO EN LOS SOPORTES» por un nombre y borraba «EN LOS SOPORTES» de todo el escrito;
  - el grabador ganó `--salida` y `--juntar`, porque en el PC el caso grabado dentro de `C:\motor-glosas\repo` se perdía con el autodespliegue.

**Revisión en contra, antes del PR** (8 agentes: 4 revisores y un verificador por cada uno). Se confirmaron 13 hallazgos, todos arreglados con su prueba, y se descartaron 6:
- **El dictamen directo volvía a salir** para ASMET cuando el servicio está en el catálogo oficial del HUS: el número de la Resolución 054 reemplazaba al que se había borrado, y el papel afirmaba «LA TARIFA APLICABLE ES LA PACTADA EN EL CONTRATO…». Ahora se apaga después del catálogo.
- **Las entidades se cruzaban:**
  - una reclamación SOAT de una aseguradora (por ejemplo «COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT») recibía el contrato ARL confirmado; la malla no lo hace (regla del 31-08);
  - «SECRETARIA DE SALUD DE NORTE DE SANTANDER» recibía el de Santander.

  Ahora el nombre de la EPS solo puede traer de más palabras de forma (EPS, S.A.S., SALUD, SUBSIDIADO…). Cualquier otra (NORTE, MUNICIPAL, SOAT…) la vuelve otra entidad.
- **El lector de lo cobrado y lo pactado:**
  - tomaba como plata porcentajes («SOAT -10 %» daba $10), años, CUPS, códigos SOAT y números de resolución. Ahora solo cuenta como plata un número con «$», con separador de miles o con «MIL», y sin «%» detrás;
  - tomaba «MAYOR VALOR COBRADO POR $15.000» (el exceso) como lo cobrado. Ya no.
- **El banco de plantillas servía la TA-G08** («acuerdo tácito… ausencia de contrato escrito») a la EPS confirmada, y el freno no la paraba. Ahora la aparta, y si el escrito lo dice, queda NO LISTO.
- **El punto del descuento** mandaba a llamarlo «unilateral» aunque el contrato no se ha leído. Ahora pide que la entidad diga en qué parte del contrato se apoya.
- **El renglón «Valor facturado» del BLOQUE 1** cambiaba con cualquier par de cifras, incluso por unidad (el caso N06, regla de Yesid del 05-10). Ahora solo cambia cuando la glosa se contradice.
- **Otros arreglos:**
  - con «50 mil» la red de valores inventados borraba el argumento principal;
  - sin la fecha del servicio, «según la propia glosa» caía en el freno del contrato;
  - la nota al auditor decía que el párrafo traía la tarifa y salía de la malla;
  - el ámbar de «POSIBLE EXTEMPORÁNEA» quedaba gris;
  - la pastilla del código perdió el color por familia;
  - la vista previa no leía «$50.000,00.» con el punto de la frase.
- **Descartados:**
  - cruzar el punto 1 con el tarifario: es la pieza 3b;
  - escribir la frase del punto 1 en código fijo;
  - las casillas del papel cuando la IA desobedece: ya existía;
  - «N/A (PLANTILLA)» como paciente: ya existía, y ahora va rotulado;
  - otros rellenos del grabador: ya existía;
  - un nombre real junto a «NO IDENTIFICADO»: casi imposible en la práctica.
- **Comprobado de punta a punta** con los guiones de los revisores, con la IA simulada:
  - ASMET con CUPS del catálogo ya no sale por el dictamen directo;
  - la aseguradora SOAT sigue con el texto fijo y el RE9602;
  - el escrito con «en ausencia de contrato» y la plantilla TA-G08 quedan NO LISTO.
- **Visto y no tocado** (ya pasaba): el motor marca como «aseguradora SOAT» cualquier glosa cuyo texto diga «SOAT». Lo que le ordenaba decir «no hay contrato» ya no sale para la EPS confirmada.

**Comprobado:**
- con pruebas que fallaban antes y pasan ahora;
- con la verificación completa en VERDE.

#### PENDIENTE
- **Grabar GL-6763 en el juego dorado.** Yesid guarda el PDF del dictamen, corre `python tools\grabar_caso_real.py "<ruta>\GL-6763.pdf" --salida "<ruta>\caso_GL-6763.json"` y sube el JSON; aquí se pasa con `--juntar`. También vale subir el PDF directamente.
- **Lo objetado de GL-6763:** el motor tomó los $50.000 cobrados como el valor objetado, porque el texto no trae «valor objetado» y se toma el primer «$». No se tocó: cambia la plata que se guarda, y lo decide Yesid.
- **El párrafo fijo** de una EPS sin ningún contrato dice «NO EXISTE ACUERDO DE VOLUNTADES» y en la misma frase invoca «PACTA SUNT SERVANDA». No es de esta pieza: es un texto fijo que va al papel y lo decide Yesid (precedente P-53).
- **Dictámenes viejos:** los que salieron con «SIN CONTRATO PACTADO» o RE9602 antes de que coordinación confirmara el contrato no quedan marcados para volver a analizar. `dictamen_stale` no mira el share.
- **La aceptación de una glosa TA de una EPS sin contrato** escribe «…FRENTE A LA TARIFA PACTADA EN SIN CONTRATO PACTADO» (`analizar.py`, ya pasaba). Es un texto que va al papel: lo decide Yesid.
- **P-115 y P-116** siguen abiertas: el otrosí de FIDEICOMISO y el nombre del Dispensario en todo el motor.
- **Pieza 3b:** el valor de la tarifa desde el tarifario confirmado, cuando lleguen las muestras de Excel.

#### LO QUE SIGUE
- Probar en el PC una glosa de ASMET con su contrato confirmado. El panel debe mostrar el contrato y el escrito no debe decir «sin contrato».
- Grabar GL-6763 y correr la verificación con ese caso.

#### CHANGELOG
- `app/services/contratos_share.py`: `contrato_confirmado_para(eps)`. Empareja como la malla y guarda lo leído 30 s, con `olvidar_confirmados()` al confirmar o quitar.
- `app/services/glosa_ia_prompts.py`:
  - `_contrato_confirmado_en_el_share`, como último respaldo de `get_contrato`, con la marca `_texto_no_leido` y `_documentos_confirmados`;
  - la nota del BLOQUE 1;
  - la rama de la calculadora tarifaria;
  - el renglón «Valor facturado» con las cifras de la entidad.
- `app/services/glosa_service.py`:
  - `_hay_contrato_confirmado`, usada en `tiene_contrato` y `_premisa_del_contrato`;
  - el párrafo de tarifa sin la tarifa no leída;
  - `_contradice_la_ficha_contractual` con la marca nueva;
  - `_parrafo_contrato_ajeno` sin afirmar;
  - el dictamen directo apagado;
  - el aviso de aseguradora SOAT;
  - la regla 5 del BLOQUE EXTRA;
  - `_RE_CANTIDAD_DE_UNIDADES`, que se mudó a `parsers_glosa`.
- `app/utils/parsers_glosa.py`: `cobrado_y_pactado_de_la_glosa(texto)`.
- `app/services/analizador_motivo_eps.py`: `cifras_de_la_entidad` como punto 1.
- `app/api/routers/analizar.py`: `/analizar/preview` devuelve `cifras_de_la_entidad` y `contrato.confirmado_por_coordinacion`; el respaldo del valor usa `parse_valor_cop`.
- `static/index.html`: `paRenderPreview` con lo confirmado y las cifras; `pintarCabeceraResultado`.
- `tools/grabar_caso_real.py`: `--salida`, `--juntar` y `_SIN_NOMBRE`. `CLAUDE.md` dice cómo grabar en el PC.
- Pruebas nuevas:
  - `test_contrato_confirmado_en_el_dictamen.py`;
  - `test_lo_cobrado_y_lo_pactado_de_la_glosa.py`;
  - `test_panel_lo_que_el_motor_leyo.py`;
  - `test_la_cabecera_dice_que_es_cada_dato.py`;
  - `test_el_grabador_guarda_fuera_del_repo.py`;
  - una clase nueva en `test_el_grabador_no_guarda_al_paciente.py`.
