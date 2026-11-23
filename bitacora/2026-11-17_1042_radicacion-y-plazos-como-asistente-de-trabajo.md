### «Radicación y plazos» pasa de tablero a asistente de trabajo (17-11)

**Lo que pidió Yesid el 17-11-2026:** «El sistema informa lo que está mal, pero no
ayuda suficientemente a solucionarlo. Por ejemplo, puede indicar que existen miles de
facturas con soportes mal nombrados, pero el gestor no encuentra fácilmente cuáles son
esas facturas, qué documentos están mal, dónde están ubicados ni qué debe hacer para
corregirlos». El camino: «DETECTAR → EXPLICAR → MOSTRAR → PROPONER → CORREGIR →
PREPARAR → VERIFICAR». Quedó anotado como RF-16.

Este PR trae la **fase 1**: de la cifra a las facturas, y de la factura a sus
documentos. La fase 2 («Preparar paquete de radicación», con su ZIP) va después.

**Lo que se revisó antes de tocar nada** (punto 9 del encargo):
- La pantalla la arma `static/v2/v2-pantallas.js`, y recibía **solo cifras**. Las
  facturas de cada cifra estaban únicamente en el Excel del informe.
- El informe ya calculaba todo, factura por factura: el estado, lo que falta, los
  nombres que no cumplen y la evidencia del envío. No hizo falta otra revisión de las
  carpetas: faltaba guardarlo y mostrarlo.
- Las reglas ya existían y no se duplicaron: el nombre de cada soporte (Anexo Técnico
  2), lo obligatorio (XML, RIPS y CUV), de quién es cada archivo y la evidencia.

**Los dos botones de la pantalla** (punto 7 del encargo):

| Botón | Qué hacía | Qué se encontró |
|---|---|---|
| **Actualizar el informe** | Lee el índice de Y:, el DGH, las glosas, Z: y net22, y deja el Excel y las cifras. Tarda minutos. | Funciona. No decía de cuándo era el recorrido de Y:, que el motor hace solo cada noche: ahora lo dice. |
| **Bajar el Excel** | Baja el Excel completo del informe. | Era la única forma de ver las facturas. El mismo Excel se baja también desde «Informes». |

Quedó un solo «Actualizar el informe», arriba. El del Excel se llama ahora «Bajar el
informe completo (Excel)» y está con las cifras. Cada lista tiene su propio Excel.

**Lo que quedó hecho:**

1. **Lo que hay que resolver.** La pantalla empieza por ahí. Cada cosa va en una frase
   con cuántas facturas son («Hay 18 facturas por radicar a las que les falta algo»),
   qué se puede hacer y dónde se buscó. Van en cinco grupos, en este orden: se puede
   resolver ya, necesita una decisión suya, para revisar, depende de Facturación y
   para saber.
2. **De la frase a las facturas.** «Ver las facturas» abre la lista, de 50 en 50.
   - Se filtra por entidad, mes, estado, quién radicó y qué les pasa.
   - Se busca por el número de la factura o por el nombre de la entidad.
   - Los óvalos «De esas:» parten la cifra: de las que les falta algo en net22,
     cuántas son por el RIPS, cuántas por el CUV…
   - «Descargar el listado» baja el Excel de esa lista, con su hoja LEAME. El de
     soportes mal nombrados trae cada archivo con el nombre que debería tener.
3. **De la factura a sus documentos («Revisar soportes»).** Se lee en ese momento de
   Y:, no del informe guardado. Por cada archivo dice el estado, cómo se llama hoy,
   cómo se debería llamar, la carpeta (con «Copiar la ruta») y el porqué.
   - **El XML, el RIPS y el CUV se abren** para ver de qué factura dicen ser. Uno que
     dice ser de otra factura no cuenta como encontrado.
   - **Lo que va dentro del ZIP se ve** sin descomprimirlo. Un ZIP que no abre no se
     da por bueno.
   - **Los repetidos se comparan por dentro.** La misma factura en la carpeta de
     Facturación y en la de la entidad no es un repetido.
   - **El nombre propuesto va marcado como propuesta.** Sale de la abreviatura que el
     archivo ya trae o de una palabra de su nombre («EPICRISIS…» → EPI).
   - **«Mirar por dentro los PDF que no se reconocen»** lee el título de la primera
     página. Es un botón aparte, porque cada PDF viaja por la red.
   - **Con un obligatorio pendiente nunca dice COMPLETOS.**
   - De una radicada muestra además la evidencia del envío; de una que no ha llegado
     a Y:, lo que tiene en net22, mirado en ese momento.
4. **Las cifras de siempre siguen,** plegadas debajo, en «Las cifras del informe».
5. **Dos correcciones del paso 1** («Radicar facturas nuevas»), de lo que mostró la
   primera corrida con las carpetas de verdad:
   - **Sin la fecha de la factura ya no sale LISTA.** Las dos únicas «LISTAS» del
     17-11 llevaban desde febrero y marzo en la carpeta de Facturación.
   - **Una carpeta de manejo interno ya no sale como entidad** («12. MALLAS SSS»).

**Nada se cambia en Y:.** El motor no renombra, no mueve y no borra: lee y propone.

**Lo que mostró el ZIP de instructivos** que mandó Yesid (ASOCIACION INDIGENAS DEL
CAUCA.zip): los pasos de radicación de 12 entidades y dos manuales en PDF. Sirven para
la fase 2 (cómo pide cada entidad el paquete). **Los .txt traían usuarios y claves de
portales:** no se guardaron ni se subieron al repositorio.

**Cómo se comprobó:**
- **182 pruebas nuevas:** 59 del listado, 66 del detalle de una factura, 22 de las
  rutas, 25 de la pantalla y 10 del paso 1. Con carpetas inventadas.
- **De punta a punta:** una prueba arma el informe con el botón de la pantalla, en un
  navegador de verdad y contra el motor de verdad, y de ahí recorre las tres vistas.
- **Otra comprueba que no se toca nada:** compara cada archivo de Y: y de net22 antes
  y después de revisar siete facturas.
- **Sin comprobar con lo real:** falta verlo en el PC, con las 107.000 facturas de Y:.
  Aquí se probó con 435 inventadas. Tampoco se midió con PDF de verdad cuánto tarda
  «Mirar por dentro», ni «Revisar soportes» en un envío con miles de archivos.

#### PENDIENTE

- **En el PC, cuando esté fusionado:** abrir «Radicación y plazos» y oprimir
  «Actualizar el informe». Hasta que termine, la pantalla dice que el informe que hay
  se armó antes de guardar el detalle. Después, abrir una lista y una factura.
- **Que Yesid decida:** P-214 (la factura sin fecha, ¿NO LISTA?), P-215 (la carpeta de
  manejo interno, ¿sin entidad?) y P-170 (el PDF con solo el número de la factura).
- **Que Yesid confirme** lo que propuso Claude en RF-16: los cinco grupos, qué quiere
  decir VALIDADO y DUPLICADO, y de dónde sale el nombre propuesto.
- **Lo que no cuadra y no se tocó:**
  - en «El recorrido de las facturas expedidas», los particulares salen con su nombre
    como si fueran entidades (el XML no dice si el comprador es una persona);
  - de las 18.291 por radicar del 17-11 se explican 18.287: faltan 4;
  - la figura 7 de la guía es de la pantalla de antes.
- «Por radicar» sigue juntando en el paso 1 lo que no ha llegado a Y:, lo de carpetas
  internas y lo pendiente. Aquí ya sale separado.

#### LO QUE SIGUE

- **Fase 2: «Preparar paquete de radicación».** Para una factura o un grupo: el ZIP,
  el índice de documentos y el informe de validación, en una carpeta de salida y sin
  tocar los originales. Con lo que pide cada entidad, de sus instructivos.
- **Fase 3:** reconocer más documentos por su contenido, y la IA solo donde la regla no
  alcance, avisando antes lo que cuesta.
- Después, el paso 3 del recorrido paso a paso.

#### CHANGELOG

- `app/services/asistente_radicacion.py` (nuevo): `guardar` deja en
  `asistente.sqlite`, al lado del Excel, lo que el informe calculó de cada factura;
  `hallazgos`, `facturas`, `excel` y `detalle`.
- `app/services/informe_radicacion_y.py`: `archivos_de_la_factura` (la regla de qué
  archivo es de qué factura, sacada de `armar_informe` para usarla en los dos lados);
  `generar` guarda el detalle; `veredicto_antes_de_radicar` sin fecha no dice LISTA;
  la carpeta interna no es entidad.
- `app/services/radicar_facturas.py`: LISTA es el veredicto exacto.
- `app/api/routers/informe_radicacion_y.py`: `/radicacion-y/asistente`,
  `/asistente/facturas`, `/asistente/facturas/excel` y `/asistente/factura/{numero}`.
- `static/v2/v2-asistente-radicacion.js` (nuevo), `static/v2/v2-pantallas.js`
  (`plazos`, `pintarRadicado`), `static/v2/v2.css` y `static/v2.html`.
- Guía (2.8, 3.3 y 3.4) y registro (RF-16, P-170, P-214 y P-215).
- Pruebas nuevas: `tests/test_services/test_asistente_radicacion.py`,
  `test_asistente_radicacion_detalle.py`,
  `test_el_paso_1_con_las_carpetas_de_verdad.py`,
  `tests/test_api/test_asistente_radicacion_api.py`,
  `tests/test_frontend/test_radicacion_y_plazos_como_asistente.py` y su motor de
  prueba, `tests/test_frontend/navegador/motor_del_asistente.py`.
