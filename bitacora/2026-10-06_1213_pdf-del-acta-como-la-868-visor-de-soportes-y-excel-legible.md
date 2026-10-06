### Conciliación, parte 3: el PDF del acta como la N° 868, el visor de soportes en la mesa y el Excel que se lee (06-10)

**Qué pidió Yesid:**
- **El PDF.** Desde el principio pidió que el acta para firmar fuera «así
  como el que le envío» (el PDF del acta N° 868, COLMENA ARL). Ya
  desplegada la parte 2, mandó el PDF que le salió («Acta de conciliación ·
  Entidad») y dijo: «no se parece en nada».
- **El Excel.** Con ACTA_SINAC_11.xlsx: «siento que todo está como muy
  pequeño, que no se ve nada».
- **Los soportes.** Con una captura del panel «Gestionar»: «que en esa
  área se tuviera una opción para ver esos archivos que están ahí, para que
  el gestor mire los soportes o cualquier cosa ahí mismo».

**Lo que se encontró:**
- El PDF que le salió era la página web vieja impresa desde Chrome, no un
  acta con la cara del modelo.
- El Excel sí salía en el modelo 2026, pero se abría al **40 % de zoom**: así
  viene guardado el modelo. Por eso se veía diminuto. Además la fecha salía
  como mes-día-año.
- En la captura, el número de la factura arriba del panel casi no se leía:
  letra oscura sobre la franja azul.

**Lo que se hizo:**
- **PDF igual a la 868:** los dos logos del modelo, el título en la franja
  azul, el encabezado completo (NIT, razón social, fecha, número de acta,
  periodo, facturas y los cinco valores), las 21 columnas, la fila TOTAL,
  las observaciones, el mérito ejecutivo y las firmas con su entidad
  encima.
  - **Se arma leyendo el mismo Excel del acta**, así que los dos traen
    siempre las mismas cifras.
  - El texto largo se ve completo, no cortado como en la hoja impresa.
  - Las tres columnas de texto se reparten el ancho según cuánto trae cada
    una.
  - Sale en la mesa («Descargar acta en PDF») y en «Acta de la mesa (Excel)»
    («Acta firmable (PDF)»). La página web vieja se quitó.
- **Visor de soportes:** cada archivo de la lista del panel tiene «👁 Ver».
  - Abre un visor grande encima de la mesa: los PDF y las imágenes se ven en
    pantalla, los JSON y XML como texto ordenado, y los ZIP se descargan.
  - Con las flechas se pasa al siguiente archivo y con Esc se cierra.
  - Lo que se sube en la mesa también se ve ahí.
  - Usa la ruta que ya existía para la pantalla dividida, que solo sirve
    archivos que el índice conoce para esa factura y deja cada apertura en
    la auditoría (es historia clínica).
- **Excel:**
  - se abre al 75 %;
  - quedan fijos los títulos y las columnas hasta la factura;
  - la fecha va día/mes/año.
- Los títulos del panel y del visor ahora van en blanco sobre el azul.

**Comprobado:**
- **El caso de la 868**, armado con las cifras de su PDF, da en el PDF
  nuevo los mismos totales: $5.744.220 a conciliar, $3.090.716 que acepta la
  IPS, $2.653.504 que levanta la EPS y $8.619.184 de valor de facturas, cada
  factura contada una vez. Cabe en una hoja, como la original.
- **Casos reales:**
  - S.O.S.: 1 hoja.
  - NUEVA_1: 10 hojas (con un reparto fijo de columnas eran 23).
  - FAMISANAR: 28 hojas, porque sus 125 renglones traen textos de
    conciliación muy largos y ahora se leen completos.
- **Un renglón de NUEVA_1 mide más que una hoja.** Eso tumbaba el PDF;
  ahora ese renglón se parte en dos hojas.
- **El visor**, con fotos de la pantalla y archivos de prueba: PDF, JSON y
  ZIP.
- **Pruebas:**
  - nuevas: 18 del PDF, 3 del Excel y 9 de la mesa y el visor;
  - se adaptaron las del acta imprimible;
  - las del módulo: 1.172 verdes.

**Una falla que venía de la base, arreglada de paso:** el gate de este
cambio dio ROJO en dos pruebas de `test_el_bot_puede_preguntar_si_hay_gente`.
- No eran de este cambio: con la base sola (`motor-glosas`, sin esta rama)
  fallan igual al correrlas después de `test_analizar_async.py`.
- La causa: el registro de «análisis en curso» (llegó el 05-10 con el #885)
  es de todo el proceso, y `test_analizar_async.py` lo dejaba con análisis
  abiertos. Entonces la pregunta de ocupación contestaba que había gente
  trabajando.
- Según cómo se repartían las pruebas, pasaba o no.
- El arreglo toca solo las pruebas: las de análisis vacían el registro al
  terminar, y las de ocupación arrancan con el registro limpio.

#### PENDIENTE

- Que Yesid abra el PDF nuevo y diga si le falta algo frente a la 868.
- El acta de FAMISANAR sale de 28 hojas. Si se prefiere menos hojas, hay
  dos caminos, y es decisión de Yesid:
  - imprimirla en hoja oficio (más ancha);
  - cortar el texto como hacía la hoja impresa.

#### LO QUE SIGUE

- Desplegar: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin «Ejecutar como administrador»).

#### CHANGELOG

## Sesión 06-oct-2026 — Conciliación parte 3: PDF como la 868, visor de soportes, Excel legible

- **`app/services/acta_conciliacion_pdf.py` (nuevo).** `pdf_acta(acta,
  modelo)` arma el PDF con reportlab, en A4 horizontal:
  - logos sacados del modelo (`logos_del_modelo`);
  - anchos medidos por columna, con el texto repartido según lo que trae
    (`anchos_de_texto`);
  - `splitInRow` para los renglones más altos que una hoja;
  - totales con cada factura una vez (`totales`).
- **`mesa_conciliacion.a_pdf`.** Arma el Excel de la mesa, lo lee con
  `leer_acta` y saca el PDF.
- **`leer_acta`.** Cada firma lleva su `entidad`, que es la celda encima de
  NOMBRE.
- **Rutas:**
  - `GET /conciliaciones/mesa/{id}/acta.pdf` (nueva);
  - `POST /conciliaciones/acta-excel/pdf` devuelve el PDF, con
    `X-Hallazgos`, en vez de HTML;
  - se borra `acta_conciliacion_excel.html_acta`.
- **`escribir_en_modelo`:**
  - `ZOOM_DEL_ACTA = 75`;
  - paneles fijos en la columna después de la factura (F12);
  - formato `DD/MM/YYYY` en la fecha.
- **Pantalla:**
  - botón «Descargar acta en PDF»;
  - `actaxPdf` descarga el PDF;
  - visor `#mesa-visor` con `mesaVisorAbrir`, `mesaVisorMostrar`,
    `mesaVisorDescargar` y `mesaVisorSubido`;
  - «👁 Ver» en cada soporte del panel y en lo subido;
  - texto blanco en los `<header>` del panel y del visor.
- **Pruebas y documentación:**
  - `tests/test_services/test_acta_conciliacion_pdf.py` es nuevo;
  - hay casos nuevos en `test_acta_modelo_2026.py` y
    `test_mesa_conciliacion.py`;
  - `test_acta_excel.py` revisa el PDF;
  - se actualizó `docs/CONCILIACION_MESA_Y_ACTA.md`;
  - aislamiento: `test_analizar_async.py` vacía `resultados_analisis` tras
    cada prueba, y `test_el_bot_puede_preguntar_si_hay_gente.py` lo vacía
    antes y después de cada una.
