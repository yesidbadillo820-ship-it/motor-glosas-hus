### La hoja de trabajo grande ya no da «error 524», y se leen las columnas que se perdían (23-10)

Yesid subió en Conciliación → «Armar el acta» la hoja
`HOJA_DE_TRABAJO_OCT_22_2026.xlsx` (11 MB). La pantalla dijo «el servidor
respondió con error 524 sin explicación (estaba caído o reiniciándose)». Pidió
además que el motor «reconozca todo lo que ya trae» y «mire las columnas que ya
tenemos», y que «solo las [hojas] visibles».

**Qué traía el libro** (medido con el archivo real, que no se subió al
repositorio):
- 24 hojas. Solo 2 visibles: «HOJA DE TRABAJO» y «Hoja6», que está vacía. Las
  otras 22 están ocultas y pesan mucho: GLOSA INICIAL, TRAMITE GLOSA INI y
  otras, con tablas dinámicas.
- La hoja de trabajo: encabezados en la fila 5, 32 columnas, 11.239 renglones
  de glosa de 73 facturas (una sola trae 1.438), un NIT (800130907) y
  $975.910.739 de glosa inicial. Las cifras se contaron directo de la hoja.

**Por qué salía el 524.** No era que el motor estuviera caído. El túnel corta a
los 100 segundos, y el motor tardaba mucho más:
1. Para saber si el archivo era un **acta ya empezada**, cargaba el libro
   **entero**: las 24 hojas, ocultas incluidas, unos 2,2 millones de celdas.
   Lo hacía solo para buscar la palabra «ITEM». Medido: más de 11 minutos y
   2 GB, sin terminar.
2. Al **escribir el acta**, preguntaba por la última columna de la hoja una vez
   por cada renglón, y cada pregunta recorre toda la hoja. Con 11.239
   renglones eran 298 segundos.
3. Copiaba la letra de cada celda una por una, y en Excel eso es caro.

Mientras tanto, la página se quedaba quieta para **todos** los usuarios.

**El arreglo:**
- Para saber si es acta, se miran solo las **hojas visibles**, en modo de solo
  lectura y en las primeras 60 filas. Las ocultas no se abren ni se nombran
  (Yesid, MC-19).
- La última columna se calcula una vez, y cada letra nueva se arma una sola
  vez.
- El trabajo pesado se hace aparte, para que la página siga atendiendo.
- El mensaje del 524 ahora dice «tardó más de lo que aguanta la conexión, unos
  100 segundos; no es que esté caído».

**Resultado con su archivo:**

| Botón | Antes | Ahora |
|---|---|---|
| Ver qué sale | más de 11 min, sin terminar | 4 s |
| Armar y descargar acta | 298 s | 25 a 29 s |
| Abrir mesa en pantalla | más de 11 min | 27 s |

- Mientras se arma un acta, otra consulta contestó en 0,21 s. Sin el cambio
  esperaba 17 s.
- El acta sale **idéntica**: se comparó celda por celda contra la del código
  anterior, con 0 diferencias en 106.881 celdas. Se comprobó también que la
  comparación sí detecta un cambio cuando lo hay.

**Las columnas.** De las 32 se leían 13; ahora se leen 16:
- **T, «MOTIVO GLOSA CONCATENADO ( R + S )»**, como descripción de la glosa.
  Antes los 11.239 renglones del acta salían sin descripción. Si una hoja no
  trae T, se usa R, «OBSERVACION GLOSA INICIAL». *Lo propuso Claude.*
- **S, «SERVICO»** (así viene escrito), como servicio.
- **AC y AD**, la nota crédito de la factura. Viene repetida en cada renglón,
  y la mesa la muestra así, como «NC de la factura», sin sumarla.

Además, un **error de Excel** («#N/A», «#REF!»…) ya **no se toma como dato**.
El abogado salía «#N/A» en 1.005 renglones, y la nota crédito habría dicho
«#N/A» en 11.044.

#### PENDIENTE

- **P-107 (plata, decide Yesid):** la ratificación de la hoja (Y, Z, AA) es el
  total de la factura repetido en cada renglón. No se lee, porque como valor
  por renglón inflaría el acta.
- **P-108:** las columnas sin casilla en el acta (saldo, tipo de notificación,
  glosa total, fechas, nota débito). ¿Se muestran en la mesa como datos de la
  factura?
- **P-109:** una mesa de 11.239 renglones tarda unos 40 s en dibujarse en el
  navegador (medido en Chromium). Propuesta: una factura a la vez, o páginas
  de 300. Mientras tanto, «Armar y descargar acta» da el Excel.
- Algunas descripciones son muy largas: la mitad tiene unas 240 letras, pero
  1.239 renglones pasan de 5.000. En el acta salen con letra pequeña. Ninguna
  pasa el límite de Excel (la más larga, 32.680 de 32.767).

#### LO QUE SIGUE

- En el PC, después de fusionar y del autodespliegue, volver a subir la hoja
  del 22-10 y usar «Ver qué sale» y «Armar y descargar acta».
- Que Yesid conteste P-107, P-108 y P-109.

#### CHANGELOG

- `app/services/acta_conciliacion_excel.py`: `_hoja_del_acta_sin_cargar`. Mira
  en modo de solo lectura y solo las hojas visibles. `leer_acta` la usa antes
  de cargar el libro.
- `app/services/acta_conciliacion_armar.py`:
  - `_nombres_de_hojas` devuelve solo las hojas visibles;
  - `ws.max_column` se calcula una sola vez en `_acomodar_la_tabla` y en
    `_encabezado_y_pie_a_escala`;
  - las letras de `_letra_de_los_renglones` se guardan por `fontId`;
  - `_ERROR_DE_EXCEL`: un error de Excel se lee como celda vacía;
  - títulos nuevos para motivo, servicio, nota crédito previa y valor de la NC
    previa.
- `app/api/routers/conciliacion.py`: `asyncio.to_thread` al leer el libro, al
  escribir el acta y al guardar la mesa.
- `static/index.html`: `_respuestaSinExplicacion` distingue el 524 y el 504
  («tardó») del servidor caído.
- Pruebas nuevas:
  - `tests/test_services/test_la_hoja_de_trabajo_grande_no_se_carga_entera.py`
    (8);
  - `tests/test_services/test_la_hoja_de_trabajo_del_22_10.py` (8), con los 32
    títulos reales y datos inventados.

  Con el código anterior fallan las que prueban los defectos y pasan las que
  comprueban que lo de siempre sigue igual.
