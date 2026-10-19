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

**7. Preguntas a los PDF (MP-09, P-80).** En curso aparte. Ver el
`#### PENDIENTE`.

**Comprobado en el navegador** con el motor de prueba:

- una glosa que dice «se mantiene la glosa»:
  - la guía preguntó la etapa con «Ratificación · lo dice la glosa» marcada,
    y después el valor;
  - el envío llevó la etapa RATIFICACION y `modo_ia=profundo`;
  - el botón volvió solo a «Automático»;
- con la glosa #1 abierta, la guía preguntó el valor y salió
  `/glosas/1/reanalizar` con `valor_aceptado: "85000"`.

#### PENDIENTE

- **P-80 (preguntas a los PDF):** se está construyendo en una rama aparte.
  Lo que quede se anota aquí antes del PR.
- **Revisión en contra, control local VERDE y PR** de todo esto.
- **Propuestas de Claude que Yesid puede cambiar:**
  - MP-06: quién escoge el modelo, y que «Pensar a fondo» valga para un solo
    análisis;
  - MP-04: el reparto del 40 % del cupo;
  - MP-08: lo que se niega (varios conceptos, nota crédito, veredicto de la
    EPS).
- **Lo que no se tocó, venía de antes:**
  - re-analizar no lee los PDF ni los soportes del servidor: rehace con el
    texto guardado;
  - los frenos que dicen «el documento está en el expediente» leen todo el
    texto de los soportes, no solo lo que le cupo a la IA.

#### LO QUE SIGUE

- **Juntar P-80.** Después: revisión en contra, control local, bitácora al
  día y PR.
- **En el PC, después del autodespliegue:**
  - analizar una glosa que diga «ratifica»;
  - abrir una de Mis glosas, poner el valor aceptado y re-analizar;
  - subir un PDF con una factura que tenga soportes en el servidor.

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
- `app/services/glosa_ia_prompts.py`: `recortar_soportes_con_reparto`.
- `app/services/preferencia_ia.py` (nuevo): `ContextVar` de lo escogido.
- `app/services/glosa_service.py`:
  - `_modelos_groq` pone primero el modelo escogido;
  - `_llamar_groq_con_retry` manda `extra_body` con «pensar a fondo» y sigue
    sin él si la API lo rechaza;
  - la clave de la caché lo distingue.
- `app/services/estado_ia_modelos.py`: el texto de Claude para el
  administrador (MP-05).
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
    nueva de `reanalizarConIA`.
