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
| Resultados | `D:\AUDITORIA_GUANE_COMPARTA_2026` | carpeta nueva, con 15 subcarpetas |
| Herramientas | `C:\motor-glosas\repo\tools\auditoria_documental\` | llegan con el autodespliegue |

## Estado

| Etapa | Estado |
|---|---|
| 1. Reconocimiento | **Herramienta lista y probada con carpetas inventadas.** Falta correrla en el PC. |
| 2 a 11 | Esperan la aprobación de Yesid (GC-04). |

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
6. toma una muestra de 300 PDF y cuenta cuántos traen texto digital y cuántos son
   escaneados y necesitarán OCR;
7. mide la velocidad de lectura del disco, para estimar cuánto tardará el SHA-256
   de todo.

**Lo que no hace** queda para la etapa 2: el SHA-256 de todo, las páginas de todos
los PDF, el OCR y la clasificación. Un archivo inventariado no está auditado.

**Cómo se corre.** En el PC del motor, PowerShell en sesión normal, sin
administrador. Tarda de 10 minutos a una hora, según cuántos archivos sean y el
disco. Avisa que sigue vivo cada 20 segundos. Si se corta con Ctrl+C, al volver a
correrlo sigue donde quedó.

```powershell
cd C:\motor-glosas\repo
.\tools\RECONOCIMIENTO_AUDITORIA.cmd --origen "D:\download_2026-11-18_08-34-58" --origen "D:\download_2026-11-18_08-33-05" --destino "D:\AUDITORIA_GUANE_COMPARTA_2026"
```

**Lo que deja en el destino:**

| Carpeta | Archivo |
|---|---|
| `14_BASE_DE_DATOS` | `auditoria.db`: la base SQLite, con todo el detalle |
| `01_INVENTARIO_DOCUMENTAL` | `INVENTARIO_INICIAL_<fecha>.xlsx`, con las hojas Resumen, Archivos, Dentro_de_ZIP y Errores |
| `00_CONTROL_Y_BITACORA` | `RESUMEN_PARA_EL_CHAT_<fecha>.txt`: solo cifras |
| `00_CONTROL_Y_BITACORA` | `RECONOCIMIENTO_COMPLETO_<fecha>.json`: el ambiente y las cifras, que se quedan en el PC |
| `00_CONTROL_Y_BITACORA` | `BITACORA_PROCESAMIENTO.md`: la bitácora del proyecto |
| `13_HERRAMIENTAS_Y_SCRIPTS` | una copia del programa, con su huella, para saber con qué versión se hizo |

Ningún informe pisa al anterior: si el nombre ya existe, le agrega un número.

## Qué sale del PC y qué no (GC-03)

- **El programa corre en el PC y no manda nada a ninguna parte.** No usa internet, ni
  OCR externo, ni IA.
- **Lo que se pega en el chat es solo `RESUMEN_PARA_EL_CHAT`:** cifras, tipos de
  archivo, extensiones y herramientas. No trae nombres de archivo ni rutas internas,
  que pueden llevar el nombre de un paciente. La excepción es `--buscar`, que lista
  los nombres del patrón que se le dé.
- **Lo que se pega en el chat sí sale del PC:** lo lee Claude, y la IA de Claude
  corre en servidores de Anthropic, no en el computador. Por eso, antes de las etapas
  con análisis clínico o jurídico, se acuerda qué se le muestra a la IA:
  - fragmentos con identificadores internos en vez de nombres y cédulas;
  - solo lo necesario para cada pregunta;
  - con la autorización de Yesid para cada tipo de documento.

## Etapas siguientes (cada una espera aprobación)

2. **Inventario completo.** El SHA-256 de cada archivo, que confirma los duplicados
   y deja la prueba de que los originales no cambiaron; las páginas de cada PDF; y lo
   que hay dentro de los ZIP.
3. **Texto y OCR.** Texto digital con PyMuPDF; OCR local, solo donde haga falta y
   solo con herramientas del PC. Los temporales van a D:, porque C: tiene poco
   espacio. Los datos críticos de un OCR dudoso (números, valores, fechas) se marcan
   para revisarlos a mano.
4. **La demanda.** Pretensiones, hechos, valor reclamado y la relación exacta de las
   facturas, con documento y página.
5. a 11. La base maestra de facturas; la auditoría de servicios y soportes, la
   económica y la de glosas; el cruce integral; el análisis probatorio; y la
   preparación para conciliar. Siguen el encargo de Yesid y los entregables de GC-05.

## Limitaciones conocidas

- **Este chat es de la nube** (claude.ai/code): no ve D: (G-07). La herramienta la
  corre Yesid en el PC, o una sesión local de la app de escritorio de Claude, que sí
  ve el disco y pide permiso antes de cada comando.
- **El C: del PC tiene poco espacio** (6,80 GB libres el 18-11). Nada del proyecto se
  escribe en C:.
- **El OCR depende de lo que haya instalado.** El reconocimiento dice si están
  Tesseract (con español) y OCRmyPDF. Si faltan, se propone instalarlos y por qué,
  antes de hacerlo (GC-04).
