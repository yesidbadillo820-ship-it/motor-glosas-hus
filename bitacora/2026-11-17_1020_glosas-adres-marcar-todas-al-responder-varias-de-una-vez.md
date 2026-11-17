### Glosas ADRES: «Marcar todas» al responder varias glosas de una vez (17-11)

**Qué pidió Yesid:** mandó un pantallazo de la ventana «Responder 128 glosas de
una vez», de la causal 4010, con todas las glosas en «ya: SE OBJETA». Dijo: «aca
por ejemplo no tenemos una opcion para marcar todo rapido y como en la foto sale
todo desordenado y la idea es que se pueda colocar masiva tambien».

**Por qué salía desordenada:** la página tiene una regla general que pone todas
las casillas al ancho completo (`input{width:100%}`). Dentro de cada renglón, la
casilla se estiraba y empujaba el texto, y cada renglón quedaba corrido a un
lado distinto, según lo largo del nombre.
- Medido en el navegador con la página real: el texto empezaba en 370, 423, 373,
  372 y 398 píxeles; ahora todos los renglones empiezan en el mismo punto.
- Se arregló solo en esta ventana, como ya se había hecho en otros cuadros
  (`.bot-casilla`, `.rad-tabla`). Cambiar la regla general movería las casillas
  de todas las tablas del motor.

**Lo que se hizo (`static/index.html`, ventana de Glosas ADRES):**
- **«Marcar todas (N)»**: marca también las que ya tienen decisión. Si van unas
  sí y otras no, la casilla queda a medias.
- **«Solo las que faltan (N)»**: vuelve a marcar solo las que no tienen
  decisión, que es como abre la ventana. Sale solo si hay de las dos.
- **Mayús + clic** marca un tramo seguido.
- Un contador: «X de N marcadas · Y ya tenían decisión: se les cambia».
- **Antes de cambiar** las que ya tenían decisión, pregunta una vez cuántas son
  y qué decisión les queda.
- **Más de 200 marcadas:** se guardan por partes, porque el servidor recibe
  hasta 200 por vez. Si se cae a la mitad, dice cuántas alcanzaron a quedar y
  refresca la pantalla.
- El servidor no se tocó: la respuesta en lote ya escribía sobre las glosas con
  decisión. Solo omite las de otra factura, otra causal, otra clasificación o
  la glosa total.
- **Arreglo de paso:** el ayudante de Mayús + clic de la página cancelaba el
  clic, y en una casilla eso la devuelve a como estaba. La última del tramo
  quedaba sin marcar. Hoy esta ventana es la única que lo usa.
- Guía de uso, sección 3.6, y el Word vuelto a sacar (30 capturas).

**Comprobado:**
- 27 pruebas de la ventana (14 nuevas), que corren el JavaScript real con node.
  Las nuevas fallan con la ventana vieja.
- En Chromium, con la página real y 128 glosas inventadas:
  - fotos de antes y después;
  - todos los renglones alineados;
  - el contador: «128 de 128 marcadas · 120 ya tenían decisión»;
  - Mayús + clic marca el tramo completo.
- **Falta el caso real:** que Yesid lo use con su factura de 128 glosas.

**La primera batería salió ROJO, por una prueba de otra pantalla:**
- La que falló fue
  `test_lo_que_salio_en_la_prueba_de_radicar_facturas.py::test_en_el_navegador_los_pasos_1_y_2…`,
  de «Radicar facturas nuevas», una pantalla que este cambio no toca.
- La causa sale del registro: después de escoger «Ver: ARMADA», la prueba
  esperaba que la tabla tuviera 2 renglones, pero ya los tenía de la búsqueda
  anterior. Con la máquina ocupada leyó el pedido viejo, «…&buscar=96», sin
  «ver».
- Ahora espera a que llegue el pedido con «ver=ARMADA».
- Pasa sola y con la máquina ocupada. **La falla no se pudo repetir a
  voluntad:** la causa es la que muestra el registro.

#### PENDIENTE

- El caso real: la ventana con la factura de la causal 4010.

#### LO QUE SIGUE

- Si Yesid pide lo mismo en otra pantalla con casillas en lista, revisar si
  allí también se estiran por la regla general.

#### CHANGELOG

- `static/index.html`:
  - CSS `.ga-lote-barra` y `.ga-lote-fila`, con la casilla en `width:auto`;
  - `gaAbrirLote`: la barra con «Marcar todas», «Solo las que faltan» y el
    contador; los renglones con su clase y `data-ya`;
  - funciones nuevas `gaLoteMarcar` y `gaLoteContar`;
  - `gaAplicarLote`: la pregunta antes de escribir encima y el envío por
    partes de 200;
  - `_setupMultiSelectShiftClick`: sin `ev.preventDefault()`.
- `tests/test_frontend/test_responder_varias_glosas_en_pantalla.py`: 14 pruebas
  nuevas. El buscador de funciones ahora también encuentra las `async`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.6) y `.docx`.
- `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_radicar_facturas.py`:
  la espera del pedido con «ver=ARMADA» antes de leerlo.
