### Prueba y error de Conciliaciones (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, arregle los tres y siga con
Conciliaciones». Es el noveno botón de la prueba y error del menú (4 · Cerrar).

**Cómo se probó, y su límite.**
- En la copia de prueba, como administración y como gestor.
- Con una hoja de trabajo **ficticia**: 5 glosas de 3 facturas (HUS0009300001 a
  HUS0009300003) por $ 215.700. La mesa se agendó para una entidad ficticia,
  «ENTIDAD FICTICIA C».
- No se probaron:
  - el archivo de la EPS (casilla 2) ni las mallas de la entidad (casilla 3);
  - «Completar con la hoja» ni los soportes de la respuesta en Z: (MC-16);
  - un cronograma real de Excel ni una hoja de trabajo grande.
- Todo quedó en la base de la copia.

**Qué hace.** Lleva la conciliación de principio a fin:
- **El calendario de las mesas:**
  - cada mesa con su fecha, hora, enlace, responsable, valor y acta;
  - se agenda a mano o se carga el cronograma de Excel, y se baja en Excel.
- **Armar el acta (antes de la mesa):**
  - con la hoja de trabajo del ingeniero arma el acta en el formato 2026;
  - «Ver qué sale» dice cuántas líneas hay y cuánto se va a conciliar.
- **La mesa en pantalla:**
  - se trabaja renglón por renglón, con la sugerencia del motor y los botones
    «Acepta todo», «Levanta todo» y «Ratifica todo»;
  - la frase del acta la arma el motor (MC-01 a MC-07);
  - se cierra, y el acta se baja en Excel y en PDF para firmar.
- **El acta de la mesa (Excel):** el acta trabajada a mano en Excel se revisa
  («Revisar cuadre»), se optimiza y sale en PDF para firmar.

**Nota: 8 de 10. Se queda:** todo el camino funciona, de la agenda al acta
firmable, y las frases salen como las pidió Yesid.

**La prueba:**
- **Abre en 0,91 s**, con el calendario del mes y sus festivos (2 y 16 de
  noviembre).
- **Agendar:** la mesa del 12-11 quedó en el calendario: ENTIDAD FICTICIA C, de
  9:00 a 10:00, $ 215.700. El menú dice «1 esta semana».
- **«Bajar en Excel»** bajó el calendario en 3,2 s (18 KB).
- **«Ver qué sale»** leyó la hoja de trabajo en 2,1 s: «5 líneas de glosa · 3
  factura(s) · a conciliar $ 215.700. Todas las líneas quedaron tipificadas
  solas».
- **«Armar y descargar acta»** bajó el acta en 2,3 s, con el nombre de MC-12:
  «ACTA Nº 999 ESE HUS - ENTIDAD FICTICIA C.xlsx».
- **«Abrir mesa en pantalla»** abrió la mesa en 2,1 s, con 5 renglones y la
  sugerencia del motor en cada uno.
- **Las frases del acta salen como las pidió Yesid:**
  - acepta todo (MC-01 y MC-02): «EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR
    EL VALOR DE $25.100 POR CONCEPTO DE, MAYOR VALOR COBRADO SEGUN CONTRATO.»;
  - levanta todo (MC-03): «EN CONCILIACION EPS LEVANTA GLOSA», con la casilla
    bloqueada;
  - ratifica todo (MC-07): «EN CONCILIACION SE RATIFICA GLOSA, SIN ACUERDO ENTRE
    LAS PARTES»;
  - mixto (MC-04): «… ACEPTA GLOSA PARCIAL POR EL VALOR DE $60.000 POR CONCEPTO
    DE, PERTINENCIA PARCIAL DEL INSUMO. EPS LEVANTA LA DIFERENCIA POR EL VALOR DE
    $60.000.»
- **El PDF y el Excel de la mesa** bajaron en 2 s cada uno, con el nombre de
  MC-12.
- **«Revisar cuadre», «Descargar Excel optimizado» y «Acta firmable (PDF)»**
  leyeron el acta en 2,1 s cada uno.
- **Cerrar la mesa:**
  - antes de cerrar, pregunta y avisa lo que queda sin decidir;
  - cerrada, no deja cambiar nada;
  - cerrarla otra vez dice «Esta mesa ya está cerrada. No se cambió nada».
- **Eliminar y recuperar (MC-09):** la mesa sale de la lista, aparece en «Mesas
  eliminadas» y vuelve como estaba, cerrada.
- **La ficha del calendario** se unió al acta 999 con «Cambiar» y quedó
  «Realizada».
- **El gestor** ve el calendario y la mesa, y puede agendar y cargar el
  cronograma: es auditor o más, como dice P-145.
- **Sin errores** en la página.

**Lo que parecía un defecto y no lo es:**
- En la prueba, el acta, el Excel de la mesa y el PDF bajaron con el nombre
  «download» y sin extensión. Por eso «Revisar cuadre» rechazó el archivo.
- La causa era el contenedor de la prueba, que no tiene el idioma en UTF-8: el
  navegador no podía escribir la «º» de «ACTA Nº» en el nombre del archivo.
- Con UTF-8, como en el PC de Windows, baja «ACTA Nº 999 ESE HUS - ENTIDAD
  FICTICIA C.xlsx», y «Revisar cuadre» lo lee. El motor manda bien el nombre en
  las tres descargas.

**Lo que no cuadra:**
1. **Del renglón sin decidir, el acta y «Revisar cuadre» dicen cosas distintas.**
   - En la mesa quedó un renglón sin decidir: HUS0009300003, TA0801, $ 48.000.
   - El PDF y el Excel del acta lo llevan como **ratificado** y sin frase, por la
     fórmula del modelo: lo que no se acepta ni se levanta queda ratificado. El
     ratificado del acta da $ 53.800. La mesa lo avisa al cerrar y al bajar el
     PDF.
   - «Revisar cuadre», con ese mismo Excel, dice: «Ratificado $ 5.800 ·
     Pendiente $ 48.000 · El acta cuadra completa: lista para firmar».
   - Con el acta recién armada, sin nada decidido ($ 215.700 pendientes),
     también dice «lista para firmar».
   - La mesa cerrada sigue diciendo «Ratificado $ 5.800 · Sin decidir 1
     renglón(es)», y el acta firmada dice $ 53.800.
   - **Arreglo que propongo:**
     - «Revisar cuadre», «Descargar Excel optimizado» y «Acta firmable (PDF)»
       avisan lo mismo que la mesa: «Las cifras cuadran. Ojo: 1 línea sigue
       sin decidir ($ 48.000) y en el acta sale como ratificada; ratificado en
       el acta: $ 53.800»;
     - no dicen «lista para firmar» mientras haya líneas sin decidir;
     - la mesa cerrada muestra el ratificado del acta.
   - Firmar o no sigue siendo de la persona.
2. **El calendario repite las mesas si se vuelve a cargar el Excel que él mismo
   bajó.**
   - Se bajó el calendario con «Bajar en Excel» y se cargó ese mismo archivo con
     «Cargar el cronograma de Excel».
   - La vista previa dijo «Nuevas 1 · Ya estaban 0», y la mesa del 12-11 quedó
     dos veces.
   - La ventana promete «Cargar el mismo archivo dos veces no repite mesas». Solo
     reconoce las mesas que vinieron de un Excel cargado antes, no las anotadas
     a mano.
   - La copia salió con el responsable «Gestor ficticio ()». El Excel escribe la
     hora entre paréntesis, «(09:00)»: al leerlo se saca la hora, pero quedan los
     paréntesis. En el calendario, las iniciales salen «G(».
   - También avisa en rojo «La hoja «LISTADO» no tiene semanas con fechas: no se
     cargó», y esa hoja la escribe el mismo motor.
   - **Arreglo que propongo:**
     - la carga reconoce como «Ya está» una mesa del mismo día, con la misma
       entidad y el mismo tipo, que ya esté en el calendario;
     - no deja los paréntesis vacíos;
     - no avisa de la hoja LISTADO.
   - La copia repetida se quitó del calendario de la copia de prueba.
3. **La guía (3.7) dice mal el paso 2 de «Armar el acta».**
   - Dice «Suba los Excel de los radicados» con «Escoger carpeta» y «Escoger
     archivos».
   - En la pantalla:
     - la casilla 1 es la hoja de trabajo, la única obligatoria;
     - la 2 es el archivo de la EPS, opcional;
     - la 3 son las mallas de la entidad, también opcional, y ahí están
       «Escoger carpeta» y «Escoger archivos».
   - Entre los tipos de mesa, la guía no trae «Circular 030» (P-146).
   - **Arreglo que propongo:** corregir la guía.
4. **Menores:**
   - la ficha de la mesa termina en «… el 10/11/2026, 08:16 p. m..», con dos
     puntos;
   - la hoja de trabajo, de 5 KB, dice «0.0 MB».

**Lo que parece raro pero está así:**
- La mesa del calendario no se une sola a su acta. Se une con «Cambiar», como
  lo dice el aviso de «Armar el acta con los datos de esta mesa».
- El Excel del calendario no lleva el enlace de la reunión, porque puede traer la
  clave de la sala (lo propuso Claude, plan sección 7). Tampoco lleva el NIT ni
  el valor: tiene la forma del cronograma.

#### Arreglado el mismo día

Yesid: «dale, arregle los cuatro y siga con Radicación y plazos».

1. **El renglón sin decidir se dice igual en todas partes.**
   - «Revisar cuadre» dice ahora: «Las cifras cuadran. Ojo: 1 línea sigue sin
     decidir ($ 48.000) y en el acta sale como ratificada (ratificado en el acta:
     $ 53.800). Revísela antes de firmar.», con la fila, la factura y el código.
   - «Lista para firmar» sale solo si cuadra todo y no queda nada sin decidir.
     Sigue queriendo decir que las cifras cuadran: así lo dice la prueba de la
     mesa («lo que sigue sin repartir se dice aparte»).
   - «Descargar Excel optimizado» y «Acta firmable (PDF)» avisan lo mismo.
   - La hoja REVISION del Excel ya no dice «SÍ» a secas. Dice «LAS CIFRAS
     CUADRAN, PERO HAY 1 LÍNEA SIN DECIDIR: EN EL ACTA SALE COMO RATIFICADA», y
     las lista.
   - La mesa cerrada dice «Ratificado $ 53.800 · incluye $ 48.000 sin decidir»,
     lo mismo que el acta. La abierta dice cuánto falta por decidir.
2. **Volver a cargar el Excel del calendario ya no repite mesas.**
   - La carga reconoce como «Ya está» la mesa del mismo día, con la misma
     entidad y el mismo tipo (un renglón sin tipo se toma por la misma mesa).
     Cada mesa cuenta una vez, y las quitadas tampoco vuelven.
   - Sin «()» en el responsable, sin «G(» en las iniciales y sin el aviso rojo
     de la hoja LISTADO.
   - La ventana ya no promete de más: dice qué no se repite.
3. **La guía (3.7)** dice que la casilla 1 es la hoja de trabajo, la única
   obligatoria, y que las otras dos son opcionales. Trae los siete tipos de
   mesa y explica lo de las líneas sin decidir.
4. **Menores:** la ficha ya no termina en «p. m..», y la casilla dice «5 KB» y
   no «0.0 MB».

- **Comprobado en vivo** en la copia de prueba, sin errores en la página:
  - «Revisar cuadre», el Excel optimizado y el PDF con el acta 999;
  - la mesa cerrada;
  - el calendario bajado y vuelto a cargar: «Nuevas 0 · Ya estaban 1», con el
    botón de cargar apagado.

#### PENDIENTE

- **En el PC, con una mesa real:** comprobar que la mesa cerrada y el acta dicen lo
  mismo del ratificado. Si el área lleva el cronograma en Excel, cargarlo otra vez
  y ver que no repite mesas.

#### LO QUE SIGUE

- **El embudo del dinero en el Inicio**, que pidió Yesid el 10-11 con dos imágenes
  de ejemplo; después, **Radicación y plazos** (4 · Cerrar).

#### CHANGELOG

- **La evaluación** no cambió código. **Los arreglos del mismo día:**
  - `app/services/acta_conciliacion_excel.py`:
    - `revisar` trae `lineas_sin_decidir`, `valor_sin_decidir`,
      `ratificado_en_el_acta` y la lista `sin_decidir`;
    - `cabecera_sin_decidir` y `lista_para_firmar_en_palabras`, nuevas;
    - la hoja REVISION lista las líneas sin decidir.
  - `app/api/routers/conciliacion.py`: «Revisar cuadre» trae la lista, y el
    Excel optimizado y el PDF mandan la cabecera `X-Sin-Decidir`.
  - `app/services/agenda_conciliaciones.py`: `_ya_en_calendario`, nueva (por la
    clave o por el día, la entidad y el tipo); `_hora_de` sin «()»; la hoja
    LISTADO no se lee.
  - `static/index.html`: `actaxAvisoSinDecidir`, `actaxSinDecidirDeLaCabecera`,
    `mesaRatificadoYSinDecidir` y `pesoDelArchivo`, nuevas.
  - `static/conciliacion-calendario.js`: `conPunto`, las iniciales solo con
    letras y el texto de la ventana de carga.
  - **Pruebas:**
    - `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_conciliaciones.py`,
      nueva;
    - `tests/test_api/test_acta_excel.py`, 13 nuevas;
    - `tests/test_services/test_calendario_de_conciliaciones.py`, 7 nuevas.
  - **Documentos:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.7).
- Lo que se usó para probar está en el scratchpad de la sesión, no en el
  repositorio:
  - `concil/probar_concil.js`, `nombre_descarga.js`, `revisar_cuadre.js`,
    `trabajar_mesa.js`, `cronograma_ida_y_vuelta.js`, `ficha_y_eliminar.js` y
    `verificar_arreglos.js`;
  - la hoja de trabajo ficticia `HOJA_DE_TRABAJO_FICTICIA.xlsx` y las capturas.
