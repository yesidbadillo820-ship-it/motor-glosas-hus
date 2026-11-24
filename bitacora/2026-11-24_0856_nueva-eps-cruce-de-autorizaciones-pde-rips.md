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

#### PENDIENTE

- **El piloto en el PC con 3 facturas.** Es el único que dice si la tabla de los
  PDE de verdad se lee bien, porque la imagen de prueba era una captura de
  pantalla. Hasta entonces, el bot está probado con datos armados y con una
  sola imagen real.
- **Las 38 facturas completas**, después del piloto.
- **No se sabe todavía con qué código va la estancia en el RIPS.** En el PDE de
  prueba se usó S12101. Si el RIPS la trae con otro código (un CUPS de
  estancia, por ejemplo), el bot la marcaría «de otro servicio» aunque esté
  bien. El piloto lo muestra en la hoja SERVICIOS RIPS. Si pasa, se agrega la
  equivalencia con el dato real, no antes.

#### LO QUE SIGUE

- Fusionar el PR, correr `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd
  YA` (sesión normal, sin bots corriendo) y el piloto con `--limite 3`.
- Con el Excel del piloto: mirar contra los PDF dos o tres hallazgos y la
  columna CÓMO SE LEYÓ, y ajustar con lo que muestre.
- Después, las 38, con `--trabajadores 5`.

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
