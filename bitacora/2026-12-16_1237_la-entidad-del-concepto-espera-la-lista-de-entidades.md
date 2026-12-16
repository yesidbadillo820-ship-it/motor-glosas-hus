### «Analizar todos» espera la lista de entidades antes de analizar cada concepto (16-12)

**Qué pasó.** En la HUS0000582761 (Dispensario), «Analizar todos» dejó el CL0101
en NO LISTO con «No se sabe a qué entidad se le responde». La entidad del
concepto sí estaba en el motor. Lo que falló fue el orden:

1. el lote cargó el concepto;
2. intentó poner su entidad en el desplegable;
3. la lista de entidades todavía no había llegado del servidor;
4. el desplegable se quedó en «OTRA / SIN DEFINIR», y con eso se analizó.

**Lo que se arregló (`static/index.html`):**

- Al cargar un concepto, la página guarda cuál es su entidad.
- Cuando llega la lista de entidades, esa entidad se vuelve a poner en el
  desplegable, siempre que nadie haya escogido otra a mano.
- «Analizar todos», en cada concepto, y «Analizar» esperan a que la lista
  termine de llegar antes de leer el desplegable.
- Si la lista no carga (falla de red), no se queda esperando: sale el aviso de
  siempre.
- Al empezar una glosa nueva, se olvida la entidad de la anterior.

#### PENDIENTE

- En el PC: el CL0101 de la HUS0000582761 se arregla a mano esta vez. Se escoge
  «DISPENSARIO MEDICO BUCARAMANGA», se oprime «Re-analizar» y se vuelve a pegar el
  escrito con `pegar_escritos_en_el_motor.py`. Con este arreglo, el próximo
  «Analizar todos» ya no lo deja sin entidad.

#### LO QUE SIGUE

- Nada más en este frente.

#### CHANGELOG

- `static/index.html`:
  - `window._entidadDelConcepto` guarda la entidad del concepto en
    `cargarConceptoDeFactura` y en `responderGlosa`;
  - `loadContratos` deja `window._contratosCargando` mientras trae la lista y
    vuelve a seleccionar la entidad pendiente si el desplegable quedó genérico;
  - `procesarConceptosSecuencial` y `analizar()` esperan esa carga;
  - `paOlvidarLaGlosaAnterior` limpia la entidad guardada.
- `tests/test_frontend/test_la_entidad_espera_la_lista.py` (nuevo, 9 pruebas en
  node). Dos de ellas fallan sin el arreglo.
