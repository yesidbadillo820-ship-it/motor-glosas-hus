### auditoria guane comparta: la radicacion de comparta segun sus hojas (17-12)

Frente: auditoría Clínica Guane – Comparta (sección 5.12 de las decisiones). Sigue a
`2026-12-16_1246_auditoria-guane-comparta-lo-que-dijo-el-bloque-2-y-las-desca.md`.

**Lo que mostró el bloque 3, preliminar (16-12, 16:01).** Yesid pegó en el chat el resumen
que sacó con lo ya leído (`--procesos 1 --minutos 0`). Faltaban 467 hojas (28,83 GB), y la
corrida completa siguió en el PC.
- Las 1.741 glosadas aparecen todas en el NAS, pero casi siempre en listas: el listado de la
  acreencia y la «Sábana de calificación» de Comparta. Eso no prueba la entrega de soportes
  (GC-07).
- De las 1.344 por buscar ($298.296.348), el NAS no trae soportes de la atención de ninguna:
  - 2 tienen su PDF solo con papeles administrativos ($19.192.246);
  - 7 tienen su PDF solo con la factura ($88.257.185);
  - a 15 las nombra el texto de un documento que no es lista ($95.802.448);
  - 1.320 solo salen en hojas de cálculo ($95.044.469).
- 94 hojas de Comparta, con 1.157.281 renglones, traen «NIT | … IPS | Factura | Fecha
  Recepción | Fecha Radicación | Consecutivo de Rad».
- El detalle quedó en `docs/AUDITORIA_GUANE_COMPARTA.md`, en «Lo que mostró el bloque 3,
  preliminar».

**El cruce con las hojas de radicación.** Claude propuso cruzar esas hojas con las glosadas.
Yesid, el 17-12-2026: «Sí, haga el cruce». La herramienta nueva es
`tools/RADICACION_DE_COMPARTA_AUDITORIA.cmd` (`radicacion_comparta.py`, versión 2026-12-17).
- Toma lo que ya leyó el bloque 3, escoge las hojas de radicación por los títulos de sus
  columnas y vuelve a leer en el archivo el renglón entero de cada factura reclamada: NIT,
  fechas y consecutivo.
- Separa los renglones de la Clínica (NIT 804006936, con o sin el dígito de verificación) de
  los de otra IPS con el mismo número. Los de una hoja sin NIT van aparte.
- De cada glosada dice si Comparta la radicó, cuándo y con qué consecutivo. Con
  `--conciliacion` la compara con la hoja ESCANER de la Clínica: si la fecha es la misma de la
  recepción o de la radicación de Comparta, o a cuántos días queda.
- Excel `RADICACION_DE_COMPARTA_<fecha>.xlsx` y resumen para el chat solo con cifras.
- Solo lee. No escribe en la base ni en los orígenes.

**Cómo se probó:**
- 62 pruebas, con carpetas inventadas: el Excel de Comparta de las pruebas del bloque 3, uno
  de radicación con otra IPS y fechas escritas y de Excel, una hoja sin NIT, un CSV adentro de
  un ZIP y el libro de conciliación.
- 17 daños a propósito. Primero las pruebas notaron 15: faltaban la plata por grupo del
  resumen y el renglón sin NIT. Se sumaron, y con ellas notaron los 17.
- **No probado:** con el NAS de verdad. Se probó después (abajo).

**Lo que mostró con el NAS de verdad (17-12, 09:24; preliminar).** El PR #1546 se fusionó, y
Yesid corrió el cruce con la hoja ESCANER y pegó la salida en el chat. Tardó 8 minutos.
- **Es preliminar:** al bloque 3 le faltaban las mismas 467 hojas del 16-12 a las 16:01. La
  corrida completa del bloque 3 no había leído ninguna.
- 380 hojas de radicación en 237 archivos. Con el número de una reclamada hay 77.481
  renglones: 12.522 de la Clínica, 62.030 de otra IPS con el mismo número y 2.929 sin NIT.
- De las 1.741 glosadas, **Comparta radicó 1.061, con $268.215.412 de los $325.304.839 en
  juego.** Las demás: 612 solo salen con el NIT de otra IPS ($44.686.837) y 68 solo en
  renglones sin NIT ($12.402.590). Ninguna deja de aparecer.
- Una sola fecha y un solo consecutivo por glosada, del 11/02/2019 al 15/07/2021.
- **Frente a la hoja ESCANER:** 965 tienen la misma fecha de radicación en las dos y 41 otra,
  ninguna a 3 días o menos. De las 680 sin radicación de la Clínica, 664 tampoco tienen fecha
  en el ESCANER.
- Por grupo: A 2 radicadas de 397, B 0 de 98, C 636 de 639 y D 423 de 607. Claude propuso,
  sin comprobar, que las de A y B quizá se presentaron por primera vez en la acreencia.
- Las 2.654 reclamadas sin la 8.1 están todas radicadas.
- El detalle quedó en `docs/AUDITORIA_GUANE_COMPARTA.md`, en «Lo que mostró el cruce de
  radicación».
- **Lo que esto cambió:** 8 de cada 10 renglones de radicación son de otra IPS. Las carpetas
  de evidencia, que todavía no se habían fusionado, los habrían puesto como evidencia. Se
  corrigieron antes de sacar su PR (ver
  `2026-12-17_0911_auditoria-guane-comparta-carpetas-de-evidencia-por-factura.md`).
- Para poder usarlo en las carpetas, la parte que vuelve a leer los renglones quedó en una
  función, `renglones_de_radicacion`. El cruce hace lo mismo que antes, y sus 62 pruebas
  siguen pasando.

#### PENDIENTE

- **Yesid:** correr completo el bloque 3 (PowerShell, sesión normal, sin administrador).
  Al arrancar debe decir «por leer: 467». Después, volver a correr el cruce, que tarda
  8 minutos. Mandar los dos `RESUMEN_PARA_EL_CHAT_…`: el `ORIGEN_5` y el `RADICACION`.

  ```
  cd C:\motor-glosas\repo
  .\tools\QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --origen 5
  .\tools\RADICACION_DE_COMPARTA_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --origen 5 --conciliacion "D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx"
  ```
- **Abrir a mano las 24 glosadas** que el NAS trae en un PDF o en el texto de un documento.
  Están en la hoja `Glosadas` del Excel `QUE_TRAE_EL_ORIGEN_5_…`. Se filtra «lo que hay en
  este origen» por «su PDF…» y «la nombra el texto…», y se quita el grupo A.

#### LO QUE SIGUE

- Con el cruce completo, comparar con el de las 09:24: cuántas de las 680 pasan a radicadas.
- Comprobar en el Excel (hoja `Glosadas`) si las de los grupos A y B son las que no tienen
  fecha en el ESCANER. Qué hacer con las 680 lo deciden Yesid y el apoderado (mandamiento 9).
- Las 965 con la misma fecha en Comparta y en el ESCANER dan otra fuente para lo que quedó
  abierto el 10-12, cuando los sellos y el ESCANER no cuadraban (GC-06). Lo decide Yesid.
- Revisar a mano una muestra de la hoja `Hojas_de_radicacion`, para ver que las columnas se
  reconocieron bien.

#### CHANGELOG

- `tools/auditoria_documental/radicacion_comparta.py` (nuevo, versión 2026-12-17).
- `tools/RADICACION_DE_COMPARTA_AUDITORIA.cmd` (nuevo; CRLF, solo ASCII).
- `tests/test_tools/test_radicacion_comparta_auditoria.py` (nuevo, 62 pruebas).
- `docs/AUDITORIA_GUANE_COMPARTA.md`: «Lo que mostró el bloque 3, preliminar», «La radicación
  de Comparta, según sus hojas» y la fila del origen 5 en el estado.
- (17-12, en la tarde) `radicacion_comparta.py`: la parte que vuelve a leer los renglones
  pasó a la función `renglones_de_radicacion(…)`, que también usan las carpetas de evidencia.
  Hace lo mismo; la versión sigue siendo 2026-12-17.
- (17-12, en la tarde) `docs/AUDITORIA_GUANE_COMPARTA.md`: «Lo que mostró el cruce de
  radicación (17-12, 09:24; preliminar)» y la fila del origen 5.
