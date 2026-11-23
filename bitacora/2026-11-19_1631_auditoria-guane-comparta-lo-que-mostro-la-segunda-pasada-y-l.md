### Auditoría Guane / Comparta: lo que mostró la segunda pasada y la versión 4 de la lectura (19-11)

**La segunda pasada corrió en el PC** (19-11, 15:54, versión 3). Releyó 1.028 páginas en
unos 8 minutos: las 898 ilegibles y 130 sin clase con texto malo. Lo que mostró, todo
preliminar:
- **19 quedaron con texto:** 12 estaban giradas y 5 las leyó el modelo best.
- **Casi ninguna de las ilegibles tiene texto que leer:**
  - 53 quedaron en blanco;
  - 842 quedaron con tinta y sin texto. De esas, 662 tienen entre 0,05 % y 0,2 % de
    tinta, que suele ser una hoja con motas del escáner o una marca pequeña. 176 tienen
    entre 0,2 % y 0,5 %, que suele ser una firma o un sello, y 4 tienen más.
  - Lo que de verdad hay que mirar a mano son unas 180 páginas, no 898. Es una medida de
    la tinta: falta que Yesid abra unas cuantas.
- **114 sin clase no mejoraron.**
- **Por factura, con las clases de la versión 2:**
  - 344 traen registros clínicos;
  - 12 traen un «recibido del usuario»;
  - 15 traen una solicitud de autorización y 29 una autorización.
- **Frente a lo que dijo Comparta:** de las 723 donde dijo «no se aportó nada», 274 traen
  registros clínicos, con $17.644.401 reclamados.
- **El cruce de las 16:03** confirmó que los 20 PDF vacíos son del lote de noviembre de
  2021. Las 20 facturas tienen otro PDF con contenido.
- **Dos cifras de ese resumen engañaban:**
  - «calidad mala: 986» contaba también las páginas sin texto;
  - «faltan: 1» era un PDF sin páginas que ya se había leído.

El detalle está en `docs/AUDITORIA_GUANE_COMPARTA.md`.

**La herramienta, versión 4.** No repite el OCR: sale del texto y la tinta guardados, y se
recalcula sola al correrla.
- **Las «casi en blanco» van aparte.** Una página sin texto con 0,05 % a 0,2 % de tinta
  queda «casi en blanco (motas o una marca pequeña)». «Para mirar a mano» queda para las
  de 0,2 % o más. Si Yesid ve firmas en las casi en blanco, se baja el umbral y las
  páginas cambian solas.
- **El tipo de PDF de cada factura** (lo propuso Claude):
  - con soportes de la atención: registros clínicos, órdenes, resultados o el recibido
    del usuario;
  - solo papeles administrativos: afiliación, identidad, autorización, RIPS, listados;
  - solo el cobro;
  - nada que se reconozca.

  Al lado va cuántas páginas quedan por mirar en cada factura. El resumen lo cruza con
  lo que dijo Comparta, con la plata reclamada de las que traen soportes.
- **La calidad del OCR solo cuenta las páginas con texto.**
- **Un PDF sin páginas cuenta como leído.**
- **El resumen cabe en la pantalla del PC,** de unas 100 columnas. La tabla por año del
  cruce también.

Se probó con una base hecha por la versión 3 y el OCR de verdad, en el contenedor. Al pasar
a la 4 sin releer nada:
- la hoja con motas pasó de «para mirar a mano» a «casi en blanco»;
- la blanca siguió en blanco;
- la de la firma siguió para mirar a mano.

#### PENDIENTE

- **Yesid** (sesión normal, sin administrador):
  - fusionar el PR;
  - correr `autodeploy_motor_local.cmd YA`, la lectura y el cruce;
  - pegar los dos resúmenes.
- **Yesid:** abrir 3 o 4 páginas «casi en blanco» y decir si son hojas con motas o si
  traen algo. Están en el Excel nuevo, hoja `Paginas`, columna «segunda pasada».
- **Yesid:** decir qué títulos traen las primeras filas de la hoja `Comienzos_sin_clase`,
  solo el título.
- **Yesid, si quiere:** autorizar o no un OCR de internet para la letra a mano. Sin su
  orden, no se usa.
- **Yesid, P-230:** ¿la Clínica tiene el CD del 24-09-2021, o una copia completa?
- **Claude:** cargar el texto oficial del Anexo Técnico 5 de la Res. 3047 de 2008.

#### LO QUE SIGUE

El resumen de la versión 4. Con él se ve cuántas facturas glosadas por soportes traen
soportes de la atención en su PDF, y cuánta plata reclamada tienen.

#### CHANGELOG

- `tools/auditoria_documental/leer_soportes.py` (versión 2026-11-19.4):
  - `UMBRAL_CASI_EN_BLANCO` (0,2 %), la etiqueta `CASI_EN_BLANCO` y
    `sin_texto_por_tinta`. La usan `releer_pagina`, `guardar_relectura` y
    `reclasificar`. Esta última corrige también la tabla `relectura`.
  - Los umbrales de la tinta entran en la huella de las reglas: si cambian, las páginas
    se vuelven a etiquetar con la tinta guardada.
  - `tipo_de_pdf`, con los grupos `ATENCION` y `ADMINISTRATIVAS`, y `POR_MIRAR`.
  - En el resumen, la tabla del tipo de PDF y el cruce con lo que dijo Comparta.
  - En el Excel, las columnas «tipo de PDF», «páginas por mirar» y «páginas casi en
    blanco».
  - La calidad del OCR sin las páginas sin texto, y con las de la segunda pasada.
  - `documentos_leidos` y `estado_de_factura`: un PDF sin páginas cuenta como leído.
  - La tabla de las clases con el ancho de la etiqueta más larga.
- `tools/auditoria_documental/relacionar.py` (versión 2026-11-19.3): `tabla_de_cifras`,
  columnas del ancho justo en la tabla por año.
- Pruebas:
  - `test_leer_soportes_auditoria.py`: 95 pruebas, con 23 nuevas (contando cada caso);
  - `test_relacionar_auditoria.py`: 53 pruebas, con 1 nueva.

  Se pusieron 16 errores a propósito, y las pruebas los atraparon todos. Al principio uno
  pasaba sin que fallara ninguna: el conteo de «por mirar» en el cruce con lo que dijo
  Comparta. Se reforzó la prueba hasta que lo atrapó.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: lo que mostró la segunda pasada, la versión 4 y el
  estado.
