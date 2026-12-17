### NUEVA EPS glosas: su Excel con las 8 columnas de la Hoja2 (17-12)

**17-12-2026.** Sigue el frente de NE-21: verificar las 205 facturas del Excel
«NUEVA EPS GLOSAS» de Yesid con los 8 puntos que él escribió en la Hoja2 (opción 6
del robot de NUEVA EPS, `C:\ROBOT NUEVA EPS RADICACION`).

- **El PC sí ve \\Prime.** Yesid corrió las 205 en el PC de cartera y el robot las
  halló todas: 205 de 205, con 1.406 PDF. Leerlas tardó unos 12 minutos (9,2 la
  lectura y 3,1 la segunda mirada con OCR) y revisarlas, menos de 1. Con eso queda
  respondido lo que NE-21 tenía en «Falta saber».
- **Se cayó en el último paso, al escribir el Excel.** Un PDF escaneado traía una letra
  invisible (un carácter de control que deja el OCR) y Excel no la acepta. Lo leído
  quedó guardado. Se arregló de raíz: el robot limpia cada celda antes de escribirla, y
  eso sirve también para la opción 1. Es la versión 7 del robot.
- **Yesid pidió el resultado en su mismo Excel (NE-22):** solo con esas facturas, con
  los 8 puntos de la Hoja2 en columnas aparte, cada una con su nombre, y todas las
  facturas, no solo las que tienen errores. Ahora la opción 6 deja dos archivos en
  `D:\USUARIO CARTERA\Documents\VERIFICACION GLOSAS NUEVA EPS\`:
  - `NUEVA EPS GLOSAS_VERIFICADO_<fecha>.xlsx`: una copia de su Excel con 8 columnas
    más (de la H a la O), con la frase de la Hoja2 por título. Cada celda empieza por
    el veredicto (SÍ, NO, POR MIRAR…) y lleva color: verde, bien; rojo, no cuadra;
    amarillo, para mirar; gris, no se halló en \\Prime; sin color, un dato. Su Excel no
    se toca, y en la copia no se cambia nada de lo suyo. Trae una hoja LEEME VERIFICACIÓN
    que dice cuántas facturas hay en cada caso.
  - `DETALLE_VERIFICACION_GLOSAS_NUEVA_EPS_<fecha>.xlsx`: el libro de antes, de respaldo,
    con de dónde salió cada dato.
- Lo que se halló y no es de ningún punto de la Hoja2 (el CUV, la FEV…) no va en una
  novena columna: se cuenta en la ventana y en el LEEME de la copia, y va completo en
  el detalle.
- **Se probó con la forma real de su Excel** (sus 205 filas; 3 se cambiaron por facturas
  de prueba, que sí estaban en un \\Prime de prueba). Sus datos y la Hoja2 quedaron
  iguales, el filtro y el formato condicional se conservaron y ninguna de las 8 celdas
  quedó vacía.
- El menú, la guía (LEEME) y el registro de decisiones quedaron al día: NE-22, la
  respuesta en NE-21 y P-337 (cómo se escribe cada celda, lo propuso Claude).

#### PENDIENTE
- Que Yesid instale el ZIP nuevo y vuelva a correr la opción 6 con las 205. Como lo
  leído quedó guardado, tarda unos minutos. Después, que suba la copia
  `NUEVA EPS GLOSAS_VERIFICADO_17122026.xlsx` para revisarla.
- P-337 (cómo se escribe cada celda) y P-333 a P-336: los decide Yesid.
- [Con el resultado real: si las celdas largas dejan las filas muy altas.]

#### LO QUE SIGUE
- Con la copia de las 205: mirar las facturas en rojo de cada columna y lo que salió
  fuera de la Hoja2, y decidir con Yesid qué se corrige antes de responder las glosas.

#### CHANGELOG
- `tools/revision_previa_nueva_eps.py`: `celda()` quita los caracteres que Excel no
  acepta (`ILLEGAL_CHARACTERS_RE` de openpyxl) y corta el texto a 32.000; `_hoja` limpia
  los títulos y las celdas. Versión «17-12-2026 (7)», la misma de
  `tools/radicar_nueva_eps.py`.
- `tools/verificar_glosas_nueva_eps.py`, versión «17-12-2026 (2)»:
  - `escribir_en_su_excel`, con `columnas_hoja2`, `nombre_de_la_copia` y
    `leeme_de_la_copia`: la copia de su Excel con las 8 columnas;
  - `escribir_detalle` (antes `escribir_excel`) y `Salidas`: el detalle se escribe
    aparte y, si falla, la copia sale igual;
  - `DICHOS_EN_LAS_8`, `rojos_fuera_de_las_8`, `fuera_de_la_hoja2` y
    `cuenta_por_columna`: lo que se cuenta en la ventana y en el LEEME;
  - la columna 3 ya no cuenta los días de estancia, que van en la 4;
  - busca «NUEVA EPS GLOSAS» con espacios, con _ o con -, también en
    `D:\USUARIO CARTERA`.
- `tools/RADICAR_NUEVA_EPS.cmd` y `tools/LEEME_radicar_nueva_eps.txt`: los textos de la
  opción 6 (siguen en CRLF).
- Pruebas: `tests/test_tools/test_verificar_glosas_nueva_eps.py` (42),
  `tests/test_tools/test_revision_previa_nueva_eps.py` (la letra invisible) y
  `tests/test_tools/test_radicar_nueva_eps.py` (la guía).
- `docs/DECISIONES_DEL_AUDITOR.md`: NE-22, NE-21 (ya se sabe que el PC ve \\Prime) y
  P-337.
