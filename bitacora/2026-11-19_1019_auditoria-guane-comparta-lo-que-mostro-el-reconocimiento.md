### Auditoría Guane / Comparta: lo que mostró el reconocimiento, y la muestra que ahora mira dentro de los ZIP (19-11)

**Lo que llegó.** Yesid corrió el reconocimiento en el PC el 19-11. Tardó 1:02:12 y
terminó a las 09:33. Pegó en el chat `RESUMEN_PARA_EL_CHAT_20261119_093348.txt`, la
bitácora del proyecto y el JSON de cifras. Nada de eso trae nombres de pacientes.

**Lo que encontró** (orígenes 1 y 2; los originales quedaron intactos):
- **4.495 archivos y 199,41 GB.** El origen 1 tiene 4.472 archivos y 199,06 GB; el
  origen 2, 23 archivos y 0,35 GB.
- **4.454 son ZIP**, con 26.401 archivos adentro: 26.385 PDF y 16 ZIP. Ninguno está
  cifrado ni dañado.
- **41 sueltos:** 35 PDF, 3 Word, 1 Excel y 2 CSV.
- **No hay XML de factura ni RIPS.**
- **Ningún archivo** ilegible, vacío o con la extensión cambiada.
- **16 grupos de posibles duplicados**, que suman 0,40 GB.
- **Las cinco partes `D07_804006936_SOPORTES.1` a `.5`** están en los originales.
  Del Temp se borraron el 18-11 siete carpetas de 0,14 GB, sin listarlas. Lo más
  probable es que fueran copias de esas partes, pero no se puede comprobar.

**El defecto que mostró el caso real.** La muestra de PDF solo había mirado los 35
PDF sueltos, que pesan 0,06 GB: «71 % escaneados». Los 26.385 que importan están
dentro de los ZIP, y de esos no se sabía nada. La herramienta los ignoraba porque
buscaba los PDF solo entre los archivos sueltos.

**Lo que se arregló** (versión 2026-11-19 de `reconocimiento.py`):
- **La muestra mira también los PDF de adentro de los ZIP.** Los lee en memoria, sin
  sacarlos al disco.
  - De cada PDF mira hasta 6 páginas repartidas, no solo las 3 primeras.
  - Estima cuántas páginas hay y cuántas irían a OCR, con su rango probable.
  - Si se miraron todos los PDF, dice «contadas».
- **Lista los 16 ZIP que vienen dentro de otro ZIP**, también en memoria.
- **Describe los nombres sin mostrar ninguno.** Da su forma, con las letras cambiadas
  por «A» y los números por «9», y cuántos empiezan con un código de soporte del motor
  (FEV, HEV, EPI…). La lista de códigos es la de `extractor_folios`, y una prueba
  la compara.
- Cuenta los XML de factura y los RIPS, y los duplicados dentro de los ZIP.
- Las cifras salen con coma decimal.
- **Con la base que ya está en el PC no repite nada.** No vuelve a abrir los 4.495
  archivos del inventario, que tardaron 38 minutos. Un tercer origen se agrega al
  final sin releer los dos primeros. Las dos cosas tienen prueba.

**Lo que dijo Yesid** (anotado como GC-01 y GC-07 en la sección 5.12 de
`docs/DECISIONES_DEL_AUDITOR.md`):
- **Una tercera carpeta:** `D:\EXPEDIENTE DIGITAL 68001233300020230015700_T134394669174603534`,
  «aca esta todo la parte legal».
- **La resolución** está en `…\Cuaderno principal\028_28_ED_16RESOLUCIONRCG29.pdf`.
- **La glosa de Comparta:** «ANEXO TÉCNICO N5 DE LA RESOLUCIÓN 3047 DE 2008. NO SE
  LOGRA EVIDENCIAR SOPORTES QUE VALIDEN LA PRESTACIÓN DEL SERVICIO».
- **Lo que hay que probar:** «tenemos que identificar que efectivamente si se envio
  en la acredencias». Claude entiende «acreencias»; está sin confirmar.

**La estrategia** quedó en `docs/AUDITORIA_GUANE_COMPARTA.md`, ordenada alrededor de
esa glosa. Por cada factura: si los soportes existen, si hay constancia de que se
enviaron, y si son los que pide el Anexo Técnico 5. Ese anexo no está cargado en el
motor y no se escribe de memoria.

#### PENDIENTE

- **Yesid:** fusionar el PR y correr el reconocimiento con los tres orígenes; el
  comando está en la guía. Después, pegar el `RESUMEN_PARA_EL_CHAT` nuevo.
- **Que Yesid decida** (se le preguntó el 19-11):
  - si aprueba la etapa 2: huellas y texto digital, todo en el PC;
  - si se instala Tesseract cuando haga falta OCR;
  - si autoriza que Claude lea el texto de la demanda y de la resolución, con los
    pacientes cambiados por un código;
  - si «acredencias» es la reclamación de acreencias.
- **La resolución RCG 29:** este chat no ve D:. Para leerla, o Yesid la sube (sale
  del PC), o se saca el texto en el PC y él pega las páginas que quiera.
- La lista del Anexo Técnico 5 de la Res. 3047 de 2008, del texto oficial.

#### LO QUE SIGUE

El resumen nuevo, con la muestra de adentro de los ZIP y la carpeta legal. Con eso se
cierra la estrategia y, si Yesid aprueba, se arma la etapa 2, empezando por el piloto
de 1 ZIP.

#### CHANGELOG

- `tools/auditoria_documental/reconocimiento.py` (versión 2026-11-19):
  - `listar_zips_de_adentro`;
  - `muestra_de_pdf` mira los sueltos y los de adentro de los ZIP, con
    `paginas_a_mirar`;
  - las tablas nuevas `muestra_pdf_paginas`, `zip_en_zip_miembros` y
    `zips_en_zip_listados`. La vieja `muestra_pdf` queda en las bases viejas y ya no
    se usa;
  - `forma_del_nombre`, `codigo_del_comienzo` y `total_estimado`;
  - en el resumen, las secciones de la muestra, los nombres, los XML y RIPS, y los
    duplicados dentro de los ZIP;
  - en el Excel, las hojas `ZIP_de_adentro` y `Muestra_PDF`.
- `tests/test_tools/test_reconocimiento_auditoria.py`: pasa de 40 a 65 pruebas. El
  ZIP de prueba trae PDF de verdad (con texto, escaneado y dañado) y un ZIP adentro.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: lo que mostró el 19-11, la pregunta central, la
  estrategia y las limitaciones.
- `docs/DECISIONES_DEL_AUDITOR.md`: el tercer origen en GC-01, GC-07 nueva, y cómo
  quedó aplicado el 19-11.
