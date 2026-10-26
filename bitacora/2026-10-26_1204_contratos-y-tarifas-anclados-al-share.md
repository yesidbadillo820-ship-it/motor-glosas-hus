### Contratos y tarifas: una sola pantalla, anclada a las carpetas del share (26-10)

**Lo que pidió Yesid.** Unir las pantallas «Contratos» y «Tarifas» y que tomen la información de las carpetas oficiales de coordinación: «ASI EVITAMOS TENER ESAS DOS OPCIONES POR SEPARADO… Y EL MOTOR TENDRIA LOS ARGUMENTOS VALIDOS Y REALES DE TODO». Pidió cambiar `Z:` por `\\Prime\servidor_cartera_glosas`, para que sirva en todos los PC. Sus decisiones quedaron en `docs/DECISIONES_DEL_AUDITOR.md`, **MG-13**:
- manda el share;
- el motor propone y el coordinador confirma;
- la IA va después;
- la primera fase es «Gratis, sin IA.».

**Pieza 1: el motor lee las carpetas y propone.**
- Recorre `\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\0-INFORMACION COORDINACION\7. CONTRATOS Y MINUTAS`, una carpeta por EPS, incluida `CONTRATOS VIGENCIA ANTERIOR`.
- **Solo lee los nombres, los tamaños y las fechas: no abre ningún archivo.** No entra a «17. SOPORTES TRAMITE INICIAL», porque puede traer datos de pacientes.
- A cada archivo le pone su tipo por el nombre: contrato, otrosí, tarifario, anexo tarifario, acta, carta de intención, propuesta, malla, correo, imagen o comprimido.
- Por EPS, propone el contrato vigente, sus otrosíes y su tarifario. Para escoger usa los números de contrato de la malla del motor. Si la malla no tiene números para esa EPS, propone lo más nuevo.
- Guarda la lectura 10 minutos, para no recorrer el share en cada clic. El botón «Volver a leer el share» la repite cuando se quiera.
- Lee el share **una sola vez a la vez y por aparte**. Nadie espera más de 15 segundos: si el servidor está lento, la tarjeta muestra lo último leído y se actualiza sola cada 5 segundos.
- Mientras lee, no tiene tomada ninguna conexión a la base. Ver «Revisión en contra», abajo.
- Se probó con el inventario real de 1.545 archivos que mandó Yesid. Acierta en estas:
  - COOSALUD (contrato 68001C00060340-24);
  - SALUD MÍA, contributivo y subsidiado;
  - PPL (contrato IPS-001B-2022 y 6 otrosíes);
  - Dispensario (contrato 440);
  - FAMISANAR 2026;
  - COMPENSAR (CSS009-2024);
  - Policía oncología;
  - POSITIVA (contrato 525 con sus otrosíes 2 y 3), después de la revisión en contra.

**Pieza 2: una sola pantalla, y el coordinador confirma.**
- En el menú queda un solo botón: **«Contratos y tarifas»**. Los enlaces viejos a «Tarifas» llevan a la misma pantalla.
- Arriba está la tarjeta **«Contratos y tarifas del share»**: cada EPS con lo propuesto y un botón **Confirmar**. Lo ya confirmado dice quién lo confirmó y tiene un botón **Quitar**. Si falta, la EPS dice «⚠ sin contrato confirmado».
- **Solo coordinación o administración confirman y quitan.** Cada confirmación queda en la auditoría del motor, con usuario y hora. El auditor ve la tarjeta, pero en vez de los botones dice «lo confirma coordinación». Aunque alguien llame al motor directamente, el motor igual se lo niega.
- Solo se puede confirmar un archivo que esté de verdad en esa carpeta del share:
  - el tarifario tiene que ser Excel;
  - el contrato o el otrosí tiene que ser PDF, Word o TIFF.
- Abajo sigue **«Tarifas: carga manual»**, para lo que todavía no está en el share.
- **Ojo: confirmar todavía no cambia ningún dictamen.** Por ahora solo queda anotado cuál es el documento bueno. El tarifario confirmado se empieza a usar en la pieza 3.

**Revisión en el navegador** (motor de prueba con el árbol del inventario real):
- La tarjeta mostró «17 EPS en el share · 17 sin contrato confirmado».
- Al confirmar COOSALUD con el botón bajó a 16.
- La página no dio ningún error.
- La captura destapó un defecto que las pruebas no veían: la carga manual quedaba por fuera del área que se desplaza, y eso aplastaba la tarjeta del share a 42 píxeles de alto. Se arregló, y una prueba nueva lo cuida.

**Revisión en contra, antes del PR** (8 agentes: 4 revisores, cada uno con un enfoque, y 4 verificadores que intentaron tumbar cada hallazgo). Se confirmaron 17 hallazgos y se descartaron 3. Todo lo confirmado quedó arreglado, cada arreglo con su prueba:
- **El más grave.** Mientras la pantalla esperaba al share, tenía tomada una conexión a la base. Con `\\Prime` lento, 15 pantallas abiertas (o 6 clics en «Volver a leer») agotaban las 15 conexiones del motor. Es la misma huella del congelón de las 9:46: un revisor lo reprodujo con el registro `[CONEXIONES]`. Además, cada «Volver a leer» hacía su propio recorrido completo, uno detrás de otro. Así quedó:
  - la ruta suelta la conexión antes de tocar el share;
  - se lee una sola vez a la vez, en un hilo aparte;
  - nadie espera más de 15 segundos.
- **Sin permiso sobre la carpeta**, la pantalla daba un error 500 genérico. Ahora dice que la cuenta del motor no tiene permiso.
- **Lo que no se pudo leer se saltaba en silencio**: una carpeta sin permiso, o una ruta de más de 260 caracteres. Ahora se cuenta y se avisa en la tarjeta, y en Windows el motor lee con el prefijo de rutas largas. Con la raíz real, 61 archivos del inventario pasan de 260 caracteres.
- **Doble clic en «Confirmar»** dejaba dos confirmaciones activas, y «Quitar» quitaba una sola. Ahora la base no deja dos activas del mismo documento, y los botones no responden mientras guardan.
- **Confirmar ya no recorre el share entero** dentro de la petición: valida contra la lista que el coordinador tiene en pantalla.
- **La propuesta:**
  - si el número de contrato de la malla ya no rige y en el share hay un contrato de un año más nuevo, se proponen los dos;
  - cada EPS dice de dónde salió su propuesta: «según la malla… no rige hoy» o «se propone el más reciente por su nombre»;
  - cada Policía busca solo sus números (antes la general recibía también el de oncología);
  - un tarifario que se llama «…ONCOLOGIA» va a oncología aunque esté en la carpeta de la general;
  - «OT3-…-MINUTA» (POSITIVA) y «MODIFICACIÓN CONTRATO…» son otrosíes;
  - «NOTIFICACION TERMINACION…» y «ENVIO CONTRATOS…» no son contratos;
  - un `.txt` nunca se propone como contrato.
- **Vigencia anterior:** 527 archivos (la mitad del share) quedaban a nombre de un pagador inventado, «CONTRATOS ESE HUS - EPS- EPSS Y SS». Ahora van a su EPS («COOSALUD 2014» → COOSALUD). COOSALUD pasó de 0 a 21 documentos de vigencias anteriores.
- **La pantalla:**
  - «Ir a: Tarifas» del buscador (Ctrl+K) y el enlace `/#tarifas` decían «Panel no disponible»: ahora llevan a la pantalla unida, abajo, a la carga de tarifas;
  - la tecla R recarga la pantalla;
  - el atajo del buscador a «Contratos» volvió a funcionar;
  - dos textos de la página y la guía de gestores todavía mandaban a una pantalla «Tarifas» que ya no existe.
- **Descartados:**
  - confirmar un documento de vigencia anterior llamando al motor directamente: solo puede hacerlo coordinación, y es su decisión;
  - otrosíes de otro contrato del mismo año: no pasa con los datos de hoy;
  - guardar 10 minutos el «no se alcanza»: el botón «Volver a leer» ya lo resuelve.
- **Revisado de nuevo en el navegador**, con una base nueva como la del PC:
  - la tabla y su índice se crearon solos al arrancar;
  - un doble clic dejó una sola confirmación;
  - el auditor ve «lo confirma coordinación» en vez de los botones;
  - el buscador lleva a «Contratos y tarifas».

**Segunda ronda en contra, solo sobre los arreglos** (3 agentes). Los revisores de hilos y de propuesta encontraron 7 cosas, todas con reproducción; el de pantalla, 3 más. Todo quedó arreglado, cada cosa con su prueba:
- **«Volver a leer» con el share lento:** la pantalla recibía lo viejo, dejaba de preguntar y nunca mostraba la lectura nueva. Ahora, mientras hay una lectura en curso, cada respuesta lo dice, y la pantalla sigue preguntando hasta ver lo nuevo.
- **Confirmar justo después de reiniciar el motor** esperaba dos veces la misma lectura (30 s). Ahora espera una sola vez.
- **Un contrato nuevo del mismo año que el vencido no se proponía.** Es el caso real de oncología de la Policía, con los dos en «2026». Ahora se compara por año y fecha.
- **PPL:** cuando su otrosí de prórroga rige, el número ya no sale como «no rige hoy». Un número rige si cualquiera de sus renglones de la malla rige.
- **El aviso del origen decía algo falso para 6 EPS**: ASMET, FOMAG, POSITIVA, PRECIMED, Secretaría de Santander y Seguros Mundial. Les atribuía un número de la malla que no tienen. Ahora dice «la malla del motor no tiene un número de contrato de esta EPS».
- **Una prueba podía colgar la verificación completa** si la ruta fallaba antes de leer el share. Ahora espera con tope.
- **Nombres viejos de carpeta en la vigencia anterior:**
  - pasados: `SSSANTANDER` → Secretaría de Santander, `POLINAL` → Policía Nacional y `SALUDVIDA` → SALUD VIDA;
  - Yesid contestó P-115 ese mismo día:
    - «las de dispensario deben decir, DISPENSARIO MEDICO BUCARAMANGA porque tambien hay dispensario naval y aero». En la pantalla, el Dispensario y `BASER 5-SANIDAD MILITAR` se llaman así. BASER 5 tiene el contrato viejo «CD 316-DIGSA-DMBUG-2020 … EJERCITO NACIONAL».
    - `AURORA-INPEC` («revisar si es el mismo AURORA»): sus archivos son «Aurora 001_2010» y sus prórrogas de 2011, la misma aseguradora. Va con AURORA.
    - `FIDEICOMISO` («esta fomag y esta PPL»): su único archivo, «Otrosí prorroga y adicion-8», no dice de cuál es. Queda aparte (P-115).
- **Revisor de pantalla (el tercero de la segunda ronda):**
  - **La tecla R** en «Contratos y tarifas» rehacía el desplegable de EPS de Analizar y el filtro de Historial. La glosa se iba con «OTRA / SIN DEFINIR» aunque la pastilla dijera COMFENALCO. Ya pasaba al guardar los metadatos de un contrato. Se arregló en la raíz: `loadContratos` vuelve a poner lo que estaba escogido. Probado en el navegador: la glosa sale con COMFENALCO.
  - **Mientras el motor lee el share,** cada reintento repintaba la tarjeta y cerraba la lista de documentos abierta. Ahora el reintento con la misma lectura solo cambia el aviso, y las listas abiertas siguen abiertas. Probado en el navegador.
  - **Al llegar al tope de 5 minutos de reintentos,** la tarjeta lo dice y pide oprimir «Volver a leer» en un rato.

**Cosas que no cuadran en las carpetas** (se le dijeron a Yesid en el chat; no se tocó nada del share):
- El contrato 2026 de Policía solo está dentro de un `.zip`. El motor no abre comprimidos, así que no lo puede proponer.
- La malla más nueva está guardada en la carpeta de SEGUROS MUNDIAL.
- La malla del 28-07 que usa el motor no aparece en las carpetas.
- El «CONTRATO 319» está en PRECIMED y también en NUEVA EPS.
- Nuevas en la revisión de hoy:
  - En ASMET SALUD, lo más nuevo es de 2020, y es lo que el motor propone. La pantalla muestra el año para que coordinación decida.
  - En FAMISANAR hay dos archivos con el mismo nombre, «CONTRATO FIRMADO FAMISANAR 2026.pdf», uno en «ABRIL 2026» y otro en «AGOSTO 2026». La pantalla los distingue por la carpeta.

#### PENDIENTE
- **Probarlo en el PC con el share de verdad**, después de fusionar:
  - abrir «Contratos y tarifas» y que la tarjeta diga «N EPS en el share»;
  - si dice «El motor no alcanza la carpeta», revisar con qué cuenta corre el motor. Tiene que ser `cartera`: el 09-10 se comprobó que la cuenta `esehus\cpimiento` no ve `\\Prime`;
  - si avisa que «N carpeta(s) o archivo(s) no se pudo leer», mirar cuáles. El prefijo de rutas largas de Windows (`\\?\UNC\…`) se probó aquí solo como texto: en el contenedor no hay Windows. Con él, los 61 archivos de más de 260 caracteres deberían leerse.
- **Pieza 3:** leer los Excel de tarifas «TARIFAS ESE HUS 2025- <EPS>.xlsx» y las resoluciones del HUS (054, 124 y 283, y RESOLUCIONES CONSOLIDADAS). Así el tarifario que confirme coordinación se carga solo, y la pantalla avisa en qué difiere de lo cargado a mano. **Falta que Yesid suba las 4 muestras**; el comando para copiarlas ya se le dio en el chat.
- **P-115 (decide Yesid):** de cuál fideicomiso (FOMAG o PPL) es el «Otrosí prorroga y adicion-8» de la carpeta vieja `FIDEICOMISO`.
- **P-116 (decide Yesid):** si «DISPENSARIO MEDICO BUCARAMANGA» va también en el resto del motor (malla, dictámenes, OBJECIONES, SIMED).
- **La IA para las cláusulas**, solo sobre los contratos confirmados y después de la pieza 3. Antes se le da a Yesid la cuenta exacta de lo que cuesta.

#### LO QUE SIGUE
- Con las 4 muestras de Yesid: hacer la pieza 3, probada primero con esos archivos reales.
- En el PC: que coordinación confirme EPS por EPS. Primero las que más glosan por tarifa.

#### CHANGELOG
- `app/services/contratos_share.py` (nuevo): recorre el share y clasifica los documentos por nombre (`recorrer`, `recorrer_con_memoria`, `tipo_de_documento`). También propone, con los números de la malla (`numeros_de_la_malla`, `proponer`), y confirma o quita (`confirmar`, `quitar`, `confirmados_por_pagador`). La raíz se cambia con la variable `CONTRATOS_SHARE_ROOT`.
- `app/models/db.py`: tabla nueva `contratos_share_confirmados`, que se crea sola al arrancar.
- `app/api/routers/contratos.py`: tres rutas nuevas. Las dos que confirman y quitan quedan en la auditoría.
  - `GET /contratos/share`, para auditor o más;
  - `POST /contratos/share/confirmar`, para coordinador o admin;
  - `DELETE /contratos/share/confirmados/{id}`, para coordinador o admin.
- Revisión en contra:
  - `contratos_share.py`: `recorrer_con_memoria` lee en un hilo aparte, una lectura a la vez, con `espera_s` (`leyendo: True`). Además:
    - `_archivos` usa `os.scandir` y anota lo no leído (`no_leidos`, `carpetas_no_leidas`);
    - `ruta_para_leer` pone el prefijo `\\?\` en Windows;
    - `_no_se_alcanza` explica el motivo cuando no se alcanza la carpeta;
    - `_partes_de_la_vigencia_anterior` saca la EPS de la vigencia anterior;
    - `proponer` lleva `origen`;
    - `numeros_de_la_malla` usa el pagador exacto;
    - `tipo_de_documento(nombre, subruta)`;
    - `leido_para_confirmar`, y `confirmar(…, share=)` atrapa `IntegrityError`.
  - `db.py`: índice único parcial `ux_contrato_share_activo` (pagador, rol, ruta) donde `activo = 1`.
  - `contratos.py`: las dos rutas llaman `db.close()` antes de tocar el share.
  - `index.html`:
    - `PANEL_ALIAS` e `irAPanel`, para el buscador, `/#…` y el atajo a Contratos;
    - `contratosYTarifasRecargar`, para la tecla R;
    - `shareCargar` desactiva su botón y se vuelve a pedir mientras el motor lee;
    - `#ctr-share-aviso`, `_shareNotaOrigen`, y `SHARE_GUARDANDO` / `_shareBotones` contra el doble clic.
  - `docs/CAPACITACION_GESTORES.md`: el camino a la carga de tarifas.
- Segunda ronda:
  - `contratos_share.py`: `_con_aviso_de_lectura` cuando hay un hilo vivo; `leido_para_confirmar` no espera dos veces; `proponer` compara por (año, fecha) y distingue `sin_numero_en_la_malla`; `numeros_de_la_malla` junta los renglones del mismo número; `CARPETA_A_PAGADOR` y `PAGADOR_EN_LA_MALLA` (el Dispensario).
  - `index.html`: `loadContratos` conserva lo escogido en `#eps-sel` y `#h-eps`; `shareRender(soloEstado)` con las listas abiertas guardadas por `data-pagador`; aviso al tope de reintentos.
- `static/index.html`: un solo botón en el menú, con la tarjeta del share arriba. Tarifas (`#p-tarifas`) quedó dentro de `contratos-area`, que es la que se desplaza. `tab('tarifas')` lleva a contratos. Los botones mandan índices, nunca rutas, para que un nombre de archivo raro no rompa la pantalla. Solo se le muestran a `SUPER_ADMIN` y `COORDINADOR` (`_sharePuedeConfirmar`).
- Pruebas:
  - `tests/test_services/test_contratos_share.py`;
  - `tests/test_frontend/test_contratos_y_tarifas_una_pantalla.py`, que comprueba que tarifas cuelgue del área que se desplaza y que el auditor no reciba botones.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-13.
