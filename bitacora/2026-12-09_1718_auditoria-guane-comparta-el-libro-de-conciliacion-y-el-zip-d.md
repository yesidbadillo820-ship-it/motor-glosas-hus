### auditoria guane comparta: el libro de conciliacion y el zip de facturacion (09-12)

**09-12-2026.** Yesid subió `CONCILIACION_GUANE.xlsx`. También tiene
`D:\USUARIO CARTERA\Downloads\CONSOLIDADO FACTURACION.zip`, de 117 MB, que no subió.
Pidió: «ravisalo y ayudame a mirar que podemos sacar y como podemos trabajarlo».

**Lo que trae el libro** (lo leyó Claude; las cifras son de sus hojas, no de los
documentos):

- **ACREENCIA:** 4.395 facturas, las mismas de la RCG2964, con una columna COINCIDENCIA
  contra las otras dos hojas.
- **RECURSO REPOSICION** (64 facturas) y **EXPEDIENTE EJECUTIVO** (54): las facturas de
  cápita con sus anticipos (contratos 16827601191CS01, 16827601201CS01 y
  16827601211CS01). Traen el anticipo, lo facturado, la glosa inicial, lo pendiente por
  legalizar y lo legalizado.
- **ESCANER:** 4.248 renglones con la factura, el paciente, el valor, las fechas de emisión
  y de radicación, si tiene anexos y la observación. Parece el índice de lo escaneado,
  quizá del ZIP: 4.248 PDF de unos 28 KB darían esos 117 MB. Está sin comprobar.

**Lo que no cuadra:**

- **Recurso contra expediente:** 36 diferencias en las mismas 54 facturas.
  - 11 fechas de servicio corridas un mes y 3 que faltan en el recurso.
  - 12 contratos escritos con «ICS01» en vez de «CS01».
  - 4 valores con un dígito cambiado, por ejemplo $38.608.015 contra $36.608.015, y 2 con
    los dígitos en otro orden, como $23.865.941 contra $23.685.941.
  - 4 valores distintos.
- **36 facturas del expediente ejecutivo no están en la lista de la acreencia.** Son
  $1.283.921.657 facturados y $186.108.608 de anticipo pendiente por legalizar. Hay que
  confirmar si se reclamaron en otra acreencia.
- **10 facturas están solo en el recurso**, por $348.502.974 facturados.
- **La COINCIDENCIA de la hoja falla en 4 facturas** (CGU181905, CGU181906, CGU183132 y
  CGU183133). Están en el recurso con «CGU» delante, y la fórmula no las encontró.
- **ESCANER**, con 121 cosas para corregir:
  - 88 números repetidos, 16 de ellos con valores distintos;
  - un número que no se lee («1}2149»);
  - 18 fechas de radicación mal escritas («10-03-202»);
  - 2 fechas de emisión fuera de 2019 a 2021;
  - 4 valores con formato de fecha;
  - la 169742 por $386.608.015, cuando el recurso y el expediente dicen $38.608.015.
  - Además, 624 dicen «NO REPORTA» en la fecha de radicación.
- **ESCANER contra ACREENCIA:** 270 facturas de la acreencia no tienen renglón en el
  escáner, y 34 del escáner no están en la acreencia.
- **Solo 183 están marcadas con anexos** (182 «SI» y una «S»). Son las primeras que hay
  que abrir en el ZIP para la causal 8.1.

Se le entregó `REVISION_CONCILIACION_GUANE_09122026.xlsx`, sin nombres de pacientes y
con la fila de origen de cada dato. Va a
`D:\AUDITORIA_GUANE_COMPARTA_2026\09_HALLAZGOS_E_INCONSISTENCIAS`. No está en el
repositorio, porque trae los datos del caso.

**El reconocimiento del ZIP** lo corrió Yesid a las 17:25 y tardó 1:19. Fuente:
`RESUMEN_PARA_EL_CHAT_20261209_172502.txt`.

- **El origen 4 es un ZIP de 0,17 GB.** Los archivos de adentro de los ZIP pasaron de
  26.401 a 30.596, así que el ZIP nuevo trae unos 4.194 PDF y un Excel.
- **Casi todos llevan el número de la factura por nombre.** Hay 2.456 con la forma
  «999999.pdf» y 1.732 con la forma «AAA999999.pdf», que es la «CGU»: 4.188 en total. La
  hoja ESCANER tiene 2.521 facturas con número solo y 1.726 con «CGU»: casi seguro es su
  índice (lo dedujo Claude por las cifras; falta verlo factura por factura).
- **El origen 2 ahora cuenta 3.051 archivos (0,73 GB), y el 19-11 tenía 23.** Son las
  copias que se descomprimieron dentro de la descarga original el 20-11. Ya se sabía que
  el próximo reconocimiento las iba a contar.
- La muestra de los PDF de adentro de los ZIP salió toda escaneada, sin texto. Casi toda
  es del origen 1.

**La etapa 2 y las glosadas** las corrió Yesid el 09-12 a las 17:42 (12:31) y el 10-12 a
las 08:13.

- Los 4.190 PDF del ZIP son todos distintos y nuevos, unas 6.800 páginas, todas
  escaneadas.
- **Se metieron al ZIP en mayo y junio de 2026:** son el archivo actual de la Clínica, no
  lo que se envió en 2021 (GC-07).
- Los grupos de las glosadas no cambiaron: A 397, B 98, C 639 y D 607.
- **De las 609 sin PDF en la descarga de la acreencia, 544 ya tienen algo con su número**
  (el 20-11 eran 10). Solo en listas quedan 63.

**10-12: la versión 2026-12-10 de las herramientas** (lo propuso Claude, con G-68):

- **`relacionar.py`:** reconoce el PDF con solo el número de la factura, fuera de la
  descarga de la acreencia.
- **`leer_soportes.py --demas`:** lee primero los PDF de la Clínica de la 8.1.
- **`glosadas_soportes.py`:** dice por factura qué trae su PDF de la Clínica y suma la
  plata por tipo. El grupo no cambia.

**10-12: la lectura del ZIP y las glosadas con la versión 2026-12-10** (PR #1490).

- **La lectura** (`--demas`, 09:16) pasó por el OCR los 4.190 PDF: 6.800 páginas en
  46:52, a 0,41 segundos por página.
- **Las glosadas** (09:18): los grupos no cambian. Las que tienen algo con su número
  subieron a 555, porque ahora el número también sale en el texto del OCR.
- **El archivo de la Clínica tiene un PDF de 1.650 de las 1.741 glosadas.** Lo que traen
  (las cifras suman al peso: 1.741 y $325.304.839; por buscar, 1.344 y $298.296.348):

  | Lo que trae | Glosadas | En juego | Por buscar | En juego |
  |---|---:|---:|---:|---:|
  | con soportes de la atención | 176 | $23.426.308 | 127 | $20.509.607 |
  | solo papeles administrativos | 56 | $4.065.175 | 53 | $3.887.675 |
  | solo la factura | 1.377 | $238.480.990 | 1.038 | $216.834.790 |
  | nada que se reconozca | 41 | $531.725 | 41 | $531.725 |
  | sin PDF en el archivo | 91 | $58.800.641 | 85 | $56.532.551 |

- **Lo que se puede sacar:**
  - 127 de las que hay que buscar tienen soportes de la atención en el archivo de la
    Clínica, por $20.509.607 en juego. La clase sale de palabras: se revisa a mano;
  - en 1.038, por $216.834.790, ese archivo solo trae la factura: los soportes hay que
    buscarlos en otra parte;
  - 85, por $56.532.551, no tienen nada en el archivo.
  - Que estén en el archivo no prueba que se enviaran con la acreencia (GC-07). Cómo se
    usan lo decide la apoderada (GC-06).

#### PENDIENTE

- **Lo que sigue con el ZIP, sin cambiar código:** PROCESAR (las huellas y las páginas de
  lo nuevo) y GLOSADAS_SOPORTES. Esta última ya busca por el nombre, en todos los
  orígenes, las glosadas del grupo D, las que no tienen PDF en la descarga de la
  acreencia. Para las de los grupos B y C, y para pasar por el OCR los PDF de la Clínica,
  hay que enseñarle a `relacionar.py` los nombres del ZIP. Hay que hacerlo sin mezclar
  «está en el archivo de la Clínica» con «se envió con la acreencia» (GC-07).
- **Leer el ZIP como origen 4** (lo que ya decía «LO QUE SIGUE» del 20-11):
  - se copia, sin moverlo, a `D:\download_2026-12-09_CONSOLIDADO_FACTURACION`;
  - se corre el reconocimiento con los cuatro orígenes, que no repite lo ya
    inventariado;
  - Yesid sube el `RESUMEN_PARA_EL_CHAT` nuevo, que solo trae cifras.
  - Si trae PDF, siguen PROCESAR, BUSCAR_PENDIENTES, LEER_SOPORTES con `--todas` y
    GLOSADAS_SOPORTES, para rehacer las 1.344 por buscar.
- **Para el apoderado** (no lo decide Claude, GC-06):
  - si las 36 facturas del expediente fuera de la lista de la acreencia se reclamaron en
    otra parte;
  - cuál cifra vale donde el recurso y el expediente no dicen lo mismo.
- Lo de antes: el CD (P-230), la búsqueda por paciente, el Anexo Técnico 5 y la revisión a
  mano.

#### LO QUE SIGUE

- Revisar a mano, en la hoja `Archivo_de_la_Clinica` del Excel de las glosadas del 10-12
  a las 09:18, las 127 por buscar con soportes en el archivo de la Clínica. Están
  primero y de más plata a menos.
- Para las 1.038 con solo la factura y las 85 sin nada: la búsqueda por paciente en el
  sistema de la Clínica, o el CD (P-230).
- Lo propuso Claude: una clase de página para el sello de radicación de Comparta en la
  factura escaneada. Mostraría la radicación factura por factura, sin repetir el OCR.

#### CHANGELOG

- `tools/auditoria_documental/relacionar.py` (versión 2026-12-10):
  `factura_con_solo_el_numero` y `pdfs_con_solo_el_numero`.
- `tools/auditoria_documental/leer_soportes.py` (2026-12-10): `documentos_de`. Con
  `--demas`, los PDF de la Clínica de la 8.1 van primero, y la corrida los cuenta.
- `tools/auditoria_documental/glosadas_soportes.py` (2026-12-10):
  - cuatro columnas nuevas;
  - la hoja `Archivo_de_la_Clinica`;
  - en el resumen, la sección «EL ARCHIVO DE LA CLÍNICA».
- Pruebas en `tests/test_tools/test_glosadas_soportes_auditoria.py` (6 nuevas) y
  `tests/test_tools/test_relacionar_auditoria.py` (14). Cubren la forma del nombre, que
  el grupo no cambia, la plata por tipo, lo que falta por leer y el orden de la lectura.
  De 8 daños hechos a propósito, las pruebas notaron 7. El octavo era una comprobación de
  más, que se quitó.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la sección del libro de conciliación y del ZIP.
- El Excel se armó con un guion de una sola vez, fuera del repositorio.
