### MUTUAL SER: el robot de Zona Ser hace la respuesta inicial, y se lanza desde la página (05-11)

Yesid, 05-11-2026, después de contestar en DGH las tres facturas de la mañana:
«listo ya respondi y toca responder a la pagina de ellos de forma masiva como se a
venido haciendo por comando pero hacerlo desde la pagina el motor de glosas».

**Lo que se encontró.**
- **Lanzarlo desde la página ya existía.** La pantalla de Bots tiene la ficha
  «Responder glosas MUTUAL SER» (Más herramientas → Automatización → Bots del
  hospital). El trabajo entra a la cola y el agente del PC (`AGENTE_BOTS.cmd`) lo
  corre con los datos del formulario.
- **El robot solo sabía la subsanación** («SUBSANAR GLOSA», «ENVIAR
  SUBSANACIÓN»). Las fotos de Yesid de hoy son de la **respuesta inicial**, que es
  otra pantalla:
  - los botones «RESPONDER GLOSA», «ENVIAR RESPUESTA DE GLOSA» y «CÓDIGO
    RESPUESTA DE GLOSA GENERAL»;
  - una tabla de 16 columnas.

  Con ella el robot se quedaba esperando un botón que no aparece.
- **Ponía el mismo texto en todas las glosas de la factura,** y las tres de hoy
  traen dos códigos (TA2901 y TA0201), cada uno con su texto.
- **Su lector de Excel, con el MASIVO de DGH, habría saltado todas las filas sin
  avisar.** El MASIVO trae una columna «Observaciones» vacía antes de la
  «OBSERVACION» con la respuesta, y el lector tomaba la primera.

**Lo que se hizo** (en `tools/responder_glosas_mutual_ser.py`):
- **Las dos pantallas.**
  - El robot ve en cuál está cada factura por el botón habilitado. Si no hay
    ninguno, la factura ya se contestó y no la toca.
  - En la respuesta inicial busca las columnas por su encabezado, y aguanta que
    la sub-fila de la glosa venga corrida una celda.
  - La subsanación sigue con sus índices calibrados, sin cambios.
- **Un texto por código de glosa.**
  - A cada glosa le pone el texto de su código.
  - Si falta el de un código, se detiene: no pone el de otro.
  - Solo con valor aceptado 0, porque el portal junta los conceptos de DGH por
    tecnología y no hay cómo repartir un valor aceptado.
- **Recibe el MASIVO de DGH,** con su propio mapeo de columnas.
- **El código RE9901** se elige con el botón «CÓDIGO RESPUESTA DE GLOSA GENERAL».
- **La ficha de la pantalla de Bots** dice ahora que hace las dos etapas, acepta
  el MASIVO y pide el piloto de 1 factura y 1 ítem sin enviar.
- `docs/CONTEXTO_MUTUAL_SER.md` (§6b) explica la pantalla nueva y cómo correrlo
  desde la página.

**Cómo se probó.** El robot corrió de punta a punta en un navegador de verdad,
contra una copia falsa de la pantalla de respuesta inicial: dos ítems, uno con dos
glosas, y las sub-filas corridas una celda.
- A cada glosa le puso el texto de su código, valor 0 y el soporte.
- Eligió RE9901 por el botón y envió.
- Con un código sin texto, se detuvo sin llenarla.

**Lo que no se ha probado (mandamiento 12): el portal de verdad.** La copia sale
de las fotos de Yesid, no del volcado del DOM. El primer piloto puede fallar en un
selector; si falla, el robot deja la tabla y el modal volcados (`dbg_*.html`) para
calibrar.

#### PENDIENTE

- **Piloto en el PC,** después de fusionar (sesión normal):
  1. `tools\autodeploy_motor_local.cmd YA` y abrir `tools\AGENTE_BOTS.cmd`.
  2. Chrome con `--remote-debugging-port=9222`, y entrar a Zona Ser a mano por el
     reCAPTCHA.
  3. En la ficha:
     - la factura HUS0000569939;
     - «máximo de ítems» 1;
     - sin «ENVIAR»;
     - el MASIVO de DGH;
     - la carpeta con el PDF del Trámite de Objeción.
  4. Mirarla en el portal; si está bien, la factura entera con «ENVIAR».
- **Las dos que vencían hoy (554729 y 555612):** se le recomendó a Yesid
  hacerlas a mano con los textos del libro de la mañana, porque el robot no
  alcanzaba a estar fusionado y piloteado a tiempo.

#### LO QUE SIGUE

- Con el piloto real, ajustar lo que el portal tenga distinto de la copia.

#### CHANGELOG

- `tools/responder_glosas_mutual_ser.py`:
  - `Etapa`, `ETAPA_RESPUESTA` y `ETAPA_SUBSANACION`;
  - `mapa_columnas`, `desfase_de_la_fila`, `codigo_de_la_glosa` y
    `etapa_de_la_pantalla`;
  - `responder_items` (`subsanar_items` queda como antes, encima de ella);
  - `plan_de_respuesta` y `_elegir_por_boton`;
  - `COLUMNAS_MASIVO`;
  - `finalizar_factura` y `_seleccionar_codigo`, con la etapa.
- `app/services/bots_hus.py`: la ficha `mutual-responder`.
- `docs/CONTEXTO_MUTUAL_SER.md`: §6b.
- `tests/test_tools/test_responder_glosas_mutual_ser.py` (nuevo, 9 pruebas; las
  2 del navegador se saltan si el equipo no tiene Chromium para Playwright).
