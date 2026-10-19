### «Analizar glosa» en una sola caja, y los modelos de Groq al día (19-10)

**Lo que pidió Yesid** (19-10, con la pantalla de inicio de Claude como
modelo): «que ese apartado me salga así tal cual osea quitar todo ese ruido
visual y se vuelva mas intuitivo asi que tenga las mismas funciones opsea que
coloquen la glosa, como ya se a radicado y el ya recorre todas las carpetas de
radicacion entonces si se requiere subir un soporte se sube mirar grop sus
modelos y siempre tener el mejor modelo de IA».

**Cómo quedó la pantalla** (registro MP-01; lo armó Claude y está marcado así):

- **Arriba:**
  - el saludo («Buenas tardes, Yesid»), con el ícono de la fecha especial
    cuando la hay (los temas que pidió el 17-06 siguen);
  - una sola línea con lo que vence, de la misma fuente que la pantalla
    Vencimientos.
- **Una caja**, como la de Claude:
  - se pega la glosa: el texto, la fila de Excel o el correo;
  - abajo a la izquierda, el «+» (subir PDF, foto de la glosa, pegar el correo,
    buscar un CUPS, «que el motor me pregunte dato por dato», «ver todos los
    campos» y «empezar de nuevo»), la entidad y el micrófono;
  - a la derecha, «Automático» y la flecha naranja de analizar (también
    Ctrl+Enter).
- **Debajo, en pastillas,** lo que el motor sabe y se cambia con un clic:
  - la factura (si el texto trae una, la ofrece: «¿Es la factura HUS…?»);
  - cuántos soportes tiene en el servidor de radicación y de qué tipo;
  - las fechas (en ámbar si faltan);
  - la etapa, el valor aceptado («$ 0 · se defiende todo») y el tono;
  - los PDF subidos, cada uno con su ×.
  - Más abajo, lo que el motor leyó en la glosa: código, valor, CUPS, contrato
    y tarifa.
- **Al tocar la flecha,** el motor pregunta uno por uno solo lo que falta: la
  entidad, la factura y las fechas. Así se sigue cumpliendo la guía del 10-09:
  un dato a la vez, nada se supone a escondidas, nada se analiza antes de
  tiempo. Si algo no cuadra (fechas al revés, un concepto de tres palabras), lo
  dice antes de analizar.
- **El resultado** sale debajo y la pantalla baja hasta él, como en una
  conversación. Sigue igual que antes: las tres capas, una sola espera y la
  tarjeta de error.
- **Se fue de esta pantalla** el tablero de la derecha (cifras del mes,
  entidades, causales y «Copilot»), que ya está en Tablero, Mi día y
  Vencimientos. Los botones Preparar el día, Borradores del piloto, En espera
  de EPS e Importar Excel quedaron debajo de la caja.
- **Se mantiene:** arranca en claro (06-10). El formulario completo sigue a un
  clic, con todos sus campos.
- **«Lectura PDF avanzada»** es de pago: ahora solo la ve el administrador
  (G-24).

**Lo que se arregló de paso (estaba roto):**

- La tarjeta «Próximas a vencer» decía siempre «no se pudo consultar», aunque
  el servidor contestara bien. La línea nueva lee la fuente de Vencimientos.
- En el modo Guiado, el botón de analizar se veía y funcionaba desde el primer
  paso.
- Ctrl+Enter no hacía nada.
- Los conceptos de la factura («Analizar todos») quedaban escondidos detrás de
  la guía.
- «Nueva glosa» dejaba adjuntos los PDF de la glosa anterior, que son de otra
  factura y de otro paciente.
- La lista fija de «Soportes recomendados» tenía cruzadas las familias CL y CO.
  Se quitó: lo que exige cada causal lo dice el motor después de analizar.
- Textos: «Dictá la glosa», «Ya escribiste», «Plantilla deterministica
  (0 tokens)».

**Los modelos de Groq (MP-02):**

- Groq retiró tres de los cuatro modelos de la cadena del motor: qwen3-32b el
  17-07, y llama-3.3-70b y llama-3.1-8b el 16-08. También retiró el de la
  pre-auditoría. El motor seguía con un solo modelo vivo.
- Ahora la cadena es:
  - gpt-oss-120b, el mejor de Groq en producción;
  - de respaldo, gpt-oss-20b, el reemplazo que indica Groq.
- La lista de retirados vive en el código: un retirado escrito en el `.env` del
  PC no entra.
- Cada 6 horas, sin frenar el motor, se le pregunta a Groq qué modelos tiene
  activos.
- La pre-auditoría usa gpt-oss-20b y le pide razonar poco, para caber en sus
  10 segundos.
- Si los modelos de Groq fallan, el aviso dice la primera causa (por ejemplo,
  el límite de uso), no la del último modelo.
- En la caja, «Automático»:
  - el gestor ve un punto verde, ámbar o rojo, y si la IA está lista, sin nombre
    de proveedor (06-10);
  - el administrador ve qué modelo escribe, el respaldo, lo descartado y el
    estado de los de pago.

#### PENDIENTE

- **Preguntas para Yesid** (registro, sección 7):
  - **P-74:** ¿la guía debe preguntar siempre la etapa y el valor aceptado? Hoy
    se ven en pastillas y no se preguntan.
  - **P-75:** un PDF que sube el gestor, ¿se suma a los del servidor o los
    reemplaza? Hoy los reemplaza en lo que lee la IA. La pantalla lo avisa.
    Claude recomienda sumar.
  - **P-76:** el motor manda solo a Claude, que es de pago, los casos
    complejos. Hoy no gasta porque la red bloquea Anthropic. ¿Se apaga hasta
    que él diga?
  - **P-77:** ¿escoger modelo o «pensar a fondo»? Hoy solo hay «Automático».
- **Sin comprobar contra Groq de verdad** (aquí no hay clave):
  - la consulta en vivo de la lista de modelos;
  - que gpt-oss-20b conteste la pre-auditoría en sus 10 segundos.
  - Va el comando para el PC en «LO QUE SIGUE».
- **Solo dos modelos gratis de Groq siguen vivos.** Si los dos dan límite de
  uso a la vez, no hay un tercero gratis.

#### LO QUE SIGUE

- Después de fusionar y del autodespliegue, abrir «Analizar glosa» en el PC:
  - pegar una glosa real;
  - mirar las pastillas (sobre todo cuántos soportes trae del servidor);
  - tocar la flecha y contestar lo que pregunte.
- El comando para comprobar Groq en el PC va en el mensaje del chat.

#### CHANGELOG

- `static/index.html`:
  - panel `#p-analizar` nuevo:
    - la caja `#pa-caja` con `#f-glosa` y `#btn-analizar` (→ `paEnviar()`);
    - los menús `#pa-menu-mas` y `#pa-menu-modelo`;
    - `#pa-pastillas`, `#pa-preview-vivo` y `#f-factura-conceptos` debajo de la
      caja;
    - `#pa-guia` y `#pa-form-clasico`;
  - CSS «ANALIZAR AL ESTILO CLAUDE»;
  - guía:
    - `paQueFalta` (puro), `PA_SALTADOS`;
    - modos `faltan`, `editar` y `lineal`;
    - `paPasoTono`, `paGuiaReflejar`;
  - caja:
    - `paEnviar`, `paEditar`, `paMenu`;
    - `paFacturaDelTexto`, `paSoportesDelServidor`;
    - `paPastillasHTML` (puro), `paPintarPastillas`, `paQuitarPdf`;
    - `paVencimientosHTML` (puro), `paVencimientos`;
    - `paModeloHTML` (puro), `paModeloEstado`;
    - `paPrepararInicio`, `paVigilarResultado`;
  - se quitaron:
    - `poblarLandingKPIs` y `poblarLandingInsights`;
    - `cargarCopilotBanner`;
    - `paCargarEmptyStateRico` y lo suyo;
    - `PA_SOPORTES_POR_TIPO` y `paSugerirSoportes`;
  - `nuevaGlosa` y `paLimpiarFormulario` limpian los PDF;
  - el botón «cargando» solo cuando arranca el análisis;
  - el aviso del borrador va encima de la caja;
  - el tema festivo va en el saludo;
  - el recorrido de bienvenida habla de la caja.
- `app/services/modelos_groq.py` (nuevo): catálogo de Groq.
  - `PREFERENCIA` y `RETIRADOS` con sus fechas;
  - `cadena()` y la comprobación en vivo en un hilo.
- `app/services/estado_ia_modelos.py` (nuevo) y `GET /sistema/ia-modelos`:
  - al gestor, sin `detalle`;
  - al SUPER_ADMIN, la cadena.
- `app/core/config.py` y `.env.example`:
  - respaldo `openai/gpt-oss-20b`;
  - pre-auditoría `openai/gpt-oss-20b`.
- `app/services/preauditoria_cruce_clinico.py`: `reasoning_effort` low,
  `include_reasoning` false y `max_tokens` 2.500.
- `app/services/glosa_service.py`:
  - `_modelos_groq` pasa por el catálogo;
  - el aviso dice la primera causa.
- `ia_status.py` y `diagnostico.py`: la cadena completa.
- `main.py`: la consulta en vivo al arrancar.
- `actividad.py`: `/sistema/ia-modelos` no frena el autodespliegue.
- Los `getattr(…, "llama-3.3-70b-versatile")` pasaron a `""`.
- Pruebas:
  - nuevas:
    - `tests/test_frontend/test_analizar_como_claude.py`;
    - `tests/test_services/test_modelos_groq_catalogo.py`;
    - `tests/test_services/test_preauditoria_con_gpt_oss.py`;
    - `tests/test_api/test_sistema_ia_modelos.py`;
  - reescrita: `test_el_cero_de_vencimientos_no_puede_mentir.py`, que ahora
    corre la función con node;
  - ajustadas, con su comentario:
    - las que esperaban modelos retirados;
    - el ancla CSS de la guía.
