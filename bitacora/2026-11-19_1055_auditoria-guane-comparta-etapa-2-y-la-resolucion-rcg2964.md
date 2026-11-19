### Auditoría Guane / Comparta: la etapa 2, el OCR sin instalar nada y lo que dice la resolución RCG2964 (19-11)

**Lo que autorizó Yesid.** Se le hicieron cuatro preguntas:
- si aprobaba la etapa 2;
- si se instalaba Tesseract;
- si Claude podía leer la demanda y la resolución;
- si «acredencias» era la reclamación de acreencias.

Su respuesta: «te autorizo para todo arranca con todo». Quedó como GC-08 en la sección
5.12 de `docs/DECISIONES_DEL_AUDITOR.md`.

**El OCR, sin instalar nada.** Se comprobó en este chat que el PyMuPDF que ya está en
el PC (1.28.2) trae el motor de OCR adentro y solo necesita el archivo del idioma
español (`spa.traineddata`, 18 MB). Una factura escaneada inventada salió completa en
0,7 segundos, con tildes, número de factura, valor y fecha. Así no hace falta
administrador ni instalar Tesseract. Yesid tiene el comando para bajar el idioma a
`D:\AUDITORIA_GUANE_COMPARTA_2026\13_HERRAMIENTAS_Y_SCRIPTS\tessdata`.

**El reconocimiento con las tres carpetas** (19-11, 10:40, tardó 1:14 porque no repitió
el inventario):
- **La carpeta legal:** 77 archivos y 0,15 GB. En total son 4.572 archivos y 199,56 GB.
- **Los PDF de adentro de los ZIP salieron todos escaneados** en la muestra de 300.
  Serían unas 715 mil páginas, contando las copias.
- **Casi todo parece repetido:** 2.782 grupos con el mismo nombre y tamaño en ZIP
  distintos, que suman 198,9 GB.
- **Ningún nombre de adentro empieza con FEV, HEV o EPI.**

**La etapa 2: `tools\PROCESAR_AUDITORIA.cmd`** (`procesar.py`), sobre la base del
reconocimiento:
- **Las huellas:** saca el SHA-256 de cada archivo y de cada documento de adentro de
  los ZIP, leídos en memoria. Nada se descomprime al disco.
- **Las copias:** la que tiene la misma huella queda anotada como copia del primero y
  no se revisa dos veces. Así el OCR pasa una sola vez por cada documento distinto.
- **Las páginas:** de cada PDF distinto revisa todas. Su texto digital va a la base,
  con buscador y con el camino al original.
- **Las fechas:** guarda la fecha que trae cada archivo dentro del ZIP. Es una pista
  de cuándo se armaron los paquetes de soportes, no una prueba de envío.
- **Las huellas oficiales:** compara la huella de cada documento del expediente con
  la que publica el índice de SAMAI.
- **La clase:** sale del nombre o de la carpeta con las reglas del motor, y si no, del
  comienzo de la primera página. Es preliminar.
- **Lo que entrega:** `INVENTARIO_DOCUMENTAL_<fecha>.xlsx` y
  `DOCUMENTOS_PENDIENTES_DE_REVISION_<fecha>.xlsx`.
- **Cómo se corre:** primero un piloto con 1 ZIP, que dice cuánto tardaría el resto.
  Se puede cortar y sigue donde quedó.

**Lo que dice la resolución RCG2964-20220607** (leída del texto que subió Yesid; la hoja
entre paréntesis):
- **Qué resolvió:** el liquidador de Comparta EPS-S en liquidación rechazó entera la
  reclamación D07-000086 de la E.S.E. Clínica Guane, radicada el 24-09-2021 por
  $585.828.601. Valor aceptado: $0, con las causales 1.1 y 8.1 (3035).
- **Los totales:** facturas $1.139.502.216; reclamado $585.828.601; glosado
  $661.201.637; pagos $478.300.579; aceptado $0 (3034). Las facturas son lo glosado más
  los pagos. Lo glosado pasa a lo reclamado en $75.373.036, y está por ver de dónde
  sale.
- **La causal 8.1:** «de 4.394 facturas reclamadas, 1.741 no presentan los soportes
  requeridos… anexo técnico N°5 de la Resolución 3047 de 2008» (34). Mete además
  historia clínica, RIPS, contrato, afiliación, autorización (430) y detalle de cargos
  (332).
- **La causal 1.1:** la falta de legitimación, porque no estaba la cédula del gerente.
  Va en todos los ítems.
- **Lo que no cuadra:**
  - el cuadro tiene 4.395 ítems y el texto dice 4.394 facturas;
  - la hoja 32 dice que actuaron por apoderado, y el artículo primero dice que no.
- **El índice del expediente (SAMAI):** no trae los documentos 001 a 005, así que la
  demanda no está en la descarga. Trae una huella oficial por documento.

#### PENDIENTE

- **Yesid:** fusionar el PR y correr el piloto de la etapa 2. Si el piloto sale bien,
  correr todo. Los comandos están en `docs/AUDITORIA_GUANE_COMPARTA.md`.
- **Yesid:** bajar `spa.traineddata` con el comando que se le dio.
- **Yesid:** subir la sábana D07-000086, la RRR0827 y sus anexos, los dos CSV, las
  pruebas de envío (021, 022, 023, los acuses y los formularios) y decir qué trae el
  RAR 012.
- **Claude:**
  - armar el cuadro de las 4.395 facturas: de la sábana, o del texto de la resolución
    si no llega;
  - armar la herramienta del OCR, que solo pasa por los documentos distintos;
  - empezar el cruce de factura contra soportes.
- La lista del Anexo Técnico 5 de la Res. 3047 de 2008, del texto oficial.

#### LO QUE SIGUE

El resumen del piloto de la etapa 2 y los documentos legales que suba Yesid.

#### CHANGELOG

- `tools/auditoria_documental/procesar.py` (nuevo) y `tools/PROCESAR_AUDITORIA.cmd`
  (nuevo, con finales de línea de Windows).
- `tools/auditoria_documental/reconocimiento.py`:
  - `escribir_excel`, para las dos etapas;
  - `anotar_en_la_bitacora` recibe el título de la etapa;
  - `copiar_este_programa` copia cualquiera de las herramientas.
- `tests/test_tools/test_procesar_auditoria.py`: 20 pruebas.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: el estado, lo que dice la resolución, el
  expediente, la etapa 2 y lo que salió del PC.
- `docs/DECISIONES_DEL_AUDITOR.md`: GC-07 (las acreencias, confirmadas por los
  documentos) y GC-08.
