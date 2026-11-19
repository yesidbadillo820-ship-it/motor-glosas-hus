### Auditoría Guane / Comparta: el piloto de la lectura por página y la versión 2 (19-11)

**Lo que corrió Yesid en el PC** (19-11, en la tarde), y pegó en el chat:
- **el cruce otra vez, a las 13:58.** Encontró sola la sábana del recurso, dentro del ZIP
  de la notificación;
- **el piloto de la lectura por página, a las 14:00.** Bajó el idioma español con la huella
  comprobada y leyó 20 PDF: 87 páginas, todas escaneadas, en 53 segundos con 4 procesos;
- **la lectura completa**, que arrancó enseguida: 1.135 PDF y unas 5.975 páginas, en cerca
  de una hora.

**Lo que mostró el cruce** (preliminar; el detalle quedó en `docs/AUDITORIA_GUANE_COMPARTA.md`):
- **20 facturas tienen el PDF vacío (0 bytes)** en la descarga de la acreencia. Por las
  cifras, parecen del lote de noviembre de 2021.
- **La descarga de la acreencia trae 3.026 PDF de factura, que son 2.764 + 262.** Cuadra
  con los 2.764 de la copia del CD y con los 262 que el FUPD dice que llegaron por el FTP.
  Es una coincidencia de cifras, sin comprobar archivo por archivo.
- **Faltan sobre todo los PDF de 2020:** de 2.118 facturas de ese año, 1.431 no tienen PDF
  con su número.
- **El 70 % de lo que está en juego por la 8.1** ($226.536.232 de $325.304.839) es de 606
  facturas sin PDF con su número en la descarga de la acreencia. En esas, Comparta dijo que
  solo llegaron listados de radicación.
- **Los PDF de factura vienen todos en la raíz de los ZIP**, sin las carpetas del CD: por
  carpeta no se puede comparar.

**Lo que mostró el piloto** (20 PDF; sirve para probar la herramienta, no para sacar
porcentajes):
- las 20 traen la factura;
- 5 traen registros clínicos, y las 5 son de las que Comparta dijo «no se aportó nada»;
- ninguna trae una autorización que se reconozca;
- 24 páginas quedaron sin clase y 13 ilegibles o en blanco.

**La versión 2 de la lectura y del cruce**, con lo que enseñó el piloto:
- **las clases se afinan sin repetir el OCR:** se recalculan con el texto guardado en la
  base, en segundos;
- **en el Excel, cómo empieza cada página**, y una hoja con los formatos que quedaron sin
  clase. El Excel no sale del PC;
- **la calidad del OCR ya no castiga los números.** Con el OCR de verdad, una factura
  inventada leída sin errores pasó de 0,54 a 0,92, y una página de puro ruido da 0,23;
- **los PDF vacíos van aparte**, en la lectura y en el cruce, y el cruce dice su fecha;
- **un PDF dañado o con clave no se vuelve a intentar** en cada corrida;
- **los avisos del OCR ya no salen en pantalla**;
- **frases nuevas** para las clases (evolución médica, órdenes médicas, solicitud de
  autorización, referencia o traslado, tomografía y otras).

La versión 2 no cambia `LEER_SOPORTES_AUDITORIA.cmd`, para no tocarlo mientras la lectura
completa corre en el PC.

#### PENDIENTE

- **Yesid:**
  - pegar el resumen de la lectura completa (`RESUMEN_PARA_EL_CHAT_FOLIOS`);
  - fusionar el PR de la versión 2 cuando termine esa lectura, y volver a correr
    `LEER_SOPORTES_AUDITORIA` (sesión normal). No repite el OCR: recalcula las clases;
  - con la versión 2, abrir la hoja `Comienzos_sin_clase` del Excel y decir qué títulos
    traen esas páginas. Solo el título, para afinar las clases sin que salga texto clínico
    del PC.
- **Yesid, P-230:** ¿la Clínica tiene el CD del 24-09-2021, o una copia completa?
- **Claude:** cargar el texto oficial del Anexo Técnico 5 de la Res. 3047 de 2008.

#### LO QUE SIGUE

El resumen de la lectura completa.

#### CHANGELOG

- `tools/auditoria_documental/leer_soportes.py` (versión 2026-11-19.2):
  - recalcula las clases con el texto guardado cuando cambian las reglas (`reclasificar`);
  - columna «cómo empieza la página» y hoja `Comienzos_sin_clase`;
  - nueva medida de calidad, probada con el OCR de verdad;
  - los PDF vacíos van aparte, y los errores que no cambian no se reintentan;
  - silencia los avisos de Tesseract mientras corre el OCR;
  - frases nuevas en las clases;
  - el resumen sin espacios al final de las líneas.
- `tools/auditoria_documental/relacionar.py` (versión 2026-11-19.2): los PDF vacíos van
  aparte, con su fecha; no cuentan en las tablas ni como «PDF idénticos».
- `tests/test_tools/test_leer_soportes_auditoria.py`: 57 pruebas (15 nuevas), más la del
  OCR de verdad. Se probaron seis errores puestos a propósito y las pruebas atraparon los
  seis.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la versión 2, lo que mostraron el piloto y el cruce
  de las 13:58, y el paso 11 de la etapa 4.
