### AXA COLPATRIA (SOAT) entra a la pantalla de Objeciones DGH (19-10)

**Lo que pasó.** Yesid pasó la glosa de AXA por el botón «Objeciones DGH» y no
la tomó: AXA no era una de las entidades que la pantalla conoce. Se hizo el bot
y **AXA es la entidad 14 del botón**.

**Cómo viene el archivo de AXA** (`GLOSA_AXA.xlsx`):

- La hoja GLOSA trae un renglón por cosa objetada, con el código del tarifario
  **SOAT** (39118, 21722, 777100…), lo cobrado, lo liquidado, la causal en
  palabras y el valor de la glosa.
- **No trae el código de glosa** (TA, SO, CL…).
- Los medicamentos (77705) y los materiales (77702) vienen en un solo renglón
  cada uno. Los ítems van en la hoja DETALLE ITEMS, con el precio al que AXA
  los reconoce.
- AXA parte cada cirugía en sus pedazos (cirujano, anestesiólogo, ayudante,
  sala, materiales). El DGH la tiene en un solo renglón.

**Lo que decidió Yesid** (en el chat, con las dos preguntas; quedó en el
registro como OT-05 y OT-06):

- **Los códigos de glosa:** la clasificación por causal que se le propuso.
- **Medicamentos y materiales, ítem por ítem, según lo que dice AXA.** En MVC,
  lo facturado menos lo que AXA dice que reconoce. Si no es pertinente, si va
  incluido o si va en los derechos de sala, el valor completo. Lo que AXA glosa
  de más no se carga: va como NO CUADRA, para aclararlo con AXA.

**Cómo se ubica cada renglón en el DGH, sin adivinar:**

- **Los pedazos de una cirugía** llevan el mismo texto y suman exactamente un
  servicio del DGH. La capsulorrafia: 39118 + 39105 + 14330 = $380.400 =
  831207A. La neurolisis: $441.700 = 042313. La reconstrucción vascular: cinco
  pedazos que suman $4.074.200 = 383802A.
- **La homologación oficial CUPS→SOAT**, que ya estaba en el repositorio:
  21722 = 879910, 21108 = 873444, 21106 = 873412, 19261 = 911003 y
  39145 = 890793. En todos, el valor cobrado cuadra.
- **El motor común**, por el nombre y el valor: la placa, los tornillos y la
  hemoclasificación.

**El lote del 19-10** (factura HUS0000554411):

- AXA glosó **$23.595.888**.
- El archivo de OBJECIONES carga **$19.694.585**, en 60 renglones, con
  CROTIPOBJ 2 (MIXTA). Ningún SLNSERPRO quedó vacío y ningún servicio quedó
  objetado por más de lo que vale en el DGH.
- **NO CUADRA por $3.901.303:**
  - **$3.182.183 en medicamentos.** AXA glosó $4.225.172, y los ítems que
    nombra dan $1.042.989 en el DGH. Todos los medicamentos de la factura
    juntos suman $1.914.968: la glosa de AXA es más que todo lo facturado en
    medicamentos.
  - **$719.120 en materiales.** AXA glosó $7.923.816, y los ítems que nombra
    dan $7.204.696.
- **REVISAR, 12 renglones:**
  - **Las 2 interconsultas del Art. 75** ($174.800). La factura tiene cuatro de
    $87.400 (anestesiología, cirugía general, ortopedia, urología) y AXA no
    dice cuáles. Quedaron en las dos primeras: hay que confirmarlas.
  - **El IOHEXOL que nombra AXA no está en la factura.** El DGH tiene
    IOBITRIDOL, otro medio de contraste.
  - **TRAMADOL 100 y ÁCIDO TRANEXÁMICO:** AXA los reconoce a un precio mayor
    que el facturado, así que no queda glosa.
  - **Las notas de la transcripción:** el «$118» del tramadol, que pudo quedar
    cortado; el texto del paracetamol, que habla de opioides; y los dos ítems
    del Art. 49 que venían pegados.
  - Los dos renglones de NO CUADRA.

**El lector del DGH:** el export de este lote trae la columna «SERVICIO DGH»,
en singular, y el lector no la conocía. Se iba por el CUPS y habría escrito
831207 donde el DGH tiene 831207A (DGH-13). Se agregó el nombre, sin quitar los
viejos.

**La revisión independiente (cuatro revisores, el mismo día).**

- **El archivo del lote salió bien.** Uno rehízo el cruce por su cuenta, sin
  mirar el bot, y llegó a los mismos 60 renglones, los mismos códigos y los
  mismos valores. Otro confirmó que los 11 códigos de glosa son exactamente los
  aprobados.
- **El bot tenía fallas que habrían salido en el próximo lote**, y los otros
  dos las sacaron con lotes armados a propósito. Se corrigieron todas, cada una
  con su prueba, sin que el archivo de este lote cambiara:
  - **Un ítem que la factura no tiene caía en otro parecido, como seguro.**
    TRAMADOL 50 se iba al de 100, y SOLUCIÓN SALINA 250 al de 100. Ahora, si
    las cifras de AXA no están en el nombre del DGH, es otro producto. Y si
    empatan productos distintos, no se carga.
  - **El cupo se repartía en el orden del archivo.** Un renglón dudoso le podía
    quitar el servicio a uno seguro. Ahora va primero lo seguro, y un dudoso
    cuyo servicio ya está ocupado se completa con otro de la factura (regla 3).
  - **Algunas MEDIA quedaban fuera de REVISAR.** Ahora todo lo que no es seguro
    va a REVISAR, con su porqué.
  - **Una causal fuera de la lista aprobada recibía igual un código.** Una
    estancia, por ejemplo, recibía CL5801. Ahora sale sin código y se avisa,
    como dice OT-05.
  - **Las cuentas del NO CUADRA.** Lo que no cabía se contaba dos veces, y al
    rebajar en proporción se perdía o se creaba un peso. Ahora el archivo más
    lo que no va da siempre lo que glosó AXA.
  - **La lectura.** El TOTAL con la factura repetida entraba como glosa, los
    ítems con la línea mala se pegaban a otra factura, la hoja de ítems con
    otro nombre no se leía y el código de glosa sucio pasaba tal cual.
  - **La pantalla** no reconocía el archivo con los nombres cortos de columna,
    y lo mandaba a SALUD TOTAL.
  - **El reporte de cruce (de todas las entidades)** decía «Revisar 8» con 12
    renglones en la hoja REVISAR. Ahora cuenta lo mismo.

**El archivo por el total de AXA (la tarde del mismo día).** Al ver el archivo,
Yesid dijo: «la glosa esta por 23.595.888 y el archivo que usted me entrego da
menos». Lo de más ya no queda como NO CUADRA: se completa con servicios de la
misma factura que tengan cupo, en este orden:

1. lo que queda de los ítems que AXA nombra;
2. los demás medicamentos o materiales;
3. lo que falte, en otros servicios.

Nunca se pasa el cupo de un servicio. Va en BAJA y a REVISAR. Quedó en el
registro como OT-06.

El archivo nuevo tiene **172 renglones y carga $23.595.888: cuadra.** Los 60 de
antes quedaron iguales, y REVISAR quedó en 122 renglones.

Los renglones completados llevan un CRDOBSERV corto («AXA glosó $X en
medicamentos y los ítems que nombra dan $Y: se completa en este servicio…»),
porque el texto entero del grupo pasaba de 2.000 caracteres (P-14).

#### PENDIENTE

- ~~SLNSERPRO de AXA sin comprobar (P-80).~~ El primer cargue lo contestó: los
  procedimientos van con el código SOAT. Ver
  `bitacora/2026-10-19_1453_axa-errores-del-primer-cargue-en-dgh.md`.
- **Para la respuesta a AXA (decide Yesid):** los $3.901.303 que AXA glosa de
  más de lo que el DGH tiene en los ítems que nombra ahora van en servicios que
  AXA no nombra (en REVISAR). Al responder, eso es lo que hay que defender o
  aclarar.
- La factura en el DGH suma $42.741.986 en el export, y AXA dice que vale
  $36.749.788. No se averiguó por qué: no cambia el archivo, pero conviene
  mirarlo antes de responder.

#### LO QUE SIGUE

- ~~Que Yesid confirme las 2 interconsultas y suba `OBJECIONES_AXA_19102026.xlsx`.~~
  Lo subió; los errores y el archivo corregido están en la nota de las 14:53.
  Con el código SOAT, las interconsultas van en un solo renglón (39140).

#### CHANGELOG

- **`tools/organizar_objeciones_axa.py`** (nuevo):
  - Lectura: `leer_axa()` (la hoja GLOSA por su nombre o sus columnas, y la de
    los ítems), `leer_detalle()`, `_pegar_items()` (por la línea; si no cuadra,
    sólo al ÚNICO renglón de grupo posible, y si no, aviso) e
    `items_del_texto()` para cuando no viene la hoja DETALLE.
  - Códigos: `codigo_de_glosa()` (sobre lo que AXA dice que objeta, sin el
    porqué), `causa_del_item()` y `CODIGO_DEL_ITEM`, con la clasificación
    aprobada. Una causal nueva sale sin código y se avisa.
  - En tres pasos (`construir_filas()`):
    1. Planear sin tocar el cupo: `_resolver_solo()` (la homologación de
       `app/data/cups_soat_homologacion.json.gz` al revés, y el motor común),
       `_pedazos_de_cirugia()` (sólo con los renglones que no se resolvieron
       solos) y `_planear_grupo()` con `servicios_del_item()`.
    2. El cupo, de lo más seguro a lo menos: `_asignar()` nunca pasa el cupo
       de un servicio (la clase `Servicio`, todos sus renglones juntos).
    3. Las filas, en el orden del archivo de AXA.
  - Lo que no cabe va al reporte como SIN CRUCE, con «NO VA EN EL ARCHIVO», y
    a `avisos_del_lote()` con la cifra.
- **`tools/_cruce_dgh.py`**: alias «SERVICIO DGH» de la columna del código, y en
  el RESUMEN del reporte, «Revisar N» cuenta lo mismo que la hoja REVISAR.
- **`app/services/objeciones_dgh_service.py`**: entidad `axa` (con los nombres
  cortos de columna en las señas) y armador `_filas_axa`. Al reconocer el
  archivo, una hoja llamada GLOSA va primero.
- **`static/index.html`**: la ayuda del botón nombra a AXA.
- **`docs/DECISIONES_DEL_AUDITOR.md`**: OT-05, OT-06 y P-80. DGH-06 y DGH-16
  pasan a 14 entidades.
- Pruebas:
  - `tests/test_tools/test_organizar_objeciones_axa.py`: 104 pruebas, con una por
    cada falla que encontró la revisión.
  - En `tests/test_services/test_objeciones_dgh_service.py`: que AXA se
    reconoce, que no le roba el archivo a ninguna otra entidad, y el lote de
    punta a punta.
  - En `tests/test_services/test_lo_que_no_es_objecion_no_entra_en_silencio.py`:
    AXA entra a la lista.
