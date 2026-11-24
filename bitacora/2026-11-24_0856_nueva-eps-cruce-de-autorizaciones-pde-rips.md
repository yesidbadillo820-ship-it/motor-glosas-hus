### NUEVA EPS: las autorizaciones del PDE contra el RIPS, servicio por servicio (24-11)

**El pedido (24-11-2026).** Yesid mandó 38 facturas de NUEVA EPS y la imagen de
un PDE («AUTORIZACIÓN DE SERVICIOS», No Autorización (POS - 13484)
P016-322478283, código 881332, cantidad 1, ecografía de vías urinarias):

> «si esta el numero de autorización como en la imagen, compararlo con lo que
> se tiene en el rips y que la autorizacion concuerde con la del servicio,
> porque por ejemplo hay vecess que dan 5 dias de estancia pero dan 3 dias con
> un coodigo de autorizacion y dan 2 con otro numero pero en los rips solo
> colocan el de un solo codigo [...] tambien por eso le paso esa imagen porque
> como se ve algunos servicios son con OCR entonces para tener en cuenta que
> toca hacer una buena busqueda»

Las facturas son HUS561042, HUS562297, HUS562784, HUS562824, HUS562961,
HUS563031, HUS563941, HUS563996, HUS564073, HUS564534, HUS565017, HUS565133,
HUS565322, HUS565467, HUS565621, HUS565732, HUS565826, HUS566053, HUS566182,
HUS566471, HUS566625, HUS566715, HUS567214, HUS567320, HUS567362, HUS567929,
HUS568173, HUS568411, HUS569217, HUS569392, HUS569430, HUS569436, HUS571843,
HUS572821, HUS573453, HUS574287, HUS575718 y HUS575921. Las carpetas son
todas las de `\\Prime\radicacion_2026`.

**Lo que se hizo.** Un bot nuevo, `tools/cruzar_autorizaciones_eps.py`. Por cada
factura:

- busca el paquete en la radicación, con el mismo buscador de AUDITAR_DEV_EPS;
- lee el RIPS (JSON) y el PDE hoja por hoja;
- de cada autorización del PDE saca **qué autoriza** (la tabla CODIGO / CANT /
  DESCRIPCION) y lo compara con cada servicio del RIPS, por código y cantidad.

Deja un Excel con las hojas RESUMEN, HALLAZGOS, SERVICIOS RIPS, AUTORIZACIONES
PDE y LEEME. En rojo:

- la cantidad mayor a la autorizada. Es el caso de los 5 días, y el detalle lo
  dice así: «El RIPS cobra 5 con la 322000111, y en el PDE esa autorización es
  por 3. El resto está autorizado con la 322000222 (2), que el RIPS no usa para
  este código»;
- la autorización del PDE que el RIPS no usa;
- la del RIPS que no está en el PDE;
- la que es de otro servicio;
- el PDE de otro paciente.

En amarillo, para mirar a ojo: la autorización «parecida», la tabla que no se
leyó y lo que no se pudo verificar. La guía completa está en
`tools/README_CRUZAR_AUTORIZACIONES_EPS.md`.

**La búsqueda con OCR: lo que se midió hoy.** Aquí se instaló Tesseract en
inglés, igual que en el PC, y se probó con la imagen de Yesid y con una hoja de
la misma forma, escaneada de prueba.

- **Con la imagen real, la lectura de siempre no sacaba el número.** El
  resaltador encima lo volvía basura: «porgeanza radia», o el número con
  «12» o «18» pegados detrás, que lo dejaban corrido (247828318 en vez de
  322478283).
- **Ahora se busca en la hoja el número que trae el RIPS**, aunque el OCR le
  cambie cifras por letras (B por 8, S por 5) o le pegue basura. Nunca cambia
  una cifra por otra, para no confundir dos autorizaciones seguidas (la de 3
  días y la de 2).
- **Con la tabla de un solo renglón, la lectura automática la partía por
  columnas** y perdía la cantidad. Por eso la primera lectura es ahora «una
  columna» (200 dpi), que sí la leyó.
- **Los PDE donde falta algo se releen solos de dos formas más:**
  - 300 dpi en bloque, la única que sacó el número de la imagen real;
  - la automática del 06-10.

  De cada hoja se usa el número de la lectura que lo halló y la tabla de la
  que la leyó.
- **Con la imagen real, el número ya sale.** La tabla no, porque en la captura
  la letra mide unos 5 píxeles. Eso solo lo resuelve el piloto con los PDE de
  verdad.
- **Un número que difiere en una o dos cifras del RIPS va en amarillo
  («parecida»)**, no en rojo. El 06-10, 46 de las 92 diferencias eran así, casi
  todas del OCR.

**Pruebas.** Del bot nuevo, 64; del bot de devoluciones, 108. Las 172 pasan.
Una de ellas corre todo el camino con Tesseract sobre un PDE escaneado de
prueba con los 5 días partidos en 3 y 2, y da el rojo con su explicación. Se
salta en un equipo sin Tesseract. No se usó IA de pago: es solo lectura de PDF
y OCR.

**Lo que atajó el semáforo.** La primera corrida completa dio ROJO por una
sola prueba: la guardia de que los números se leen en un solo sitio
(`tools/_dinero.py`). El bot nuevo y el de devoluciones traían su propia forma
de leer la cantidad. La regla existe porque llegaron a convivir diez copias y
cuatro estaban mal. Se corrigió:

- la cantidad del PDE se lee con `_dinero.a_numero`;
- la del RIPS ya viene como número en el JSON, así que no necesita lector;
- la función que solo muestra la cantidad dejó de convertir números.

El CI de GitHub, en cambio, salió rojo en todo sin alcanzar a correr: no tiene
minutos, y en `motor-glosas` pasa igual con todas las fusiones de hoy. Se dejó
dicho una vez en el PR #1263.

El #1263 se fusionó antes de que llegara el arreglo de la guardia, que entró
con el #1264. El semáforo completo sobre `motor-glosas`, ya con los dos, dio
VERDE: 32.270 pruebas.

**La corrida real de las 38 facturas (24-11).** Yesid corrió las 38 en el
PC y subió el Excel y lo leído del OCR. Las 38 se hallaron en la radicación,
pero el resultado casi no servía:

- solo 3 en OK;
- 51 avisos de «no se leyó qué autoriza»;
- varios rojos falsos.

Con el texto que había sacado el PC salieron las causas:

- **El PDE viene de tres formas, y el bot solo conocía una.**
  - La forma nueva, en PDF con texto, pone el código, la cantidad y la
    descripción cada uno en su renglón.
  - Las estancias no traen tabla: lo dicen en una frase, «Estancia de 10 día
    por INTERNACIÓN … [129A02]».
- **El OCR, y también la capa de texto que deja la aplicación de escaneo, daña
  el código pero no la descripción:** «820344» por 890344, «E9224» por 890247.
- **Leída desde arriba de la hoja, la tabla tomaba basura:**
  - el NIT del hospital («900006037 × 4»);
  - el diagnóstico;
  - el valor de la lista de chequeo («S101 × 500»);
  - el código de la EPS («EPS037»);
  - un nombre de archivo («438101») tomado por número de autorización.

Se arregló todo:

- el bot lee las tres formas;
- reconoce el servicio por su descripción con el catálogo CUPS del motor, sin
  confundir los parecidos (pediatría y psiquiatría, endocrinología y
  endocrinología pediátrica);
- lee la tabla solo debajo de su encabezado;
- la misma autorización impresa varias veces no suma días;
- los servicios sin autorización que el PDE tampoco trae se cuentan aparte, y
  los insumos cobrados con la autorización del procedimiento van en amarillo
  (P-248).

Corrido aquí con lo que ya había leído el PC, sin repetir el OCR, el resultado
es:

- **18 facturas en OK**, 6 para mirar a ojo, 13 con hallazgos y 1 sin verificar.
  La sin verificar es HUS575718: su PDE no trae el número del RIPS en ninguna
  hoja.
- **«No se leyó qué autoriza» bajó de 51 a 1.**
- **Los días de estancia partidos, el caso de Yesid, aparecen en 6 facturas.**
  Por ejemplo, en HUS568173 el RIPS cobra 6 días con la 324990259, que autoriza
  1; los otros 5 están autorizados con la 325560014, que el RIPS no usa.
  - En HUS575921, los 3 días de cuidado básico neonatal (120B01) se cobraron
    con la 327461309, que es la de cuidado intensivo; la de los 3 días es la
    327461310.
- **Los 36 rojos se revisaron contra el texto del PDE.**
- **Los 12 servicios reconocidos por su descripción eran los del RIPS.**
- **Dos pruebas de sabotaje** (quitar el freno de los nombres parecidos y bajar
  la tolerancia) las atajaron las pruebas nuevas.

El semáforo completo dio VERDE: 32.287 pruebas. Esta segunda vuelta entró con
el PR #1265, que Yesid fusionó el 24-11 a las 10:07. El CI de GitHub volvió a
caerse sin correr: sus trabajos no tuvieron máquina (`runner_id: 0`).

**La corrida oficial en el PC (24-11).** Yesid corrió las 38 con la versión del
#1265 y subió el Excel y lo que leyó el OCR. Solo HUS569217 pidió OCR nuevo, en
sus dos relecturas. El resultado salió igual, factura por factura, a lo que había
dado aquí con lo leído:

- 18 en OK, 6 para mirar a ojo, 13 con hallazgos y 1 sin verificar;
- 44 renglones en HALLAZGOS;
- 1.175 servicios sin autorización ni en el RIPS ni en el PDE.

Se revisaron contra el texto del PDE los que quedaban en duda:

- **HUS564534:** el «880344 x ?» es el mismo 890344, leído mal en la copia
  escaneada de la misma autorización. El hallazgo queda: se autorizó control por
  endocrinología (890344) y se cobró la de primera vez (890244).
- **HUS562824:** el renglón de la tabla no se lee en ninguna de las tres
  lecturas. Queda para mirar a ojo.
- **HUS565621:** la cantidad sale ilegible («js»). Queda para mirar a ojo.
- **HUS575718:** el PDE no trae la autorización. Trae dos solicitudes del
  hospital («SOLICITUD DE AUTORIZACIÓN DE SERVICIOS DE SALUD», estancia del 08-10
  al 14-10 y del 08-10 al 11-10) y los correos con que se mandaron a NUEVA EPS.
  No trae la respuesta con la 327605783, ni ningún número de esa serie.

**Las dos decisiones.** Yesid contestó: a P-248 «si», y a P-249 «hallazgo».
Quedaron como CA-01 y CA-02, en la sección 5.15 de
`docs/DECISIONES_DEL_AUDITOR.md`. CA-02 no cambia el bot: ya lo ponía en rojo.

Ese mismo día, otra sesión había anotado una P-248 para otra pregunta, la del XML
de la factura. Las dos se fusionaron (#1265 y #1266), y en `motor-glosas` quedó
el número repetido, con la prueba del registro en ROJO. Al pasar las dos de la
sección 7 a CA-01 y CA-02, P-248 quedó solo para la pregunta del XML, y la de la
otra sesión no hubo que tocarla.

**Tres arreglos del informe, con lo que mostró la corrida oficial:**

- cuando el PDE trae solo la solicitud de autorización, la nota y el detalle lo
  dicen. Antes decían «escaneo borroso o número tapado», y el PDE se leía bien;
- la cantidad de un hallazgo que junta renglones repetidos ahora es la suma. En
  HUS565621 decía 1 al lado de «El RIPS cobra 4»;
- la autorización sin tabla leída deja la cantidad vacía. En HUS568411 decía 0.

Pasado por lo que leyó el PC, el código nuevo cambia solo esos 3 renglones de
los 44. Tres pruebas de sabotaje (quitar cada arreglo) las atajaron las pruebas
nuevas. Pruebas del bot: 86.

El semáforo completo dio VERDE: 32.334 pruebas, ya con el #1266 de la otra sesión.
Esta tercera vuelta entró con el PR #1267, que Yesid fusionó el 24-11 a las
10:46. El CI de GitHub volvió a caerse sin máquina; se dejó dicho una vez en el
PR.

#### PENDIENTE

- **Revisar contra los PDF lo que dejó el Excel oficial del 24-11:** los 13 con
  hallazgos y los 6 para mirar a ojo. Lo hace el área. Lo que haya que corregir
  en el RIPS se corrige antes de radicar.
- **HUS575718:** falta la autorización de NUEVA EPS (la 327605783) en el
  soporte. Solo están las solicitudes del hospital.

#### LO QUE SIGUE

- Correr `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión
  normal, sin bots corriendo), para que el PC tenga el #1267. Para las 38 de
  hoy no hace falta volver a correr: el Excel oficial sirve, y lo único que
  cambia son esos 3 renglones.
- El próximo lote de NUEVA EPS ya sale con esta versión.

#### CHANGELOG

- `tools/cruzar_autorizaciones_eps.py` (nuevo):
  - `leer_autorizaciones_pde(texto, esperadas, otras)`: autorización por hoja,
    con la tabla atada a la última autorización nombrada antes de ella;
  - `menciones_de` y `_patron_tolerante`: búsqueda de los números del RIPS
    tolerante a letras y basura, sin cambiar cifras;
  - `_lo_mejor_de_la_hoja`: mezcla de lecturas por hoja, sin mezclar cuando
    hay varias autorizaciones;
  - `cruzar`: estados por servicio, cantidades por (autorización, código),
    «parecida» con `cifras_distintas` ≤ 2 (sin contar las que el RIPS usa tal
    cual), autorización sin usar contada por código;
  - `LECTURAS`: NORMAL 200 dpi `--psm 4`; relecturas FINA 300 dpi `--psm 6` y
    AUTO 200 dpi `--psm 3`;
  - hasta 100 hojas con OCR por PDF; caché por lectura; `--sin-relectura`;
  - `_cantidad` lee con `_dinero.a_numero`; `_num` solo formatea (guardia de
    `tests/test_tools/test_un_solo_lector_de_pesos.py`).
- `tools/auditar_devoluciones_eps.py`: cambios compatibles, que no alteran lo
  que ya hacía:
  - `_ocr_pagina` y `_texto_pdf` aceptan `config` (el modo solo se pasa si
    viene);
  - `_texto_pdf` acepta `separador`;
  - `leer_rips` agrega cantidad, nombre y fechas de cada servicio. La
    cantidad (`_cantidad_json`) se toma como número del JSON, sin lector de
    pesos;
  - `autorizaciones_en` devuelve dónde está cada número;
  - `_leer_en_paralelo` acepta otro lector.

  La copia dentro de `AUDITAR_DEV_EPS.cmd` se regeneró, con CRLF.
- `tests/test_tools/test_cruzar_autorizaciones_eps.py` (nuevo, 64 pruebas, sin
  datos de pacientes reales).
- `tools/README_CRUZAR_AUTORIZACIONES_EPS.md` (nuevo) y una línea en
  `tools/README_AUDITAR_DEV_EPS.md`.

Segunda vuelta (24-11), con lo que mostró la corrida real:

- `tools/cruzar_autorizaciones_eps.py`:
  - `filas_de_tabla`: lee la forma vieja (en renglón), la nueva (en columna:
    «Código / Cantidad / Descripción Servicio») y la frase de la estancia
    (`_RE_ESTANCIA`). Solo lee debajo del encabezado (`_fin_de_cabecera`: dos
    de las tres palabras en cuatro renglones). Termina en el pie (`_RE_PIE`) o
    en el título del formulario (`_RE_ES_AUTORIZACION`). Toma hasta tres
    renglones de descripción;
  - `_fila` descarta los números de 7 cifras (teléfono), los de 9 o más (NIT,
    documento), el código de la EPS y los institucionales;
  - `menciones_de` solo toma números de 9 cifras;
  - la hoja con la etiqueta y sin número abre otra autorización;
  - `_agregar` no repite el mismo (código, cantidad);
  - `describe`: reconoce el servicio por su descripción. Busca en los
    catálogos de `app/data` (`cups_soat_homologacion.json.gz`,
    `tarifas_propias_hus.json.gz`) y en el nombre del RIPS:
    - distancia de Sellers;
    - tope `max(2, largo // 8)`;
    - freno de los hermanos: los nombres que empiezan igual en sus primeros
      15 caracteres;
  - `cruzar`:
    - estados nuevos, los dos en amarillo: `INSUMO_CON_OTRA` y
      `CANTIDAD_SIN_LEER`;
    - «sin autorización» es hallazgo solo si el PDE trae una para ese
      código;
    - la del PDE sin usar que difiere en una cifra de una usada, y termina
      igual, pasa a «parecida»;
  - `correr`: nota cuando ninguna hoja trae el número del RIPS;
  - Excel:
    - RESUMEN tiene la columna «SIN AUTORIZACIÓN (EL PDE TAMPOCO LA TRAE)»;
    - AUTORIZACIONES PDE muestra «820344 (es el 890344, por la
      descripción)»;
    - LEEME, al día.
  - Las claves del caché no cambiaron: la corrida nueva usa lo ya leído en el
    PC.
- `tests/test_tools/test_cruzar_autorizaciones_eps.py`: de 64 a 81 pruebas,
  con las formas reales del PDE armadas sin datos de pacientes.
- `tools/README_CRUZAR_AUTORIZACIONES_EPS.md`: secciones «Las formas del PDE»
  y «Reconocer el servicio por su descripción», y la tabla de hallazgos al día.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-248 y P-249, en la sección 7.

Tercera vuelta (24-11), con lo que mostró la corrida oficial:

- `tools/cruzar_autorizaciones_eps.py`:
  - `_RE_SOLICITUD` y la constante `SOLO_SOLICITUD`: si no se leyó ninguna
    autorización y el PDE trae el título «SOLICITUD DE AUTORIZACIÓN DE
    SERVICIOS», la nota y el detalle lo dicen;
  - `cruzar(..., sin_verificar="")`: el porqué de «no se pudo verificar».
    Por defecto es `SIN_PDE_LEIDO`;
  - al juntar hallazgos repetidos se suma la cantidad;
  - una autorización sin tabla leída lleva la cantidad en `None`, no en 0;
  - LEEME, al día.
- `tests/test_tools/test_cruzar_autorizaciones_eps.py`: de 81 a 86 pruebas.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-248 y P-249 salen de la sección 7, como
  CA-01 y CA-02 en la sección 5.15 nueva. Con eso se va el P-248 repetido de
  `motor-glosas`.
- `tools/README_CRUZAR_AUTORIZACIONES_EPS.md`: CA-01 y CA-02, el aviso de la
  solicitud y lo probado en la corrida oficial.
