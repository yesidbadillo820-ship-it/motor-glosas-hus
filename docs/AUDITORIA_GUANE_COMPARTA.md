# Auditoría de la demanda de Clínica Guane contra Comparta EPS

**Qué es.** Una auditoría documental, financiera, médica y jurídica de los documentos
de la demanda de Clínica Guane contra Comparta EPS, unos 250 GB. El objetivo es
reconstruir con evidencia, factura por factura, lo que se reclama y preparar la
conciliación. Lo pidió Yesid el 18-11-2026, y sus reglas están en
`docs/DECISIONES_DEL_AUDITOR.md`, sección 5.12, de GC-01 a GC-08. Cuando esta guía y
ese registro no digan lo mismo, manda el registro.

**Dónde está todo (GC-01):**

| Qué | Dónde | Cómo se usa |
|---|---|---|
| Originales, origen 1 | `D:\download_2026-11-18_08-34-58` | solo lectura |
| Originales, origen 2 | `D:\download_2026-11-18_08-33-05` | solo lectura |
| Originales, origen 3: el expediente judicial (desde el 19-11) | `D:\EXPEDIENTE DIGITAL 68001233300020230015700_T134394669174603534` | solo lectura; va de tercer `--origen` |
| Resultados | `D:\AUDITORIA_GUANE_COMPARTA_2026` | carpeta nueva, con 15 subcarpetas |
| Herramientas | `C:\motor-glosas\repo\tools\auditoria_documental\` | llegan con el autodespliegue |

## La pregunta central (GC-07, 19-11-2026)

Comparta glosó con este motivo: «ANEXO TÉCNICO N5 DE LA RESOLUCIÓN 3047 DE 2008. NO SE
LOGRA EVIDENCIAR SOPORTES QUE VALIDEN LA PRESTACIÓN DEL SERVICIO». Yesid: «tenemos que
identificar que efectivamente si se envio en la acredencias». Claude entiende
«acreencias»: está sin confirmar.

Por eso, de cada factura se establece:
- si los soportes existen, y dónde están (origen, ZIP, archivo y página);
- si hay constancia de que se enviaron con la reclamación;
- si son los que pide el Anexo Técnico 5 para ese servicio.

Donde no aparezcan, también se dice (GC-06). La lista del Anexo Técnico 5 no está
cargada en el motor (`app/services/anexos_soportes.py`): se carga del texto oficial
antes de calificar, no de memoria.

## Estado

| Etapa | Estado |
|---|---|
| 1. Reconocimiento | **Hecho el 19-11**, con los tres orígenes (versión 2026-11-19, a las 10:40). |
| 2. Huellas, páginas y texto digital | **Hecha el 19-11, hasta las 12:16** (1:01:56): los 4.572 archivos, sin errores. Abajo, lo que mostró. |
| 3. La parte legal | **Leída el 19-11** (GC-08): la RCG2964, la RRR0827 en PDF y en Word, las dos sábanas, los formularios, la constancia, la evidencia de FileZilla y de la copia del CD, los acuses y el auto admisorio. Abajo, lo que dicen. |
| 4. El cruce | **Primera parte corrida en el PC el 19-11, a las 13:10:** `tools\RELACIONAR_AUDITORIA.cmd` dice qué PDF hay de cada factura y en qué origen. En la tarde se le sumó la carpeta de adentro de los ZIP, el año de la factura y la plata de la 8.1. **Segunda parte corrida en el PC el 20-11, a las 09:08:** `tools\BUSCAR_PENDIENTES_AUDITORIA.cmd` buscó las 609 pendientes por cualquier nombre y por el texto. En las partes de `SoportesDetalle` no hay nada de ellas; abajo, lo que mostró. **Otra vez a las 10:05**, con el texto nuevo de la lectura con `--todas`: una pendiente más con su número en otro documento. **Y a las 10:59**, con todo lo escaneado ya leído: 599 solo en listas y 10 con pista. La búsqueda en lo que hay en el PC quedó cerrada. |
| 5. Qué trae cada página | **Lectura completa hecha el 19-11, a las 14:55** (6.062 páginas en 49 minutos), **segunda pasada de las ilegibles a las 15:54** y **versión 4 a las 16:48** (tipo de PDF por factura y las «casi en blanco», sin repetir el OCR): `tools\LEER_SOPORTES_AUDITORIA.cmd` lee cada página del PDF de las facturas con la 8.1 (con OCR en el PC) y dice qué es y en qué página está. Abajo, lo que mostraron. **Con `--todas` el 20-11, a las 09:55:** 1.617 páginas de los PDF de las facturas sin la 8.1, en 12 minutos. **Versión 2026-11-20:** el resumen cuenta aparte lo de cada corrida, trae las facturas sin la 8.1, y `--demas` lee los demás PDF escaneados. **Con `--demas` a las 10:52:** 62 PDF que no son de ninguna factura, 1.040 páginas en 12 minutos. Falta la revisión a mano. |
| Origen 5: el NAS de Comparta | **16-12:** 6.515 archivos y 99 GB, copiados a D: para entrar como quinto origen. La herramienta que dice lo que trae, `tools\QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd`, es de ese día. **El bloque 2 se corrió a las 12:22:** del NAS, 360 PDF nuevos y 29 pendientes con un archivo con su número. Los 301 `.crdownload` no estaban a medias: son Excel, y la versión 2026-12-16.2 de la herramienta los lee. **El bloque 3 dio un informe preliminar el 16-12 a las 16:01**, con 467 hojas por leer: el NAS no trae soportes de la atención de ninguna de las 1.344 por buscar. **El 17-12 se sumó el cruce con las hojas de radicación de Comparta** (`tools\RADICACION_DE_COMPARTA_AUDITORIA.cmd`), **corrido a las 09:24, preliminar:** Comparta radicó 1.061 de las 1.741 glosadas ($268.215.412 de $325.304.839), y a esa hora el bloque 3 seguía sin leer las mismas 467 hojas. Abajo, en «El NAS de Comparta como origen 5». |
| 6 a 11 | **El informe ejecutivo preliminar (GC-05) se entregó el 19-11** (abajo). **El del 18-12 reúne todo hasta ese día y reemplaza a los anteriores; su versión de 15 páginas trae también lo que se puede subsanar.** **El 17-12 se sumaron las carpetas de evidencia por factura** (`tools\CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd`, en `10_INFORMES_POR_FACTURA`, con la radicación de Comparta de cada una; abajo, en «Las carpetas de evidencia por factura»). **El 17-12 se sumaron las cinco matrices de GC-05 y el Excel de factura por factura** (`tools\MATRICES_AUDITORIA.cmd`; abajo, en «Las matrices de GC-05 y el Excel de factura por factura»). La revisión clínica, económica y jurídica a mano sigue la estrategia de abajo. |

## Lo que dice la resolución RCG2964-20220607 (leída el 19-11)

Fuente: `028_28_ED_16RESOLUCIONRCG29.pdf` del expediente, 3.036 hojas con texto digital.
Su texto quedó en `D:\AUDITORIA_GUANE_COMPARTA_2026\03_OCR_Y_TEXTO_EXTRAIDO\RESOLUCION_RCG29.txt`.
Es la misma `Resolucion_RCG2964-20220607.pdf` del origen 2: pesa lo mismo (21,5 MB),
aunque falta confirmarlo con la huella.

- **Quién y cuándo:** el agente especial liquidador de Comparta EPS-S en liquidación,
  el 07-06-2022 (hojas 1 y 3036).
- **La reclamación:** D07-000086, de la E.S.E. Clínica Guane (NIT 804006936),
  radicada el 24-09-2021 por **$585.828.601** (hojas 32 y 3035).
- **La decisión:** se rechaza entera. Valor aceptado: **$0**, con las causales 1.1 y
  8.1 (hoja 3035, artículo segundo).
- **Los totales del cuadro** (hoja 3034):

  | Concepto | Valor |
  |---|---|
  | Valor facturas | $1.139.502.216 |
  | Valor reclamado | $585.828.601 |
  | Valor glosas médicas | $0 |
  | Valor glosado | $661.201.637 |
  | Valor pagos | $478.300.579 |
  | Valor aceptado | $0 |

  Las facturas son lo glosado más los pagos, y eso cuadra. Lo reclamado y lo glosado
  no son lo mismo: lo glosado pasa a lo reclamado en $75.373.036. Hay que ver de dónde
  sale esa diferencia.
- **Causal 8.1**, la que citó Yesid (hoja 34): «presenta 4.394 facturas reclamadas, las
  cuales 1.741 no presentan los soportes requeridos que validan la prestación de los
  servicios de salud contemplados en el anexo técnico N°5 de la Resolución 3047 de
  2008». En la misma causal mete además:
  - que no hay historia clínica ni RIPS;
  - que no se identifica contrato;
  - que no hay prueba de la afiliación;
  - «430», la falta de autorización;
  - «332», la falta de factura con detalle de cargos.
- **Causal 1.1**, falta de legitimación. Va en todos los ítems: «no se avizora la
  cédula de ciudadanía del gerente de la entidad reclamante».
- **Lo que no cuadra dentro de la misma resolución:**
  - el cuadro tiene 4.395 ítems (el último, en la hoja 3034), y el texto habla de
    4.394 facturas (hoja 34);
  - la hoja 32 dice que actuaron «mediante apoderado judicial», con poder
    autenticado; el artículo primero (hoja 3035) dice que la acreencia «no fue
    presentada a través de apoderado judicial».
- **El cuadro, por factura** (hojas 34 a 3034) trae:
  - el ítem y el número de factura («Concepto»);
  - el valor del título, el reclamado y las glosas médicas;
  - los pagos y retenciones, con su comprobante y fecha;
  - el valor glosado, el aceptado, el código de glosa y la observación.

  En Excel, `Sabana Calificacion Acreencia -D07-000086.xlsx` trae los mismos pagos, pero
  no las glosas ni los códigos (comprobado el 19-11).
- **En el texto, las vocales con tilde de mayúscula salen como «೦»** («REVISI೦N»,
  «T೦CNICO»). Es la fuente del PDF; al buscar se tiene en cuenta.

## Lo que dicen los papeles de la acreencia y del recurso (leídos el 19-11)

Yesid los subió en `RAR_012.zip` (GC-08). Todo es preliminar: dice lo que escribió cada
parte, no lo que muestran los soportes.

- **La RRR0827 cambió la decisión.** Es del 15-11-2023 y se notificó el 29-11-2023.
  Revocó la RCG2964 y reconoció **$7.701.420** (hojas 11 y 12). Levantó la causal 1.1 en
  todas las facturas y dejó la 8.1 en las mismas 1.741.
  - Lo reclamado en esas 1.741 facturas suma $347.753.399. De eso, $325.304.839 caben en
    el saldo que registra Comparta. La cuenta es de Claude: el menor entre lo reclamado y
    el saldo, que es la regla con que Comparta aceptó en el recurso.
  - Los otros $230.373.782 no aceptados no son de soportes: Comparta da por pagadas esas
    2.654 facturas.
  - Las retenciones se levantaron ($17.465.091), porque la E.S.E. no paga renta.
- **Hay dos versiones de la RRR0827.** La notificada, en PDF, dice «(15/11/2023)» y
  «REVOCAR». La de Word dice «(12/12/2022)», «Dada… a los (10) días del mes de julio de
  2023» y «Revocar Parcialmente», y trae el cuadro de las 4.395 facturas. Los valores son
  los mismos.
- **Cómo cayó la 8.1** (lo comprobó Claude con el cuadro de la RCG2964):
  - en 1.741 de las 1.798 facturas con saldo, y en ninguna de las 2.597 que Comparta da
    por pagadas;
  - por fecha: todas las facturas con saldo hasta el 26-07-2021 la tienen. Las 57 del 27
    al 31-07-2021 no la tienen, y en el recurso se aceptaron;
  - con el mismo texto en las 1.741, palabra por palabra.
- **Lo que hay sobre el envío:**
  - el formulario, del 21/09/2021, está firmado, pero deja en blanco «No de folios» y «No
    de medios (CD/DVD)», que su instructivo marca obligatorios;
  - la constancia (022) tiene el sello de Comparta del 24 SEP 2021 y la nota «Se recibe
    cuerpo cierto sin verificación de contenido 1 CD - magnético»;
  - FileZilla (021) muestra el cargue al FTP el 23-09-2021, con 46 archivos borrados de
    FACTURAS 2019, 2 envíos fallidos y 8 en cola. El título dice 2022;
  - Comparta amplió el plazo hasta el 28-09-2021 por la lentitud del FTP (Resolución
    L-005, citada en la RRR0827, hoja 4);
  - el FUPD, de Comparta, dice «OPORTUNA», y de las 3 subcarpetas de soportes: «la primera
    contiene 262 pdf y la segunda y tercera se encuentran vacias»;
  - la copia del CD que aportó la Clínica (023) trae 2.764 PDF:
    - «Facturas 2019»: 520;
    - «Facturas 2020»: 681;
    - «Facturas 2021 con anexos»: 496;
    - «Facturas 2021 sin anexos»: 1.067.

    Los de 2019 que alcanzan a verse pesan de 45 a 62 KB y tienen fecha de 2001;
  - en el recurso, Comparta escribió que para 1.015 facturas de la 8.1 llegaron «listados
    de radicación», no los soportes del Anexo 5. Para otras 726 dice que no llegó nada.
- **Lo que no cuadra.** El FUPRR dice que el recurso fue «EXTEMPORÁNEA», pero la RRR0827 lo
  tuvo por presentado a tiempo el 08-11-2022. Fue el décimo día hábil, porque el
  07-11-2022 fue festivo. Lo demás está en el Excel del cruce, en la hoja
  `Lo_que_no_cuadra`.
- **Lo que decide la pregunta central es el CD.** Lo que traía no está en las descargas;
  solo están los pantallazos de la Clínica. Hay que conseguir el CD o una copia completa.
  - *20-11:* por las cifras, lo más probable es que sí esté. `SOPORTES.1` a `.5` traen
    2.764 PDF, tantos como la copia del CD, y por año casi cuadran. Falta comprobarlo
    archivo por archivo: ver «Lo que mostró la búsqueda de las pendientes».

El Excel con todo esto, factura por factura, es `CRUCE_RCG2964_RRR0827_POR_FACTURA.xlsx`.
Se le entregó a Yesid el 19-11, para guardarlo en
`D:\AUDITORIA_GUANE_COMPARTA_2026\08_CRUCE_DEMANDA_FACTURAS_SOPORTES\`. No está en el
repositorio, porque trae los datos del caso.

## El expediente judicial (origen 3, 19-11)

- **Es el proceso 68001-23-33-000-2023-00157-00.** Su índice
  (`Listado_….xlsx`) viene de SAMAI, el sistema de la Jurisdicción Contencioso
  Administrativa.
- **Cada documento trae su huella oficial en la columna «Certificado».** La etapa 2 la
  compara con la que saca el PC: así queda probado que la copia del PC es la publicada.
- **Los documentos 001 a 005 no están, ni en la carpeta ni en el índice.** La demanda
  no está en esta descarga. Sus pretensiones se pueden leer en el auto admisorio
  (006) y en la contestación (010).
- **Las dos carpetas de descarga parecen dos trámites distintos** (sin comprobar):
  - el origen 2 trae el formulario de la acreencia (`FUPD_D07-000086.pdf`), la RCG2964
    con sus acuses y la sábana;
  - el origen 1 trae el del recurso (`FUPRR__R07-000593.pdf`), la RRR0827 con sus
    acuses y la ejecutoria DEJ4021-20231130;
  - el origen 1 también trae los 4.454 ZIP «RADICACION_CUENTAS», la cédula del
    representante legal y su acta de posesión. El origen 2 no los trae.

## Lo que mostró el reconocimiento del 19-11 (orígenes 1 y 2)

Fuente: `D:\AUDITORIA_GUANE_COMPARTA_2026\00_CONTROL_Y_BITACORA\RESUMEN_PARA_EL_CHAT_20261119_093348.txt`.

- **4.495 archivos y 199,41 GB** (como cuenta Windows; en GB decimales son 214).
  El origen 1 tiene 4.472 archivos y 199,06 GB; el origen 2, 23 archivos y 0,35 GB.
- **4.454 son ZIP**, con 26.401 archivos adentro: 26.385 PDF (199,07 GB) y 16 ZIP
  (0,54 GB). Ninguno está cifrado ni dañado. Los ZIP casi no comprimen: descomprimidos
  pesarían 199,61 GB. Por eso no se descomprimen: los PDF se leen dentro del ZIP.
- **41 archivos sueltos:** 35 PDF, 3 Word, 1 Excel y 2 CSV.
- **No hay XML de factura electrónica ni RIPS**, ni sueltos ni dentro de los ZIP.
- **Lo que no apareció:** archivos ilegibles, vacíos, con la extensión cambiada o con
  rutas largas (la más larga tiene 98 caracteres).
- **16 grupos de posibles duplicados** (mismo nombre y tamaño, 0,40 GB). Se confirman
  con el SHA-256.
- **Los 35 PDF sueltos:** 25 escaneados (71 %), 6 con texto (17 %), 2 mixtos (6 %) y
  2 que abren sin páginas. Suman 3.132 páginas.
  - Esa muestra **no dice nada de los 26.385 PDF de los ZIP**, que son el 99,97 % del
    volumen. Por eso salió la versión 2026-11-19.
- **El tiempo:** tardó 1:02:12. El inventario abrió los 4.472 archivos a unos
  94 MB/s, lo mismo que lee el disco (97 MB/s). Es como si cada ZIP se leyera entero
  al abrirlo, probablemente el antivirus (sin comprobar). Una pasada completa por
  todo tardaría entonces de 40 minutos a hora y media.
- **Las partes `D07_804006936_SOPORTES.1` a `.5`** están en los originales (búsqueda
  `--buscar`). Lo que se borró del Temp el 18-11 eran 7 carpetas de 0,14 GB cada una,
  del mismo minuto que la que tenía la parte `.5`. Lo más probable es que fueran copias
  de esas partes, pero se borraron sin listarlas: no se puede comprobar.

## Etapa 1: el reconocimiento

**Qué hace** `tools\RECONOCIMIENTO_AUDITORIA.cmd`, que corre
`tools/auditoria_documental/reconocimiento.py`:

1. comprueba que existen los dos orígenes y que se pueden leer;
2. crea el destino con sus 15 carpetas y prueba que se puede escribir. Si el destino
   queda dentro de un origen, se detiene antes de escribir nada;
3. mide el espacio libre de D: y de C:, y la memoria del equipo;
4. revisa lo que ya está instalado, sin instalar nada:
   - Windows, Python y Node;
   - Tesseract y su idioma español, OCRmyPDF, Ghostscript, Poppler y qpdf;
   - 7-Zip, WinRAR y LibreOffice;
   - Excel y Word;
   - las librerías de Python: PyMuPDF, pdfplumber, openpyxl, python-docx, OpenCV…;
5. hace el inventario inicial. De cada archivo guarda la ruta, el nombre, la
   extensión, el tamaño, la fecha, el tipo según su contenido y si se pudo leer:
   - el tipo sale de los primeros bytes, no de la extensión, y se marca el archivo
     cuya extensión no corresponde;
   - reconoce las facturas electrónicas en XML y los RIPS en JSON;
   - los ZIP se listan por dentro, sin descomprimirlos;
6. toma una muestra de hasta 300 PDF sueltos y otra de hasta 300 de los que están
   dentro de los ZIP. Los de adentro se leen en memoria, sin sacarlos al disco.
   - de cada PDF mira hasta 6 páginas repartidas, para saber cuáles traen texto
     digital y cuáles necesitarán OCR;
   - con eso estima cuántas páginas hay y cuántas irían a OCR, con su rango
     probable;
   - la versión 2026-11-18 solo miraba los sueltos y las 3 primeras páginas;
7. lista también los ZIP que vienen dentro de otro ZIP, en memoria;
8. describe cómo se llaman los archivos, sin mostrar ningún nombre:
   - su forma: «D07_804006936_SOPORTES.1.zip» queda «A99_999999999_AAAAAAAA.9.zip»;
   - cuántos empiezan con un código de soporte que el motor conoce (FEV, HEV, EPI…);
9. mide la velocidad de lectura del disco, para estimar cuánto tardará el SHA-256
   de todo.

**Lo que no hace** queda para la etapa 2: el SHA-256 de todo, las páginas de todos
los PDF, el OCR y la clasificación. Un archivo inventariado no está auditado.

**Cómo se corre.** En el PC del motor, PowerShell en sesión normal, sin
administrador. Tarda de 10 minutos a una hora, según cuántos archivos sean y el
disco. Avisa que sigue vivo cada 20 segundos. Si se corta con Ctrl+C, al volver a
correrlo sigue donde quedó.

```powershell
cd C:\motor-glosas\repo
.\tools\RECONOCIMIENTO_AUDITORIA.cmd --origen "D:\download_2026-11-18_08-34-58" --origen "D:\download_2026-11-18_08-33-05" --origen "D:\EXPEDIENTE DIGITAL 68001233300020230015700_T134394669174603534" --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

Los orígenes van siempre en ese orden: la base guarda cada uno con su número.

Con la base que ya está en el PC, volver a correrlo no repite lo hecho:
- no vuelve a abrir los 4.495 archivos ya inventariados, que tardaron 38 minutos;
- lee el origen nuevo;
- lista los ZIP de adentro;
- toma la muestra nueva.

**Lo que deja en el destino:**

| Carpeta | Archivo |
|---|---|
| `14_BASE_DE_DATOS` | `auditoria.db`: la base SQLite, con todo el detalle |
| `01_INVENTARIO_DOCUMENTAL` | `INVENTARIO_INICIAL_<fecha>.xlsx`, con las hojas Resumen, Archivos, Dentro_de_ZIP, ZIP_de_adentro, Muestra_PDF y Errores |
| `00_CONTROL_Y_BITACORA` | `RESUMEN_PARA_EL_CHAT_<fecha>.txt`: solo cifras |
| `00_CONTROL_Y_BITACORA` | `RECONOCIMIENTO_COMPLETO_<fecha>.json`: el ambiente y las cifras, que se quedan en el PC |
| `00_CONTROL_Y_BITACORA` | `BITACORA_PROCESAMIENTO.md`: la bitácora del proyecto |
| `13_HERRAMIENTAS_Y_SCRIPTS` | una copia del programa, con su huella, para saber con qué versión se hizo |

Ningún informe pisa al anterior: si el nombre ya existe, le agrega un número.

## Lo que mostró la etapa 2 (19-11, 12:16)

Fuente: `D:\AUDITORIA_GUANE_COMPARTA_2026\00_CONTROL_Y_BITACORA\RESUMEN_PARA_EL_CHAT_ETAPA2_20261119_121633.txt`.

- **De los 199,98 GB, solo 0,84 GB son distintos.** Hay 26.537 documentos, pero 2.903
  distintos por la huella: los otros 23.634 son copias exactas. Los archivos de los
  orígenes forman 24 grupos idénticos, con 4.449 copias de más (198,44 GB): casi todos
  los ZIP del origen 1 repiten unos pocos.
- **Los PDF distintos son 2.890, con 15.534 páginas:**
  - 6.815 páginas con texto digital y 8.719 sin texto, que son las que necesitan OCR;
  - 2.820 PDF escaneados, 48 con texto en todas sus páginas y 10 mixtos;
  - 12 PDF sin páginas, y ninguno dañado ni con clave.

  Contando las copias serían 763.977 páginas. El OCR pasa solo por las distintas: a
  0,7 segundos por página, como en la prueba, serían unas 1,7 horas.
- **La fecha que trae cada documento dentro de su ZIP:**

  | Mes | Documentos | Distintos |
  |---|---|---|
  | 2021-11 | 274 | 15 |
  | 2022-01 | 5.528 | 2.764 |
  | 2022-11 | 20.614 | 20 |
  | 2023-12 | 3 | 3 |
  | 2024-01 | 2 | 2 |

  Lo que sugiere, sin comprobar todavía (lo dice el cruce de la etapa 4):
  - los 2.764 distintos de enero de 2022 son tantos como los PDF de la copia del CD
    (2.764);
  - los de noviembre de 2022, la época del recurso, son 20 documentos repetidos 20.614
    veces. Encaja con lo que escribió Comparta: que se aportaron «listados de
    radicación».
- **El expediente es el publicado:** las huellas de sus 76 documentos coinciden con las
  del índice de SAMAI.
- **Hay 20 documentos vacíos**, de 0 bytes: todos iguales.
- **El clasificador del motor no le puso clase a ninguno:** los nombres son números de
  factura o «RADICACION CUENTAS». El tipo de cada soporte sale del OCR.

## Etapa 2: huellas, páginas y texto digital (aprobada el 19-11, GC-08)

**Qué hace** `tools\PROCESAR_AUDITORIA.cmd`, que corre
`tools/auditoria_documental/procesar.py` sobre la base del reconocimiento. Los
orígenes los lee de la base.

1. Saca el SHA-256 de cada archivo de los orígenes.
2. Abre cada ZIP en memoria, y los ZIP que vienen adentro también. De cada documento
   saca su huella, su tipo, según el contenido, y la fecha que el ZIP guarda de él.
3. Cuando la huella de un documento ya apareció, lo anota como copia del primero
   (`igual_a`) y no vuelve a revisar sus páginas.
4. De cada PDF distinto revisa todas las páginas: cuántos caracteres de texto
   digital trae cada una y si trae imagen. El texto va a la base, con su camino al
   original y el método.
5. Clasifica por el nombre, la carpeta o el comienzo de la primera página, con las
   reglas del motor. Es una clase preliminar.

**Qué entrega:**

| Carpeta | Archivo |
|---|---|
| `01_INVENTARIO_DOCUMENTAL` | `INVENTARIO_DOCUMENTAL_<fecha>.xlsx`, con las hojas Resumen, Archivos, Documentos y Duplicados |
| `12_PENDIENTES_DE_REVISION` | `DOCUMENTOS_PENDIENTES_DE_REVISION_<fecha>.xlsx`: lo dañado, lo protegido con clave y lo que no abre |
| `00_CONTROL_Y_BITACORA` | `RESUMEN_PARA_EL_CHAT_ETAPA2_<fecha>.txt`, solo cifras, y la anotación en la bitácora |
| `14_BASE_DE_DATOS` | en `auditoria.db`, las tablas `documentos` y `paginas`, y el buscador `paginas_texto` |

**Cómo se corre.** PowerShell en sesión normal, sin administrador. Primero el piloto:
procesa un ZIP de tamaño mediano y dice cuánto tardaría el resto. Después, todo; lo
del piloto no se repite.

```powershell
cd C:\motor-glosas\repo
.\tools\PROCESAR_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --piloto 1
.\tools\PROCESAR_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

Se puede cortar con Ctrl+C. Al volver a correrlo, sigue donde quedó: cada archivo se
guarda de una sola vez.

## Etapa 4, primera parte: qué PDF hay de cada factura (19-11)

**Qué hace** `tools\RELACIONAR_AUDITORIA.cmd`, que corre
`tools/auditoria_documental/relacionar.py` sobre la base del reconocimiento:

1. **Toma las facturas** del CSV de la acreencia (`D07_804006936_carpeta_….csv`). Si hay
   dos listas distintas, no adivina: pide `--facturas`.
2. **Toma lo que dijo Comparta**, de las sábanas D07 y R07: pagos, glosas, lo aceptado,
   los códigos y lo que dijo en el recurso de cada factura.
3. **Busca el PDF de cada factura** en los orígenes, dentro de los ZIP y de los ZIP de
   adentro. Son los que llevan su número: `D07_<NIT>_[<prefijo>_]<número>[_<parte>].pdf`,
   también con `.pdf.pdf`.
4. **Le anota los acompañantes:** a una factura que va sola en su ZIP, los demás archivos
   de ese ZIP. Por ejemplo, los listados de radicación del recurso.
5. **Si ya corrió la etapa 2, suma las páginas y la fecha** de cada PDF dentro de su ZIP.
   Esa fecha ayuda a separar lo que se armó para la acreencia (septiembre de 2021) de lo
   que se armó para el recurso (noviembre de 2022). Es una pista, no una prueba de envío.
6. **Con las huellas de la etapa 2, cuenta lo distinto:** cuántos PDF distintos hay de
   cada factura, cuántos de los ZIP de cada origen son distintos y qué facturas traen
   el mismo PDF que otra, byte por byte. Ese PDF repetido no es un soporte de esa factura:
   hay que mirarlo.
7. **Busca las sábanas también dentro de los ZIP** (19-11, en la tarde). La del recurso
   (R07) llegó dentro del ZIP de la notificación, y la primera corrida no la vio: hubo
   que dársela con `--sabana`. Ahora la encuentra sola y la lee en memoria, una sola vez
   aunque el ZIP esté repetido.
8. **Cuenta los PDF de factura por la carpeta de adentro del ZIP.** Sirve para ver si
   los 2.763 PDF de enero de 2022 están repartidos como las carpetas del CD (520, 681,
   496 y 1.067). En el resumen para el chat, las palabras de la carpeta que no son
   conocidas salen cambiadas por «A», y los números largos, por «9».
9. **Cuenta las facturas por el año de la factura:** reclamadas, con PDF en cada origen,
   sin PDF y con la 8.1.
10. **Cruza la 8.1 con lo que dijo Comparta en el recurso**, según si hay PDF con su
    número en la descarga de la acreencia, con lo reclamado y lo que está en juego.
11. **Cuenta aparte los PDF vacíos (0 bytes)** (versión 2, 19-11). Llevan el nombre de
    la factura, pero no traen nada. En las tablas no cuentan como PDF de la factura, y
    dos vacíos ya no se toman por «el mismo PDF bajo números distintos». En el Excel,
    cada factura dice cuántos tiene.

**Qué no hace:** no abre los PDF. Que haya un PDF con el número no prueba que traiga los
soportes del Anexo 5. Y que no lo haya no prueba que no se envió: puede tener otro nombre
(GC-06).

**Qué entrega:**

| Carpeta | Archivo |
|---|---|
| `08_CRUCE_DEMANDA_FACTURAS_SOPORTES` | `RELACION_FACTURA_SOPORTE_<fecha>.xlsx`, con las hojas Resumen, Facturas, PDF_de_facturas, Acompanantes, PDF_sin_reclamar y Con_el_NIT_sin_forma |
| `00_CONTROL_Y_BITACORA` | `RESUMEN_PARA_EL_CHAT_CRUCE_<fecha>.txt`, solo cifras, y la anotación en la bitácora |

**Cómo se corre.** PowerShell en sesión normal, sin administrador; tarda un par de
minutos. Abre la base en modo de solo consulta, así que puede correr mientras la etapa 2
trabaja. Se vuelve a correr cuando la etapa 2 termine.

```powershell
cd C:\motor-glosas\repo
.\tools\RELACIONAR_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

## Etapa 4, segunda parte: buscar las pendientes por otros caminos (20-11)

Lo pidió Yesid el 20-11, sobre las partes `D07_804006936_SOPORTES.1` a `.5` y el PDF
suelto `D07_804006936_161171.pdf` de la carpeta `SoportesDetalle` de la descarga de la
acreencia: «revisar bien en esta rutas ... si de esas 609 que quedaron pendientes se puede
encontrar algo cualquier archivo y con nombre de su pdf nos sirve».

**Por qué hacía falta.** El cruce de la primera parte solo reconoce los PDF que se llaman
como pidió la liquidación: `D07_<NIT>_[prefijo_]número[_parte].pdf`. Un archivo con otro
nombre («HISTORIA 150000.pdf»), una carpeta con el número adentro del ZIP, o el número
dentro del texto de otro PDF, no los veía.

**Qué hace** `tools\BUSCAR_PENDIENTES_AUDITORIA.cmd`, que corre
`tools/auditoria_documental/buscar_pendientes.py`:
1. **Toma las pendientes:** las facturas con la 8.1 sin un PDF con su número en la descarga
   de la acreencia. Con `--todas`, todas las reclamadas que no lo tienen.
2. **Busca su número en el nombre de cada archivo** de los tres orígenes, suelto, dentro de
   un ZIP o dentro de un ZIP de adentro, con cualquier forma de nombre. También lo busca en
   las carpetas de adentro de los ZIP y en el nombre de los ZIP.
3. **Lo busca en el texto de las páginas** que ya están en la base: el texto digital de la
   etapa 2 y el OCR de la etapa 5.
   - Un documento que nombra 20 o más facturas reclamadas se cuenta aparte, como «lista»:
     la resolución, un listado de radicación. No es un soporte.
   - De cada página dice qué es (por sus palabras), si el número tiene la palabra «factura»
     al lado y si el documento es el PDF de otra factura. Eso último es un soporte guardado
     junto con el de otra factura.
4. **Anota los nombres parecidos.** Un PDF con forma de factura y un número que no está en
   la lista puede ser un error de digitación: un dígito cambiado, dos al revés, uno de más
   o uno de menos. Por ejemplo, el `161171` que señaló Yesid, si no está en la lista.
5. **Hace el inventario de cada archivo de los orígenes.** En el resumen van los de la
   descarga de la acreencia, entre ellos las cinco partes de `SoportesDetalle`: cuántos
   archivos trae cada una, cuántos son PDF de factura, cuántos tienen otro nombre y
   cuántos están vacíos.

**Lo que no hace:**
- No abre los ZIP ni los PDF: todo sale de la base, en modo de solo consulta.
- No hace OCR. Las páginas escaneadas que la etapa 5 no leyó no tienen texto; el Excel las
  lista en la hoja `Sin_texto`. Son sobre todo los PDF de las facturas sin la 8.1, que se
  leen con `LEER_SOPORTES_AUDITORIA.cmd --todas`.
- Que un archivo lleve el número no prueba que sea el soporte de esa factura, ni que se
  entregara con la acreencia (GC-06, GC-07): se abre y se revisa.

**Qué entrega:**

| Carpeta | Archivo |
|---|---|
| `08_CRUCE_DEMANDA_FACTURAS_SOPORTES` | `PENDIENTES_BUSQUEDA_<fecha>.xlsx`, con estas hojas: Resumen; Pendientes (una fila por factura: lo que se halló y su estado); Por_el_nombre; En_el_texto (con el texto alrededor del número); Parecidos; Archivos_de_los_origenes; Sin_texto |
| `00_CONTROL_Y_BITACORA` | `RESUMEN_PARA_EL_CHAT_PENDIENTES_<fecha>.txt`, solo cifras y nombres enmascarados, y la anotación en la bitácora |

**Cómo se corre.** PowerShell en sesión normal, sin administrador. Tarda un par de minutos.

```powershell
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\BUSCAR_PENDIENTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

## Las glosadas con y sin soportes, para buscarlas (20-11)

Lo pidió Yesid el 20-11, con el cruce del 19-11 a la 1 de la tarde en la mano: «aca sale
esto chorro de facturas y supestamenta todas tienen soporte yo solo necesito las que me
glosaron y de esas cuales tienen y cuales no para buscarlas».
- Ese cruce (`RELACION_FACTURA_SOPORTE_20261119_130434.xlsx`) es de la versión 1. Ni trae la
  columna de la glosa 8.1.
- Además, el cruce solo dice si hay un PDF con el número de la factura. «Tiene PDF» no
  quiere decir «tiene soporte»: lo que trae el PDF lo dice la etapa 5.

**Qué hace** `tools\GLOSADAS_SOPORTES_AUDITORIA.cmd`, que corre
`tools/auditoria_documental/glosadas_soportes.py`:
1. **Toma solo las facturas con la 8.1.**
2. **Pone cada una en un grupo** por el tipo de su PDF, el de la etapa 5:
   - **A.** con soportes de la atención;
   - **B.** solo papeles administrativos;
   - **C.** solo la factura;
   - **D.** sin PDF con su número en ningún origen.

   Las que tuvieran PDF sin leer, o sin nada que se reconozca, van en hojas aparte. Hoy, en
   la 8.1, no hay ninguna.
3. **De cada una dice:**
   - la plata reclamada y la que está en juego;
   - lo que dijo Comparta en el recurso;
   - qué trae el PDF y en qué página, y dónde está el PDF;
   - si está en la descarga de la acreencia;
   - qué hacer para buscarla.

   A las que no tienen PDF en la descarga de la acreencia les suma lo que halló la búsqueda
   de las pendientes, con las mismas reglas de `buscar_pendientes.py`.
4. **El resumen para el chat** da la plata de cada grupo. El informe dejó «[en el Excel]» la
   de los grupos B y C.

**Qué no hace:** no vuelve a leer los PDF. Si falta la etapa 5, lo dice y para. Que una
factura esté en el A no prueba que el soporte cumpla el Anexo 5. Que esté en el C o en el D no
prueba que no se atendió (GC-06).

**Qué entrega:**

| Carpeta | Archivo |
|---|---|
| `08_CRUCE_DEMANDA_FACTURAS_SOPORTES` | `GLOSADAS_CON_Y_SIN_SOPORTES_<fecha>.xlsx`, con las hojas Resumen, Todas, A_Con_soportes, B_Solo_administrativos, C_Solo_la_factura y D_Sin_PDF. En cada hoja, lo que más plata tiene en juego va primero |
| `00_CONTROL_Y_BITACORA` | `RESUMEN_PARA_EL_CHAT_GLOSADAS_<fecha>.txt`, solo cifras, y la anotación en la bitácora |

**Cómo se corre.** PowerShell en sesión normal, sin administrador. Tarda un par de minutos.

```powershell
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\GLOSADAS_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

Se probó con carpetas inventadas: 9 pruebas nuevas. Se dañó el código a propósito en 10
partes, y las pruebas lo atraparon las 10 veces. La primera tanda atrapó 9. Faltaba una
prueba con pagos, porque en las facturas de prueba lo en juego era igual a lo reclamado.

**Lo que mostró en el PC (20-11, 11:58).** La fuente es
`RESUMEN_PARA_EL_CHAT_GLOSADAS_20261120_115830.txt`, que subió Yesid. El Excel es
`GLOSADAS_CON_Y_SIN_SOPORTES_20261120_115830.xlsx`. Todo es preliminar.

| Grupo | Facturas | Reclamado | En juego |
|---|---:|---:|---:|
| A. Con soportes de la atención | 397 | $27.127.841 | $27.008.491 |
| B. Solo papeles administrativos | 98 | $4.674.950 | $4.674.950 |
| C. Solo la factura | 639 | $78.345.946 | $69.003.166 |
| D. Sin PDF con su número | 607 | $237.604.662 | $224.618.232 |
| **Total** | **1.741** | **$347.753.399** | **$325.304.839** |

- **Para buscar quedan 1.344 facturas** (B, C y D), con $298.296.348 en juego: el 92 % de lo
  que está en juego por la 8.1.
- **Las cifras cuadran con las de antes:**
  - el total es el del cruce;
  - el A es el de la lectura;
  - el D más las 2 que tienen su PDF solo en el recurso ($1.938.250) da los $226.556.482 de
    las 609.
- **Lo que dijo la búsqueda de esas 609:** 599 solo en listas, 7 con algo, 2 con PDF en otro
  origen y 1 con un nombre parecido. Son las mismas cifras de las 10:59.
- Con esto se sacó la versión 4 del informe ejecutivo, con la plata de B y C.

## Etapa 5: qué trae cada página del PDF de cada factura (19-11)

Lo pidió Yesid el 19-11: «si de las facturas glosadas que son tantas si trae el soporte
en el pdf tal con folio tal».

**Qué hace** `tools\LEER_SOPORTES_AUDITORIA.cmd`, que corre
`tools/auditoria_documental/leer_soportes.py` sobre la base de las etapas 1 y 2:

1. **Toma las facturas con la 8.1** (con `--todas`, también las demás) y el PDF que
   lleva su número, con el mismo cruce de la etapa 4.
2. **Lee cada página una sola vez.** Un PDF repetido se lee una vez, por la huella:
   - la página con texto digital, con el texto que sacó la etapa 2;
   - la escaneada, con OCR en el PC: PyMuPDF y el idioma español de Tesseract, sin
     internet y sin IA. El texto queda en la base con el método «OCR», en el buscador
     y con una medida de su calidad, de 0 a 1.
3. **Dice qué es cada página por sus palabras.** Manda el título: si en las primeras
   letras sale, por ejemplo, «EPICRISIS» o «FACTURA ELECTRÓNICA DE VENTA», esa es la
   clase. Si no, gana la que más frases suma. Guarda la frase que lo muestra. Las
   clases: factura, detalle de cargos, historia clínica, epicrisis, urgencias,
   consentimiento, autorización, orden o fórmula, resultados de apoyo diagnóstico,
   medicamentos, cirugía, anestesia, recibido del usuario, RIPS, listado de radicación,
   documento de identidad, afiliación y contrato. Lo que no encaja queda «sin clase», y
   lo que trae menos de 30 letras, «ilegible o en blanco».
4. **Arma la respuesta por factura:** qué trae su PDF y en qué página, por ejemplo
   «factura: pág. 1 · historia clínica: págs. 2-4 · autorización: pág. 5», y siete
   preguntas de sí o no: factura, detalle de cargos, registros clínicos, autorización,
   orden o fórmula, resultados y recibido del usuario.
5. **Lo cruza con lo que dijo Comparta en el recurso**: «no se aportó nada» o «solo
   listados de radicación», frente a lo que trae el PDF.

**Qué no hace:**
- La clase es PRELIMINAR: sale de palabras clave y se revisa a mano antes de usarla.
- No compara con el Anexo Técnico 5: su texto oficial no está cargado.
- No es una auditoría médica: no dice si el servicio se prestó (GC-06).
- Que el PDF traiga un soporte no prueba que Comparta lo recibiera con la acreencia.
- «Página» es la del PDF. El folio que trae sellado el papel puede ser otro.

**Qué entrega:**

| Carpeta | Archivo |
|---|---|
| `08_CRUCE_DEMANDA_FACTURAS_SOPORTES` | `FOLIOS_POR_FACTURA_<fecha>.xlsx`, con las hojas Resumen, Por_factura (una fila por factura, con el tipo de su PDF, las páginas por mirar, dónde está cada copia de su PDF y sus PDF vacíos), Paginas (una fila por página: clase, frase, cómo empieza, cómo se leyó y calidad), Comienzos_sin_clase (los formatos que no se reconocieron) y Palabras_sin_clase (las palabras que más se repiten en lo que no se reconoció, para afinar las clases) |
| `00_CONTROL_Y_BITACORA` | `RESUMEN_PARA_EL_CHAT_FOLIOS_<fecha>.txt`, solo cifras, y la anotación en la bitácora |
| `14_BASE_DE_DATOS` | en `auditoria.db`, el texto del OCR (tabla `paginas`, método «OCR»), la clase de cada página (`folios`) y lo terminado (`folios_hechos`) |

**El idioma del OCR.** Va en
`D:\AUDITORIA_GUANE_COMPARTA_2026\13_HERRAMIENTAS_Y_SCRIPTS\tessdata\spa.traineddata`.
Si falta, `--bajar-idioma` lo baja una sola vez del registro público de npm: el paquete
`@tesseract.js-data/spa` 1.0.0, de unos 10 MB, el mismo que se probó el 19-11. Antes de
guardarlo comprueba su huella (SHA-256 `0b0fcbb4…7c96`): si no es la del archivo
probado, no lo guarda. Esa descarga es lo único que sale a internet, y no lleva nada
del caso.

**Cómo se corre.** PowerShell en sesión normal, sin administrador. El OCR corre en
varios procesos a la vez (por defecto, los núcleos del PC menos uno, hasta 4). Primero el
piloto, con 20 PDF repartidos en toda la lista: dice cuánto tardaría lo demás en ese PC.

```powershell
cd C:\motor-glosas\repo
.\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --bajar-idioma --piloto 20
.\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

Se puede cortar con Ctrl+C. Al volver a correrlo sigue donde quedó: cada PDF se guarda de
una sola vez, y lo que ya se leyó no se repite. Si el OCR falla en las primeras páginas,
para y dice por qué. Si un proceso se cae por falta de memoria, lo dice: se vuelve a
correr con `--procesos 1`.

**La versión 2 (19-11, después del piloto):**
- **Las clases se afinan sin repetir el OCR.** El texto de cada página queda en la base.
  Si cambian las reglas de las clases o de la calidad, al volver a correrla se
  recalculan con ese texto, en segundos, y el resumen lo dice.
- **En el Excel, cómo empieza cada página.** La hoja Paginas trae las primeras letras de
  cada página, que casi siempre son el título. La hoja Comienzos_sin_clase junta las
  páginas sin clase que empiezan igual, con los números cambiados por 9: son los
  formatos que las reglas todavía no reconocen. El Excel no sale del PC.
- **La calidad del OCR ya no castiga los números.** La primera medida solo contaba las
  palabras de puras letras. Con el OCR de verdad, en el contenedor:
  - una factura inventada, leída sin un error, daba 0,54 («regular»); ahora da 0,92;
  - una historia clínica pasó de 0,85 a 1;
  - una página de puro ruido da 0,23.
- **Un PDF vacío (0 bytes) no se lee:** se anota aparte, con dónde está.
- **Un PDF dañado o con clave no se vuelve a intentar** en cada corrida. Solo se reintenta
  el OCR de una página que falló.
- **Los avisos del OCR ya no salen en pantalla.** «Image too small to scale» y
  «Line cannot be recognized» los escribe Tesseract cuando encuentra rayas de 1 o 2
  puntos. No son errores, y en la primera corrida llenaron la pantalla.
- **Frases nuevas:** evolución y notas médicas, signos vitales, control de líquidos,
  interconsulta, valoración, atención inicial de urgencias, solicitud de autorización
  (aparte de la autorización), referencia o traslado, órdenes médicas, tomografía,
  resonancia, electrocardiograma, patología y química sanguínea.

**La versión 3 (19-11): la segunda pasada de las ilegibles.** Lo pidió Yesid al ver la
lectura completa: «necesito que esas 898 que son ilegibles se vuelvan legibles asi nos
toque con otro lector de OCR». Con `--releer`, cada página que quedó ilegible, y cada
una sin clase con texto malo (calidad menor de 0,5), se vuelve a leer en el PC, sin
internet ni IA:
1. derecha, con el contraste estirado: así salen las fotocopias muy claras;
2. si no sale, de lado y de cabeza: el OCR de la primera pasada no endereza las páginas;
3. si todavía no sale, con el modelo «best» de Tesseract, más preciso y más lento. Viene
   en el mismo paquete público de npm; `--bajar-idioma` lo baja y comprueba su huella
   (SHA-256 `00623777…a70`).

Se queda con la lectura que más palabras limpias trae. Una página sin clase solo cambia
si la lectura nueva es mejor que la primera. Lo que al final no tiene texto queda:
- **«en blanco (sin tinta)»**, si no tiene tinta que se pueda medir (menos de 0,05 % de
  la página);
- **«con tinta, sin texto legible (revisar a mano)»**, si tiene algo: letra a mano,
  sellos, firmas o fotos. Esas van en el Excel con factura, PDF y página, para mirarlas.

La tinta no decide antes de leer: una fotocopia muy clara puede no tener tinta medible y
sí leerse con el contraste estirado.

Se probó con el OCR de verdad, en el contenedor y en dos procesos. Las páginas fueron
inventadas:
- una girada de lado se leyó entera, y quedó como historia clínica;
- una fotocopia muy clara dio 23 palabras con el contraste estirado, y 0 sin él;
- una en blanco quedó «en blanco».

**Lo que no hace:** la letra a mano no la lee bien ningún OCR que corra en el PC. Un OCR
de internet (Google, Microsoft) la leería mejor, pero son historias clínicas: solo con la
autorización expresa de Yesid (regla 5 del encargo).

```powershell
cd C:\motor-glosas\repo
.\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --bajar-idioma --releer --piloto 50
.\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --releer
```

El piloto relee 50 páginas repartidas. Se puede cortar con Ctrl+C y sigue donde quedó.

**La copia del programa es la que arrancó** (versión 3). La lectura de las 14:55 la hizo
la versión 1, pero la copia que guardó al final era la versión 2: se fusionó mientras
corría, y la copia se leía del disco al terminar. Lo comprobó Claude con las huellas:
`leer_soportes_2026-11-19_73146b4a737c.py` es la versión 2 con finales de línea de
Windows, y la versión 1 es la del piloto, `…_b1658d13d575.py`. Desde la versión 3, cada
programa se guarda en memoria al arrancar, y la copia sale de ahí.

**La versión 4 (19-11, con lo que mostró la segunda pasada).** Nada de esto repite el OCR:
sale del texto y de la tinta que ya están en la base, y al correrla se recalcula solo.
- **Las «casi en blanco» se separan de las que hay que mirar a mano.** De las 842 páginas
  con tinta y sin texto, 662 tienen entre 0,05 % y 0,2 % de tinta. Eso suele ser una hoja
  en blanco con motas del escáner, o una marca pequeña: un número, un sello chico, unas
  iniciales. Ahora quedan «casi en blanco (motas o una marca pequeña)», y «con tinta, sin
  texto legible (revisar a mano)» queda para las de 0,2 % o más: unas 180. Es una medida
  de la tinta, no una mirada: está pendiente que Yesid abra unas cuantas. Si ve firmas o
  sellos en las de 0,05 % a 0,2 %, el umbral (`UMBRAL_CASI_EN_BLANCO`) se baja, y las
  páginas cambian solas en la siguiente corrida, con la tinta guardada.
- **El tipo de PDF de cada factura** (lo propuso Claude), por las clases de sus páginas:
  - **con soportes de la atención:** trae registros clínicos (historia, epicrisis,
    urgencias, medicamentos, cirugía, anestesia, traslado o consentimiento), órdenes o
    fórmulas, resultados de apoyo diagnóstico o el recibido del usuario;
  - **solo papeles administrativos:** trae afiliación, documento de identidad,
    autorización, solicitud de autorización, RIPS, listado de radicación o contrato, y
    nada de lo anterior;
  - **solo el cobro:** la factura o el detalle de cargos, y nada más que se reconozca;
  - **nada que se reconozca.**

  Al lado va cuántas páginas quedan **por mirar** (sin clase, ilegibles, sin leer o con
  tinta sin texto legible) y cuántas casi en blanco: una factura de «solo el cobro» con
  páginas por mirar todavía puede traer un soporte. El resumen trae la tabla de los
  tipos, y los cruza con lo que dijo Comparta en el recurso, con la plata reclamada de
  las que traen soportes. Es una clasificación preliminar por palabras: no dice si el
  soporte cumple el Anexo Técnico 5, que no está cargado.
- **La calidad del OCR solo cuenta las páginas con texto.** Una hoja en blanco no es un
  OCR malo. La versión 3 contaba las 6.043 páginas del OCR, también las 895 sin texto,
  que dan calidad 0 o un número sin sentido (en una prueba, una firma dio 1). De las 986
  «malas», las páginas con texto mal leído eran 120 (versión 4, 16:48).
- **Un PDF que abre bien y no tiene páginas cuenta como leído.** Era el «faltan: 1» del
  resumen de las 15:54: la versión 3 solo contaba como leídos los PDF con páginas o con
  error. Por las cifras, es uno de los 12 PDF sin páginas que encontró la etapa 2; no se
  comprobó cuál en el PC. Ahora el resumen dice «leídos: N (sin páginas: K)».
- **La tabla de las clases ya no se descuadra** con las etiquetas largas, y el resumen
  cabe en la pantalla del PC, de unas 100 columnas.
- **En el cruce (`relacionar.py`, versión 2026-11-19.3),** la tabla por año usa columnas
  del ancho justo: con siete columnas pasaba de 100 y se partía en la pantalla.

Se probó en el contenedor, también con el OCR de verdad: una base hecha con la versión 3
pasó a la 4 sin releer nada. La hoja con motas (0,12 % de tinta) pasó de «para mirar a
mano» a «casi en blanco», la blanca siguió en blanco y la de la firma (0,28 %) siguió para
mirar a mano.

```powershell
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
.\tools\RELACIONAR_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

Sesión normal, sin administrador. La lectura no tiene nada pendiente de OCR: solo
recalcula, en segundos, y arma el resumen y el Excel nuevos.

**La versión 2026-11-20 (con lo que mostró la corrida con `--todas` del 20-11, a las
09:55):**
- **El resumen dice aparte lo de ESTA CORRIDA:** cuántos PDF leyó de cada grupo y cuántas
  páginas pasaron por el OCR. Los grupos son las facturas con la 8.1, las demás (con
  `--todas`) y los demás PDF (con `--demas`).
  - Antes esa línea quedaba debajo de las páginas de la 8.1.
  - En la corrida de las 09:55, las 1.617 páginas de las facturas sin la 8.1 parecían de
    la 8.1, y el resumen no decía nada más de lo que se leyó.
- **Con `--todas`, el resumen trae las facturas sin la 8.1:** cuántas tienen PDF, cuántos
  PDF se leyeron, sus páginas y el tipo de su PDF. Antes solo lo traía el Excel, en la
  hoja `Por_factura` con «glosa 8.1» = no.
- **`--demas` lee los demás PDF escaneados:** los que no son el PDF de ninguna factura
  reclamada, con o sin la 8.1. Son listados, documentos del expediente y anexos de la
  acreencia.
  - No van al Excel por factura. Su texto queda en la base, y
    `BUSCAR_PENDIENTES_AUDITORIA.cmd` busca también ahí.
  - Después de la búsqueda de las 10:05 quedaban 1.934 páginas sin texto, en 197
    documentos. Unas 895 son de la 8.1: ya pasaron por el OCR y no tienen texto. Las otras,
    unas 1.039, son de esos documentos. La cuenta es de Claude; falta verla en la hoja
    `Sin_texto`.

Se probó con carpetas inventadas: 6 pruebas nuevas. Se dañó el código a propósito en 12
partes, y las pruebas lo atraparon las 12 veces.

```powershell
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --todas --demas
.\tools\BUSCAR_PENDIENTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

Sesión normal, sin administrador. La lectura solo pasa por el OCR lo que falta. A 0,45
segundos por página con 4 procesos, unas 1.039 páginas son unos 8 minutos; el programa
dice su cálculo antes de empezar.

## El informe ejecutivo preliminar (19-11)

Lo pidió Yesid: «preparar un buen informe y mirar que podemos salvar que podemos sacar de
todo esto porque es un caso que queremos ganar todo no perder nada», y «sin el membrete de
sinac» (GC-09).

**Se le entregó** `INFORME_EJECUTIVO_AUDITORIA_COMPARTA.docx`, de 10 páginas, para guardarlo
en `D:\AUDITORIA_GUANE_COMPARTA_2026\11_INFORMES_CONSOLIDADOS\`. No está en el repositorio,
porque trae las cifras del caso. Tampoco el programa que lo armó, por la misma razón.

**Qué trae:**
- lo esencial, en una caja;
- los valores por separado (GC-06), dónde está la plata y lo que pasó, en orden;
- cómo se hizo, y el avance con cantidades reales;
- lo que se encontró;
- qué se puede salvar, grupo por grupo;
- lo que puede hacer perder plata, y el plan para no perder nada;
- las preguntas para la apoderada y lo que el informe no dice;
- de dónde sale cada cifra.

**Los grupos de la 8.1** (preliminar):

| Grupo | Facturas | Plata | Cómo está hoy |
|---|---:|---|---|
| A. El PDF trae soportes de la atención | 397 | $27.127.841 reclamados | la más fuerte |
| B. Solo papeles administrativos | 98 | por sumar en el Excel | media: pueden pasar al A |
| C. El PDF trae solo la factura | 639 | por sumar en el Excel | débil por el lado del PDF |
| D. Sin PDF con su número | 607 (609 en la descarga de la acreencia) | $226.556.482 en juego | débil hoy, y es la más grande |

Fuera de la 8.1 quedan dos partidas:
- $230.373.782 de las 2.654 facturas que Comparta da por pagadas, que están por auditar;
- $7.701.420 que ya se reconocieron en el recurso.

**Lo que más pesa para las 1.741:**
- la 8.1 se puso en bloque;
- Comparta recibió el CD «sin verificación de contenido»;
- en 395 facturas dijo «no se aportó nada», y el PDF sí trae algo.

**Lo que decide el resto** es el CD del 24-09-2021 (P-230).

*20-11:* la búsqueda de las pendientes mostró que lo más probable es que el CD sea lo mismo
que `SOPORTES.1` a `.5`. Si es así, el CD prueba la entrega de las 1.132 facturas con PDF,
pero no saca facturas del grupo D. El informe entregado el 19-11 todavía no lo dice.

**La versión 2 (20-11).** Yesid: «necesito un informe de todo esto a medio dia». Se le
entregó `INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261120.docx`, sin membrete (GC-09), para
guardarlo junto al del 19-11, sin reemplazarlo. En la vista previa del contenedor son 11
páginas; en Word, con la Bookman, salen más. Tampoco está en el repositorio, porque trae las
cifras del caso. Lo nuevo:
- en lo esencial, las 609: 601 solo en listas ($224.131.482) y 8 con pista ($2.425.000), y
  que el CD ya no promete salvarlas;
- la sección 4.7, con la búsqueda: las partes de `SoportesDetalle`, el resultado y el CD
  frente a la descarga, año por año;
- el grupo D, los riesgos y el plan, que ahora empieza por el archivo de la Clínica, las 8
  pistas y la búsqueda por paciente;
- dos preguntas más para la apoderada, y las fuentes nuevas en el anexo A;
- la nota de que las partes se descomprimieron dentro de la descarga original el 20-11.

Faltaban los resúmenes de la lectura con `--demas` y de la búsqueda que Yesid estaba
corriendo. Si cambian algo, sale otra versión.

**La versión 3 (20-11, mediodía).** Yesid subió los resúmenes de las 10:52 y las 10:59: «ahora
si sacame el informe». Se le entregó `INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261120_v3.docx`,
con las mismas reglas: sin membrete, para guardarlo junto a los anteriores, sin
reemplazarlos. Trae lo de abajo: 599 solo en listas, 10 con pista, la lectura de los 62 PDF
que no son de ninguna factura, y que 1.599 de las 1.615 facturas sin la 8.1 con PDF traen
solo la factura.

**La versión 5 (10-12).** Yesid preguntó qué cambió desde la vez pasada y pidió el informe
«mas completo pero mas corto y que se entienda super bien». Se le entregó
`INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261210_v5.docx`, con las mismas reglas que los
anteriores:
- sin membrete (GC-09) y en Bookman;
- para guardarlo junto a los anteriores, sin reemplazarlos;
- fuera del repositorio, igual que su programa.

En la vista previa son 6 páginas; la versión 4 pasaba de 11. Se entregó dos veces el 10-12: a la
primera le faltaban dos hechos en contra que traían las versiones anteriores, el de los 262
PDF del formulario y el de la carpeta del CD «Facturas 2021 sin anexos». Vale la segunda. Lo
nuevo:
- el archivo de la Clínica: soportes de la atención en 127 de las 1.344 por buscar
  ($20.509.607);
- los sellos de recibido: 336 de las 1.741, con fechas que casi nunca coinciden con la hoja
  ESCANER (62 de 830);
- los errores del libro de conciliación;
- un plan que empieza por las 127 y por aclarar la fecha de radicación.

Detalle y correcciones: `bitacora/2026-12-10_1210_auditoria-guane-comparta-el-informe-ejecutivo-version-5.md`.

**La versión 6 (10-12, tarde).** Sale con lo que mostraron el diagnóstico de las 12:43 y la
revisión del Excel de los sellos (abajo, en «Lo que mostró el diagnóstico…»). Es
`INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261210_v6.docx`, con las mismas reglas, para guardarlo
junto al v5 sin reemplazarlo. Se entregó dos veces. La primera decía que la fecha leída era
la del sello y que iba de 4 a 27 días antes que el escáner; el Excel mostró que no. Vale la
segunda, que cambia la parte 5.4, la caja de lo esencial, un riesgo, el paso 2 del plan y el
anexo:
- la fecha que tomó el detector casi nunca es la del sello, sino una fecha impresa;
- donde se lee la fecha propia del sello, coincide con el escáner en 165 de 203 (81 %);
- por su forma, lo más probable es que el sello sea de Comparta.

**El informe único (10-12, noche).** Yesid pidió juntar el v5, el v6 y lo de noviembre «como
si fuera de hoy», sin decir qué es nuevo y qué es viejo (GC-10). Se le entregó
`INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261210.docx`: 7 páginas en la vista previa, sin
membrete y en Bookman, sin número de versión. Además de lo del v5 y el v6, trae de las notas
de noviembre:
- el cuadro de la RCG2964: lo glosado supera lo reclamado en $75.373.036, sin explicación;
- lo que más dice la 8.1 (RIPS, contrato, afiliación, autorización y detalle de cargos), y
  que en las carpetas originales no hay RIPS ni XML;
- lo que dijo Comparta, por factura y con la plata, y el año de las facturas sin PDF;
- los 3.026 PDF de la descarga y los 262 del FTP;
- las retenciones levantadas en el recurso;
- lo que no cuadra en los papeles: 4.394 contra 4.395, el apoderado, el FUPRR
  «EXTEMPORÁNEA», las dos RRR0827 y la fecha que cita la demanda;
- las unas 180 páginas con tinta y sin texto legible, para mirar a mano.

**El informe del 17-12.** Yesid preguntó qué faltaba «para tener ya todo listo el informe con
todo». Aprobó hacerlo antes de las matrices: «Sí, después del informe». La carpeta
`11_INFORMES_CONSOLIDADOS` del PC estaba vacía: los informes del 19-11 al 10-12 se entregaron por el
chat y no se guardaron ahí. Se armó con esta guía y las notas, y se entregó
`INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261217.docx`:
- es uno solo, escrito como de hoy (GC-10), sin membrete y en Bookman;
- tiene 13 páginas en la vista previa;
- reemplaza a todos los anteriores;
- suma la radicación de Comparta, el NAS, las fechas de corte, las carpetas de evidencia y los
  sellos de la versión 2026-12-10.4;
- trae un anexo B que dice dónde está cada archivo de la auditoría.

Cada número se buscó en sus fuentes antes de entregarlo. Detalle en
`bitacora/2026-12-17_1621_auditoria-guane-comparta-el-informe-ejecutivo-del-17-12.md`.

**El informe del 18-12.** Yesid pidió actualizarlo («Actualizar el informe»), y se entregó
`INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261218.docx`, de 14 páginas, que reemplaza al del 17-12
(GC-10). Cambia en esto:
- las carpetas de evidencia están en `E:\NAS_COMPARTA\SOPORTES` (GC-12), en el punto 9 de lo
  esencial, en el apartado 5.10 y en el anexo B;
- el anexo B da por hechas las matrices, el Excel de factura por factura y el Excel por origen
  (GC-13);
- el plan ya no trae armar las matrices, y en su lugar trae mirar las 4 aceptadas de más (H16);
- suma lo de H14 (en la sábana del recurso, lo glosado y lo reclamado difieren solo en
  $3.021.437), lo de H16 (las 61 aceptadas) y las 601 «NO REPORTA» de la hoja ESCANER, con sus
  fuentes en el anexo A.

**El mismo informe, con lo que se puede subsanar (18-12).** Después de la corrida de las 09:54,
Yesid volvió a pedir «Actualizar el informe». Se entregó con el mismo nombre y la misma fecha
(GC-10), y quedó de 15 páginas. Reemplaza al de 14 que se entregó antes ese día, y trae esto:
- el punto 10 de lo esencial, con las cifras de lo que se puede subsanar (GC-14 y GC-15);
- el apartado 5.11, con las ocho razones, la tabla 11 (la de cada grupo pasa a ser la 12) y lo
  que no dice;
- un renglón en «Cómo se hizo», otro en el plan (revisar a mano una muestra de cada respuesta,
  empezando por la que quedó POR REVISAR) y otro en «Lo que este informe no dice»;
- en los anexos, los archivos de la corrida de las 09:54, que dan lo mismo que la del 17-12, y el
  Excel de lo que se puede subsanar.

Cada cifra nueva se comparó con el RESUMEN_PARA_EL_CHAT_MATRICES de las 09:54. Cada cambio se
revisó en la vista en PDF, y en el anexo B se ensanchó la columna de los nombres para que no se
partieran.

## Lo que mostró la lectura con `--demas` y la búsqueda de las 10:59 (20-11)

Fuentes: `RESUMEN_PARA_EL_CHAT_FOLIOS_20261120_105205.txt` y
`RESUMEN_PARA_EL_CHAT_PENDIENTES_20261120_105923.txt`, que subió Yesid. Todo es preliminar.

- **La lectura de las 10:52** corrió con el programa fusionado: la copia que guardó es
  `leer_soportes_2026-11-20_79f41e2d0107.py`.
  - Leyó con OCR 62 PDF que no son de ninguna factura: 1.040 páginas en 12:00, con 4
    procesos (0,69 segundos por página). La cuenta de Claude era de unas 1.039.
  - Esos 62 PDF tienen 4.487 páginas: 4.330 quedaron con texto y 157 sin texto.
  - El resumen ya trae lo de cada corrida y las facturas sin la 8.1. De esas 2.654, 1.615
    tienen PDF: 1.599 traen solo la factura, 10 traen soportes de la atención, 2 solo
    papeles administrativos y 4 nada que se reconozca.
  - Quedan 167 páginas nuevas para la segunda pasada (`--releer`). Es opcional, porque la
    primera vez dio texto en 19 de 1.028.
- **La búsqueda de las 10:59**, con todo lo escaneado ya leído:
  - las páginas con texto pasaron de 13.600 a 14.483. Las sin texto quedaron en 1.051, de
    147 documentos: las 895 de la 8.1 y unas 157 de los otros PDF, en blanco, casi en blanco
    o con tinta que el OCR no lee;
  - las listas pasaron de 2 a 11: el OCR dejó leer los listados de radicación;
  - 2 pendientes más salen en un documento que no es una lista, en páginas de listados de
    radicación más cortos (3 páginas). No son soportes, pero pueden mostrar la radicación.

  | Las 609 | A las 09:08 | A las 10:05 | A las 10:59 | En juego a las 10:59 |
  |---|---:|---:|---:|---:|
  | Solo salen en listas | 602 | 601 | 599 | $223.884.402 |
  | Hay algo con su número: abrir y revisar | 4 | 5 | 7 | $730.430 |
  | Su PDF está en la descarga del recurso | 2 | 2 | 2 | $1.938.250 |
  | Un nombre parecido | 1 | 1 | 1 | $3.400 |

  Con alguna pista quedan 10 facturas, con $2.672.080 en juego: el 1,2 % de lo que está en
  juego en las 609.
- **Con esto se cerró la búsqueda en lo que hay en el PC.** Lo que puede salvar las 599 está
  fuera de las descargas: el archivo de la Clínica, la búsqueda por paciente y los
  argumentos jurídicos. El Excel de la búsqueda dice en qué listas sale cada una: la hoja
  `Pendientes`, en la columna «listas que lo nombran», y la hoja `En_el_texto`.

## Lo que mostró la lectura con `--todas` y la búsqueda de las 10:05 (20-11)

Fuentes: `RESUMEN_PARA_EL_CHAT_FOLIOS_20261120_095506.txt` y
`RESUMEN_PARA_EL_CHAT_PENDIENTES_20261120_100514.txt`, que subió Yesid. Todo es preliminar.

- **La lectura con `--todas` (09:55)** pasó por el OCR 1.617 páginas de los PDF de las
  facturas sin la 8.1. Tardó 12:03 con 4 procesos: 0,45 segundos por página. El cálculo
  de la nota de las 09:32 era de 20 a 30 minutos.
  - Las cifras de la 8.1 son las mismas de la versión 4: no se releyó nada de ellas.
  - El resumen no decía nada más de lo leído, y la línea de las 1.617 páginas quedó
    debajo de las de la 8.1. Por eso salió la versión 2026-11-20 (en la etapa 5).
- **La búsqueda de las 10:05,** con ese texto nuevo:
  - las páginas con texto pasaron de 11.983 a 13.600, y las sin texto, de 3.551 en 1.812
    documentos a 1.934 en 197;
  - apareció **una pendiente más** con su número en un documento que no es una lista. Sale
    en una página de factura, con la palabra «factura» al lado, y tiene $371.950 en juego.

  | Las 609 | A las 09:08 | A las 10:05 | En juego a las 10:05 |
  |---|---:|---:|---:|
  | Solo salen en listas | 602 | 601 | $224.131.482 |
  | Hay algo con su número: abrir y revisar | 4 | 5 | $483.350 |
  | Su PDF está en la descarga del recurso | 2 | 2 | $1.938.250 |
  | Un nombre parecido | 1 | 1 | $3.400 |

  Con alguna pista quedan 8 facturas, con $2.425.000 en juego: el 1,1 % de lo que está en
  juego en las 609.
- **Lo que falta leer:** unas 1.039 páginas escaneadas de los PDF que no son de ninguna
  factura. La cuenta es de Claude: las 1.934 sin texto, menos las 895 de la 8.1 que ya
  pasaron por el OCR. Se leen con `--demas` (unos 8 minutos), y después se repite la
  búsqueda.

## Lo que mostró la búsqueda de las pendientes (20-11, 09:08)

Fuente: `RESUMEN_PARA_EL_CHAT_PENDIENTES_20261120_090821.txt`, que subió Yesid. El Excel es
`D:\AUDITORIA_GUANE_COMPARTA_2026\08_CRUCE_DEMANDA_FACTURAS_SOPORTES\PENDIENTES_BUSQUEDA_20261120_090821.xlsx`.
Corrió con el programa fusionado: las copias que guardó en `13_HERRAMIENTAS_Y_SCRIPTS` tienen
la misma huella que el código de la rama principal. Todo es preliminar.

- **En las partes de `SoportesDetalle` no hay nada de las 609**, ni con su número, ni con
  otro nombre, ni en una carpeta de adentro:
  - `SOPORTES.1` a `.5` traen 2.764 PDF (269, 1.000, 995, 150 y 350), todos de enero de
    2022: 2.763 de facturas de la demanda que ya tenían su PDF contado, y 1 de un número que
    no está en la demanda;
  - el «`D07_804006936_161171.pdf`» es un ZIP (`…161171.pdf.zip`): Windows esconde el
    `.zip`. Trae los 262 PDF del FTP, de noviembre de 2021: 260 de facturas de la demanda,
    2 de números que no están en ella y 20 vacíos (0 bytes);
  - en la raíz de la descarga hay otro ZIP, con 6 archivos de otro nombre de noviembre de
    2021, y 16 archivos sueltos: 13 PDF, 1 Word, 1 Excel y 1 CSV.
- **Las 609, según lo que se halló:**

  | Lo que se halló | Facturas | En juego |
  |---|---:|---:|
  | Solo salen en listas (la resolución o los listados): no es un soporte | 602 | $224.503.432 |
  | Su PDF está en la descarga del recurso (origen 1): revisar si sirve | 2 | $1.938.250 |
  | Su número sale en otro documento, que no es una lista: abrir y revisar | 4 | $111.400 |
  | Un PDF con un número casi igual: posible error al nombrarlo | 1 | $3.400 |
  | **Total** | **609** | **$226.556.482** |

  Se revisaron 31.038 nombres (4.456 ZIP y 26.582 archivos) y 11.983 páginas con texto.
  Las listas son 2 documentos. Quedan 3.551 páginas sin texto, de 1.812 documentos, donde no
  se pudo buscar (hoja `Sin_texto`).
- **Lo que preguntó Yesid al verlo:** «es que tenemos alrededor de 3.000 facturas imposible
  que solo hubieramos encontrado 200». Su búsqueda de Windows en `SoportesDetalle` da 3.028
  elementos. Son los 3.026 PDF que contó el programa (2.764 + 262), más el ZIP del 161171 y
  la carpeta donde se descomprimió. Esos 3.026 PDF son de 2.744 facturas de la demanda, y ya
  estaban contados desde el cruce del 19-11:
  - hay más PDF que facturas porque varias facturas vienen en dos partes (`_1` y `_2`), y
    porque los del FTP repiten facturas de SOPORTES. 232 son el mismo archivo, byte por byte.
    La cuenta es de Claude, con las huellas del cruce del 19-11: 2.763 + 241 distintos, y en
    la descarga hay 2.772;
  - de los 3.026, solo 3 llevan un número que no está en la demanda. No queda un PDF de sobra
    donde puedan estar las 609 con otro número;
  - de las 1.741 facturas con la 8.1, 1.132 tienen su PDF ahí. Las 609 son las otras.
- **Por qué faltan, según las cifras** (lo vio Claude; falta comprobarlo archivo por archivo
  con el CD, P-230). La copia del CD que aportó la Clínica (023) trae 2.764 PDF, tantos como
  `SOPORTES.1` a `.5`, y por año casi cuadra:

  | Año | Carpeta del CD | Facturas con PDF en la descarga de la acreencia | Facturas reclamadas |
  |---|---:|---:|---:|
  | 2019 | 520 | 519 | 622 |
  | 2020 | 681 | 684 | 2.118 |
  | 2021 | 1.563 (496 «con anexos» y 1.067 «sin anexos») | 1.541 | 1.655 |

  Lo más probable es que `SOPORTES.1` a `.5` sea lo que traía el CD, y que el CD no llevara
  las 609. De ellas, 470 son de 2020: para ese año el CD traía 681 PDF y se reclaman 2.118
  facturas. Si es así, el CD prueba la entrega de las 1.132 que tienen PDF, pero no saca
  facturas del grupo D. Nada de esto prueba que las 609 no se atendieron ni que no tengan
  soportes (GC-06): dice que no están en lo que tiene Comparta.
- **Lo que queda para las 609** (lo propuso Claude; cada paso lo decide Yesid):
  1. **El archivo de la Clínica.** Con la hoja `Pendientes`, se le piden:
     - los soportes de cada una;
     - la constancia de cómo se radicaron ante Comparta, de 2019 a 2021;
     - lo que intentó subir por el FTP en septiembre de 2021. El FUPD dice que dos de las
       tres carpetas llegaron vacías.

     Lo que entregue se lee como origen 4, solo para leer.
  2. **Las 7 con pista** ($2.053.050), en las hojas `Por_el_nombre`, `En_el_texto` y
     `Parecidos`. *A las 10:05 eran 8, con $2.425.000.*
  3. **El OCR de lo que falta, con `LEER_SOPORTES_AUDITORIA.cmd --todas`.** Lee los PDF de
     las facturas sin la 8.1, por si alguno trae otra factura adentro, y después se repite la
     búsqueda.
     - Rinde poco: en las 11.983 páginas ya leídas, solo 4 de las 609 aparecieron fuera de las
       listas. Pero no sale nada del PC.
     - Quedan a lo sumo unas 2.650 páginas sin texto sin pasar por el OCR: las 3.551, menos
       las 895 de la 8.1, que ya pasaron y siguen sin texto. Son unos 20 a 30 minutos al ritmo
       del 19-11.

     *Hecho el 20-11, a las 09:55: 1.617 páginas en 12 minutos, y la búsqueda de las 10:05
     encontró una más.*
  4. **Por paciente.** La Clínica saca de su sistema la lista factura → documento del
     paciente → fechas de atención. Con ella se busca si los soportes de alguna de las 609
     están en el PDF de otra factura del mismo paciente y de las mismas fechas. La lista se
     queda en el PC (GC-03).

  No se recomienda renunciar a ninguna de las 609: lo decide la apoderada (GC-06).
- **Lo que no cuadró: las partes se descomprimieron dentro de la descarga original.** En el
  pantallazo de Yesid, los archivos de `SoportesDetalle` tienen fecha de modificación
  20-11-2026, 8:11 a. m. Por eso las rutas que pasó no llevan `.zip`.
  - No cambia lo hecho, porque la base es del 19-11.
  - Si se vuelve a correr el reconocimiento sobre el origen 2, esas copias se cuentan.
  - La etapa 5 lee los PDF dentro de los ZIP, así que los ZIP tienen que seguir ahí.

  Lo próximo que se descomprima va en `D:\AUDITORIA_GUANE_COMPARTA_2026\`.

## Lo que mostró la versión 4 de la etapa 5 (19-11, 16:48)

Fuentes: `RESUMEN_PARA_EL_CHAT_FOLIOS_20261119_164823.txt` y
`RESUMEN_PARA_EL_CHAT_CRUCE_20261119_164852.txt`, que subió Yesid. Todo es preliminar: la clase
sale de palabras clave, no se comparó con el Anexo Técnico 5 y no es una auditoría médica.
- **Corrió el programa fusionado.** Las copias que guardó en `13_HERRAMIENTAS_Y_SCRIPTS`
  tienen la huella del código de GitHub con finales de línea de Windows:
  `leer_soportes_2026-11-19.4_560c139a9dd3.py`, `relacionar_2026-11-19.3_1d20be2879c5.py`
  y `reconocimiento_2026-11-19_396c987563e5.py`. Lo comprobó Claude.
- **Salió lo que se esperaba, sin repetir el OCR:** recalculó las 6.062 páginas. De las 895
  sin texto, 53 quedaron en blanco, 662 casi en blanco y 180 para mirar a mano. Ahora dice
  «leídos: 1.154 (sin páginas: 1) · faltan: 0».
- **La calidad del OCR, solo en las 5.167 páginas con texto:** buena 4.517, regular 530,
  mala 120. La versión 3 decía 986 malas porque contaba las páginas sin texto.
- **El tipo de PDF de las 1.134 facturas con la 8.1 y su PDF leído:**

  | Tipo de PDF | Facturas | Con páginas por mirar | Con páginas casi en blanco |
  |---|---:|---:|---:|
  | con soportes de la atención | 397 | 367 | 113 |
  | solo papeles administrativos | 98 | 98 | 17 |
  | solo el cobro | 639 | 2 | 1 |
  | nada que se reconozca | 0 | 0 | 0 |

  - **En 637 de las 639 de «solo el cobro» no queda ninguna página por mirar:** según sus
    palabras, el PDF trae solo la factura. Una página leída como «factura» puede ser otra
    cosa: se confirma a mano con una muestra.
  - **Las 98 de «solo papeles administrativos» tienen todas páginas por mirar.** Son las
    primeras para revisar a mano: pueden traer hojas clínicas que las reglas no
    reconocieron (escritas a mano, o con un formato que falta en las clases). Lo propuso
    Claude.
- **Frente a lo que dijo Comparta en el recurso:**

  | Lo que dijo Comparta | Leídas | Con soportes de la atención (reclamado) | Solo papeles administrativos | Solo el cobro | Sin soportes, con páginas por mirar |
  |---|---:|---:|---:|---:|---:|
  | no se aportó nada para esta factura | 723 | 318 ($20.354.501) | 77 | 328 | 78 |
  | listados de radicación, no los soportes del Anexo 5 | 411 | 79 ($6.773.340) | 21 | 311 | 22 |

  De las 318, 274 traen registros clínicos; de las 79, 70. Que el PDF traiga un soporte no
  prueba que Comparta lo recibiera con la acreencia.
- **El cruce de las 16:48 dio las mismas cifras que el de las 16:03.** Lo único que cambió es
  la tabla por año, que ahora tiene 81 columnas y cabe en la pantalla.
- **En la consola del PC se partieron las filas de la tabla del tipo de PDF:** las cifras
  quedaron en la línea de abajo. En el archivo del resumen están bien. Se compacta con el
  próximo cambio del programa.

## Lo que mostró la segunda pasada de la etapa 5 (19-11, 15:54)

Fuente: `RESUMEN_PARA_EL_CHAT_FOLIOS_20261119_155450.txt`, que subió Yesid, de la versión 3.
Todo es preliminar.
- **Se releyeron 1.028 páginas en unos 8 minutos:** las 898 ilegibles y 130 sin clase con
  texto malo.
- **19 quedaron con texto:** 12 estaban giradas y 5 las leyó el modelo best.
- **De las ilegibles, casi ninguna tiene texto que leer:**
  - 53 quedaron en blanco, sin tinta que se pueda medir;
  - 842 quedaron «con tinta, sin texto legible», pero la tinta dice que la mayoría casi no
    tiene nada:

    | Tinta de la página | Páginas | Lo que suele ser |
    |---|---:|---|
    | menos de 0,05 % | 53 | en blanco |
    | de 0,05 % a 0,2 % | 662 | motas del escáner, o una marca pequeña |
    | de 0,2 % a 0,5 % | 176 | una firma o un sello |
    | más de 0,5 % | 4 | algo más grande: letra a mano, una foto |

    Una firma sola dio 0,6 % en las pruebas, y una página con texto pasa del 1 %. La
    columna de la derecha es lo que suele ser, no lo que se vio: falta que Yesid abra
    unas cuantas.
  - **114 sin clase no mejoraron** con la segunda pasada.
- **Con las clases nuevas (versión 2), por factura:** 1.132 traen la factura; 344
  registros clínicos; 161 orden o fórmula; 59 resultados; 29 autorización; 12 un
  «recibido del usuario»; 15 una solicitud de autorización; 48 la atención de urgencias.
- **Frente a lo que dijo Comparta:** de las 723 donde dijo «no se aportó nada», 274 traen
  registros clínicos ($17.644.401 reclamados); de las 411 donde dijo «solo listados», 70
  ($6.306.990).
- **Dos cifras de ese resumen engañaban**, y la versión 4 las corrige: «calidad mala: 986»
  incluía las páginas sin texto, y «faltan: 1» era un PDF sin páginas ya leído.
- **El cruce de las 16:03** (`RESUMEN_PARA_EL_CHAT_CRUCE_20261119_160333.txt`) confirmó lo de
  los vacíos: los 20 PDF de 0 bytes tienen fecha de noviembre de 2021 dentro del ZIP, y
  las 20 facturas tienen otro PDF con contenido en el mismo origen.

## Lo que mostró la lectura completa de la etapa 5 (19-11, 14:55)

Fuente: `RESUMEN_PARA_EL_CHAT_FOLIOS_20261119_145559.txt`, que subió Yesid. Es la versión
1 de las clases: preliminar, y se recalcula con la 2 sin repetir el OCR.
- **1.155 PDF distintos de las facturas con la 8.1, de las 1.134 que tienen PDF:** se
  leyeron 1.154. Uno no abre; por las cifras, parece el vacío de las 20 facturas, que la
  versión 2 separa como «vacío».
- **6.062 páginas, todas escaneadas:** el OCR tardó 49:48 con 4 procesos, 0,50 segundos
  por página.
- **Qué son las páginas:**

  | Clase | Páginas | Facturas |
  |---|---:|---:|
  | sin clase | 1.490 | |
  | historia clínica | 1.284 | 339 |
  | factura | 1.263 | 1.132 |
  | ilegible o en blanco | 898 | |
  | afiliación | 489 | 483 |
  | orden o fórmula médica | 210 | 160 |
  | documento de identidad | 144 | 135 |
  | resultado de apoyo diagnóstico | 104 | 59 |
  | autorización | 67 | 30 |
  | epicrisis | 53 | 38 |
  | administración de medicamentos | 39 | 34 |
  | atención de urgencias | 14 | 14 |
  | consentimiento informado | 6 | 6 |
  | RIPS | 1 | 1 |

- **Por factura:** 1.132 traen la factura; 343 registros clínicos; 160 orden o fórmula;
  59 resultados; 30 autorización; ninguna un «recibido del usuario». En 1.110 se lee el
  número de la factura.
- **640 traen solo la factura, o además páginas que no se reconocen.** No quiere decir
  que no traigan soportes: hay 1.490 páginas sin clase y 898 ilegibles por mirar.
- **Frente a lo que dijo Comparta en el recurso:**
  - «no se aportó nada para esta factura»: 723 leídas. 273 traen registros clínicos,
    con $17.613.501 reclamados; 18 traen autorización.
  - «listados de radicación»: 411 leídas. 70 traen registros clínicos, con $6.306.990
    reclamados; 12 traen autorización.
- **Ojo con «recibido del usuario: 0».** Cada página lleva una sola clase. Una firma del
  usuario en la misma hoja de la factura cuenta como factura, no como recibido.

## Lo que mostró el piloto de la etapa 5 (19-11, 14:00)

Fuente: el resumen que pegó Yesid en el chat ese día. Es una muestra de 20 PDF,
repartidos en toda la lista: sirve para ver si la herramienta funciona, no para sacar
porcentajes.
- **El idioma se bajó** con la huella comprobada.
- **Las facturas con la 8.1 tienen 1.155 PDF distintos.** Son las 1.134 que tienen PDF
  con su número.
- **El piloto leyó 20 PDF: 87 páginas, todas escaneadas**, en 53 segundos, con 4
  procesos: 0,62 segundos por página. Lo demás (1.135 PDF, unas 5.975 páginas) se
  calculó en una hora.
- **Lo que trajeron, según la primera versión de las clases:**
  - las 20 traen la factura, y en 19 se lee su número;
  - 5 traen registros clínicos, y las 5 son de las que Comparta dijo «no se aportó
    nada para esta factura»;
  - ninguna trae una autorización que se reconozca;
  - 24 páginas quedaron sin clase y 13 ilegibles o en blanco.
- **La calidad** salió «buena» en 32 páginas, «regular» en 39 y «mala» en 16, con la
  primera medida, que castigaba los números. La versión 2 la recalcula.

## Lo que mostró el cruce del 19-11, a las 13:58

Fuente: `RESUMEN_PARA_EL_CHAT_CRUCE_20261119_135857.txt`, que subió Yesid. Todo es
preliminar.
- **La sábana del recurso se encontró sola**, dentro del ZIP de la notificación.
- **20 facturas tienen el PDF vacío (0 bytes)** en la descarga de la acreencia. Por las
  cifras de las fechas, parecen del lote de noviembre de 2021: los 20 son copias de un
  mismo contenido, y ese lote es el único del origen con 19 copias de más (260 PDF, 241
  distintos). La versión 2 del cruce dice la fecha de los vacíos.
- **La descarga de la acreencia trae 3.026 PDF de factura, que son 2.764 + 262.** Los
  2.764 son tantos como los de la copia del CD, y los 262, tantos como los que el FUPD
  dice que llegaron por el FTP. Es una coincidencia de cifras: no está comprobada
  archivo por archivo.
- **Por carpetas no se puede comparar con el CD.** Los PDF de factura vienen todos en
  la raíz de los ZIP, sin las carpetas del CD.
- **Faltan sobre todo los PDF de las facturas de 2020:**

  | Año | Reclamadas | Sin PDF con su número | Con la 8.1 | 8.1 sin PDF |
  |---|---:|---:|---:|---:|
  | 2019 | 622 | 103 | 202 | 96 |
  | 2020 | 2.118 | 1.431 | 567 | 469 |
  | 2021 | 1.655 | 112 | 972 | 42 |

- **La 8.1, según si hay PDF en la descarga de la acreencia y lo que dijo Comparta:**

  | PDF | Lo que dijo Comparta | Facturas | Reclamado | En juego |
  |---|---|---:|---:|---:|
  | con PDF | no se aportó nada | 723 | $78.477.897 | $76.758.397 |
  | con PDF | listados de radicación | 409 | $29.732.590 | $21.989.960 |
  | sin PDF | listados de radicación | 606 | $239.496.212 | $226.536.232 |
  | sin PDF | no se aportó nada | 3 | $46.700 | $20.250 |
  | | **total** | **1.741** | **$347.753.399** | **$325.304.839** |

  El 70 % de lo que está en juego por la 8.1 es de facturas sin PDF con su número en
  la descarga de la acreencia. Que no lo haya no prueba que no se envió: puede tener
  otro nombre o haber ido en papel (GC-06). Lo aclara la P-230, la copia del CD.

## El libro CONCILIACION_GUANE.xlsx y el ZIP de facturación (09-12)

Yesid subió `CONCILIACION_GUANE.xlsx`. Tiene además
`D:\USUARIO CARTERA\Downloads\CONSOLIDADO FACTURACION.zip` (117 MB), que no subió. Lo
de abajo dice lo que dicen las hojas del libro, no lo que muestran los documentos
(GC-06).

| Hoja | Qué trae |
|---|---|
| ACREENCIA | Las 4.395 facturas de la RCG2964 y una columna COINCIDENCIA contra las otras dos hojas. |
| RECURSO REPOSICION | 64 facturas de cápita, con anticipo, facturado, glosa inicial, pendiente por legalizar y legalizado. |
| EXPEDIENTE EJECUTIVO | 54 facturas con las mismas columnas. Todas están también en el recurso. |
| ESCANER | 4.248 renglones: factura, paciente, valor, emisión, radicación, si tiene anexos y la observación. Parece el índice de lo escaneado, quizá del ZIP; está sin comprobar. |

- **Las mismas facturas no dicen lo mismo en el recurso y en el expediente:** 36
  diferencias en las 54. Son fechas de servicio corridas un mes, el contrato con «ICS01»,
  valores con un dígito cambiado o con los dígitos en otro orden, y otros valores.
- **36 facturas del expediente no están en la lista de la acreencia**, por $1.283.921.657
  facturados y $186.108.608 de anticipo pendiente por legalizar. Hay que confirmar si se
  reclamaron en otra acreencia: no lo decide Claude.
- **La COINCIDENCIA falla en 4 facturas,** porque en el recurso tienen «CGU» delante.
- **El ESCANER tiene 121 cosas para corregir** antes de usarlo como prueba, entre ellas 88
  números repetidos y la 169742 por $386.608.015, cuando el recurso y el expediente dicen
  $38.608.015.
- **Solo 183 renglones del ESCANER están marcados con anexos.** Son los primeros que hay
  que abrir en el ZIP.

El detalle, con la fila de origen de cada dato y sin nombres de pacientes, está en
`REVISION_CONCILIACION_GUANE_09122026.xlsx`. Va a `09_HALLAZGOS_E_INCONSISTENCIAS`. No
está en el repositorio.

**El ZIP se lee como origen 4,** solo para leer, como se dijo el 20-11:
- se copia, sin moverlo, a `D:\download_2026-12-09_CONSOLIDADO_FACTURACION`;
- va de cuarto `--origen`, para que los otros tres conserven su número en la base;
- el reconocimiento no repite lo que ya está en la base;
- si trae PDF, siguen PROCESAR, BUSCAR_PENDIENTES, LEER_SOPORTES con `--todas` y
  GLOSADAS_SOPORTES. Con eso se rehacen las 1.344 por buscar.

**Lo que mostró el reconocimiento (09-12, 17:25, en 1:19):**
- el ZIP trae unos 4.194 PDF y un Excel: los archivos de adentro de los ZIP pasaron de
  26.401 a 30.596;
- 4.188 PDF llevan por nombre el número de la factura: 2.456 «999999.pdf» y 1.732 con
  «CGU» delante. Por las cifras, la hoja ESCANER parece ser su índice (2.521 y 1.726);
- el origen 2 cuenta ahora 3.051 archivos, por las copias descomprimidas el 20-11.

`relacionar.py` solo reconoce como PDF de factura la forma `D07_<NIT>_número.pdf`. Por eso
el ZIP de la Clínica todavía no entra en los grupos A a C. Para el grupo D,
`GLOSADAS_SOPORTES` ya lo busca por el nombre en todos los orígenes.

**Lo que mostraron la etapa 2 (09-12, 17:42, en 12:31) y las glosadas (10-12, 08:13):**
- Los PDF distintos pasaron de 2.890 a 7.080: los 4.190 del ZIP son todos nuevos. Traen
  unas 6.800 páginas (de 15.534 a 22.334), todas escaneadas: sin el OCR no se sabe qué
  traen.
- La etapa 2 les puso la clase «factura» por la carpeta, a los 4.190.
- **Se metieron al ZIP en mayo (4.143) y junio de 2026 (47).** Es la fecha que guarda
  cada archivo dentro del ZIP. Son el archivo actual de la Clínica: no son lo que se
  envió en 2021.
- Las copias que se descomprimieron en el origen 2 el 20-11 son 3.030, todas iguales a
  documentos que ya estaban. No agregan nada.
- **Las glosadas siguen en los mismos grupos:** A 397, B 98, C 639 y D 607. Pero de las
  609 sin PDF en la descarga de la acreencia, **544 tienen ya algo con su número**. El
  20-11 eran 10. Solo en listas quedan 63.

**La versión 2026-12-10 de las herramientas** dice qué trae el PDF de la Clínica sin
cambiar los grupos (GC-07):
- `relacionar.py` reconoce el PDF con solo el número de la factura (`139632.pdf`,
  `CGU183478.pdf`) fuera de la descarga de la acreencia (`pdfs_con_solo_el_numero`).
- `LEER_SOPORTES_AUDITORIA.cmd --demas` lee primero los de las facturas con la 8.1. Si
  se corta con Ctrl+C, sigue donde quedó.
- `GLOSADAS_SOPORTES_AUDITORIA.cmd` agrega cuatro columnas: si hay PDF en el archivo de
  la Clínica, qué trae, de qué tipo es y dónde está. Suma también la hoja
  `Archivo_de_la_Clinica` y, en el resumen, la plata por tipo, en todas y en las que hay
  que buscar (B, C y D).

```
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --demas
.\tools\GLOSADAS_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

El OCR de las 6.800 páginas tarda cerca de una hora al ritmo del 19-11: 6.062 páginas en
49 minutos. Al arrancar, la lectura dice su propio cálculo.

**Lo que mostraron (10-12):**
- La lectura (09:16) pasó por el OCR las 6.800 páginas en 46:52.
- Las glosadas (09:18) tienen un PDF en el archivo de la Clínica en 1.650 de los 1.741
  casos. Fuente: `RESUMEN_PARA_EL_CHAT_GLOSADAS_20261210_091844.txt`.

| Lo que trae el PDF de la Clínica | Glosadas | En juego | Por buscar (B, C y D) | En juego |
|---|---:|---:|---:|---:|
| con soportes de la atención | 176 | $23.426.308 | 127 | $20.509.607 |
| solo papeles administrativos | 56 | $4.065.175 | 53 | $3.887.675 |
| solo la factura | 1.377 | $238.480.990 | 1.038 | $216.834.790 |
| nada que se reconozca | 41 | $531.725 | 41 | $531.725 |
| sin PDF en el archivo | 91 | $58.800.641 | 85 | $56.532.551 |

Las cifras suman al peso: 1.741 glosadas y $325.304.839 en juego; 1.344 por buscar y
$298.296.348. La clase sale de palabras: se revisa a mano.
- El archivo de la Clínica es casi todo facturas sueltas, que no traen los soportes de
  la atención.
- Lo nuevo que sirve son 127 facturas por buscar, con $20.509.607 en juego, que sí los
  traen.
- Que estén ahí no prueba que se enviaran con la acreencia (GC-07).
- Cómo se usan lo decide la apoderada (GC-06).

## El sello de recibido de Comparta en el PDF de cada factura (10-12)

Claude propuso buscar en las facturas escaneadas el sello de recibido de Comparta, para
saber factura por factura cuáles quedaron radicadas. Yesid contestó: «si hazlo». La
herramienta es `tools\SELLOS_RADICACION_AUDITORIA.cmd` (`sellos_radicacion.py`, versión
2026-12-10; la 2026-12-10.2 suma el cruce con la hoja ESCANER, abajo).

- **Solo lee la base.** Usa el texto que ya guardaron las etapas 2 y 5: no abre los ZIP
  ni repite el OCR.
- **Dónde busca:** en cada página de los dos PDF de cada factura reclamada, el de la
  descarga de la acreencia y el del archivo de la Clínica.
- **Qué busca:** una palabra de recibido (RECIBIDO, RADICADO, RADICACIÓN, RECEPCIÓN,
  VENTANILLA) con una fecha a no más de 150 letras.
  - Si el nombre de Comparta también está cerca, es «SELLO DE COMPARTA».
  - Si no está, es «POSIBLE SELLO», para mirarlo a mano. También queda como posible el
    que dice «NO» justo antes, como «NO RADICADO».
  - No cuentan el recibido del paciente («RECIBÍ A SATISFACCIÓN», «COMPROBANTE DE
    RECIBIDO», la firma del usuario) ni el texto clínico («PACIENTE RECIBIDO EN
    URGENCIAS», «MUESTRA RECIBIDA»).
  - Lee la fecha como 15/02/2019, 15-02-19, 2019-02-15, 15 FEB 2019, FEB 15 2019, 15 DE
    FEBRERO DE 2019, FEBRERO 15 DE 2019 y 2019 FEB 15. Una fecha con su propio rótulo
    (vencimiento, emisión, impresión, ingreso, egreso, fecha de atención, fecha del
    servicio…) no es la del sello.
  - Acepta los cambios del OCR: el cero y el uno en vez de la O y la I en la palabra, y la O
    y la I en vez del cero y el uno dentro de la fecha («15/O2/2O19»). Solo cuentan fechas
    de 2018 a 2024.
- **Qué dice de cada factura:**
  - el sello y su fecha;
  - en qué PDF y en qué página está, y qué es esa página;
  - la palabra que lo marcó y la frase donde se vio;
  - dónde está ese PDF;
  - lo que hay en cada uno de los dos PDF, con su página y su fecha.

  Avisa en la columna «alerta», y el resumen cuenta cada aviso:
  - si la fecha del sello es anterior a la factura, que casi siempre es el OCR, o si es
    la misma, que puede ser la fecha impresa de la factura;
  - si dice «NO» antes de la palabra;
  - si cerca dice devolución, rechazo o anulación;
  - si la página es un soporte de la atención (historia, epicrisis, resultados…), donde
    la palabra puede ser texto clínico.
- **Separa la factura sin PDF de la que tiene el PDF sin leer.** Esa se lee con
  `LEER_SOPORTES_AUDITORIA.cmd --todas --demas`.
- **Entrega:**
  - `SELLOS_DE_RADICACION_<fecha>.xlsx` en `08_CRUCE_DEMANDA_FACTURAS_SOPORTES`, con las
    hojas `Todas`, `Con_sello` y `Posible_sello`;
  - `RESUMEN_PARA_EL_CHAT_SELLOS_<fecha>.txt`, solo con cifras: lo que hay en cada caso,
    con su plata, en todas y en las de la 8.1, y de los sellos el año, el PDF, qué es la
    página y la palabra.

Lo que no dice (GC-06 y GC-07):
- Un sello que el OCR no leyó no aparece. «Sin sello en el texto» no prueba que la factura
  no se radicó.
- Las palabras son preliminares hasta la primera corrida con el caso real. Se revisa a mano
  una muestra, con la frase y la página que trae el Excel.
- Un sello puede ser de otro trámite, como la acreencia o el recurso: se mira el año. En
  una página «listado de radicación» puede ser el oficio de la Clínica y no el sello de
  Comparta: se mira la frase.
- No dice qué se envió con la acreencia.

```
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\SELLOS_RADICACION_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

Sesión normal, sin administrador. Tarda un par de minutos.

### Lo que mostró la primera corrida con el caso real (10-12, 10:54)

Fuente: `RESUMEN_PARA_EL_CHAT_SELLOS_20261210_105407.txt`. Las cifras suman al peso, y la
plata de la 8.1 es la misma de las glosadas: 1.741 facturas y $325.304.839 en juego.

| Lo que muestra el texto | Reclamadas | Reclamado | Con la 8.1 | En juego |
|---|---:|---:|---:|---:|
| sello de Comparta | 617 | $58.363.004 | 173 | $28.878.561 |
| posible sello | 341 | $67.148.954 | 163 | $54.956.444 |
| sin sello en el texto | 3.299 | $367.879.032 | 1.340 | $187.417.933 |
| PDF sin leer | 0 | $0 | 0 | $0 |
| sin PDF | 138 | $92.437.611 | 65 | $54.051.901 |
| total | 4.395 | $585.828.601 | 1.741 | $325.304.839 |

- **De los 958 con sello o posible sello:**
  - las fechas son de 2019 (41), 2020 (588) y 2021 (329): ninguna de 2022 en adelante,
    así que no salieron sellos de la acreencia ni del recurso;
  - 559 están en el archivo de la Clínica y 399 en la acreencia;
  - 817 están en la página de la factura;
  - casi todos los marcó la palabra RADICADO (917).
- **Los avisos, para revisar a mano primero:**
  - 36 con la fecha antes de la factura y 38 con la misma fecha de la factura;
  - 23 con devolución o rechazo cerca;
  - 58 en una página de la atención;
  - 1 con «NO» antes de la palabra.
- «Sin sello en el texto» no prueba que no se radicó (GC-06): el OCR no siempre lee un
  sello.

**La hoja ESCANER trae su propia fecha de radicación.** En el libro que subió Yesid el
09-12 hay fecha en 3.606 de sus 4.248 renglones, y son solo 29 fechas distintas: la Clínica
radicó por lotes. Por ejemplo, 759 facturas el 13-05-2021 y 385 el 22-01-2020. Por eso la
versión 2026-12-10.2 trae el cruce con esa hoja.

### El cruce con la hoja ESCANER (versión 2026-12-10.2)

Con `--conciliacion "<ruta de CONCILIACION_GUANE.xlsx>"`, la herramienta lee la hoja
ESCANER del libro. Solo toma las columnas NRO FACTURA, FECHA RADICACION y OBSERVACION; la
del paciente no se toca (GC-03). El libro no se cambia (GC-02).

- **De cada factura dice la fecha de radicación del escáner** y si coincide con la del
  sello. Si no coincide, dice cuántos días antes o después. Lo que dice la celda cuando no
  hay fecha («NO REPORTA», «10-03-202») también se muestra. Con dos renglones del mismo
  número vale la fecha más cercana al sello.
- **En el resumen:**
  - una tabla de lo que muestra el texto contra lo que dice el escáner: con fecha,
    coincide, otra fecha, sin fecha y no está;
  - de los sellos con otra fecha, cuántos están a 3 días o menos, cuántos caen en la fecha
    de otro lote y cuántos no;
  - cuántas dicen «DEVOLUCION» en el escáner, y cuántas de ellas tienen sello;
  - **una fila por cada lote** (cada fecha de radicación): cuántas facturas, en cuántas el
    sello coincide, cuántas dicen otra fecha, cuántas no muestran sello, y su plata.
- **En el Excel:** tres columnas más en cada fila y la hoja `Por_lote_del_escaner`.

Para qué sirve:
- donde coinciden, el sello de Comparta y el registro de la Clínica dicen lo mismo;
- un lote con al menos un sello que coincide tiene su fecha confirmada por Comparta;
- para las facturas sin sello en el texto, el lote dice qué oficio de radicación hay que
  buscar.

La fecha del escáner la anotó la Clínica: es su registro, no el recibido de Comparta.

```
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
$libro = Get-ChildItem "D:\USUARIO CARTERA\Downloads","D:\USUARIO CARTERA\Desktop","D:\AUDITORIA_GUANE_COMPARTA_2026" -Recurse -Filter "CONCILIACION_GUANE*.xlsx" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
if ($libro) { "Libro: $libro"; .\tools\SELLOS_RADICACION_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --conciliacion "$libro" } else { "No encontré CONCILIACION_GUANE.xlsx: hay que dar su ruta a mano." }
```

Sesión normal, sin administrador. La búsqueda mira Descargas, el Escritorio y la carpeta
de la auditoría. Si no lo encuentra, lo dice y no corre: se le da la ruta del libro a mano
con `--conciliacion`.

### Lo que mostró el cruce con el escáner (10-12, 11:45)

Fuente: `RESUMEN_PARA_EL_CHAT_SELLOS_20261210_114534.txt`. En el PC, el libro se llama
`D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx`, con espacio. La hoja ESCANER dio
4.159 números de factura, 3.527 con fecha de radicación.

| Lo que muestra el texto | Facturas | Con fecha en el escáner | Coincide | Otra fecha | Sin fecha | No está |
|---|---:|---:|---:|---:|---:|---:|
| sello de Comparta | 617 | 567 | 46 | 521 | 30 | 20 |
| posible sello | 341 | 263 | 16 | 247 | 63 | 15 |
| sin sello en el texto | 3.299 | 2.660 | - | - | 538 | 101 |
| sin PDF | 138 | 4 | - | - | 0 | 134 |
| total | 4.395 | 3.494 | 62 | 768 | 631 | 270 |

- **Solo 62 de los 830 sellos con fecha en el escáner coinciden (7,5 %).** De los 768 que
  no, 8 están a 3 días o menos, 4 caen en la fecha de otro lote y 756 no se acercan a
  ninguna.
- Si fueran recibidos de Comparta por lote, sus fechas se repetirían cerca de las 29
  fechas del escáner, y no pasa. Puede ser que la fecha que toma el detector no sea la del
  sello, que «RADICADO» no sea el sello de Comparta, o que el escáner no anote la fecha de
  radicación. Está sin resolver. Ni los sellos ni el escáner se usan como prueba de la
  fecha hasta aclararlo (GC-06).
- **Los 29 lotes suman 3.501 facturas** (7 cuentan en dos lotes). En 13 hay al menos un sello
  que coincide. El del 22/01/2020 (378 facturas) no tiene ningún sello en el texto.
- Los lotes con más plata de la 8.1 son:
  - 09/07/2020: las 164 facturas tienen la 8.1, con $55.721.003 en juego;
  - 13/05/2021: 749 facturas, 180 con la 8.1, $28.008.275;
  - 15/07/2021: las 261 tienen la 8.1, con $16.711.400.
- 270 facturas reclamadas no están en el escáner, y 631 están sin fecha. 85 dicen
  «DEVOLUCION», y 37 de ellas tienen sello.

### El diagnóstico de las fechas (versión 2026-12-10.3)

Para saber por qué no coinciden, sin mirar nombres, el resumen trae tres cosas más:
- **cuántos días separan las fechas, por tramos:** el sello frente a la factura y frente al
  escáner, de «más de un año antes» a «más de un año después»;
- **la fecha de sello que más se repite en cada lote**, cuántas veces y a cuántos días del
  lote. Un recibido por lote se vería como una fecha repetida; una fecha distinta en cada
  factura apunta a otra cosa, como una fecha impresa;
- **lo que rodea al sello:** las formas más comunes de lo que hay justo antes de la fecha
  y justo después de la palabra. Solo se ven los rótulos de una lista fija (FECHA,
  RADICADO, No, HORA, los meses…). Lo demás sale como «…», un nombre por ejemplo, y cada
  número como «#».

```
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\SELLOS_RADICACION_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --conciliacion "D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx"
```

Sesión normal, sin administrador. Un par de minutos.

### Lo que mostró el diagnóstico (10-12, 12:43) y la revisión del Excel

Fuentes: `RESUMEN_PARA_EL_CHAT_SELLOS_20261210_124314.txt` y el Excel
`SELLOS_DE_RADICACION_20261210_124314.xlsx`, que Yesid subió al chat. El Excel se revisó
con un filtro que deja ver solo las palabras de sello o de entidad, las fechas y los
números cortos. Lo demás sale como «…», nombres de pacientes incluidos. Todo es preliminar.

- **Primero se leyó mal.** Con el resumen solo, parecía que la fecha leída era la del sello
  y que el sello iba de 4 a 27 días antes que el escáner, lote por lote. Así lo dijo la
  primera v6 del informe. Las frases del Excel mostraron que no.
- **La fecha que tomó el detector casi nunca es la del sello.** Cerca del sello hay otras
  fechas impresas:
  - el encabezado de impresión del sistema, «USUARIO: … FECHA: dd/mm/aaaa HORA: … PAGINA:
    #»: 393 de los 958;
  - la factura electrónica, «DOCUMENTO GENERADO EL dd/mm/aaaa … POR EL PROVEEDOR
    TECNOLOGICO … SAS CON NIT …»: 281;
  - otra «FECHA:», casi siempre del mismo encabezado: 99.

  Eso explica el desfase ordenado: la Clínica imprimía o generaba las facturas de un lote
  unos días antes de radicarlo.
- **La fecha del sello va con el mes en letras**, como la pone un fechador («10 MAR 2020»,
  «09 JUL 2020»).
  - Muchas veces el OCR lee el año como «2070»; el detector la descarta por imposible y
    toma la fecha impresa más cercana.
  - A veces el día pierde el «1» («4 ABR» por «14 ABR»).
- **Por su forma, lo más probable es que el sello sea de Comparta** (lo dedujo Claude;
  falta verlo en la imagen): «COMPARTA … 10 MAR 2020 … RADICADO … CUENTAS MEDICAS».
  - En 148 de los 153 casos en que se leen los dos, «COMPARTA» va a 40 letras o menos
    antes de la fecha del sello.
  - En 200 de 232, «RADICADO» va justo después.
- **Con la fecha propia del sello, el escáner cuadra.** En 232 de los 958 se lee la fecha
  del sello con el mes en letras. De las 203 que tienen fecha en el escáner:
  - 141 son la misma;
  - otras 24 también, si se le devuelve el «1» al día;
  - en total 165 de 203 (81 %), en 16 de los 18 lotes donde se pudo comparar. Las otras 38
    se miran a mano.
- **Lo que sigue:** corregir el detector (versión 2026-12-10.4) para que no tome la fecha
  del encabezado de impresión ni la de la factura electrónica, y lea como «202x» el año
  «207x» del fechador. Después, correrlo otra vez en el PC.
- Con esto se corrigió la versión 6 del informe ejecutivo.

### La fecha del sello, corregida (versión 2026-12-10.4)

Lo que cambia, por lo que mostró el Excel de las 12:43:
- **No toma las fechas que imprime el sistema de la Clínica:**
  - la del encabezado de impresión, con «FECHA:» delante y «USUARIO» antes o «PAGINA»
    después;
  - la de la factura electrónica, con «GENERADO EL» delante o «PROVEEDOR TECNOLOGICO»
    después.

  Un sello con sus propios campos «FECHA: … HORA: …» sí se toma.
- **Lee como «202x» el año «207x» de una fecha con el mes en letras**, la del fechador
  («10 MAR 2070» es el 10 de marzo de 2020). Una fecha con números («10/03/2070») no se
  arregla.
- **El sello cuya fecha no se lee sigue siendo sello** si la palabra va junto a «CUENTAS
  MÉDICAS» o pegada (a 40 letras o menos) a «COMPARTA». Queda sin fecha y con el aviso «sin
  fecha legible». En el cruce y en los lotes va en la columna «ilegible». Antes se llevaba
  la fecha impresa más cercana, o no contaba.
- **Entre dos sellos del mismo nivel gana el que trae fecha:** en la página, entre las
  páginas y entre los dos lugares.

**Lo que dio con las frases reales del Excel.** Se probó aquí, sin el PC: el detector nuevo
leyó la frase de cada uno de los 958 sellos y posibles sellos. En el PC puede dar un poco
distinto, porque allá lee la página entera y no solo la frase.

| La fecha del sello frente a la hoja ESCANER | 2026-12-10.3 | 2026-12-10.4 |
|---|---:|---:|
| la misma fecha | 62 | 142 |
| otra fecha | 766 | 65 |
| con fecha, pero sin fecha en el escáner | 128 | 95 |
| sello sin fecha legible | 0 | 613 |
| ya no cuenta como sello | 2 | 43 |

Las 43 que dejan de contar tenían solo una fecha impresa cerca, y ni «CUENTAS MÉDICAS» ni
«COMPARTA» junto a la palabra. Entre las 65 con otra fecha están las del «1» del día que
perdió el OCR («4 ABR» por «14 ABR»): el detector no lo adivina.

Pruebas: 138 en su archivo, con textos inventados. De 20 daños hechos a propósito a la
versión nueva, las pruebas notaron los 20.

Cuando se fusione, en el PC:

```
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\SELLOS_RADICACION_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --conciliacion "D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx"
```

Sesión normal, sin administrador. Un par de minutos.

## El NAS de Comparta como origen 5 (16-12)

Yesid bajó del enlace compartido del NAS de Comparta la carpeta `E:\NAS_COMPARTA\ENLACE_01`
(cómo se bajó: `bitacora/2026-12-11_1639_nas-de-comparta-descargar-uno-a-uno-script-y-guia.md`).
Lo pidió así: «informacion que nos ayude a verificar lo que sea un docuemnto lo que sea que nos
ayude como prueba para lo que teniamos en la resolucion de la demanda».

**Lo que trae, según el conteo de PowerShell del 16-12:** 6.515 archivos y 99,36 GB.

| Tipo | Archivos | MB |
|---|---:|---:|
| .xlsx | 4.183 | 61.059,9 |
| .pdf | 1.451 | 3.230,9 |
| .txt | 376 | 7.125,8 |
| .crdownload | 301 | 29.847,4 |
| .docx | 57 | 53,3 |
| .PNG | 52 | 1,4 |
| .eml (correos) | 49 | 61,4 |
| .XLS (Excel viejo) | 20 | 28,5 |
| .zip | 13 | 321,6 |
| .xlsm | 9 | 17,9 |
| .JPG | 4 | 0,2 |

- **Los 301 `.crdownload` no quedaron a medias (corregido el 16-12 en la tarde).** Se creyó
  así en la mañana. El reconocimiento los abrió todos, y por dentro son Excel: se leen como
  cualquier otro. Solo hay que volver a bajar los que no se dejen leer. Abajo, en «Las
  descargas sin confirmar».
- **Hasta el 16-12 ninguna herramienta abría los Excel por dentro.** Las etapas 2 y 5 leen
  PDF; de un Excel solo sacaban la huella.

**Cómo entra.** Se copia con `robocopy`, sin mover nada de E:, a
`D:\download_2026-12-16_NAS_COMPARTA_ENLACE_01`. Así la base guarda una ruta que no cambia si E:
es un disco que se desconecta. Va de quinto `--origen`, como la Clínica fue el cuarto el 09-12.
Copiarla no choca con GC-01 («No dupliques los 250 GB»): es otra carpeta, de 99 GB, y D: tenía
291 GB libres.

**Lo del NAS no es de la Clínica (versión 2026-12-16).** `glosadas_soportes.py` tomaba como
«archivo de la Clínica» los PDF con solo el número de una factura de cualquier origen fuera de
la descarga de la acreencia, así que habría mezclado los del NAS. Ahora `relacionar.es_del_nas`
reconoce el origen por su carpeta («NAS» como palabra en ella, o en la de arriba si la carpeta
es `ENLACE_<n>`), y:
- el informe de las glosadas deja el NAS fuera del archivo de la Clínica;
- la lectura (`leer_soportes.py --demas`) lo dice aparte, y sus PDF con el número de una
  glosada van primero.

**La herramienta nueva: `tools\QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd`**, que corre
`tools/auditoria_documental/que_trae_el_origen.py`. Mira UN origen aparte de los demás (por
defecto, el último que se sumó):
1. qué trae: archivos, tipos, GB, y las descargas sin confirmar de Chrome: las que abren
   completas se leen como Excel, y las que no, se dicen para volver a bajarlas;
2. cuánto es copia de lo que ya estaba, por la huella SHA-256 de la etapa 2, y de cuál origen;
3. de cada glosada, el grupo que tenía **sin** ese origen (el mismo de `GLOSADAS_SOPORTES`) y
   lo que hay de ella en el origen, en este orden: su PDF y lo que trae; otro archivo con su
   número en el nombre; el texto de una página que la nombra (las listas de 20 o más
   reclamadas van aparte); una celda de un Excel, un TXT, un CSV, un correo o un Word;
4. las clases de hoja de sus Excel, por los títulos de sus columnas, y sus correos: asunto,
   de quién, a quién, la fecha y los adjuntos.

Una columna de plata no cuenta: un valor de $150.000 se escribe igual que la factura 150000. La
clase de cada columna sale de su título (VALOR, SALDO, PAGO… es plata; FACTURA, CUENTA… es de
facturas) o, sin título, de qué parte de ella son facturas reclamadas (desde el 30 %). De una
columna que no es de facturas quedan 50 coincidencias de muestra, y las demás se cuentan. En
una base de afiliados, una cédula vieja de 6 cifras puede ser igual al número de una factura;
en miles de archivos, guardarlas todas llenaría la memoria.

**Por qué los Excel no se abren con openpyxl** (`tools/auditoria_documental/leer_hojas.py`).
Medido el 16-12 en el contenedor con un Excel inventado de 12 MB y 2,4 millones de celdas,
parecido al promedio del NAS (14,6 MB): openpyxl tardó 30 segundos; la lectura nueva, de 1 a 1,4.
Un TXT de 99 MB tarda 0,5 segundos. La lectura nueva saca el XML de cada hoja por bloques y no
mira celda por celda. Los números de las facturas van armados como un árbol de cifras: el
buscador salta directo a ellos, y lo demás (cédulas, valores, fechas) no lo toca. Con los 4.183
Excel, openpyxl habría tardado unas 36 horas; la lectura nueva, una o dos con un proceso, y
menos con varios a la vez (`--procesos`). En el PC puede ir más lento por el antivirus y el
disco: la herramienta dice al arrancar cuánto le falta y avisa cada 30 segundos.

**Se puede cortar.** Lo leído de cada hoja queda en
`14_BASE_DE_DATOS\QUE_TRAE_EL_ORIGEN_HOJAS_LEIDAS.jsonl` y no se vuelve a leer. Con
`--minutos 30` lee Excel media hora y saca el informe con lo que lleve, diciendo cuántos faltan.

**Lo que no hace.** No cambia los grupos ni los demás informes. No abre los .XLS viejos, las
imágenes ni los adjuntos de los correos: los cuenta, para mirarlos a mano. Que algo lleve el
número de una factura no prueba que sea su soporte ni que se haya enviado con la acreencia
(GC-06, GC-07).

**Qué entrega:**

| Carpeta | Archivo |
|---|---|
| `08_CRUCE_DEMANDA_FACTURAS_SOPORTES` | `QUE_TRAE_EL_ORIGEN_<n>_<fecha>.xlsx`, con las hojas Resumen, Glosadas, Sin_la_81_con_algo, Documentos_del_origen, Descargas_sin_confirmar (antes Descargas_a_medias), Hojas_de_calculo, En_las_hojas, Correos y En_el_texto |
| `00_CONTROL_Y_BITACORA` | `RESUMEN_PARA_EL_CHAT_ORIGEN_<n>_<fecha>.txt`, con solo cifras, los títulos de las columnas y los nombres enmascarados |

**Cómo se probó.** 36 pruebas, con archivos inventados: Excel armados como los guarda Excel y
como los guarda openpyxl, CSV, TXT, correos, Word y JSON, y un NAS inventado como tercer origen.
De 12 daños hechos a propósito, las pruebas notaron los 12. La primera tanda, de 10, notó 8:
- faltaba un PDF con la forma de la acreencia en el NAS inventado, sin el cual el grupo «sin el
  origen» no se ponía a prueba;
- openpyxl no escribe la lista de textos compartidos que usa Excel, así que ese camino no se
  probaba.

La prueba de ese camino encontró un error, que se arregló: el número de una lectura fonética
contaba como factura. **No probado:** con el NAS de verdad.

**Cómo se corre, en el PC** (PowerShell, sesión normal, sin administrador), después del
reconocimiento y la etapa 2 con el origen 5:

```powershell
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\LEER_SOPORTES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --demas
.\tools\QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

### Lo que dijo el bloque 2 con el NAS de verdad (16-12, de 11:12 a 12:22)

Yesid corrió el reconocimiento con los 5 orígenes, la etapa 2, la lectura con `--demas` y la
búsqueda de las pendientes. Subió los 4 resúmenes y la bitácora del procesamiento.

- **Reconocimiento:** 14.132 archivos y 299,51 GB en los 5 orígenes. Del NAS, 6.515 y
  99,36 GB, y nada ilegible. C: tenía 5,68 GB libres.
- **Etapa 2 (huellas):** el NAS tardó 51 minutos, sin errores de archivo.
  - De 1.587 PDF del NAS (los sueltos y los de adentro de sus ZIP), solo 360 son nuevos. Los
    demás son copia, por la huella, de PDF que ya estaban: los distintos pasaron de 7.080 a
    7.440.
  - Excel: 4.218 documentos, 1.860 distintos. Correos: 49, 6 distintos. TXT: 378, 135
    distintos. Word: 62, 35 distintos.
  - Las 76 huellas del índice del expediente (SAMAI) siguen coincidiendo.
  - «No se pudo leer»: 157 «muy grandes para leerlos en memoria» y 2 con error, 110 GB. Antes
    del NAS no había ninguno. Casi seguro son las hojas de las descargas sin confirmar (abajo):
    la etapa 2 tomó cada parte de esos Excel por un documento. No son para revisar a mano, porque
    la herramienta los lee enteros. Los 2 con error pueden ser descargas a las que les falta un
    pedazo, y la herramienta lo dice.
- **Lectura (`--demas`):** 124 PDF escaneados nuevos, 1.136 páginas, en 13 minutos. Las
  glosadas siguen igual: 1.134 con un PDF con su número y 607 sin él. El NAS no trajo ningún
  PDF con la forma de la acreencia (`D07_804006936_<número>.pdf`) para las que no lo tienen.
- **Búsqueda de las 609 pendientes** (`buscar_pendientes.py`, versión 2026-11-20):

  | | 20-11 | 16-12 |
  |---|---:|---:|
  | con un archivo que lleva su número | 2 | 544 |
  | nombradas en un documento que no es una lista | 9 | 378 |
  | HAY ALGO CON SU NÚMERO: abrir y revisar | 7 | 559 ($221.134.027) |
  | SOLO EN LISTAS | 599 | 48 ($3.484.205) |
  | TIENE SU PDF EN OTRO ORIGEN | 2 | 2 ($1.938.250) |

  El salto no lo trajo el NAS. De las 544 por el nombre, 542 tienen el archivo en el origen 4,
  el archivo de facturación de la Clínica. Se sumó el 09-12, y hasta hoy no se había buscado
  así. Del NAS son 29. Lo de la Clínica prueba que la factura existe, no que se entregó con la
  acreencia (GC-07). El resumen no dice de qué origen es lo hallado por el texto: lo dice el
  Excel, en la hoja En_el_texto. Uno de los hallados por el nombre es «un ZIP con su número»:
  puede ser el número que Chrome pone en «Sin confirmar 123456.crdownload». Desde la versión
  2026-12-16 de `buscar_pendientes.py`, ese número ya no se busca.

### Las descargas sin confirmar (corregido el 16-12 en la tarde)

En la mañana se dijo que los 301 `.crdownload` quedaron a medias y había que volver a
bajarlos. **No era así:**
- El reconocimiento de las 11:12 los abrió todos como ZIP («no se pudieron abrir: 0»).
- Por dentro traen las partes de un Excel. Entre todos los ZIP del NAS (estos y los 13 `.zip`)
  aparecieron 6.171 `.xml`, 2.577 `.rels`, 656 `.bin` y 180 `.vml`, que son partes de Excel.
  Los XML pesan 233 GB descomprimidos. Antes del NAS no había ninguno.
- Que el índice del ZIP abra quiere decir que el final del archivo está. Si Chrome bajaba por
  pedazos, puede faltar uno del medio, y eso lo dice la lectura.
- 281 tienen un nombre de la forma «AAA AAAAAAAAA 999999.crdownload». Es la que Chrome le pone
  a lo que nadie confirmó: «Sin confirmar 123456.crdownload». El número lo pone Chrome al azar,
  y el nombre real se perdió.

**Qué cambió** (`que_trae_el_origen.py` versión 2026-12-16.2; `buscar_pendientes.py`
versión 2026-12-16):
- Cada descarga sin confirmar que por dentro es un Excel (o un Word) vuelve a ser un solo
  documento, con la huella del archivo entero, y se lee como libro. Sin el cambio, la
  herramienta habría leído cada parte suelta como un texto, con dos problemas:
  - no sabía en qué columna iba cada número, así que contaba también los de las columnas de
    plata;
  - cargaba en memoria hojas de varios GB, y con 4 procesos a la vez podía colgar el PC.
- Lo de adentro de un ZIP que pasa de 512 MB se lee por partes.
- Los temporales del Excel van a `14_BASE_DE_DATOS\TEMPORALES_DEL_EXCEL`, en D:, y se borran
  al terminar. openpyxl escribe cada hoja en un temporal, y C: tenía 5,68 GB libres.
- El número que Chrome pone en el nombre no se busca como factura.
- La hoja `Descargas_a_medias` pasa a llamarse `Descargas_sin_confirmar`. De cada descarga
  dice qué es por dentro, si se leyó y qué hacer. Solo hay que volver a bajar las que no abren
  o no se dejan leer.

**Cómo se probó.** 5 pruebas nuevas en `test_que_trae_el_origen_auditoria.py`, más un caso
cambiado, y una de 5 casos en `test_buscar_pendientes_auditoria.py`. Usan:
- un Excel completo guardado como «Sin confirmar 139632.crdownload», con el número de una
  glosada;
- uno al que le falta la hoja;
- uno igual a otro Excel;
- un CSV dentro de un ZIP, leído por partes.

Primero se hicieron 6 daños a propósito. Las pruebas notaron 5: faltaba la del Excel
repetido, que se agregó, y con ella notaron los 6. **No probado:** con el NAS de verdad.

**Cuánto tarda el bloque 3.** En el contenedor, un Excel de 110 MB de XML se leyó en 1,6 a
2 segundos: unos 60 MB por segundo y por proceso. Las descargas sin confirmar son 233 GB de XML,
unos 16 minutos con 4 procesos. Los demás Excel pueden tardar otro tanto: depende de cuánto
pesen los 1.860 distintos. En total, de media hora a una hora y media. La herramienta avisa
cada 30 segundos cuánto falta, y se puede cortar y volver a correr.

### Lo que mostró el bloque 3, preliminar (16-12, 16:01)

**Primero corrió con la versión vieja.** Yesid lo arrancó antes de que se fusionara el #1538,
con la versión 2026-12-16 de `que_trae_el_origen.py`. Esa versión no junta las partes de las
descargas sin confirmar: tenía 5.480 hojas por leer en vez de 2.035, leía cada parte como un
texto y la cargaba entera en la memoria. A las 2 h 49 min llevaba 4.265 y calculaba 64 horas.
Se cortó. Lo leído de los Excel y los textos sirve, porque `leer_hojas.py` no cambió.

Con la versión 2026-12-16.2, el informe con lo que ya estaba leído (`--procesos 1 --minutos
0`) dio esto. Fuente: `RESUMEN_PARA_EL_CHAT_ORIGEN_5_20261216_160123.txt`, que Yesid pegó en
el chat. Faltaban 467 hojas por leer (28,83 GB); la corrida completa siguió en el PC.

- **Copias:** 2.409 documentos nuevos, 44 copias de otro origen y 4.189 repetidos dentro del
  mismo NAS. De los 360 PDF nuevos (8.058 páginas, 6.922 con texto digital), la etapa 5 leyó
  124.
- **Las 1.741 glosadas aparecen todas en el NAS, pero casi siempre en listas.** Entre ellas
  están el listado de la propia acreencia (`D07_804006936…`, con las 4.395 reclamadas) y la
  «Sábana de calificación» de Comparta. Eso prueba que estaban en la reclamación, no que se
  entregaron sus soportes (GC-07).
- **De las 1.344 por buscar** (B, C y D, $298.296.348), el NAS no trae soportes de la atención
  de ninguna:

  | Lo que hay de ellas en el NAS | Facturas | En juego |
  |---|---:|---:|
  | su PDF, solo papeles administrativos | 2 | $19.192.246 |
  | su PDF, solo la factura | 7 | $88.257.185 |
  | la nombra el texto de un documento (no una lista) | 15 | $95.802.448 |
  | en una hoja de cálculo o correo, en columna de facturas | 1.320 | $95.044.469 |

  Las 24 primeras se abren a mano: hoja `Glosadas` del Excel `QUE_TRAE_EL_ORIGEN_5_…`.
- **Hojas de Comparta que pueden servir:** 94 hojas, con 1.157.281 renglones, traen «NIT | …
  IPS | Factura | Fecha Recepción | Fecha Radicación | Consecutivo de Rad». Por eso se hizo
  el cruce de abajo.
- Los 6 correos no nombran ninguna factura reclamada. Los 20 `.xls` viejos y las 56 imágenes
  se miran a mano.

### La radicación de Comparta, según sus hojas (17-12)

Claude propuso cruzar esas hojas con las glosadas, para saber en qué fecha recibió y radicó
Comparta cada una. Yesid contestó el 17-12-2026: «Sí, haga el cruce». La herramienta es
`tools\RADICACION_DE_COMPARTA_AUDITORIA.cmd` (`radicacion_comparta.py`, versión 2026-12-17).

**Qué hace:**
1. Toma lo que ya leyó el bloque 3 y escoge las **hojas de radicación**: las que, por los
   títulos de sus columnas, traen la factura y una fecha de radicación o de recepción. Una
   columna es:
   - la **factura** si su título dice FACTURA, FACT, FRA o FV, sin VALOR, SALDO ni otra
     palabra de plata. Si hay dos, vale la que trae más facturas reclamadas;
   - la **fecha de radicación** si dice FECHA y RADIC…, y la de **recepción** si dice
     FECHA y RECEP… o RECIB…;
   - el **consecutivo** si dice CONSECUTIVO, «No. Radicado» o «Número de radicación»;
   - el **NIT** si dice NIT, y no de la EPS, la entidad o el pagador.
2. De cada renglón de esas hojas con una factura reclamada en la columna de la factura,
   **vuelve a leer el renglón entero en el archivo**: el NIT, la factura, las dos fechas y el
   consecutivo. Lee un Excel, un CSV o un TXT, sueltos o adentro de un ZIP.
3. **Separa los renglones de la Clínica** (NIT 804006936, con o sin el dígito de
   verificación) de los de otra IPS que tenga una factura con el mismo número. Si la hoja no
   trae NIT, o el renglón lo trae vacío, el renglón va aparte, para revisarlo.
4. **De cada glosada (8.1) y de cada reclamada dice** cuál de estas es, la primera que
   cumpla:
   - radicada por Comparta;
   - recibida, sin fecha de radicación;
   - en una hoja de radicación, sin fecha legible;
   - solo en renglones sin NIT: revisar;
   - solo con el NIT de otra IPS;
   - no aparece en las hojas de radicación.

   Además da la primera fecha de radicación y de recepción, las otras si hay más de una, el
   consecutivo, en cuántos archivos está y lo que dice el renglón.
5. **Con `--conciliacion`** compara con la hoja ESCANER del libro de conciliación de la
   Clínica. Dice si la fecha que anotó la Clínica es la misma de la recepción o de la
   radicación de Comparta, o a cuántos días queda. La fecha del ESCANER es el registro de la
   Clínica, no el de Comparta.

**Las fechas.** Toma el número de serie de Excel, con o sin la hora, y las fechas escritas
(24/09/2021, 2021-09-24, 24-SEP-2021, 24 de septiembre de 2021). Si una fecha escrita no deja
saber si el día va primero, lo decide la columna entera: si alguna trae más de 12 en el
segundo lugar y ninguna en el primero, van con el mes primero. Si no, con el día primero,
como se escribe aquí. Lo que no es una fecha entre 2000 y 2030 no se adivina: queda el texto
de la celda.

**Las fechas de corte (versión 2026-12-17.2, del 17-12 en la tarde).** La revisión del cruce
de las 13:45 mostró 92 glosadas con una primera «radicación» el día 1 del mes: el 01/11/2019,
el 01/12/2019 o el 01/01/2020. Salían de 3 hojas con la columna «FECHA RADICA», y en 90 de
ellas la hoja ESCANER traía su otra fecha. Yesid pidió arreglarlo en este chat: «Arréglelo
aquí». Desde esta versión, una columna de radicación o de recepción es la fecha de corte de un
informe (el mes) si en esa hoja trae al menos 5 fechas y al menos el 80 % caen el día 1 del mes.
Entonces:
- no cuenta como radicación ni como recepción, ni en los años ni en las fechas más comunes;
- va aparte en el Excel: en `Glosadas` y `Sin_la_81` («fecha de corte de un informe…»), en
  `Renglones` y en `Hojas_de_radicacion`;
- una glosada que con el NIT de la Clínica solo tiene esa fecha queda como «solo con una
  fecha de corte (día 1 del mes)»;
- con menos de 5 fechas no se decide, porque una radicación de verdad también puede caer el
  día 1.

**Con el NAS de verdad (17-12, 15:23, versión 2026-12-17.2).** Yesid corrió el cruce otra vez y
pegó la salida en el chat:
- 9 hojas traen la fecha de radicación como fecha de corte;
- las 92 glosadas quedaron con una sola fecha de radicación, y aparte su fecha de corte. Por
  año: 2019, 65; 2020, 489; y 2021, 508. Entre las 10 fechas más comunes ya no están el
  01/12/2019 ni el 01/01/2020;
- ninguna glosada quedó «solo con una fecha de corte»;
- lo demás es igual que a las 13:45: 1.062 radicadas ($269.790.148), 80 solo sin NIT
  ($13.825.140) y 599 solo con el NIT de otra IPS ($41.689.551). Frente al ESCANER, 965 con la
  misma fecha de radicación y 41 con otra;
- faltan las mismas 2 hojas de cálculo del bloque 3, que no se dejan leer.

**Qué entrega:**
- `RADICACION_DE_COMPARTA_<fecha>.xlsx` en `08_CRUCE_DEMANDA_FACTURAS_SOPORTES`, con estas
  hojas:
  - `Glosadas` y `Sin_la_81`, una fila por factura;
  - `Renglones`, cada renglón encontrado, también los de otra IPS;
  - `Hojas_de_radicacion`, cada hoja con las columnas que reconoció y cómo van sus fechas,
    para revisar a mano una muestra;
  - `Por_fecha`, las facturas por la fecha de su primera radicación.
- `RESUMEN_PARA_EL_CHAT_RADICACION_<fecha>.txt`, solo con cifras: las hojas, las glosadas
  por lo que dicen esas hojas y por grupo, con su plata, las fechas por año, y el cruce con el
  ESCANER. Los títulos van enmascarados y no salen nombres de archivo (GC-03).

**Lo que no dice (GC-06 y GC-07):**
- La fecha de radicación dice cuándo recibió Comparta la factura, no qué soportes iban con
  ella.
- Una glosada que no aparece no prueba que no se radicó. Puede estar en una hoja sin títulos,
  en una que falta leer o en un archivo que no se bajó.
- Las columnas se reconocen por las palabras del título. Se revisa a mano una muestra en
  `Hojas_de_radicacion`.

**Cómo se probó.** 62 pruebas en `tests/test_tools/test_radicacion_comparta_auditoria.py`,
con carpetas inventadas. Usan:
- el Excel de Comparta de las pruebas del bloque 3;
- uno de radicación con la Clínica, otra IPS con el mismo número, fechas escritas y de
  Excel, el NIT con el dígito de verificación y un renglón sin NIT;
- una hoja sin NIT;
- un CSV adentro de un ZIP, leído también por partes;
- el libro de conciliación.

Se le hicieron 17 daños a propósito, y las pruebas los notaron todos, después de sumar las
de los 2 que al principio no notaban: la plata por grupo del resumen y el renglón sin NIT.
**No probado:** con el NAS de verdad.

Se corrió el 17-12 a las 09:24 (abajo). Se vuelve a correr cuando el bloque 3 haya leído
todo (PowerShell, sesión normal, sin administrador; tardó 8 minutos):

```
cd C:\motor-glosas\repo
.\tools\RADICACION_DE_COMPARTA_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --origen 5 --conciliacion "D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx"
```

### Lo que mostró el cruce de radicación (17-12, 09:24; preliminar)

Yesid pegó en el chat la salida de la versión 2026-12-17, con la hoja ESCANER. **Es
preliminar:** al bloque 3 le faltaban 467 hojas de cálculo por leer, las mismas del 16-12 a
las 16:01. Las cifras pueden subir.

**Las hojas de radicación del NAS.** 380 hojas en 237 archivos, con 23.487.817 renglones. Los
renglones con el número de una factura reclamada son 77.481:
- 12.522 con el NIT de la Clínica;
- 62.030 con el NIT de otra IPS que tiene una factura con el mismo número;
- 2.929 sin NIT.

El 80 % de esos renglones es de otra IPS. Por eso las carpetas de evidencia solo toman los de
la Clínica (abajo).

**Las 1.741 glosadas (8.1), $325.304.839 en juego:**

| Lo que dicen las hojas | Glosadas | En juego |
|---|---:|---:|
| Radicada por Comparta | 1.061 | $268.215.412 |
| Solo en renglones sin NIT: revisar | 68 | $12.402.590 |
| Solo con el NIT de otra IPS | 612 | $44.686.837 |
| No aparece | 0 | $0 |

- Cada una de las 1.061 tiene una sola fecha de radicación y un solo consecutivo. Van del
  11/02/2019 al 15/07/2021: 65 de 2019, 489 de 2020 y 507 de 2021. Solo 3 traen fecha de
  recepción.
- **Frente a la hoja ESCANER de la Clínica:** 965 tienen la misma fecha de radicación en las
  dos, y 41 otra fecha, ninguna a 3 días o menos. Son dos registros que no dependen uno del
  otro: el de Comparta y el de la Clínica.
- **Las 680 que no aparecen con el NIT de la Clínica** suman $57.089.427. De ellas, 664
  tampoco tienen fecha en el ESCANER o no están en él. Esto se saca de la tabla del ESCANER:
  de las que no tienen fecha de Comparta, solo 16 tienen fecha en el ESCANER.
- **Por grupo (el de GLOSADAS_SOPORTES, sin el NAS):**

  | Grupo | Glosadas | Radicadas | Sin radicación de la Clínica |
  |---|---:|---:|---:|
  | A. Con soportes de la atención | 397 | 2 | 395 |
  | B. Solo papeles administrativos | 98 | 0 | 98 |
  | C. Solo la factura | 639 | 636 | 3 |
  | D. Sin PDF con su número | 607 | 423 | 184 |

  Casi todas las de los grupos A y B están entre las que no aparecen radicadas, y casi
  todas las del C sí aparecen. **Lo propuso Claude, sin comprobar:** puede que las de A y B
  no se hayan radicado por el camino de siempre y se hayan presentado con sus soportes en
  la acreencia. Se comprueba en el Excel, hoja `Glosadas`, cruzando «grupo (sin este
  origen)» con «ESCANER frente a la radicación». Qué hacer con eso lo deciden Yesid y el
  apoderado.
- **Las 2.654 reclamadas sin la 8.1 aparecen todas radicadas por Comparta.**

**Lo que esto no dice (GC-06 y GC-07):** la fecha de radicación dice cuándo recibió Comparta
la factura, no qué soportes iban con ella. Que una glosada no aparezca con el NIT de la
Clínica no prueba que no se radicó: puede estar en una de las 467 hojas sin leer, en una hoja
sin títulos o en un archivo que no se bajó.

### Las carpetas de evidencia por factura (17-12)

Yesid, el 17-12-2026: «lo que sigue es todo lo que evidenciamos lo saquemos en carpetas,
ejemplo si estan soportes de la factura xxxx enfonces se hace una carpeta con estas para poder
refutar lo que llego en la acreencias». Dio las tres rutas de donde sale:
- `D:\download_2026-11-18_08-34-58` (el recurso, origen 1);
- `D:\download_2026-11-18_08-33-05` (la acreencia, origen 2);
- `D:\download_2026-12-16_NAS_COMPARTA_ENLACE_01` (el NAS, origen 5).

La herramienta es `tools\CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd` (`carpetas_de_evidencia.py`,
versión 2026-12-17). Es el `INFORME_POR_FACTURA` de GC-05, y va en `10_INFORMES_POR_FACTURA`.

**Los originales no se tocan (GC-02).**
- Se copian: nunca se mueven, ni se cambian, ni se renombran.
- Lo de adentro de un ZIP se saca a la carpeta sin tocar el ZIP.
- Cada corrida va en su propia carpeta, con la fecha y la hora, y nada se sobrescribe.
- La copia se lee otra vez del disco y su huella SHA-256 tiene que ser la del original; si no,
  se dice.
- Solo se copia lo de cada factura, no los 250 GB (GC-01).

**Qué hace, de cada glosada** (con `--todas`, de cada reclamada):
1. Reúne lo que lleva su número en esos orígenes:
   - sus PDF: los que llevan su número en el nombre o en su carpeta, con la forma de la
     acreencia (`D07_804006936_139632.pdf`) o con otra (`150000.pdf`);
   - los demás archivos con su número en el nombre o en su carpeta, como una imagen o un ZIP;
   - las páginas de otros PDF que la nombran en su texto, sin las listas, que nombran 20
     facturas o más;
   - del NAS, los renglones de las hojas de cálculo y los correos que la nombran, de lo que
     leyó el bloque 3;
   - del NAS, lo que dicen las hojas de radicación de Comparta, como en el cruce de
     radicación: vuelve a leer en el archivo cada renglón con su número y separa los de la
     Clínica de los de otra IPS. **Los renglones con el NIT de otra IPS no son evidencia de
     esta factura: no van en la carpeta**, solo se cuentan. El 17-12 eran 62.030 de 77.481.
     Los renglones sin NIT van aparte, para revisarlos. Volver a leerlos toma unos 8 minutos.
2. Le arma una carpeta: `10_INFORMES_POR_FACTURA\EVIDENCIA_POR_FACTURA_<fecha>\<grupo>\<factura>`.
   - Cada PDF distinto y cada archivo con su número van una sola vez, aunque estén repetidos.
     Primero los de la acreencia, después los del recurso y los del NAS. El nombre dice de
     dónde salió: `01_ACREENCIA__D07_804006936_139632.pdf`, `02_NAS_COMPARTA__150000.pdf`.
   - Las páginas de otro PDF que la nombran van en un PDF aparte:
     `03_NAS_COMPARTA__PAGINAS_2__ACTA_ENTREGA.pdf`.
   - La ficha `00_FICHA_<factura>.txt` dice:
     - de dónde sale cada archivo (origen, ZIP y ruta de adentro);
     - dónde están sus copias idénticas y la huella de la copia, el camino a la fuente para
       el apoderado (GC-03);
     - qué trae cada PDF página por página, y si trae factura, detalle de cargos, registros
       clínicos, autorización, orden o resultados: lo que Comparta echó de menos en la 8.1;
     - **la radicación de Comparta:** si la radicó, la fecha de radicación y la de recepción,
       el consecutivo, y cada renglón con el NIT de la Clínica, con el archivo y la hoja de
       Comparta donde está y su huella SHA-256. Esos archivos no se copian, porque son hojas
       de cientos de miles de renglones: la ficha dice dónde están. La fecha de corte de un
       informe (una columna con casi todas sus fechas el día 1 del mes) va aparte y no cuenta
       como radicación. Con `--conciliacion`, también la fecha de la hoja ESCANER de la Clínica
       y si es la misma;
     - los demás renglones de las hojas de cálculo del NAS (en esas no se mira el NIT, y la
       ficha lo dice);
     - lo reclamado, lo que está en juego, lo que dijo Comparta en el recurso y el grupo en
       GLOSADAS_SOPORTES sin el NAS.
3. **El grupo de la carpeta** se saca como en GLOSADAS_SOPORTES, pero con los PDF de la carpeta:
   - `A_Con_soportes`: con soportes de la atención;
   - `B_Solo_administrativos`: solo papeles administrativos;
   - `C_Solo_la_factura`: solo la factura;
   - `D_Sin_PDF`: sin PDF, con otra evidencia;
   - `E_Nada_que_se_reconozca`: nada que se reconozca;
   - `F_Sin_leer`: con PDF todavía sin leer.

   Una glosada que sin el NAS era C o D y con el NAS es A queda en `A_Con_soportes`: el NAS le
   trae soportes. La ficha dice los dos grupos.
4. **Una factura sin nada en esos orígenes no tiene carpeta.** El índice la cuenta (GC-06).
   Tampoco la tiene una que solo sale en renglones de otra IPS. Una que no tiene más que su
   radicación con el NIT de la Clínica sí tiene carpeta, con la ficha.

**Qué entrega:**
- las carpetas;
- `INDICE_DE_EVIDENCIA_POR_FACTURA_<fecha>.xlsx` en `10_INFORMES_POR_FACTURA`, una fila por
  factura: el grupo, la carpeta, cuánto se copió, qué no se copió y por qué, qué trae, y su
  radicación (lo que dicen las hojas de Comparta, la fecha, el consecutivo, el ESCANER y
  cuántos renglones de otra IPS se dejaron por fuera);
- `RESUMEN_PARA_EL_CHAT_EVIDENCIA_<fecha>.txt`, solo con cifras: las glosadas por grupo con su
  plata y cuántas radicó Comparta, qué traen sus PDF, la radicación de las glosadas, y
  cuántos archivos y GB se copiaron, por origen.

**Lo que no dice (GC-06 y GC-07):**
- Que un archivo esté en la descarga de la acreencia o del recurso dice que se presentó en ese
  trámite. Que esté en el NAS dice que Comparta lo tenía.
- No dice si el soporte es el que pide el Anexo Técnico 5 para ese servicio. Eso se revisa a
  mano, página por página, y la clase de cada página es preliminar.
- Una factura sin carpeta no prueba que no se envió: puede tener otro nombre, o estar en una
  página que el OCR no leyó.
- La fecha de radicación dice cuándo recibió Comparta la factura, no qué soportes iban con
  ella.
- Si al bloque 3 le faltan hojas por leer, el resumen y cada ficha lo dicen con un «OJO»:
  puede haber más renglones y más radicaciones. Si el bloque 3 no se ha corrido, también lo
  dicen, y las carpetas salen sin lo de las hojas de cálculo.

**Cómo se probó.** 20 pruebas en `tests/test_tools/test_carpetas_de_evidencia_auditoria.py`,
con carpetas inventadas:
- el PDF de la 139632 repetido en la acreencia, el recurso (en un ZIP de adentro) y el NAS;
- la 150000, que solo tiene PDF en el NAS;
- un acta que la nombra en su segunda página;
- la imagen de su autorización;
- un PDF vacío;
- (17-12) las hojas de radicación de las pruebas del cruce: la 150000 de la Clínica tres
  veces y de otra IPS una vez, la 139632 solo en una hoja sin NIT, y la 139700 y la
  CGU-183132, que en el NAS no tienen más que su radicación;
- el libro de conciliación, y lo que le falta al bloque 3.

Se le hicieron 18 daños a propósito en la primera versión y 24 con la radicación y el
piloto, y las pruebas los notaron todos. Al principio notaban 16 de los 18: faltaba
comprobar la copia leída otra vez del disco. Con la radicación notaban 22 de los 24.
Faltaban una factura que no tuviera más que su radicación con el NIT de la Clínica y la
cuenta del piloto con facturas sin carpeta. **No probado:** con los orígenes de verdad.

**Cómo se corre en el PC.** Primero se termina el bloque 3, para que estén todas las hojas
del NAS. Después va el piloto (G-31), que arma una sola carpeta: la de la glosada con más
plata en juego que tenga archivos que copiar y radicación de la Clínica. Esa misma corrida
dice cuánto se copiaría con todas. Al final se arman todas. PowerShell, sesión normal, sin
administrador:

```
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --origen 1 --origen 2 --origen 5 --conciliacion "D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx" --piloto
.\tools\CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --origen 1 --origen 2 --origen 5 --conciliacion "D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx"
```

- El primero arma la carpeta de una sola glosada, para mirarla, y dice cuántas carpetas,
  archivos y GB saldrían con todas.
- El segundo arma todas.
- Cada uno tarda unos 8 minutos en volver a leer las hojas de radicación, más lo que tome
  copiar.
- `--solo <factura>` arma solo esa, y `--sin-copiar` cuenta sin copiar nada.
- Cada corrida deja su carpeta. Las de prueba se pueden borrar a mano cuando ya no sirvan.

### Lo que mostró el piloto de las carpetas (17-12, 14:07)

Yesid corrió el piloto después de que terminaron el bloque 3 y el cruce de radicación, y pegó
la salida en el chat.
- **El bloque 3 terminó:** leyó 2.033 de las 2.035 hojas de cálculo distintas del NAS. Faltan
  2 (0,17 GB), y el resumen y la ficha lo dicen con su «OJO».
- **Volver a leer las hojas de radicación tardó 19 minutos,** no 8. Ahora son 625 hojas en
  415 archivos; a las 09:24 eran 380 en 237.
- **La carpeta del piloto** es de una glosada con $35.513.641 en juego, radicada por Comparta
  y sin fecha en el ESCANER. Queda en `C_Solo_la_factura`. Se le dejaron por fuera 30
  renglones de otra IPS con el mismo número. Lleva su PDF entero y las páginas sueltas de 4 PDF
  que la nombran, los 5 del NAS.
- **Con todas:** 1.741 carpetas para las 1.741 glosadas, con 1.278 archivos y 0,30 GB, sin
  contar las páginas sueltas.
  - Todas tienen carpeta porque todas salen en alguna hoja de cálculo del NAS: por ejemplo, en
    el listado de la acreencia, que trae las 4.395 reclamadas.
  - Las que no tienen PDF ni radicación de la Clínica solo tendrán su ficha. La ficha dice lo
    que se encontró y lo que no.

### La copia de la evidencia en `E:\NAS_COMPARTA\SOPORTES` (17-12, GC-12)

Yesid pidió: «LOS SOPORTES QUE QUEDEN EN "E:\NAS_COMPARTA\SOPORTES"». Se le preguntó qué quería
decir, y escogió «Copiar ahí la evidencia» (GC-12). Se copian ahí tres cosas:
- la carpeta `EVIDENCIA_POR_FACTURA_20261217_155118`, con su nombre y su fecha;
- su índice, `INDICE_DE_EVIDENCIA_POR_FACTURA_20261217_155118.xlsx`;
- el Excel de factura por factura, `EVIDENCIA_FACTURA_POR_FACTURA_20261217_171449.xlsx`.

Los dos Excel quedan al lado de la carpeta. Así sigue sirviendo la ruta de cada carpeta que
traen, porque la dicen a partir de donde está el Excel.

- **Cómo se copia:** con `robocopy`, sin `/MIR` ni `/MOV`, así que no borra nada ni en E: ni
  en D:. Después se compara la huella SHA-256 de cada archivo en los dos lados.
- **La de D: se quita.** Lo pidió Yesid el 17-12: «Quitar la copia de D». El comando de abajo
  vuelve a comparar las huellas y la borra solo si la de E: es igual. El índice y los Excel se
  quedan también en D:, porque las matrices leen el índice de allá. Para abrir la carpeta de
  una factura se usan los Excel de E:.
- **No es un origen.** Son copias, y casi todo viene de la acreencia: 1.173 archivos, contra
  79 del NAS y 26 del recurso. Cada archivo dice de dónde salió en su nombre y en la ficha de
  su carpeta. Ni `E:\NAS_COMPARTA\SOPORTES` ni `E:\NAS_COMPARTA` entero se pasan nunca como
  `--origen`: se contaría dos veces lo mismo, y como si fuera del NAS.
- **Si las carpetas se vuelven a armar,** la nueva se copia con el mismo comando, cambiando la
  fecha de la carpeta y la de los dos Excel.

**Se corrió el 17-12 a las 17:28:** copió 1.746 carpetas y 3.019 archivos, 356 MB, sin
errores. Las huellas de los 3.019 son iguales en D: y en E:.

El comando va en PowerShell, sesión normal, sin administrador. Tarda uno o dos minutos y
termina diciendo LISTO u OJO:

```
cd C:\motor-glosas\repo
$origen   = "D:\AUDITORIA_GUANE_COMPARTA_2026\10_INFORMES_POR_FACTURA"
$destino  = "E:\NAS_COMPARTA\SOPORTES"
$carpeta  = "EVIDENCIA_POR_FACTURA_20261217_155118"
$archivos = @("INDICE_DE_EVIDENCIA_POR_FACTURA_20261217_155118.xlsx", "EVIDENCIA_FACTURA_POR_FACTURA_20261217_171449.xlsx")
if (-not (Test-Path -LiteralPath "$origen\$carpeta")) { "No encuentro $origen\$carpeta" } else {
  "Libre en E: {0:N1} GB" -f ((Get-PSDrive E).Free / 1GB)
  robocopy "$origen\$carpeta" "$destino\$carpeta" /E /COPY:DAT /DCOPY:T /R:1 /W:1 /NP /NFL /NDL /XJ
  robocopy $origen $destino $archivos /COPY:DAT /R:1 /W:1 /NP /NFL /NDL
  $huellas = { param($raiz) Get-ChildItem -LiteralPath $raiz -Recurse -File | ForEach-Object { $_.FullName.Substring($raiz.Length) + " " + (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash } }
  $a = @(& $huellas "$origen\$carpeta")
  $b = @(& $huellas "$destino\$carpeta")
  $distintos = @(Compare-Object $a $b).Count
  foreach ($f in $archivos) { if ((Get-FileHash -LiteralPath "$origen\$f").Hash -ne (Get-FileHash -LiteralPath "$destino\$f").Hash) { $distintos++ } }
  "Archivos de la carpeta: en D: $($a.Count), en E: $($b.Count). Distintos: $distintos"
  if ($distintos -eq 0 -and $a.Count -eq $b.Count) { "LISTO: la copia es igual al original, archivo por archivo (huella SHA-256)." } else { "OJO: la copia no es igual. Pegueme esto en el chat." }
}
```

**Quitar la copia de D:** (PowerShell, sesión normal, sin administrador). Vuelve a comparar las
huellas, y borra la carpeta de D: solo si la de E: es igual:

```
cd C:\motor-glosas\repo
$origen  = "D:\AUDITORIA_GUANE_COMPARTA_2026\10_INFORMES_POR_FACTURA"
$destino = "E:\NAS_COMPARTA\SOPORTES"
$carpeta = "EVIDENCIA_POR_FACTURA_20261217_155118"
$huellas = { param($raiz) Get-ChildItem -LiteralPath $raiz -Recurse -File | ForEach-Object { $_.FullName.Substring($raiz.Length) + " " + (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash } }
$a = @(& $huellas "$origen\$carpeta")
$b = @(& $huellas "$destino\$carpeta")
$distintos = -1
$distintos = @(Compare-Object $a $b).Count
"Archivos: en D: $($a.Count), en E: $($b.Count). Distintos: $distintos"
if ($a.Count -gt 0 -and $a.Count -eq $b.Count -and $distintos -eq 0) {
  Remove-Item -LiteralPath "$origen\$carpeta" -Recurse -Force
  if (Test-Path -LiteralPath "$origen\$carpeta") { "OJO: no se pudo borrar todo. Pegueme esto en el chat." } else { "LISTO: se quito de D:. La evidencia queda solo en $destino\$carpeta" }
} else { "NO SE BORRO NADA: la copia de E: no es igual. Pegueme esto en el chat." }
```

### La evidencia por origen, en Excel (17-12, GC-13)

Yesid pidió separar la evidencia también por dónde se encontró: «separamela tambien por la
evidencia encontrada en la ACREENCIA, EN EL NAS Y LO QUE ENVIO LA CLINICA», y «esto damelo en
excel». Sale `EVIDENCIA_POR_ORIGEN_<fecha>.xlsx` en `10_INFORMES_POR_FACTURA`, con una copia en
`E:\NAS_COMPARTA\SOPORTES`:
- **RESUMEN:** una tabla por origen, con las facturas, la plata en juego, la cuenta por grupo y
  los totales en fórmula;
- **ACREENCIA:** lo que trae el PDF de cada glosada en la descarga de la acreencia;
- **NAS:** la radicación en las hojas de Comparta y los documentos del NAS;
- **CLINICA:** el archivo de facturación de la Clínica, armado en 2026, y su hoja ESCANER;
- **TODAS:** cada glosada, con lo de los tres orígenes en columnas, una al lado de la otra.

Por ahora lo saca un programa dado por el chat, que quedó en
`D:\AUDITORIA_GUANE_COMPARTA_2026\13_HERRAMIENTAS_Y_SCRIPTS\evidencia_por_origen_20261217.py`.
Lee la hoja TODAS del Excel de factura por factura más nuevo, y reparte cada renglón de «lo que se
evidenció» según cómo empieza. Se probó con el caso inventado de las pruebas de las matrices. No
es parte del motor todavía: falta pasarlo a `matrices_de_la_auditoria.py`, con su prueba.

**Con los datos de verdad (17-12, 17:44)** todo cuadra con el informe del 17-12:
- en la acreencia: A, 397; B, 98; C, 639; y D, 607;
- en las hojas de radicación del NAS: 1.062 radicadas, 599 solo con otra IPS y 80 solo sin NIT;
- en los documentos del NAS:
  - 9 con su PDF: 7 traen solo la factura y 2, solo papeles administrativos;
  - 15 nombradas en un documento;
  - 1.717 solo en hojas de cálculo o correos;
- en el archivo de la Clínica: 176 con soportes, 56 con solo papeles administrativos, 1.377 con
  solo la factura, 41 sin nada que se reconozca y 91 sin PDF;
- en la hoja ESCANER:
  - 1.022 con fecha (965 + 41 + 16);
  - 114 que no están;
  - 605 sin fecha: 601 traen «NO REPORTA» y 4 tienen la fecha mal escrita.

### Lo que se puede subsanar, factura por factura (18-12, GC-14)

Yesid pidió un Excel que diga, con cifras, qué se puede subsanar y qué no, y de dónde sacar con
qué hacerlo, con el nombre del archivo: «se evidencia que en el archivo xxxx esta la evidencia para
refutar lo que dice la resolucion de la acredencia respecto a la factura xxxx». Sale
`SUBSANAR_FACTURA_POR_FACTURA_<fecha>.xlsx` en `10_INFORMES_POR_FACTURA`, con una copia en
`E:\NAS_COMPARTA\SOPORTES`. Trae estas hojas:
- **RESUMEN:**
  - lo que dice la resolución;
  - cuántas facturas y cuánta plata hay en cada respuesta;
  - por qué, con la cuenta por grupo;
  - en cuántas se encontró cada punto que la resolución dice que falta, y en qué origen;
- **TODAS**, y una hoja por respuesta: SI, SI_CON_LA_CLINICA, EN_PARTE, POR_REVISAR y
  NO_SE_ENCONTRO.

En cada glosada dice:
- si se puede subsanar (preliminar) y por qué;
- lo que se evidencia, con el nombre del archivo y las páginas;
- punto por punto (factura y detalle de cargos, historia, órdenes y resultados, autorización,
  RIPS, afiliación y contrato), dónde se encontró;
- la radicación de Comparta y el registro de la Clínica;
- la ruta completa de cada archivo, con su carpeta de evidencia en E:;
- qué hacer.

Cada factura va en la primera de 8 razones que le toque, de la más fuerte a la más débil (GC-14).
Todo es preliminar: lo legal lo decide la apoderada.

Por ahora lo saca un programa dado por el chat, que quedó en
`D:\AUDITORIA_GUANE_COMPARTA_2026\13_HERRAMIENTAS_Y_SCRIPTS\subsanar_factura_por_factura_20261218.py`.
Junta los Excel de las herramientas con el mismo cruce de `matrices_de_la_auditoria.py`, sin leer
los orígenes. Se probó con el caso inventado de las pruebas de las matrices, también guardado como
lo deja PowerShell (UTF-8 con BOM), y no sacó ningún nombre de paciente. Falta correrlo con los
datos de verdad, y después pasarlo a la herramienta, con su prueba.

**Todas las reclamadas (18-12).** Yesid pidió «todas las facturas no solo las que hablan de la
glosa 18.1» (la 8.1), y el Excel trae las 4.395. En las 2.654 que no tienen la 8.1 la resolución
no habla de soportes. Salen con su motivo:
- **YA RECONOCIDA EN EL RECURSO:** Comparta la aceptó en el recurso. Falta ver si ya se pagó.
- **DEPENDE DE LOS PAGOS:** Comparta la da por pagada, o le queda un saldo menor que lo
  reclamado. Se controvierte con la cartera de la Clínica, no con soportes.
- **POR REVISAR SU GLOSA:** sin aceptación y sin diferencia de pagos que lo explique.

Cada una lleva lo que dicen las dos sábanas, su PDF, su radicación y sus archivos. El RESUMEN
trae una tabla para las de la 8.1 y otra para las demás: con lo reclamado, lo aceptado y lo no
aceptado. El programa es
`D:\AUDITORIA_GUANE_COMPARTA_2026\13_HERRAMIENTAS_Y_SCRIPTS\subsanar_todas_las_facturas_20261218.py`, y
reemplaza al de solo las glosadas. Se probó con el caso inventado, que trae dos de cada clase.

**En el motor, y fácil de leer (18-12, GC-15).** Yesid pidió que fuera «mas intuitivo mas facil de
leer entender» y después «Meterlo al motor». Desde la versión 2026-12-18 de las matrices, el Excel
lo saca `tools\MATRICES_AUDITORIA.cmd`, con `tools/auditoria_documental/subsanar_factura_por_factura.py`,
y ya no hacen falta los programas dados por el chat. Trae:
- **la hoja INICIO:** las cifras grandes y un semáforo de colores por respuesta, con el total en
  fórmulas y un enlace a la hoja de cada una;
- **la hoja 0_TODAS, y una hoja por respuesta,** ordenadas de la de más plata a la de menos;
- **por factura, en una fila, lo esencial primero:**
  - la respuesta con su color;
  - el porqué, en una línea;
  - la prueba, con el nombre del archivo y lo que trae;
- **por cada punto de la resolución, una marca:** ✓ se encontró, ✗ no, — no aplica. La letra dice
  dónde: A el PDF de la acreencia, C el archivo de la Clínica, N el NAS de Comparta, R el recurso;
- **«Abrir carpeta»:** un enlace a la carpeta de evidencia;
- **el detalle largo y las rutas completas,** al final de la fila;
- **PUNTO_POR_PUNTO, POR_GRUPO_Y_AÑO, DONDE_ESTA_LA_PLATA, COMO_LEER y FUENTES,** esta última con
  el archivo y la huella de cada fuente.

Con `--copia-en "E:\NAS_COMPARTA\SOPORTES"` deja también allá este Excel y el de factura por
factura, comprobados por su huella, y los enlaces de «Abrir carpeta» apuntan a esa carpeta (GC-12).
Si E: no está conectado, lo dice en el resumen y sigue.

Las cifras salen en el RESUMEN_PARA_EL_CHAT_MATRICES. Con los datos de verdad del 18-12
(corrida de las 08:59) cuadraban con el informe:
- **con la 8.1 (en juego):**
  - SÍ, 397 ($27.008.491);
  - SÍ con el archivo de la Clínica, 127 ($20.509.607);
  - EN PARTE, 1.141;
  - POR REVISAR, 1;
  - NO SE ENCONTRÓ, 75;
- **sin la 8.1:**
  - YA RECONOCIDA, 61 ($7.701.420 aceptados);
  - DEPENDE DE LOS PAGOS, 2.593.

**Cómo se probó:**
- Se sumaron 19 pruebas a `tests/test_tools/test_matrices_de_la_auditoria.py`:
  - la razón de cada factura, con un caso por cada una de las 11;
  - lo que trae cada PDF y el nombre de su archivo;
  - con el caso inventado, las cuatro reclamadas con su razón, su archivo, sus marcas y su orden;
  - la portada con su semáforo y sus fórmulas;
  - los enlaces, con copia y sin copia;
  - la copia comprobada por su huella, y qué pasa si no se puede copiar.
- Se le hicieron 13 daños a propósito, y las pruebas los notaron todos.
- Las pruebas encontraron un error en el Excel que se entregó por el chat: dos columnas se llamaban
  «Factura», la del número y la de la marca. Se arregló llamando a la segunda «Factura y detalle».

**Con la herramienta, de verdad (18-12, 09:54).** Yesid la corrió en el PC después de fusionar el
PR #1571, con `--copia-en`. Tomó las mismas seis fuentes del 17-12 y dio lo mismo que la corrida de
las 08:59, en cada respuesta y peso por peso:
- **con la 8.1:**
  - SÍ, 397 ($27.008.491);
  - SÍ con el archivo de la Clínica, 127 ($20.509.607);
  - EN PARTE, 1.046 con prueba de recibo ($267.242.041) y 95 con solo la factura ($4.564.700);
  - POR REVISAR, 1 ($30.900);
  - NO SE ENCONTRÓ, 75 ($5.949.100).

  Son las 1.741 glosadas, y suman los $325.304.839 en juego.
- **sin la 8.1:**
  - YA RECONOCIDA, 61 ($8.372.770 reclamados);
  - DEPENDE DE LOS PAGOS, 2.593 ($229.702.432).

  Son las 2.654 restantes, y suman los $238.075.202 que faltaban para los $585.828.601 reclamados.

Ninguna factura quedó en las razones 2, 3 y 11.

Los 17 hallazgos dieron lo mismo que el 17-12, y los dos Excel quedaron en E: «igual, por su huella».

### Las matrices de GC-05 y el Excel de factura por factura (17-12)

Yesid aprobó hacer las matrices de GC-05 después del informe: «Sí, después del informe».
Mientras se hacían, subió el Excel de SIIFA que le sacó otro chat y pidió: «tambien quiero un
excel con la factura por factura de lo que se evidencio de cada una como este excel» (GC-11).

La herramienta es `tools\MATRICES_AUDITORIA.cmd` (`matrices_de_la_auditoria.py`, versión
2026-12-17). **No vuelve a leer los orígenes:** junta, factura por factura, los Excel que ya
dejaron las demás herramientas. Tarda un par de minutos y no escribe en ellos ni en la base
(GC-02).

| Fuente | De dónde | Lo que da |
|---|---|---|
| `relacion` | `RELACION_FACTURA_SOPORTE_…` | la lista de reclamadas, los valores de las sábanas y los PDF de cada origen |
| `glosadas` | `GLOSADAS_CON_Y_SIN_SOPORTES_…` | lo que trae el PDF y el archivo de la Clínica |
| `radicacion` | `RADICACION_DE_COMPARTA_…` | la radicación de Comparta, la hoja ESCANER, lo que está en juego y el grupo sin el NAS |
| `sellos` | `SELLOS_DE_RADICACION_…` | el sello de recibido |
| `nas` | `QUE_TRAE_EL_ORIGEN_<n>_…` | lo que trae el NAS (el origen que la base reconoce como NAS) |
| `indice` | `INDICE_DE_EVIDENCIA_POR_FACTURA_…` | la carpeta de evidencia y lo que trae |

- De cada fuente toma el Excel más nuevo. Del índice de las carpetas toma el que tiene más
  facturas, para no tomar el de un piloto o el de `--solo`.
- Si falta una fuente, sigue: sus columnas van vacías y el resumen dice con qué se saca. Sin
  el cruce por factura no sigue, porque de él sale la lista.
- El grupo es el del informe: el de GLOSADAS_SOPORTES **sin el NAS**, como lo dan el cruce de
  radicación y el índice.

**Qué entrega:**

| Carpeta | Archivo | Qué trae |
|---|---|---|
| `04_BASE_MAESTRA_FACTURAS` | `MATRIZ_MAESTRA_FACTURAS_<fecha>.xlsx` | una fila por reclamada, con todo lo de cada fuente |
| `05_AUDITORIA_CLINICA` | `AUDITORIA_SERVICIOS_Y_SOPORTES_<fecha>.xlsx` | una fila por glosada: lo que trae cada PDF; la columna del Anexo Técnico 5 queda «sin calificar» y la de la revisión a mano, para el auditor |
| `06_AUDITORIA_ECONOMICA` | `AUDITORIA_ECONOMICA_<fecha>.xlsx` | cada valor por separado (GC-06): Cuadro, Glosadas_por_grupo, Por_factura, Glosado_y_reclamado y Sin_la_81 |
| `07_AUDITORIA_JURIDICA` | `MATRIZ_DEMANDA_Y_PRUEBAS_<fecha>.xlsx` | de cada glosada, la prueba de cuatro cosas (la factura, la radicación, los soportes en la acreencia y lo que existe hoy) y lo que falta; y la hoja Expediente, con las huellas de SAMAI |
| `09_HALLAZGOS_E_INCONSISTENCIAS` | `MATRIZ_HALLAZGOS_<fecha>.xlsx` | 17 hallazgos sacados de los datos con una regla fija, con sus facturas, la plata, la fuente, lo que no dicen y qué hacer |
| `10_INFORMES_POR_FACTURA` | `EVIDENCIA_FACTURA_POR_FACTURA_<fecha>.xlsx` | con el formato del de SIIFA (GC-11): RESUMEN y una hoja por grupo, con lo que se evidenció de cada glosada en palabras |
| `00_CONTROL_Y_BITACORA` | `RESUMEN_PARA_EL_CHAT_MATRICES_<fecha>.txt` | solo cifras: las fuentes, los totales y los hallazgos |

Cada matriz trae la hoja **Léame**, que dice de dónde sale cada columna, y la hoja
**Fuentes**, con el archivo, la fecha y la huella SHA-256 de cada fuente (mandamiento 10).
Cada factura lleva un identificador interno, F-0001… (GC-03): con él se comparte una matriz
sin el número, y la equivalencia queda en la maestra. Las matrices no copian frases de las
páginas, porque pueden traer el nombre de un paciente.

**Lo que no dicen (GC-06 y GC-07):**
- que un PDF traiga un soporte no prueba que se entregó con la acreencia;
- no dicen si el soporte es el que pide el Anexo Técnico 5;
- la fecha de radicación dice cuándo recibió Comparta la factura, no qué soportes iban;
- que algo no aparezca no prueba que no exista;
- no recomiendan aceptar, desistir ni renunciar a ningún valor.

**Cómo se probó.** Hay 19 pruebas en `tests/test_tools/test_matrices_de_la_auditoria.py`. Usan
el caso inventado de las carpetas de evidencia, pasado por todas las herramientas:
- la lectura y el bloque 3;
- el cruce por factura, las glosadas y los sellos;
- la radicación con el libro de conciliación;
- las carpetas.

Comprueban:
- cada matriz y su contenido, y que la económica cuadra con el cruce;
- el formato del de SIIFA;
- que no pasa ningún nombre de paciente y que las fuentes no se tocan;
- que no toma el índice de un piloto, ni el más nuevo ni el más viejo;
- y lo que pasa cuando falta una fuente.

Se le hicieron 21 daños a propósito, y las pruebas los notaron todos. En la primera tanda se
aplicaron 18 y quedaron 2 vivos:
- que el índice saliera del piloto más viejo;
- que siguiera sin el cruce por factura.

Se reforzaron sus dos pruebas.

**Con los Excel de verdad (17-12, 17:14).** Yesid la corrió en el PC después de fusionar el PR
#1563, y salieron las seis. Tomó las mismas fuentes que cita el informe del 17-12, salvo la
radicación: la de las 15:31 y no la de las 15:23, que da las mismas cifras. Todo cuadra con el
informe:
- 4.395 reclamadas por $585.828.601, y 1.741 glosadas con $325.304.839 en juego;
- 1.062 radicadas por Comparta ($269.790.148), 80 solo sin NIT y 599 solo con el NIT de otra IPS;
- 965 con la misma fecha del registro de la Clínica y 41 con otra;
- 663 sin radicación de la Clínica y sin fecha en su registro (679 menos 16);
- el grupo A, 397 ($27.008.491), y 395 en que Comparta dijo «nada» y el PDF trae algo (318 + 77);
- 332 con sello ($100.099.639), 127 con soportes solo en el archivo de la Clínica ($20.509.607)
  y 9 con su PDF en el NAS ($107.449.431, las 2 + 7 de la tabla 9);
- $252.822.342 reclamados de más frente al saldo ($22.448.560 de las glosadas y $230.373.782 de
  las que no tienen la 8.1), $17.465.091 de retenciones y $7.701.420 aceptados;
- ninguna de las que no tienen la 8.1 queda sin radicación.

Dos cosas que el informe no decía:
- **H14 no explica los $75.373.036.** En la sábana del recurso, lo glosado y lo reclamado se
  diferencian en 3.311 facturas, pero sumadas solo en $3.021.437. Los $75.373.036 son de la
  RCG2964, donde lo glosado es el título menos los pagos ($661.201.637). Sigue siendo la
  pregunta 9 para la apoderada.
- **H16 da 61 facturas aceptadas en el recurso** ($7.701.420), y el informe nombra 57, las del 27
  al 31-07-2021. Las otras 4 están en la hoja Facturas_por_hallazgo de la matriz de hallazgos.

**Cómo se corre en el PC** (PowerShell, sesión normal, sin administrador), después de las
demás herramientas:

```
cd C:\motor-glosas\repo
.\tools\autodeploy_motor_local.cmd YA
.\tools\MATRICES_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --copia-en "E:\NAS_COMPARTA\SOPORTES"
```

Desde el 18-12 saca también `SUBSANAR_FACTURA_POR_FACTURA_<fecha>.xlsx`, lo que se puede subsanar
de las 4.395 reclamadas (arriba, en «Lo que se puede subsanar, factura por factura»). Con
`--copia-en`, los dos Excel de factura por factura quedan también en E:, con las carpetas.

## Qué sale del PC y qué no (GC-03)

- **Los programas corren en el PC y no mandan nada a ninguna parte.** No usan OCR
  externo ni IA. La única vez que uno sale a internet es `--bajar-idioma` de la etapa 5:
  pide el archivo público del idioma español y no envía nada del caso.
- **Lo que se pega en el chat es solo `RESUMEN_PARA_EL_CHAT`:** cifras, tipos de
  archivo, extensiones, herramientas y la forma de los nombres, con las letras
  cambiadas por «A» y los números por «9». No trae nombres de archivo ni rutas
  internas, que pueden llevar el nombre de un paciente. La excepción es `--buscar`,
  que lista los nombres del patrón que se le dé.
- **Lo que se pega en el chat sí sale del PC:** lo lee Claude, y la IA de Claude
  corre en servidores de Anthropic, no en el computador. Por eso, antes de las etapas
  con análisis clínico o jurídico, se acuerda qué se le muestra a la IA:
  - fragmentos con identificadores internos en vez de nombres y cédulas;
  - solo lo necesario para cada pregunta;
  - con la autorización de Yesid para cada tipo de documento.

## Estrategia propuesta el 19-11 (lo propuso Claude; cada paso espera aprobación)

Va ordenada alrededor de la pregunta central (GC-07).

1. **Completar el reconocimiento** con la versión 2026-11-19 y los tres orígenes.
   Solo lee. Toma de 15 minutos a una hora, según pese la carpeta legal.
2. **Etapa 2: huellas y texto digital.** Corre en el PC, sin IA y sin instalar nada:
   - el SHA-256 de cada archivo: confirma los duplicados y es la prueba de que los
     originales no cambiaron;
   - cada PDF de los ZIP se lee en memoria, sin descomprimirlo al disco: su huella,
     sus páginas y cuáles tienen texto;
   - el texto digital de cada página va a la base, con su camino al original
     (origen → ZIP → archivo → página) y el método con que salió;
   - la clasificación por el nombre, donde el nombre lo diga (FEV, HEV, EPI…);
   - entrega `INVENTARIO_DOCUMENTAL.xlsx` y `DOCUMENTOS_PENDIENTES_DE_REVISION`.

   Primero se corre un piloto con 1 ZIP (G-31). La corrida completa se estima en 2 a
   4 horas de máquina; el piloto lo mide. Se puede cortar y sigue donde quedó.
3. **Etapa 3: la parte legal** (origen 3). Se ubican:
   - la demanda y sus pretensiones;
   - la reclamación y su constancia de envío;
   - la respuesta de Comparta con la glosa.

   Con eso se arma la relación exacta de facturas reclamadas, con documento y página.
4. **Etapa 4: el cruce.** De cada factura:
   - qué soportes hay, por tipo;
   - si están en lo que se envió;
   - qué pide el Anexo Técnico 5 para ese servicio, tomado del texto oficial;
   - qué falta.
5. **OCR solo donde haga falta.** Antes se mide con un piloto. Yesid lo aprobó el 19-11
   (GC-08) y quedó en la etapa 5, sin instalar Tesseract. Nada va a C:. Los datos
   críticos de un OCR dudoso (números, valores, fechas) se marcan para revisarlos a
   mano.
6. **Después**, las etapas 7 a 11 del encargo:
   - la auditoría económica y la de glosas;
   - el cruce integral y el análisis probatorio;
   - la preparación para conciliar, con los entregables de GC-05.

**Lo que va a la IA, y cómo (GC-03):**
- Lo que se puede hacer con un programa se hace en el PC: el inventario, las huellas,
  el texto, el OCR local y los cruces de números.
- A este chat solo llegan cifras y formas de nombres.
- Para que Claude lea la demanda o la glosa, se muestra solo el texto necesario. Los
  nombres y las cédulas de los pacientes van cambiados por un código interno
  (P-00001), y la tabla de equivalencias se queda en el PC. Esto, solo con la
  autorización de Yesid.
- Ninguna historia clínica completa sale del PC. Si hace falta ver una página
  clínica, se pide permiso para esa página, diciendo cuál es y por qué.
- Cada envío se anota en `BITACORA_PROCESAMIENTO`: qué se mandó, cuántas páginas,
  por qué y quién lo autorizó.
- **El 19-11 Yesid autorizó que Claude lea los documentos legales (GC-08).** Ese día
  subió al chat:
  - los dos resúmenes del reconocimiento;
  - la lista de los archivos que no son ZIP;
  - el texto entero de la RCG2964;
  - el índice del expediente;
  - el paquete `RAR_012.zip`: la demanda, el FUPD y el FUPRR, la RRR0827 en PDF y en
    Word, las dos sábanas, el CSV de la acreencia, el formulario de radicación, la
    constancia, la evidencia de FileZilla y de la copia del CD, los acuses de notificación
    y el auto admisorio.

## Limitaciones conocidas

- **Este chat es de la nube** (claude.ai/code): no ve D: (G-07). La herramienta la
  corre Yesid en el PC, o una sesión local de la app de escritorio de Claude, que sí
  ve el disco y pide permiso antes de cada comando.
- **El C: del PC tiene poco espacio**: 6,80 GB libres el 18-11 y 16,99 GB el 19-11.
  Nada del proyecto se escribe en C:. D: tenía 319,22 GB libres el 19-11.
- **El OCR no necesita instalar Tesseract** (lo comprobó Claude el 19-11):
  - el PyMuPDF 1.28.2 del PC trae el motor de OCR adentro y solo le falta el idioma
    español, `spa.traineddata` (18 MB);
  - se guarda en `D:\AUDITORIA_GUANE_COMPARTA_2026\13_HERRAMIENTAS_Y_SCRIPTS\tessdata`,
    y la etapa 5 lo baja sola con `--bajar-idioma`;
  - en la prueba, una factura escaneada inventada salió completa en 0,7 segundos.
  - Faltan Tesseract y OCRmyPDF, y también Ghostscript, Poppler, qpdf, 7-Zip,
    LibreOffice, python-docx, pandas y OpenCV. Hay Python 3.12 con PyMuPDF,
    pdfplumber, PyPDF2, openpyxl y Pillow, más Node 20, WinRAR, Excel y Word.
  - 7-Zip no hace falta: Python abrió los 4.456 ZIP.
- **Casi todos los PDF son escaneados.** La etapa 2 los contó: 2.820 de los 2.890
  distintos. Ningún nombre de adentro empieza con un código de soporte (FEV, HEV,
  EPI…): el tipo de cada soporte sale del OCR.
- **Casi todo es copia.** La etapa 2 lo confirmó con las huellas: 0,84 GB distintos de
  199,98 GB.
- **No hay XML de factura ni RIPS** en los orígenes 1 y 2. Para «¿existe XML?» la
  respuesta, por ahora, es «no está en estas carpetas».
- **Lo que se adjunta en un chat de Claude sale del PC.** Las 8 carpetas del Temp del
  18-11, de las 14:56, parecen copias que hizo la app de Claude al adjuntar archivos
  en un chat (sin comprobar). Mejor no adjuntar soportes.
