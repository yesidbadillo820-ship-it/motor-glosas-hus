### E2 del lote: analizar la lista pegada de una vez (16-12) (Claude Code)

Yesid, el 16-12-2026, pidió que el motor «lea el excel, identifique el problema de cada glosa,
encuentre la solución y radique por lote». El E1 dejó pegar la lista de facturas en la
Bandeja. Este E2 analiza esa lista de una vez.

**Lo que se hizo:**
- **«Analizar estas N»** en la franja de la lista pegada de la Bandeja, para quien puede
  analizar. N son las glosas de esa pestaña, hasta 300.
- **Pregunta una sola vez y avisa el costo antes de empezar**: puede tardar varios minutos
  por glosa, y lo que no tiene respuesta usa la IA. Hay que dejar la pestaña abierta.
- **Después, «Analizar» abre cada glosa como con «Responder» y corre su «Analizar todos»**,
  el de siempre, sin preguntar en cada una:
  - lo que ya tiene respuesta guardada se trae como está, sin la IA;
  - los renglones con la misma glosa se analizan una sola vez.
- **Un letrero abajo a la derecha dice cómo va**: glosa 3 de 11, con su factura.
  - **Detener** para al terminar la glosa que va, así ninguna queda a medias.
  - Al final dice cuántas se analizaron y cuáles no, con su motivo: «no se pudo abrir»,
    «no trae conceptos; analícela sola» o «Analizar todos» no corrió.
  - Si una glosa no abre, la lista no se queda esperando el clic del aviso de siempre
    («No se pudo cargar la glosa»): el aviso pasa a la lista de las que no se analizaron, y
    sigue con la próxima.
  - La Bandeja también avisa cuando termina.
- **Recargar la página no repite la lista**: la cola se entrega una vez y se quita de la
  dirección.
- **El botón «Analizar todos» de siempre sigue preguntando**, como antes.
- **La guía de uso dice cómo se usa.**

No se duplicó la lógica de «Analizar todos». La lista usa el mismo «Analizar todos», con sus
grupos, lo guardado y sus frenos; solo se le agregó la opción de no preguntar. El analizador por
lotes del servidor no servía para esto: junta toda la glosa en un solo escrito, y «Analizar
todos» contesta concepto por concepto. Lo propuso y lo hizo Claude (G-75).

#### PENDIENTE

- **Probarlo en el PC** con la lista de las facturas por vencer, empezando con 2 o 3. Hay que
  medir cuánto tarda cada una y cuántas quedan LISTO sin tocar nada (E4).

#### LO QUE SIGUE

- **E3: radicar desde la lista, por entidad**, con lo que ya hace «Radicar respuestas por
  entidad».
- **E4: medir con las facturas reales.**

#### CHANGELOG

- `static/index.html`:
  - `responderTodosLosConceptos(opciones)`: con `sinPreguntar` no pregunta; devuelve true si
    corrió y false si no se analizó nada;
  - `analizarLaCola`, `_colaEsperarConceptos`, `_colaPintar`, `detenerLaCola` y
    `cerrarLaCola`. Mientras abre cada glosa, el `alert()` de `responderGlosa` va a la lista
    de fallas, y después se devuelve el de siempre;
  - la orden `cola` en el puente de la página embebida.
- `static/v2/v2-embebidas.js`: `colaDe(params)`. La cola va como orden pendiente o directa
  al marco, sale de la dirección (`replaceState`), y al final hay un aviso.
- `static/v2/v2-bandeja.js`: el botón «Analizar estas N» y `analizarLaLista`, con la
  ventana que pregunta.
- `app/services/bandeja_glosas.lo_de_la_lista` y `ListaPegadaOut`: `glosas`, en el orden de
  la bandeja, hasta 300.
- Pruebas:
  - `tests/test_frontend/test_la_lista_de_la_bandeja_se_analiza_de_una_vez.py` (15): la cola
    corre en Node con el banco de «Analizar todos»;
  - `tests/test_api/test_la_bandeja_con_la_lista_pegada.py`, 2 más;
  - `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`: la prueba que partía
    en `responderTodosLosConceptos(){` parte ahora en `responderTodosLosConceptos(`, porque
    la función recibe las opciones.
