# Auditoría de la demanda de Clínica Guane contra Comparta EPS

**Qué es.** Una auditoría documental, financiera, médica y jurídica de los documentos
de la demanda de Clínica Guane contra Comparta EPS, unos 250 GB. El objetivo es
reconstruir con evidencia, factura por factura, lo que se reclama y preparar la
conciliación. Lo pidió Yesid el 18-11-2026, y sus reglas están en
`docs/DECISIONES_DEL_AUDITOR.md`, sección 5.12, de GC-01 a GC-06. Cuando esta guía y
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
| 1. Reconocimiento | **Corrió en el PC el 19-11** con los orígenes 1 y 2 (versión 2026-11-18). Falta correr la versión 2026-11-19 con los tres orígenes: la muestra de la primera no miró los PDF de adentro de los ZIP. |
| 2 a 11 | Esperan la aprobación de Yesid (GC-04). La estrategia propuesta está abajo. |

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

## Qué sale del PC y qué no (GC-03)

- **El programa corre en el PC y no manda nada a ninguna parte.** No usa internet, ni
  OCR externo, ni IA.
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
5. **OCR solo donde haga falta.** Antes se mide con un piloto de 100 páginas. Hoy no
   hay OCR en el PC: instalarlo lo decide Yesid. Los temporales van a D:, nunca a C:.
   Los datos críticos de un OCR dudoso (números, valores, fechas) se marcan para
   revisarlos a mano.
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

## Limitaciones conocidas

- **Este chat es de la nube** (claude.ai/code): no ve D: (G-07). La herramienta la
  corre Yesid en el PC, o una sesión local de la app de escritorio de Claude, que sí
  ve el disco y pide permiso antes de cada comando.
- **El C: del PC tiene poco espacio**: 6,80 GB libres el 18-11 y 16,99 GB el 19-11.
  Nada del proyecto se escribe en C:. D: tenía 319,22 GB libres el 19-11.
- **No hay OCR en el PC** (19-11): faltan Tesseract y OCRmyPDF, y también Ghostscript,
  Poppler, qpdf, 7-Zip, LibreOffice, python-docx, pandas y OpenCV.
  - Hay Python 3.12 con PyMuPDF 1.28.2, pdfplumber, PyPDF2, openpyxl y Pillow, más
    Node 20, WinRAR, Excel y Word.
  - Sin OCR, lo escaneado no se puede leer en el PC. Instalarlo se propone antes de
    hacerlo, con su porqué (GC-04).
  - 7-Zip no hace falta: Python abrió los 4.454 ZIP.
- **No hay XML de factura ni RIPS** en los orígenes 1 y 2. Para «¿existe XML?» la
  respuesta, por ahora, es «no está en estas carpetas».
- **Lo que se adjunta en un chat de Claude sale del PC.** Las 8 carpetas del Temp del
  18-11, de las 14:56, parecen copias que hizo la app de Claude al adjuntar archivos
  en un chat (sin comprobar). Mejor no adjuntar soportes.
