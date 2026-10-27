### Pendientes del 27-10: el otrosí del FIDEICOMISO, el nombre del Dispensario y tres textos con error (27-10)

**Lo que pidió Yesid el 27-10.** Respondió las preguntas abiertas y dio una orden:
- P-115: «volver a enviar los codigos del cmd para asi salir de dudas y leer los pdf»;
- P-116: «¿«DISPENSARIO MEDICO BUCARAMANGA» va en todo el motor? determinar»;
- P-117: «ya que tenemos en indenixador trabajando y buscando los soportes se deberia traer ese soporte e incluso la hoja y pagina de donde esta»;
- y sobre tres textos que salían mal: «ayudame a corregir y dejar listo todos estos errores».

**P-115 · El otrosí de la carpeta FIDEICOMISO es de PPL.** Yesid subió el PDF y se leyó. Es el **otrosí n.° 13 al contrato IPS-001B-2022**, entre el Patrimonio Autónomo Fondo de Atención en Salud PPL 2024 (Fiduprevisora) y el HUS. Se firmó el 31-05-2024 y prorroga el contrato 2 meses desde el 01-06-2024. Desde hoy, el motor pone esa carpeta con PPL.

**P-116 · El Dispensario se llama por su nombre, y los otros dispensarios no reciben su contrato.** Yesid dejó que Claude lo determinara. Lo que se determinó (lo propuso Claude):
- **Por dentro el nombre no cambia.** Sigue siendo «DISPENSARIO MEDICO»: así lo guardan la base de datos, la malla de contratos, las cláusulas y el control de glosas repetidas. Cambiarlo ahí habría separado las glosas viejas de las nuevas en el Historial y en los informes.
- **Lo que lee la entidad dice «DISPENSARIO MEDICO BUCARAMANGA».** Va así en:
  - el renglón «EPS / Entidad» del PDF, también en las glosas viejas;
  - «INTERPUESTA POR …», «SUSCRITO CON …» y los marcadores [ENTIDAD] del dictamen;
  - el dato que lee la IA;
  - el Excel radicable, cuando el contrato no tiene razón social cargada.
- **En la pantalla también.** El desplegable de la entidad y el filtro del Historial muestran el nombre completo.
- **Ya no se guarda «DMBUG» como entidad.** Cuando el desplegable quedaba en «OTRA» y el texto nombraba al Dispensario, el motor guardaba e imprimía «DMBUG», y esa glosa no iba a la cola del portal SIMED. Ahora queda con el nombre de adentro y sale impresa con el completo.
- **Los otros dispensarios ya no reciben lo del de Bucaramanga.** Antes de este arreglo se comprobó que a «DISPENSARIO MEDICO NIVEL II BOGOTA» y a «DISPENSARIO MÉDICO BAHÍA MÁLAGA» les tocaba el contrato 440-DIGSA, la sigla DMBUG del Excel y, al de Bogotá, el texto fijo de tarifas del DMBUG. Eso ya no pasa con un dispensario de otra unidad (Nivel II Bogotá, Bahía Málaga, naval, aéreo, CACOM, Hospital Naval). Tampoco pasa con la importación, que lo convertía en el de Bucaramanga.
- **Lo que no se tocó:**
  - el texto fijo de tarifas del Dispensario, que dice «INTERPUESTA POR DMBUG» y «RESPONSABILIDAD DEL DMBUG»: es texto aprobado por Yesid y DMBUG ya nombra a Bucaramanga;
  - qué portal le toca a un dispensario de otra unidad: hoy los manda a SIMED, y no está comprobado si eso está bien.

**Los tres textos con error.**
- **Lo objetado de GL-6763.** La glosa decía «se cobra $50.000 y esta pactado en $80.000», sin ninguna cifra marcada como objetada, y el papel salía con «Valor objetado: $50.000». Lo cobrado nunca es lo objetado (regla del 31-08), y lo pactado tampoco. Ahora esas dos cifras se saltan. Si no queda otra cifra, lo objetado queda sin leer: el papel dice «valor en el expediente» y la glosa no deja aceptar hasta que se escriba el valor. No se inventa una diferencia. La vista previa usa el mismo lector del motor, así que muestra lo mismo que se guarda. En la glosa de FAMISANAR con las cifras en otro orden, ahora sale lo objetado de verdad: $220.100, y no los $500.000 facturados.
- **El párrafo sin contrato.** Decía «NO EXISTE ACUERDO DE VOLUNTADES» y, en el mismo párrafo, invocaba «PACTA SUNT SERVANDA (ART. 1602)», la buena fe contractual (art. 871) y el «ACUERDO MODIFICATORIO». Los dos artículos parten de que hay un contrato. Ahora, sin contrato, dice: «LA ENTIDAD TAMPOCO SEÑALA LA NORMA DE LA QUE SALDRÍA EL TOPE QUE ALEGA. SE SOLICITA QUE LA PRECISE: SIN ACUERDO DE VOLUNTADES, UN TOPE FIJADO POR LA ENTIDAD EN VÍA DE GLOSA NO ES OPONIBLE AL PRESTADOR.» No se agregó ninguna norma. Lo mismo se hizo en el texto fijo de TA sin contrato: cuando dice «NO EXISTE CONTRATO PACTADO», ya no cita los arts. 871 y 1602. Con contrato vencido o vigente todo sigue igual (P-59). Lo de «tarifas propias» y «SOAT supletorio» no se tocó (MG-06). De paso, «POR VALOR OBJETADO DE EL VALOR INDICADO…» pasó a «POR EL VALOR OBJETADO QUE CONSTA EN EL EXPEDIENTE». Los textos los propuso Claude.
- **La aceptación de una TA.** Escribía:
  - «…FRENTE A LA TARIFA PACTADA EN SIN CONTRATO PACTADO»;
  - con las ARL y aseguradoras sin número, «…EN SIN NÚMERO EN LA MALLA — no citar número de contrato»;
  - con el Dispensario, su contrato vencido, que DS-09 prohíbe nombrar.

  Ahora, si no hay un contrato que rija, dice «ESTO CORRESPONDE A UN MAYOR VALOR COBRADO FRENTE A LA TARIFA APLICABLE AL SERVICIO. SE AJUSTAN LOS VALORES DANDO CUMPLIMIENTO A ESA TARIFA.». Si hay contrato, dice «…EN EL CONTRATO S-13-…». El texto lo propuso Claude.

**Comprobado:**
- con pruebas que fallaban antes del arreglo y pasan después;
- con unas 4.700 pruebas del Dispensario y de la malla, y 3.600 de los lectores de valores y de tarifa;
- con la verificación completa.

Un caso real todavía no: GL-6763 sigue sin grabarse en el juego dorado.

#### PENDIENTE
- **P-117 · El soporte con su hoja y su página.** Ya está el mapa de lo que hay:
  - el índice de PDF por factura del bot de lotes;
  - el buscador de página (`app/services/ubicacion_soportes.py`), que abre el PDF y halla la página donde aparece el documento.

  Para construirlo faltaban cuatro respuestas de Yesid (respondidas al final de la sesión, ver abajo):
  1. «Traer ese soporte», ¿es subirlo al SIMED con la respuesta o nombrarlo en el texto con archivo y página? Hoy el robot no puede subir nada: corre con `--sin-soportes` fijo, y si se le quita, sube la carpeta entera de la factura. La EPS ya ratificó 31 veces con «ANEXAN OTROS DOCUMENTOS QUE NO SE ESTAN SOLICITANDO».
  2. «Hoja y página», ¿es la página del PDF o el folio impreso en la hoja?
  3. El texto exacto. Ojo: el robot del SIMED quita los signos, y «HEV_900006037_HUS552002.pdf, PÁGINA 3» llega al portal como «HEV 900006037 HUS552002 pdf PAGINA 3».
  4. Qué dice el texto cuando el indexador no lo encuentra. La propuesta es la frase de MG-02: «EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD …».

  También falta saber si lo que está en Y: es lo mismo que se radicó. El lote del 26-10 tiene su primer vencimiento el 03-11.
- **Confirmar los textos nuevos.** Son los del párrafo sin contrato, la aceptación TA y «POR EL VALOR OBJETADO QUE CONSTA EN EL EXPEDIENTE». Yesid pidió corregirlos, pero la redacción exacta la propuso Claude (P-118).
- **Lo mismo en lo que lee la IA.** La plantilla TA-G01 y las dos cláusulas «anti-rebatimiento» de tarifa le siguen dando a la IA el art. 1602 aunque no haya contrato. Quitarlo es de Jurídica (P-47).
- **Una glosa ya leída con $50.000 de objetado** que se vuelva a analizar queda ahora con el objetado sin leer, porque se lee de nuevo del texto. No se cambió que /analizar sobrescriba lo guardado: en GL-6763 eso conservaría justo la cifra equivocada.
- **El portal de un dispensario de otra unidad.** Hoy sigue yendo a SIMED. No está comprobado si es el portal de ellos.
- **Grabar GL-6763** con `tools\grabar_caso_real.py "<ruta>\GL-6763.pdf" --salida "<ruta>\caso_GL-6763.json"` y subir el JSON.

**P-117, respondida el 27-10.** Yesid escogió:
- nombrar el soporte en el texto, con el archivo y la página del PDF;
- la frase «… OBRA EN EL ARCHIVO <archivo>, PÁGINA <n>, DE LOS SOPORTES RADICADOS CON LA FACTURA»;
- si no se encuentra, la frase de MG-02, y la glosa queda marcada para revisar.

Quedó en P-117 de `docs/DECISIONES_DEL_AUDITOR.md`.

#### LO QUE SIGUE
- Con esas respuestas, construir el buscador del soporte (archivo y página) para las plantillas del Dispensario, empezando por SOPORTE, MATERIALES y LISTA_PRECIOS, y probarlo con una factura real del lote del 26-10 antes del 03-11.
- Volver a analizar una glosa del Dispensario y una de ASMET (GL-6763) en el PC. En el papel deben salir «DISPENSARIO MEDICO BUCARAMANGA» y lo objetado sin leer. Después se graban en el juego dorado.

#### CHANGELOG
- `app/services/pagador_normalizer.py`:
  - nuevas `nombre_visible`, `mismos_nombres`, `es_el_dmbug` y `nombra_otra_unidad`;
  - la tabla del nombre visible es la misma que `etiquetaEntidad` en `static/index.html`, y una prueba las amarra.
- Nombre visible aplicado en:
  - `dictamen_pdf.entidad_para_el_papel`;
  - `glosa_service`: `_parrafo_contrato_ajeno`, `_parrafo_cobertura_soat`, `_rellenar_placeholders`, `generar_texto_tarifa_match` y el reemplazo de «OTRA / SIN DEFINIR»;
  - `glosa_ia_prompts.build_user_prompt` (BLOQUE 1);
  - `excel_radicable.nombre_entidad`.
- `glosa_ia_prompts._TOKENS_PAGADOR_EN_TEXTO`: los valores «DMBUG» pasan a la clave «DISPENSARIO MEDICO».
- `nombra_otra_unidad`, para que otra unidad no reciba lo del DMBUG, en:
  - `malla_contractual.contratos_de`;
  - `glosa_service._es_dispensario_medico`;
  - `excel_radicable._entidad_corta`;
  - `routers/glosas._normalizar_eps`.
- `app/services/contratos_share.py`: «FIDEICOMISO» → PPL.
- `app/utils/parsers_glosa.py`: nueva `sin_lo_cobrado_ni_lo_pactado`, sobre la nueva `_tramos_por_etiqueta`. La usa `GlosaService._extraer_valor`. `/analizar/preview` usa `objetado_del_texto` en lugar de su copia del lector.
- `glosa_service._parrafo_tarifario_determinista`: la marca `sin_acuerdo` cambia la frase del tope y el desglose. `generar_texto_injustificada` ya no lleva la frase de los arts. 871 y 1602 cuando la premisa niega el contrato, y cambió su frase «POR VALOR OBJETADO».
- `routers/analizar.py`: nuevas `_contrato_que_se_cita` y `_MOTIVO_ACEPTACION_TA_SIN_CONTRATO`; la plantilla TA dice «EN EL {contrato}».
- Pruebas nuevas:
  - `test_el_dispensario_se_llama_por_su_nombre.py` (77);
  - `test_lo_cobrado_y_lo_pactado_no_son_lo_objetado.py`;
  - `test_sin_contrato_no_se_invoca_el_contrato.py`;
  - `test_la_aceptacion_ta_no_cita_un_contrato_que_no_rige.py`.
- Pruebas ajustadas a propósito, cada una con su porqué en el código: las de «DMBUG» (dos archivos), `test_sello_no_convive_con_bloqueo`, `test_lo_que_destaparon_las_pruebas_de_estres` y `test_contratos_y_tarifas_una_pantalla`.
