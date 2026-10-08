### FAMILIAR entra a la pantalla de Objeciones DGH (08-10)

**Lo que pasó.** Yesid pasó el consolidado de FAMILIAR por el botón
«Objeciones DGH» y no lo tomó: «No reconozco de qué entidad es este
archivo». Estaba bien que no lo tomara, porque FAMILIAR no era una de las
entidades que la pantalla conoce. Así no armó un archivo con el lector
equivocado. Se hizo el bot y **FAMILIAR es la entidad 13 del botón**.

**Cómo viene el archivo de FAMILIAR:** seis columnas (FACTURA, NOMBRE, CANT,
VALOR_GLOSA, COD_GLOSA, CONCEPTO). No trae el código del servicio, solo el
nombre, con la categoría pegada: «POS-CONSULTA DE URGENCIAS…»,
«Materiales e Insumos-CATETER INTRAVENOSO 22». En los medicamentos trae
apenas el genérico y un código propio de FAMILIAR: «POS-TRAMADOL-COLFF004-0-176».
La cantidad a veces viene con la unidad: «2 (UN: 176)».

**Lo que se descubrió y permitió cruzar sin adivinar:** FAMILIAR glosó **el
saldo entero de cada factura** y lo repartió **al 38 % de cada renglón**.
Cada glosa es exactamente el 38 % de un renglón del DGH, al peso, en los 626
renglones. Con eso:

- **389 renglones** quedaron identificados solo por el valor: un único
  servicio de la factura da esa cifra.
- Los demás los desempató el nombre, buscando solo entre los servicios que
  dan ese valor.
- Cada glosa ocupa **un renglón distinto** del DGH. Cuando el mismo servicio
  aparece con el mismo valor bajo dos códigos (POTASIO CLORURO, una vez como
  211363-3 y dos como 19939225-1), las glosas se reparten una por renglón.

**El lote del 08-10:** 2 facturas, **626 renglones, $19.528.788**. Los 626
salieron con código de servicio y ninguno vacío. Confianza: 550 ALTA, 62
MEDIA, 14 BAJA, ninguno sin cruce. Las tres reglas quedaron verificadas, y
la pantalla y la consola dan el mismo archivo.

**La prueba más fuerte:** los **182 códigos** del DGH cuadran. Cada uno
quedó con tantas glosas como renglones tiene, y su glosa suma el 38 % de lo
facturado.

**Las 14 de REVISAR** son el mismo medicamento con otro nombre, y todas
quedaron en el servicio correcto:

- 11 «SODIO CLORURO»: en el DGH, SOLUCIÓN SALINA NORMAL en bolsas de 100,
  250 y 500 ml. Las de 100 y 500 ml valen lo mismo y FAMILIAR las llama
  igual, así que cuál glosa va a cuál no se puede saber. Las cantidades sí
  cuadran: 3 y 2.
- 2 «PARACETAMOL»: en el DGH, ACETAMINOFÉN.
- 1 «METAMIZOL»: en el DGH, DIPIRONA. El motor común la ponía en la
  CEFAZOLINA, que ya tenía su glosa; ahora los cruces que ganan solo por el
  valor esperan a que los firmes tomen su renglón.

#### PENDIENTE

- **Para la respuesta a FAMILIAR (decisión de Yesid):** las dos facturas
  (HUS0000445807 por $17.699.396 y HUS0000464497 por $1.829.392) están
  glosadas por **todo su saldo**, con un solo código (SO4701) y el mismo
  texto genérico de «revisión preliminar… pendientes de verificación durante
  el proceso de conciliación». No es una glosa servicio por servicio: es un
  porcentaje parejo sobre toda la cuenta. Vale la pena mirarlo antes de
  responder.
- La lista de equivalencias de nombres (SODIO CLORURO = SOLUCIÓN SALINA,
  PARACETAMOL = ACETAMINOFÉN, METAMIZOL = DIPIRONA) sigue sin autorizar. Con
  ella, estas 14 saldrían de REVISAR. Es un cambio en el motor que usan
  todas las entidades: no se toca sin el visto bueno de Yesid.

#### LO QUE SIGUE

- Que Yesid suba a DGH `OBJECIONES_FAMILIAR_08102026.xlsx` (626 renglones,
  $19.528.788), después de mirar las 14 de REVISAR.

#### CHANGELOG

- **`tools/organizar_objeciones_familiar.py`** (nuevo):
  - Lectura: `leer_familiar()`, `partir_nombre()` (categoría y servicio, sin el
    código de medicamento), `cantidad()` («2 (UN: 176)» → 2) y
    `codigo_glosa()`.
  - Porcentaje: `porcentaje_de_la_factura()` mide el porcentaje parejo, primero
    como total glosado ÷ total facturado, redondeado a un porcentaje limpio, y si
    no, el que más se repite sin empate. Solo se usa si explica el 90 % de las
    glosas de la factura.
  - Caminos en `construir_filas()`:
    1. El porcentaje señala un solo código: ALTA.
    2. Varios códigos dan ese valor: `resolver_servicio()` solo entre ellos,
       con `_renglon_libre()` para no amontonar glosas en un renglón ya usado.
       Los que ganan solo por el valor se deciden al final, sobre los renglones
       libres (`AVISO_RENGLON_LIBRE`).
    3. Sin porcentaje: el motor común contra toda la factura.
  - Regla 3: completa con un renglón libre de los que dan ese valor
    (`AVISO_COMPLETADO`, diciendo entre cuáles). Reemplaza la pista
    «empatan…» del motor, que miraba toda la factura y confundía.
  - Avisos: `AVISO_MAS_GLOSAS_QUE_RENGLONES`, y `avisos_del_lote()`, que dice en
    pantalla cómo glosó FAMILIAR.
- El lector sigue la regla del 06-10 de los demás bots: el renglón TOTAL del
  pie no entra y una fila con valor pero sin factura se anota en `omitidos`;
  la pantalla y la consola lo dicen con la cifra (`avisos_de_omitidos`).
- **`app/services/objeciones_dgh_service.py`**: entidad `familiar` (señas
  FACTURA, NOMBRE, CANT, VALOR_GLOSA, COD_GLOSA, CONCEPTO), armador
  `_filas_familiar` (pasa los avisos del lote a la pantalla) y rama de
  `escribir_objeciones`.
- **`static/index.html`**: la ayuda del botón nombra a FAMILIAR.
- Pruebas:
  - `tests/test_tools/test_organizar_objeciones_familiar.py`: 40 pruebas.
  - En `tests/test_services/test_objeciones_dgh_service.py`: que FAMILIAR se
    reconoce, que no se queda con el archivo de ninguna de las otras 11
    entidades, y el lote de punta a punta.
  - En `tests/test_services/test_lo_que_no_es_objecion_no_entra_en_silencio.py`:
    FAMILIAR entra a la lista de entidades (TOTAL y fila sin factura).
