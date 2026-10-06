### Devoluciones de NUEVA EPS: el bot AUDITAR_DEV_EPS llena el Excel nuevo (FEV, PDE, RIPS-JSON y SAT) (06-10)

**Qué pidió Yesid:** con el Excel `NUEVA_EPS_DEV.xlsx` (1.569 facturas de
septiembre, radicadas el 1-oct y devueltas el 2 y el 5-oct, en 159 envíos),
llenar desde las carpetas de radicación (`\\Prime\radicacion_2026\…`):
- **SOPORTES FEV (FACTURA):** todos los tipos y números de documento del
  paciente que traiga la factura, y su nombre completo;
- **SOPORTES PDE (AUTORIZACION):** tipo, número y todas las autorizaciones de
  cada servicio, separadas por «||»;
- **RIPS - JSON:** lo que se envió en el JSON;
- **AFILIACION POR SAT:** las autorizaciones tramitadas por SAT.

**Lo que se encontró:** ya existía un bot para esto, `AUDITAR_DEV_EPS.cmd`
(del 28-09), pero con el Excel nuevo no servía:
- buscaba una columna «FAC» que el Excel nuevo no trae, así que ni lo abría;
- escribía por posición fija: habría puesto el RIPS donde va el FEV, y la
  observación y las rutas encima del bloque RIPS y de la columna SAT;
- no leía el FEV: la factura en PDF iba revuelta con los soportes.

**Lo que se hizo (sin tocar el formato viejo, que sigue igual):**
- El bot reconoce solo el Excel nuevo y ubica cada columna **por su título**.
- Llena los cuatro bloques pedidos, con «||» cuando hay varios valores. No
  toca el bloque FACTURA DGH ni el Excel original: deja una copia
  `_AUDITADO`.
- Todo sale del **mismo envío en la carpeta de radicación**: FEV_, PDE_ y
  Rips_. Busca primero en el mes de radicación (octubre) y en el de la
  factura (septiembre). Si la factura está en dos envíos, gana el de la
  columna ENVIO.
- En rojo lo que no cuadra (documento del FEV o del PDE distinto al del JSON,
  autorizaciones distintas); en amarillo, el JSON con una autorización en
  null.
- Hojas nuevas:
  - **FUENTES:** de qué archivo salió cada dato, y lo que no cuadra;
  - **DETALLE:** los servicios del JSON;
  - **LEEME:** cómo se lee el archivo.
- Pregunta al arrancar **cuántas facturas**, para hacer una prueba primero.
  Guarda lo ya leído: volver a correrlo no repite el OCR.
- De paso, la búsqueda en el servidor: con 1.569 facturas, el bot probaba
  1.569 patrones contra cada archivo (horas). Ahora lee el número una vez y
  lo busca en una lista.

**Comprobado:**
- Las columnas se ubican bien en el Excel real de Yesid (K-M, N-P, Q-S y T).
- Una corrida completa sobre una copia de servidor armada a propósito con
  sus tres primeras facturas: cuadra, recién nacido con RC provisional, y
  factura en dos envíos.
- 12 pruebas nuevas; las 30 de antes siguen pasando.

**La primera corrida real (06-10, tarde).** Yesid lo corrió con las 1.569:
- Las halló todas en la carpeta de octubre.
- Calculaba de 1½ a 2½ horas: casi todos los soportes están escaneados y
  cada hoja se lee con OCR, de 3 a 5 segundos.
- La ventana se llenaba de avisos «cmsOpenProfileFromMem failed». Es un
  perfil de color dañado dentro del PDF; el texto se lee igual.
- En lo leído hasta ahí (300 lecturas), el PDE salía bien, pero **el bloque
  FEV salía vacío en todas**, y algún PDE escaneado salía sin autorización.

**Primer arreglo (PR #893):** lee varias facturas a la vez, una por núcleo
del PC y hasta 4 (medido con OCR de verdad: 24 PDF escaneados pasaron de
18,1 s a 6,6 s con tres a la vez); los avisos de MuPDF ya no salen; y lo leído
se guarda a medida que avanza. La batería completa sobre ese PR dio VERDE
(16.232 pruebas).

**Segundo arreglo, con el texto real de dos facturas y un PDE que mandó
Yesid (el PR de esta nota):**
- **El FEV.** La factura del DGH no escribe «CC 123…» como suponía el
  lector: escribe «Paciente» seguido del número, el nombre enseguida (en el
  mismo renglón si el PDF está escaneado, en el de abajo si tiene texto) y
  el tipo de documento **en palabras**, «CédulaCiudadanía», a veces varios
  renglones más abajo. Por eso salía vacío. Ahora lee esa forma y pasa la
  palabra a la sigla (CC). No toma al usuario del sistema («Usuario …»), ni
  a quien elaboró la factura, ni el pie «FIRMA Y HUELLA PACIENTE / AUDITOR».
- **El PDE.** El OCR del PC lee en inglés y escribe «Autorizacién» por
  «Autorización»: el bot no lo reconocía y ese PDE salía sin autorización.
  Ahora acepta la «ó» de cualquier forma, y sigue sin tomar los números que
  no son autorización (POSTVENTA, «Referencia - Cuenta Médica»).
- **Comprobado con ese texto real:** las dos facturas (una escaneada y otra
  con texto) salen con su cédula y su nombre completo, como en el PDF, y el
  PDE escaneado sale con su autorización y no con los otros dos números que
  trae. Con el código anterior, ese mismo texto daba vacío, que es lo que vio
  Yesid: el arreglo ataca la causa. El texto real no se guardó en el
  repositorio (tiene datos del paciente): las pruebas usan esa misma forma con
  datos cambiados.
- **El caché ahora guarda el texto de cada PDF,** no lo que el bot concluye
  de él. Si mañana hay que corregir otro lector, no se repite el OCR (antes,
  cada arreglo costaba otra vez la hora de OCR). Con el caché de la corrida
  real: relee todos los FEV (estaban vacíos) y, de los PDE, solo los que no
  tenían ninguna autorización; los demás se aprovechan.
- **Avisos nuevos:**
  - en rojo, el mismo número con otro tipo de documento (TI en el FEV y CC
    en el JSON, por ejemplo), que también es motivo de devolución;
  - en FUENTES, y contados al final de la ventana: el FEV donde no se halló
    al paciente y el PDE sin ninguna autorización; y «?» en el TIPO cuando el
    bot no reconoce la palabra;
  - al arrancar, con qué idioma lee el OCR.

**Lo que sigue sin comprobar (dicho tal cual):**
- De los tipos de documento en palabras, en una factura real solo se vio la
  cédula de ciudadanía. Los demás (TarjetaIdentidad, RegistroCivil,
  CertificadoNacidoVivo…) siguen la misma forma, pero falta verlos. Si sale
  uno distinto, queda «?» y lo dice FUENTES: no se inventa.
- Un PDE con varias autorizaciones, donde el OCR leyó bien unas y mal otras,
  si en la corrida anterior ya tenía alguna, no se relee. Para releer todo
  se borra el archivo `…_cache_lectura.json` (cuesta otra vez el OCR
  completo).

**Lo que no cuadra (aunque nadie lo preguntó):** el OCR del PC de Yesid
parece estar en inglés, sin el español: el texto trae «Afios» por «Años» y
«Direccién» por «Dirección». Lo más probable es que venga del propio bot:
cuando Tesseract no está, el `.cmd` lo instala en silencio, y así el
instalador deja solo el inglés. Es muy probable, pero no está comprobado en
el PC: al arrancar, la ventana del bot ya lo dice. Con el español, los
nombres con Ñ o tilde de los escaneados saldrían bien escritos.

**La segunda corrida real (06-10, noche), con el bot del PR #895:**
- La ventana confirmó que el OCR lee en inglés.
- Halló las 1.569 facturas. Tenía que leer 2.827 grupos de PDF, porque la
  corrida anterior se cortó temprano y solo dejó 307 PDE aprovechables.
- Hacia la lectura 100 salieron dos «MemoryError» en la ventana. El bot
  siguió.
- Con el comando que se le pasó, Yesid mandó la memoria del PC: 15,8 GB, de
  los que solo quedaban 2,9 GB libres. El bot usaba unos 2,7 GB: cada uno de
  los 4 lectores, unos 470 MB en Python y 200 MB en Tesseract.
- Medido aquí con Tesseract de verdad: una hoja carta gasta unos 220 MB por
  lector, y una hoja que el escáner declara cuatro veces más grande, 1,2 GB.
- Yesid, con razón: «un trabajo que era para ya se está convirtiendo en
  horas». Quedó así: **la corrida en marcha es la buena y se deja
  terminar**. El arreglo de memoria queda en el repositorio para la próxima,
  sin pedirle que pruebe otro bot hoy.

**El arreglo de memoria (el PR de esta parte):**
- La hoja se pasa al OCR en gris y con un tope de 2.500 píxeles por lado. La
  carta queda igual (2.200) y la gigante baja de 1,2 GB a unos 0,2 GB, con el
  mismo texto. En la prueba hasta salió mejor: a tamaño gigante, el OCR
  metía ruido.
- Cuántos PDF lee a la vez depende también de la memoria disponible: 700 MB
  por lector, sacados de lo que se midió en el PC.
- Una lectura donde el OCR falló, o el PDF no abrió, no se guarda: se usa en
  esa corrida, FUENTES lo dice, y la siguiente corrida la reintenta.
- Un texto guardado vacío (puede ser un OCR que falló en la corrida de hoy)
  se vuelve a leer.
- Un «MemoryError» en el OCR sale en una línea clara, no en 15 renglones.
- El `.cmd` propone el Excel de NUEVA EPS más reciente. Antes proponía
  «DEV SALUD TOTAL.xlsx», por ir primero en el abecedario, y Yesid tuvo que
  escribir la ruta a mano.
- **Sin comprobar:** el cálculo de la memoria en Windows. Se probó en Linux;
  si en Windows no se pudiera saber, el bot sigue con el cálculo por
  núcleos de antes. Lo mismo la búsqueda del Excel en el `.cmd`, que no se
  puede correr aquí.

**La tercera corrida y lo que faltaba (06-10, tarde):**
- Gerencia necesitaba el informe a las 3:30 y no salió a tiempo. Yesid,
  con razón: «soluciones, no problemas». La corrida con 4 lectores iba
  para más de una hora. Se cortó y se volvió a correr con el lector nuevo
  desde PowerShell, con `--trabajadores`:
  - con 7 a la vez (el PC tiene 8 procesadores), Tesseract se caía por
    memoria y dejaba abiertas ventanas de «Error de la aplicación» que
    trababan la corrida;
  - con 5 terminó en minutos, sin lecturas fallidas.
- Resumen de esa corrida: 1.569 facturas, 112 en rojo, 37 por SAT. Pero
  hubo **602 PDE sin autorización y 315 FEV con «?» en el tipo**. Yesid:
  «todo eso es problema de lectura». Era cierto:
  - **FEV:** el DGH también escribe `Cédula_Ciudadanía`, con guion bajo, y
    el OCR en inglés cambia letras: `Tarjetaldentidad`, `CéqulaCiudadania`,
    `Saivoconducto`;
  - **PDE:** había otra forma, «No. Autorización: (POS - 11587) P016 -
    317…», a veces con el «(POS» o la palabra deformados por el OCR.
- Con el arreglo, medido sobre el texto guardado de las 1.569:
  - FEV con «?»: de 315 a 1;
  - PDE sin autorización: de 602 a 73 (66 son soportes de SAT, que no la
    traen);
  - PDE con la misma autorización que el JSON: de 898 a 1.394.
- Quedan unas 92 facturas en rojo porque la autorización del PDE no es la
  del JSON. En 46 la diferencia es de una o dos cifras: lo más probable es
  que sea el OCR, pero puede ser un error de digitación. Se miran a ojo.
- **Lo que deja de lección:**
  - se probó con datos armados y no con un FEV real antes de la corrida
    grande;
  - el bot leía con 4 lectores en un PC de 8 procesadores;
  - los tiempos se calcularon por lo bajo.

#### PENDIENTE

- **El Excel ya se volvió a llenar con el lector corregido:** FEV con «?», 1;
  PDE sin autorización, 73 (4 sin PDE, 5 afiliaciones por SAT y unos 68 con
  el número ilegible a 200 dpi).
  - Corrección: antes se había dicho que 66 eran de SAT, y eran 5. Se
    habían contado mal.
  - Yesid pidió sacar los que faltan: se agregó `--ocr-fino`, que relee a
    300 dpi solo esos PDE.
  - Falta ver cuántos se recuperan en su PC. Los que tengan el número tapado
    o dañado seguirán sin salir, y FUENTES lo dice.
- **Mirar a ojo las ~92 facturas** cuya autorización del PDE no es la del
  JSON. En 46 la diferencia es de una o dos cifras.
- **La ventana «tesseract.exe – Error de la aplicación»** deja trabado al
  lector hasta que alguien le da Aceptar. Se puede evitar desde el bot
  (`SetErrorMode` en Windows), pero falta hacerlo y probarlo.
- **El español para el OCR** (lo decide Yesid): `spa.traineddata` en la
  carpeta `tessdata` de Tesseract (con administrador si está en Program
  Files). Se le ofreció que el bot lo baje solo. Costo: la siguiente corrida
  vuelve a pasar el OCR de todos los escaneados.
- **Datos reales en las pruebas del bot (desde el 28-09):**
  `tests/test_tools/test_auditar_dev_eps.py` trae el caso HUS532392 de la
  guía, con el nombre del bebé, sus documentos, el teléfono y el nombre del
  liquidador. Choca con la regla de no subir datos de pacientes. Cambiarlos
  por datos inventados es rápido. Borrarlos también del historial de git es
  otra decisión, y le toca a Yesid.

#### LO QUE SIGUE

- Revisar con Yesid el resumen final de la corrida y, solo si hace falta,
  completar lo que quedó vacío con el bot nuevo.

#### CHANGELOG

- **`tools/auditar_devoluciones_eps.py`**:
  - `detectar_formato_2026()` y `procesar_2026()`; `procesar()` elige el
    formato.
  - Lectores nuevos: `extraer_documentos_fev()`, `extraer_nombre_fev()` y
    `leer_fev()`.
  - Búsqueda en el servidor: `indexar_radicacion()` (por meses, con
    prioridad), `elegir_paquete()` (envío del Excel, mes de radicación,
    más archivos) y `_Cache` (`*_cache_lectura.json`).
  - `indexar_arbol()` usa `_facturas_en()`, con el mismo criterio que
    `_patron_factura()`.
  - En el índice, «fev» y «jsons» propios; el FEV sigue también en «otros»
    para el formato viejo.
  - El NIT de NUEVA EPS va en `_INSTITUCIONALES`.
  - Opción `--limite`; la base por defecto es `\\Prime\radicacion_2026`.
  - PR #893: `_leer_en_paralelo()` (procesos aparte, y si no se puede, uno
    por uno), `_cuantos_trabajadores()`, `_iniciar_trabajador()`,
    `_silenciar_mupdf()`; opción `--trabajadores`.
  - La factura del DGH: `_RE_PACIENTE_FEV`, `_pacientes_dgh()`,
    `_nombre_dgh()`, `_tipo_doc_dgh()` con `_TIPOS_DOC_FEV` (la palabra →
    la sigla); sin la palabra, el tipo del «CC 123…» con el mismo número.
  - `_RE_AUT` acepta «Autorizaci?n» con cualquier letra en la «ó».
  - `_NO_ES_PACIENTE` suma AUDITOR, LIQUIDACIÓN, FIRMA y HUELLA.
  - Lectura y extracción separadas: `_texto_fev()`/`datos_fev()` y
    `_texto_soportes()`/`datos_soportes()`; `leer_fev()` y
    `leer_soportes()` siguen igual por fuera.
  - Caché: guarda el texto con la llave `TEXTO-FEV@<idioma OCR>` /
    `TEXTO-PDE@…` (`_clase_lectura()`); `pde_anterior()` aprovecha el PDE del
    caché viejo que traía autorizaciones; descarta el FEV viejo; se guarda
    cada minuto y por archivo aparte (`os.replace`); un caché que no es un
    diccionario se ignora. Se retiran `LECTOR_FEV` y `LECTOR_PDE`.
  - `_tipos_por_numero()`: el mismo número con otro tipo, en rojo. Notas y
    conteos de FEV sin paciente, PDE sin autorización y tipo sin reconocer.
    Al arrancar dice el idioma del OCR. La hoja LEEME lo explica.
- **`tools/AUDITAR_DEV_EPS.cmd`**: copia embebida al día; pregunta la carpeta
  de radicación y cuántas facturas; PERMISOS.
- **`tools/README_AUDITAR_DEV_EPS.md`**: sección «Formato 2026», cómo se lee
  la factura del DGH y el OCR en español.
- **Pruebas** (`tests/test_tools/test_auditar_dev_eps.py`):
  `TestFormato2026` (9), `TestElPacienteDeLaFactura` (22),
  `TestVariasFacturasALaVez` (4), `TestLasAutorizacionesDelPdeEscaneado`
  (4), `TestElCacheGuardaElTexto` (4) y `TestLoQueNoCuadraOFaltaSeDice` (4).
  El fixture de la radicación usa la forma real de la factura del DGH, con
  datos cambiados. Son 31 casos nuevos (77 en total): con el código
  anterior fallan 29, y los otros 2 cuidan lo que ya funcionaba.
- **Memoria (06-10, noche):**
  - `_ocr_pagina()`: en gris, sin pasar por PNG, con tope `_MAX_LADO_OCR`
    (2.500 px); devuelve None si el OCR falla.
  - `_texto_pdf(..., fallas)`, `_texto_fev()` y `_texto_soportes()` anotan lo
    que no se pudo leer.
  - `_leer_trabajo()` entrega también lo que falló y no se cae con un PDF
    dañado.
  - `procesar_2026()` no guarda en el caché lo que falló (`incompletas`) y
    vuelve a leer los textos guardados vacíos.
  - `_memoria_libre_mb()` (Windows: la física disponible y lo que queda por
    comprometer; Linux: MemAvailable); `_cuantos_trabajadores()` usa
    `_MB_POR_LECTOR` (700).
  - `_aviso_de_hilo()`: el MemoryError en una línea.
  - `.cmd`: el Excel más reciente, primero el de NUEVA EPS, sin `_AUDITADO`
    ni `~$`.
  - Pruebas: `TestLaMemoriaDelPc` (9 casos).
- **Lectura, con el texto real de las 1.569 (06-10, tarde):**
  - `_RE_POS` y `_RE_NUM_AUT`: la otra forma del PDE («(POS - 11587) P016 -
    …»), aunque el OCR deforme el «(POS»;
  - `extraer_autorizaciones()` junta las dos formas, en orden y sin repetir;
  - `_TIPOS_DOC_FEV` con `_SEP_TIPO` (espacio o guion bajo) y lo que cambia el
    OCR: I/l/1, d/q, l/i;
  - pruebas: 10 tipos más como venían, 9 renglones reales de PDE y uno con
    números que no son autorización.
- **Relectura fina (06-10, tarde):**
  - `--ocr-fino`: los PDE sin autorización (que no son de SAT) se releen a
    300 dpi, con hasta 4 hojas y el tope `_MAX_LADO_OCR_FINO` (3.600 px);
  - el texto se guarda con la llave `TEXTO-PDE-FINO@…` y se suma al de 200
    dpi;
  - `_RE_CIFRAS_PARTIDAS`/`_pegar_cifras` juntan el número que el OCR partió
    con espacios, pero no una fecha;
  - pruebas: `TestLaLecturaFinaDeLosPdeSinAutorizacion` y la del número
    partido.
