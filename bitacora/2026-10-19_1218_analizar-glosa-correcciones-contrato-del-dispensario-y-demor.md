### «Analizar glosa»: el contrato del Dispensario en una glosa de COOSALUD, la demora de dos minutos y lo que encontró la revisión en contra (19-10)

El #975 (la pantalla nueva) se fusionó antes de que terminara la revisión en
contra y sin el control local. Esto lo corrige, con lo que Yesid vio en el PC
apenas salió.

**1. «mire este erro garrafal, dice contracto de dispensario y no el de coosalud»** (Yesid, 19-10)

- **Lo que pasó** (reproducido idéntico en el motor de prueba): Yesid pegó una
  glosa de COOSALUD encima de una del Dispensario.
  - La entidad siguió siendo el Dispensario: el motor la tomó como si él la
    hubiera escogido a mano y no la cambió.
  - El recuadro «Contrato y tarifa» se calculó con esa entidad (440-DIGSA/DMBUG-2025).
  - Después la entidad pasó a COOSALUD, pero el recuadro no se volvió a calcular.
- **El escrito sí salió con el contrato de COOSALUD** (68001C00060340-24 /
  68001S00060339-24, SOAT −15 %), porque se mandó con la entidad corregida. El
  riesgo era mandarlo sin notar la entidad.
- **Arreglo:**
  - Cuando se pega otra glosa encima (o se borra todo), se quita lo que era de
    la anterior y se avisa en pantalla: la entidad, la factura, el radicado, las
    fechas, la etapa, el valor aceptado, los PDF, el concepto marcado y la
    glosa abierta.
  - Si el texto nombra una entidad distinta de la elegida, sale una pastilla en
    ámbar: «La glosa dice COOSALUD y la entidad elegida es DISPENSARIO MEDICO ·
    clic para usar COOSALUD». La flecha pregunta la entidad antes de analizar.
  - El recuadro del contrato se vuelve a pedir cada vez que cambia la entidad.

**2. «mas de 2 minutos para procesar una glosa»** (Yesid, 19-10; CL0101 de COOSALUD por $10.586.060)

- **Por qué** (leído en el código; falta el registro del PC para medirlo):
  - Desde $10 millones el motor manda la glosa a Claude (R-CEREBRO #5), y la
    red del hospital corta Anthropic.
  - Cada llamada hacía tres intentos (conexión de hasta 15 s y esperas de 2,
    4 y 6 s) antes de pasar a Groq. Eso se repetía en el dictamen, en el
    segundo intento y en la autocrítica. Por eso salió «[degradado]».
- **Arreglo:** si los tres intentos fallan por la red, el dictamen no vuelve a
  probar Anthropic durante 10 minutos y pasa de una a Groq. El auditor forense
  ya hacía lo mismo. No cambia nada de plata: si la red se abre, P-76 sigue
  pendiente.

**3. Lo que encontró la revisión en contra, y quedó arreglado:**

- **Plata:**
  - «Nueva glosa» y «Empezar de nuevo» no borraban el «Aceptar 100 %» del
    concepto anterior, y la pastilla decía «se defiende todo». Ahora se borra,
    y si hay un concepto marcado la pastilla dice «Acepta: todo el concepto».
  - «1.200.000» escrito en la pastilla del valor quedaba en $1. Ahora se lee
    en pesos colombianos; si una cifra no se deja leer sin dudas, se avisa y no
    se escribe.
- **Glosa abierta desde Mis glosas:**
  - La flecha preguntaba fechas que el re-análisis no usa. Ahora no pregunta, y
    la pantalla dice que se rehace con lo guardado.
  - El re-análisis manda el tono que se ve; antes siempre «conciliador».
  - Ya no pide confirmar dos veces.
- **La flecha:**
  - Ctrl+Enter ya no lanza un segundo análisis encima del que corre ni dentro
    de «Analizar todos».
  - Después de un análisis fallido ya no queda muerta un minuto.
- **La guía completa (dato por dato):**
  - No cambia la entidad por «OTRA / SIN DEFINIR».
  - Se puede cancelar (botón y Escape).
  - El paso del texto trae lo que ya está en la caja.
  - El resumen muestra lo que de verdad se manda.
- **Las pastillas se repintan** al pegar el correo, al «Aplicar» la fila de
  Excel, con la foto y la voz, al abrir una glosa de Mis glosas, al cargar un
  concepto y al cambiar la etapa o el tono.
- **Otros:**
  - Los avisos de los PDF (más de 10, más de 15 MB uno, más de 80 MB entre
    todos) salen al subirlos.
  - La tarjeta «Asistente IA» de la glosa anterior se esconde.
  - Lo que el motor leyó no se esconde cuando la flecha solo hace una pregunta.
  - Las pastillas «volver a intentar» y «súbalos con +» funcionan.
- **Del servidor, venía de antes:** `/glosas/duplicados` y `/glosas/mi-estilo`
  contestaban 422. La ruta `/glosas/{id}` se las comía, y por eso el aviso
  «esta factura ya fue cargada» nunca salía.
- **Segunda vuelta de la revisión** (pantalla, Groq y datos):
  - **Una sola tecla al comienzo del texto borraba la factura, las fechas y el
    valor.** El primer arreglo de «otra glosa» tenía ese error. Ahora solo
    cuenta como otra glosa lo que se PEGA (o arrastra) encima, o borrar todo.
  - Abrir una glosa de Mis glosas suelta lo de la anterior, sobre todo los PDF
    de otro paciente.
  - Un concepto escogido de la lista se analiza como concepto, con su
    «Aceptar». Antes, con una glosa abierta, la flecha la re-analizaba como
    defensa aunque la pastilla dijera «Acepta: todo el concepto». Y con la
    glosa abierta, la pastilla ya no dice «Acepta» (el re-análisis siempre
    defiende).
  - Mientras se rehace el dictamen de una glosa de Mis glosas, la flecha y
    Ctrl+Enter no lanzan otro análisis de la misma factura (salían dos
    dictámenes contradictorios a la vez).
  - El servidor de radicación no se consulta mientras se escribe el número de
    factura: cada consulta queda en el registro de acceso a datos del
    paciente. Abrir una glosa ya no lo consulta dos veces, y «el índice se está
    armando» se vuelve a preguntar al minuto.
  - El valor con centavos no se redondea al reabrir su pastilla.
  - «Empezar de nuevo» también borra el resultado.
  - **Teclado:** los menús se cierran al salir con Tab, Escape devuelve el foco
    al botón que los abrió, y la guía no deja el foco perdido.
  - **Oscuro:** la caja de conceptos de la factura se lee (era letra clara
    sobre fondo blanco).
  - **Lo que dice la pantalla, ahora cierto:**
    - el aviso de los PDF subidos explica qué deja de leer la IA y qué no;
    - la pastilla «Sin factura» dice que el servidor igual busca la factura en
      el texto.
  - **Groq:**
    - «La redacción automática tiene problemas» si Groq rechaza la clave o no
      hay conexión; antes decía «lista»;
    - al administrador se le dice que Claude escribe primero los casos
      complejos (P-76);
    - el mapa forense y el ping usan el modelo de la cadena;
    - la hora de la comprobación sale en la de Colombia.
- **Tercera vuelta** (lo que confirmó el verificador de la pantalla en el
  navegador):
  - **Después de «Nueva glosa», las pastillas podían no volver.** Si la glosa
    siguiente daba las mismas pastillas que la anterior (lo de todos los días:
    sin factura, sin fechas), la caja se quedaba sin ellas. Ese error lo había
    metido este mismo cambio.
  - **Con una glosa de Mis glosas abierta, lo pegado se botaba.** Al abrirla,
    la caja queda vacía para escoger un concepto. Si se pegaba ahí un texto, la
    flecha rehacía la glosa abierta con lo guardado. Ahora:
    - si lo pegado nombra otra factura u otra entidad, es otra glosa: se
      quitan los datos de la anterior, como al pegar encima;
    - si no, es un concepto de esa misma factura: se analiza con su factura y
      sus fechas, y un aviso lo dice.
  - **«Pegar el correo»** tampoco hereda las fechas, el valor ni los PDF de la
    glosa anterior.
  - **Con la glosa abierta,** la pastilla de la etapa muestra la guardada, que
    es la que usa el servidor. Antes mostraba «Segunda respuesta». Las
    pastillas «clic para usar…» ya no salen, porque el re-análisis no las usa.
  - **El «caso de ejemplo» de la voz** se ve en la caja.
  - Comprobado en el navegador con el motor de prueba:
    - con la glosa #1 abierta, pegar un concepto de la misma factura manda
      `/analizar/async` con HUS0000541440 y sus fechas;
    - pegar una glosa de NUEVA EPS con otra factura no manda nada y la guía
      pregunta la factura;
    - dos glosas seguidas sin factura dejan 5 pastillas cada una.
- **Cuarta vuelta** (lo último que dejaron los verificadores):
  - **Pegar un código encima de otro** (seleccionar «TA0202» y pegar
    «TA0203») contaba como otra glosa y borraba todo. Ahora, si lo pegado
    deja casi todo el texto igual, no es otra glosa. Pero si nombra otra
    factura que la del campo, sí lo es, aunque se parezca (la misma plantilla
    de la EPS con otro número): si no, la glosa nueva se iba con los soportes
    de la otra factura.
  - El valor con centavos se ve como se manda («$ 85.000,50», no
    «$ 85.001»).
  - El menú «Automático» se cierra al salir con Tab.
  - En modo oscuro, el título y la entidad de la caja de conceptos se leen.
  - Los avisos dicen lo que hace el servidor: lo subido reemplaza el texto
    del servidor solo si trae más de 1.000 letras, y sin factura el servidor
    igual la busca en el texto.
  - **El gestor ya no ve el proveedor ni el modelo de IA por Ctrl+K**
    («Estado de IAs»). Es la regla del 06-10. `/ia-status/proveedores` y
    `/ia-status/health-check` quedaron solo para el administrador.
- **El control local estaba en ROJO** después del #975. Dos pruebas de
  vencimientos leían la tarjeta que se quitó. Ahora miran la línea nueva, que
  pinta en rojo lo crítico con los umbrales de la pantalla Vencimientos.

#### PENDIENTE

- **Revisión en contra:** cuando se cerró este cambio no habían terminado los
  verificadores de Groq y de datos. Lo que encuentren va en un cambio aparte.
- **¿El re-análisis respeta el «Aceptar» del concepto?** Hoy `/reanalizar`
  siempre defiende. Que reciba el modo y el valor aceptado es una decisión de
  plata (la toma Yesid): P-79.
- **La demora:** se arregló por lo que dice el código. Para medirla hace falta
  el registro del motor de esa glosa (el comando va en el chat).
- **Fechas en el PC:** en la glosa de COOSALUD las dos fechas quedaron en
  19/10/2026 («DENTRO DE TÉRMINOS (0 DÍAS HÁBILES)»). Con fechas que no son las
  reales, la extemporaneidad no se revisa de verdad.
- **«4136 glosas vencen en 2 días o menos»:** es el mismo número del menú
  Vencimientos (misma fuente). Parece demasiado: hay que mirar en esa pantalla
  qué glosas son. No se tocó.
- **Preguntas que siguen abiertas:** P-74 a P-79.
- **De la revisión, sin hacer:**
  - **`reasoning_effort` nunca le llega a Groq** con la versión instalada (groq
    0.13.1): el motor lo apaga en la primera llamada. Mandarlo por `extra_body`
    cambia cómo razona la IA en la autocrítica; hay que probarlo con Groq de
    verdad antes.
  - **Sin clave de Groq,** el estado dice «no está configurada» aunque escriba
    otro proveedor.

#### LO QUE SIGUE

- Después del autodespliegue, pegar en el PC una glosa de una entidad encima de
  otra:
  - debe salir el aviso «Glosa nueva»;
  - la entidad tiene que ser la del texto;
  - el contrato tiene que ser el de esa entidad.
- Analizar otra vez una glosa de más de $10 millones y mirar cuánto tarda.

#### CHANGELOG

- `static/index.html`:
  - funciones nuevas: `paOlvidarLaGlosaAnterior` (una sola limpieza para
    «Nueva glosa», «Empezar de nuevo» y otra glosa pegada),
    `paCambioDeTexto` y `paEsOtraGlosa` (pura), `paEntidadDelTexto` (pura),
    `paEntidadQueChoca`, `paUsarEntidad`, `paLeerPesos` (pura),
    `paDatosDeLosCampos`, `paReintentarSoportes`, `paIrAConceptos`;
  - la clave de `paPreviewLive` lleva la entidad;
  - `paQueFalta` pregunta la entidad que choca;
  - con la glosa abierta, `paEnviar` va directo al re-análisis y las pastillas
    quedan fijas;
  - `reanalizarConIA(glosaId, yaConfirmado)` lee el tono de `#tono-v` y
    apaga la flecha mientras corre;
  - `paCambioDeTexto`: con la glosa abierta y la caja vacía, lo pegado suelta
    la glosa (y si nombra otra factura u otra entidad, olvida la anterior);
  - `paPintarPastillas` olvida `data-html` al vaciar la región, y con la glosa
    abierta muestra `window._glosa_abierta_etapa` (la que guarda
    `responderGlosa`);
  - `paPastillasHTML`: con la glosa abierta no ofrece «Acepta», ni el choque
    de entidad, ni la factura sugerida;
  - `paEsOtraGlosa` mide también el final común; `paCambioDeTexto` toma como
    otra glosa lo pegado que nombra otra factura;
  - `_paPesos` (centavos), un solo `focusin` para cerrar los menús, la regla
    oscura de `#f-factura-conceptos`, y `soloAdmin` en Ctrl+K;
  - `paPegarCorreoEPS` y `cargarCasoEjemplo` llaman a
    `paOlvidarLaGlosaAnterior` (y el ejemplo repinta la caja);
  - el botón «cargando» y lo leído dependen de que el análisis arranque;
  - `validarPDFs` avisa con un toast.
- `app/services/glosa_service.py`: `_anthropic_sin_red`, con
  `_anthropic_sigue_sin_red`, `_anotar_anthropic_sin_red` y
  `_olvidar_anthropic_sin_red`, y `_llamar_anthropic` las usa.
- `app/api/routers/glosas.py`: `GET /{glosa_id:int}`.
- `app/api/routers/ia_status.py`: las dos rutas con `get_admin`.
- `tests/conftest.py`: cada prueba empieza sin la marca de Anthropic caído.
- Pruebas:
  - nuevas: `tests/test_services/test_anthropic_sin_red_no_se_insiste.py`,
    `tests/test_api/test_glosas_rutas_con_nombre_no_son_un_id.py` y
    `tests/test_api/test_ia_status_solo_del_administrador.py`;
  - casos nuevos en `tests/test_frontend/test_analizar_como_claude.py` (la
    plata, la glosa abierta, otra glosa encima, el choque de entidad, las
    pastillas que vuelven y lo pegado con una glosa abierta, corridos en Node
    con una página de mentira);
  - ajustadas, con su porqué: `test_vencimiento_dinamico.py`,
    `test_todo_se_lee_y_se_entra_sin_estorbos.py` y
    `test_el_motor_mira_el_servidor_de_soportes.py` (fijaba la frase «no
    puede mirar el servidor», que no era cierta).
