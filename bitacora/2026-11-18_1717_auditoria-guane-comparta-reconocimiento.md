### Auditoría de la demanda de Clínica Guane contra Comparta: la herramienta de reconocimiento (18-11)

**Qué pidió Yesid.** Un frente nuevo, con un encargo escrito y largo: una auditoría
documental, financiera, médica y jurídica de unos 250 GB de documentos de la demanda
de Clínica Guane contra Comparta EPS, para preparar una conciliación con evidencia.
- Originales: `D:\download_2026-11-18_08-34-58` y `D:\download_2026-11-18_08-33-05`.
- Resultados: `D:\AUDITORIA_GUANE_COMPARTA_2026`.
- Pidió empezar **solo con el reconocimiento** y esperar su aprobación antes del
  procesamiento masivo.

Sus reglas quedaron en `docs/DECISIONES_DEL_AUDITOR.md`, sección 5.12, de GC-01 a
GC-06: las carpetas, que los originales no se tocan, la privacidad, el orden de las
etapas, los entregables y cómo se audita.

**Lo que se comprobó.** Este chat corre en la nube: no ve D: (G-07). Se consultó si el
PC servía alguna carpeta por Control Remoto, y no había ninguna. No se hizo como si
se pudiera: el reconocimiento lo hace una herramienta que se corre en el PC.

**Lo que se hizo:**
- `tools\RECONOCIMIENTO_AUDITORIA.cmd`, que corre
  `tools/auditoria_documental/reconocimiento.py` con el Python del motor, en sesión
  normal, sin administrador. Hace esto:
  - comprueba los dos orígenes;
  - crea el destino con sus 15 carpetas;
  - mide el espacio y revisa lo que hay instalado (Windows, Python, Node, Tesseract,
    OCRmyPDF, Ghostscript, Poppler, 7-Zip, LibreOffice, Excel, Word, librerías de
    Python), sin instalar nada;
  - hace el inventario inicial en SQLite y en Excel, con el tipo de cada archivo según
    su contenido;
  - lista los ZIP por dentro sin descomprimirlos;
  - toma una muestra de 300 PDF (con texto o escaneados) y mide la velocidad de
    lectura.
- Solo lee los originales. Si el destino queda dentro de un origen, se detiene sin
  escribir nada.
- A la pantalla y al resumen para el chat solo salen cifras, sin nombres de archivo.
- Se puede cortar y seguir donde quedó, y no pisa informes anteriores.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la guía del proyecto. Explica qué sale del PC y
  qué no, las etapas y las limitaciones.
- Probado con carpetas inventadas (40 pruebas): los originales quedan idénticos byte
  por byte; el resumen no trae el nombre del «paciente» de prueba; y cortar y seguir
  no repite nada.

**Lo que falta saber.** Las carpetas de los originales se llaman
`download_2026-11-18_08-3x`, igual que las carpetas `…_download_2026-11-18_14-56…` de
Temp que se borraron ese día (los soportes de Clínica Guane, en la otra nota de
bitácora del 18-11). El reconocimiento se corre con `--buscar "*804006936_SOPORTES*"`:
si esos zips están en los originales, no se perdió nada.

#### PENDIENTE

- **Yesid:** fusionar el PR y correr el reconocimiento en el PC (el comando está en la
  guía). Después, pegar en el chat el `RESUMEN_PARA_EL_CHAT`.
- Con ese resumen se presentan:
  - qué hay, cuánto ocupa y qué formatos predominan;
  - las herramientas que hay y las que faltan;
  - las limitaciones;
  - la estrategia de procesamiento.

  La etapa 2 espera su aprobación (GC-04).
- Qué tiene Claude Desktop en ese PC (extensiones, acceso a carpetas) no se puede ver
  desde la nube. Si quiere que una sesión local corra las etapas, se revisa allá.

#### LO QUE SIGUE

El resumen del reconocimiento. Con él se presenta la estrategia, y se espera la
aprobación antes de procesar.

#### CHANGELOG

- `tools/auditoria_documental/reconocimiento.py` (nuevo) y
  `tools/RECONOCIMIENTO_AUDITORIA.cmd` (nuevo, con finales de línea de Windows).
- `tests/test_tools/test_reconocimiento_auditoria.py`: 40 pruebas.
- `docs/AUDITORIA_GUANE_COMPARTA.md` (nuevo).
- `docs/DECISIONES_DEL_AUDITOR.md`: sección 5.12, de GC-01 a GC-06.
