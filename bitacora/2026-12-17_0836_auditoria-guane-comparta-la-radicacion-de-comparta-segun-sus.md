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
- **No probado:** con el NAS de verdad.

#### PENDIENTE

- **Yesid:** cuando termine el bloque 3, mandar su `RESUMEN_PARA_EL_CHAT_ORIGEN_5_…` completo.
- **Yesid, cuando se fusione el PR:** correr el cruce (abajo) y mandar su
  `RESUMEN_PARA_EL_CHAT_RADICACION_…`.

  ```
  cd C:\motor-glosas\repo
  .\tools\autodeploy_motor_local.cmd YA
  .\tools\RADICACION_DE_COMPARTA_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --origen 5 --conciliacion "D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx"
  ```

  PowerShell, sesión normal, sin administrador. Tarda unos minutos.
- **Abrir a mano las 24 glosadas** que el NAS trae en un PDF o en el texto de un documento.
  Están en la hoja `Glosadas` del Excel `QUE_TRAE_EL_ORIGEN_5_…`. Se filtra «lo que hay en
  este origen» por «su PDF…» y «la nombra el texto…», y se quita el grupo A.

#### LO QUE SIGUE

- Con el resumen del cruce:
  - ver cuántas glosadas radicó Comparta y cuándo;
  - si su fecha cuadra con los lotes de la hoja ESCANER. Eso podría resolver lo que quedó
    abierto el 10-12, cuando los sellos y el ESCANER no cuadraban (GC-06). Lo decide Yesid.
- Revisar a mano una muestra de la hoja `Hojas_de_radicacion`, para ver que las columnas se
  reconocieron bien.

#### CHANGELOG

- `tools/auditoria_documental/radicacion_comparta.py` (nuevo, versión 2026-12-17).
- `tools/RADICACION_DE_COMPARTA_AUDITORIA.cmd` (nuevo; CRLF, solo ASCII).
- `tests/test_tools/test_radicacion_comparta_auditoria.py` (nuevo, 62 pruebas).
- `docs/AUDITORIA_GUANE_COMPARTA.md`: «Lo que mostró el bloque 3, preliminar», «La radicación
  de Comparta, según sus hojas» y la fila del origen 5 en el estado.
