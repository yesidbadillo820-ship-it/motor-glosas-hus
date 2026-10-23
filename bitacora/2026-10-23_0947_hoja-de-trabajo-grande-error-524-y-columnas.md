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

**Lo que Yesid decidió esa misma tarde, y lo que se hizo** (MC-20, MC-21 y
MC-22 del registro):

- **La ratificación** «es solo informacion para tener en cuenta de los
  gestores». En la mesa se ve junto a la factura: «Ratif. hoja (factura):
  $…», igual que el abogado. No entra en ninguna cuenta ni va al acta. En la
  hoja del 22-10 trae valor en 3.475 renglones de 34 facturas; en el resto
  dice «#N/A».
- **Lo que no tiene casilla en el acta**: «consultas». Cada columna de la hoja
  que el motor no usa va al detalle del renglón, bajo «De la hoja de trabajo,
  solo para consulta», con su título tal cual. Con la hoja del 22-10 llegan
  13 con datos:
  - las fechas de ingreso, egreso y radicación;
  - el saldo y el tipo de notificación;
  - las fechas de objeción y de respuesta;
  - la respuesta a la glosa inicial;
  - la ratificación (fecha, valor y aceptado);
  - la nota débito.

  Las tres de la glosa total (sí/no y sus dos fechas) vienen vacías en esa
  hoja, y por eso no salen.

  Lo vacío y los «#N/A» no salen. «Completar con la hoja» también los trae a
  una mesa ya abierta, sin contarlos como «actualizados».
- **La mesa**: «paginas». Tiene páginas de 300 renglones, con la barra arriba
  y abajo, y los filtros escogen sobre la mesa entera. Una mesa que cabe en
  una página se ve igual que antes.
- «Completar con la hoja» también se pasó a otro hilo, como los demás botones.

**Medido con la mesa real de 11.239 renglones**, cargada en la página de verdad
en Chromium:
- dibujar la primera página: 0,11 s (antes, la tabla entera, unos 40 s);
- ir a la última página: 0,05 s;
- filtrar una factura: 0,02 s;
- ningún error en la página.

El servidor abre la mesa en unos 22 a 29 s. La respuesta pesa 41 MB (antes
33,8), sobre todo por la respuesta a la glosa inicial. Viaja comprimida: por la
red son 0,9 MB (antes 0,7). Los títulos de la consulta van una vez por mesa y
no en cada renglón.

**La revisión en contra, y lo que se arregló.** Antes de abrir el PR se le pidió
a una revisión aparte que buscara defectos y que comprobara cada uno. Encontró
siete. Todos se confirmaron y todos se arreglaron:
- **(Grave)** Con «Mostrar: Solo los sin decidir», el gestor decidía la página 1
  y al pulsar «Siguiente ›» se saltaba renglones. Con 900 renglones se saltaba
  del 301 al 600, y la barra decía «Página 2 de 2», como si ya no quedara nada.
  Pasaba porque la lista se volvía a escoger en cada clic, sin los ya
  decididos. Ahora la lista se queda quieta hasta que se cambia el filtro, como
  antes de las páginas. Comprobado en Chromium con la mesa real: la página 2
  trae del 301 al 600.
- «Completar con la hoja» **reemplazaba** los datos de consulta del renglón. Si
  la hoja nueva traía la ratificación en «#N/A», se perdía sin aviso. Ahora se
  juntan: lo que no trae la hoja nueva se queda.
- «RESPUESTA GLOSA INICIAL» y «FECHA DE RADICACION» se leían, pero no llegaban
  a la mesa ni a la consulta. Ahora van a la consulta.
- Si se cambiaba el filtro mientras se guardaba un renglón, la casilla seguía
  en 0 aunque se había guardado 1.000. Ahora el renglón se vuelve a dibujar con
  lo guardado.
- Dos columnas con el mismo título se fundían en una. Ahora cada una lleva su
  letra («FECHA (columna D)»).
- Un «VALOR RATIFICADO» por renglón salía rotulado como «total de la factura».
  La nota ahora sale solo si la columna dice TOTAL.
- La barra de páginas escondida seguía ocupando un poco de espacio.

Además, un texto de consulta de más de 500 letras se corta con «…» al final.
Con la hoja del 22-10, 5.255 respuestas a la glosa inicial pasan de ese largo.

#### PENDIENTE

- Algunas descripciones son muy largas: la mitad tiene unas 240 letras, pero
  1.239 renglones pasan de 5.000. En el acta salen con letra pequeña. Ninguna
  pasa el límite de Excel: la más larga tiene 32.680 letras, de 32.767.
- La respuesta de la mesa grande pesa 41 MB (0,9 MB comprimida) y se baja
  entera, aunque la pantalla dibuje de a 300 renglones. Si en el PC se demora
  en llegar, se puede pedir al servidor de a una página. No se hizo todavía
  porque no se ha visto que haga falta.
- Una hoja que traiga a la vez «MOTIVO GLOSA» y «SERVICIO» (o «FECHA FACTURA»
  y «FECHA ATENCION») muestra en la mesa solo el primero, y el segundo no va a
  la consulta. En la hoja del 22-10 no pasa: el servicio ya va dentro del
  motivo y no trae fecha de atención. No se tocó sin un caso real.

#### LO QUE SIGUE

- En el PC, después de fusionar y del autodespliegue, volver a subir la hoja
  del 22-10 y probar los tres botones. En la mesa, pasar de página, filtrar una
  factura y abrir el detalle de un renglón (▸) para ver los datos de consulta.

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

Lo de la tarde (MC-20, MC-21 y MC-22):
- `acta_conciliacion_armar.py`: `_columnas_de_consulta` y
  `_consulta_del_renglon` (cada fila lleva `consulta`); `LineaActa` tiene
  `datos_consulta`.
- `models/db.py`: `MesaLineaRecord.datos_consulta` (JSON), agregada en
  `COLUMNAS_NUEVAS_MESA`.
- `mesa_conciliacion.py`: `consulta_a_texto`, `consulta_de` y
  `consulta_para_la_pantalla`. La consulta se guarda al abrir la mesa y al
  completar con la hoja, sin contarla como actualizado.
- `routers/conciliacion.py`:
  - `_mesa_json` entrega `consulta_titulos` y `consulta` por renglón;
  - `completar-con-hoja` corre en otro hilo.
- `static/index.html`:
  - `mesaFilaHtml`, `mesaPintarFilas`, `mesaPasaFiltro`, `mesaPagina`,
    `mesaHtmlPaginas`, `mesaIrAPagina` y `mesaFiltrarPronto`;
  - `mesaHtmlConsulta` y `mesaNotaRatificacionHoja`;
  - la barra de páginas y su CSS.
- Pruebas nuevas:
  - `tests/test_api/test_mesa_datos_de_consulta.py` (8);
  - `tests/test_api/test_mesa_por_paginas.py` (12), que corre con Node las
    funciones de verdad.

  Sin el código nuevo fallan 18 y pasan 2: las 2 que dicen que la consulta no
  cambia ninguna cuenta.

Lo de la revisión en contra:
- `acta_conciliacion_armar.py`:
  - `_CAMPOS_QUE_NO_LLEGAN_A_LA_MESA`: fecha de radicación y respuestas, que
    ahora van a consulta;
  - `_columnas_de_consulta` pone la letra de columna a los títulos repetidos;
  - `_consulta_del_renglon` corta con «…».
- `mesa_conciliacion.py`: `completar_con_hoja` junta la consulta vieja con la
  nueva.
- `static/index.html`:
  - `MESA_VISIBLES` y `mesaEscogerVisibles`: la lista del filtro se escoge en
    `mesaFiltrar` o cuando llega otra mesa, no en cada página;
  - `mesaFiltroCuenta` cuenta esa misma lista;
  - `MESA_DIBUJOS` y `mesaRepintarFila`: `mesaGuardar` repinta el renglón si
    la tabla se dibujó mientras se guardaba;
  - `mesaRatificacionHoja` exige TOTAL;
  - `.mesa-paginas[hidden]{display:none}`.
- Pruebas:
  - `test_mesa_datos_de_consulta.py`: 5 nuevas y la lista de títulos puesta al
    día. Sin los arreglos fallan las 6;
  - `test_mesa_por_paginas.py`: 7 nuevas. Las de la tabla y el guardado corren
    con Node las funciones de verdad. Sin los arreglos fallan las 7, pero 5 de
    ellas solo porque la función nueva no existía. Por eso el caso de la página
    2 se corrió aparte contra el código viejo, y salió el defecto: del 601 al
    900, «Página 2 de 2». Con el arreglo sale del 301 al 600, «Página 2 de 3».
    El de la casilla en 0 lo reprodujo la revisión en Chromium;
  - `test_al_repintar_la_tabla_el_filtro_se_mantiene`, puesta al día.
