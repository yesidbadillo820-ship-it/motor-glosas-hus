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
salieron con código de servicio y ninguno vacío. Las tres reglas quedaron
verificadas, y la pantalla y la consola dan el mismo archivo.

**La prueba más fuerte:** los **182 códigos** del DGH cuadran. Cada uno
quedó con tantas glosas como renglones tiene, y su glosa suma el 38 % de lo
facturado.

**La revisión independiente (dos revisores, el mismo día).** Uno rehízo el
cruce por su cuenta, sin mirar el bot, y llegó al **mismo código en los 626
renglones**. Otro buscó fallas del bot con lotes armados a propósito.

Entre los dos encontraron cosas que se corrigieron antes de guardar el bot.
**El archivo de OBJECIONES no cambió en nada**: solo la confianza y la hoja
REVISAR.

- **Un cruce solo por valor salía como ALTA, sin ir a REVISAR.**
  «RESONANCIA MAGNÉTICA DE CEREBRO» quedó en el contraste (GADOLINIO), que es
  el único renglón con ese valor, pero el nombre no coincide y se parece más a
  la resonancia de columna. Ahora, cuando el nombre no coincide, el cruce baja
  a MEDIA (regla 6). Si además el nombre apunta a otro servicio de la factura,
  va a REVISAR, y si el nombre es exacto y único, manda el nombre.
- **La cantidad no se usaba.** Coincide en 625 de los 626 renglones. Ahora
  desempata cuando el nombre no decide. Así se resolvieron, sin adivinar, el
  PARACETAMOL de 6 unidades (el único de 6 es el ACETAMINOFEN), el METAMIZOL
  de 2 (la DIPIRONA) y las salinas de 250 ml (la jeringa del mismo valor es de
  4 unidades).
- El único renglón con cantidad distinta (un CUIDADO INTRAHOSPITALARIO de 18
  días que FAMILIAR reporta como 1) ahora se avisa.
- Las glosas SA (seguimiento a los acuerdos) no se contaban como grupo.
- El aviso del lote decía «reparto parejo» también cuando la glosa era por el
  valor completo de cada servicio.

**Cómo quedó:** 481 ALTA, 140 MEDIA, 5 BAJA y ninguno sin cruce. Los 140 de
MEDIA son, casi todos, sinónimos de medicamento: van en MEDIA sin alerta.
**REVISAR quedó en 7**, todas con motivo real:

- la resonancia;
- el cuidado intrahospitalario (1 contra 18 días);
- **5 de SODIO CLORURO a $1.330**: la bolsa de 100 ml y la de 500 ml valen lo
  mismo y FAMILIAR las llama igual, así que no se puede saber cuál es cuál.
  Las cantidades sí cuadran: 3 y 2.

Se le volvió a mandar a Yesid la hoja CRUCE con esta REVISAR.

#### PENDIENTE

- **Para la respuesta a FAMILIAR (decisión de Yesid):** las dos facturas
  (HUS0000445807 por $17.699.396 y HUS0000464497 por $1.829.392) están
  glosadas por **todo su saldo**, con un solo código (SO4701) y el mismo
  texto genérico de «revisión preliminar… pendientes de verificación durante
  el proceso de conciliación». No es una glosa servicio por servicio: es un
  porcentaje parejo sobre toda la cuenta. Vale la pena mirarlo antes de
  responder.
- La lista de equivalencias de nombres (SODIO CLORURO = SOLUCIÓN SALINA,
  PARACETAMOL = ACETAMINOFÉN, METAMIZOL = DIPIRONA, COLECALCIFEROL =
  VITAMINA D3) sigue sin autorizar. Con ella, esos cruces pasarían de MEDIA a
  ALTA. Es un cambio en el motor que usan todas las entidades: no se toca sin
  el visto bueno de Yesid.
- El concepto de FAMILIAR es un párrafo largo, igual en los 626 renglones, y
  deja CRDOBSERV de hasta 887 caracteres. No está comprobado cuál es el
  límite del DGH para ese campo: si el cargue lo rechaza por largo, es eso.

#### LO QUE SIGUE

- Que Yesid suba a DGH `OBJECIONES_FAMILIAR_08102026.xlsx` (626 renglones,
  $19.528.788), después de mirar las 7 de REVISAR.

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
    1. El porcentaje deja un solo servicio (mismo nombre en el DGH, aunque sea
       bajo varios códigos): `_por_el_porcentaje()`. Es ALTA si el nombre
       coincide. Si no coincide, MEDIA (regla 6), y `_lo_que_dice_el_nombre()`
       pregunta al motor adónde apunta el nombre solo, con todos los renglones
       libres: si es exacto y único, manda el nombre; si apunta a otro
       servicio, `AVISO_NOMBRE_APUNTA_A_OTRO` → REVISAR.
    2. Varios servicios dan ese valor: `resolver_servicio()` solo entre ellos,
       con `_renglon_libre()` para no amontonar glosas en un renglón ya usado.
       Lo que el nombre no decide (o gana solo por la plata) se decide al final,
       con los firmes ya en su sitio: primero la cantidad (solo entre los
       libres), luego el renglón libre que da ese valor (`AVISO_RENGLON_LIBRE`).
    3. Sin porcentaje: el motor común contra toda la factura.
  - Regla 3: completa con un renglón libre de los que dan ese valor
    (`AVISO_COMPLETADO`, diciendo entre cuáles). Reemplaza la pista
    «empatan…» del motor, que miraba toda la factura y confundía.
  - Avisos: `AVISO_MAS_GLOSAS_QUE_RENGLONES`, `AVISO_CANTIDAD`, y
    `avisos_del_lote()`, que dice en pantalla cómo glosó FAMILIAR (y se calla
    cuando la glosa es por el valor completo de cada servicio).
  - `crotipobj_factura()` toma las dos primeras letras de cada código, igual
    que `verificar_reglas`; `GRUPOS_MANUAL` (con SA y DE) solo sirve para avisar
    de un código con forma rara.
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
