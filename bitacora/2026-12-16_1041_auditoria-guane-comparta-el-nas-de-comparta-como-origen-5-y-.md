### auditoria guane comparta: el NAS de Comparta como origen 5 y la herramienta que dice lo que trae (16-12)

Frente: auditoría Clínica Guane – Comparta (sección 5.12 de las decisiones).

**El pedido (16-12).** Yesid: «necesito seguir con el trabajo de auditoria de comparta y
verificacion para levantar esas glosas aca tengo una carpeta y dentro de ella informacion que
nos ayude a verificar lo que sea un docuemnto lo que sea que nos ayude como prueba para lo que
teniamos en la resolucion de la demanda "E:\NAS_COMPARTA\ENLACE_01"». Es la carpeta que bajó del
NAS de Comparta con el script del 11-12 y el 14-12.

**Lo que trae, según el conteo que corrió Yesid a las 10:01:** 6.515 archivos y 99,36 GB:
4.183 .xlsx (61 GB), 1.451 PDF (3,2 GB), 376 TXT (7,1 GB), 301 .crdownload (29,8 GB), 57 Word,
52 PNG, 49 correos .eml, 20 .XLS viejos, 13 ZIP, 9 .xlsm y 4 JPG.
- **Los 301 `.crdownload` son descargas que quedaron a medias.** Hay que volver a bajarlos del
  NAS. *(Corregido en la tarde: no quedaron a medias, son Excel completos; ver la nota de las
  12:46.)*
- D: tenía 291 GB libres. La copia a `D:\download_2026-12-16_NAS_COMPARTA_ENLACE_01` arrancó a
  las 10:01:46. Yesid preguntó dos veces qué hacer, porque robocopy no muestra nada mientras
  copia: se le dio un contador para otra ventana.

**Lo que se le dio a Yesid (por el chat):**
- bloque 1: el conteo por tipo y la copia a D: con robocopy;
- bloque 2: el reconocimiento con el NAS como quinto `--origen`, la etapa 2, la lectura con
  `--demas` y la búsqueda de las pendientes.

**Lo que se hizo en el código (lo propuso Claude, con G-68):**
- **Una herramienta nueva, `tools\QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd`**
  (`que_trae_el_origen.py`). De UN origen dice:
  - qué trae y cuánto es copia de lo que ya estaba (por la huella);
  - de cada glosada, el grupo que tenía sin ese origen y lo que hay de ella ahí: su PDF y lo
    que trae, otro archivo con su número, una página que la nombra, o una celda de un Excel,
    un TXT, un CSV, un correo o un Word;
  - las clases de hoja de sus Excel y sus correos.
- **Una lectura rápida de Excel y textos, `leer_hojas.py`.** Con openpyxl, un Excel de 12 MB
  tardaba 30 segundos y los 4.183 del NAS habrían sido unas 36 horas; con esta, de 1 a 1,4
  segundos por Excel. Un TXT de 99 MB tarda 0,5 segundos. Lee varios a la vez, avisa cuánto le
  falta y, si se corta, sigue donde iba.
- **Lo del NAS no se mezcla con el archivo de la Clínica:**
  - `relacionar.es_del_nas` reconoce el origen por su carpeta;
  - `glosadas_soportes.py` lo deja fuera del «archivo de la Clínica»;
  - `leer_soportes.py` lo dice aparte, y sus PDF de la 8.1 van primero.
- Una columna de plata no cuenta como factura: un valor de $150.000 se escribe igual que la
  factura 150000.
- De una columna que no es de facturas (por ejemplo, de cédulas) quedan 50 coincidencias de
  muestra y las demás se cuentan. Así no se llena la memoria si el NAS trae bases de
  afiliados.

**Cómo se probó:**
- 36 pruebas nuevas, con archivos inventados, y las 442 de las demás herramientas de la
  auditoría, que siguen pasando.
- De 12 daños hechos a propósito, las pruebas notaron los 12. La primera tanda, de 10, notó 8.
  Faltaban
  un PDF con la forma de la acreencia en el NAS inventado y un Excel armado como lo guarda Excel:
  openpyxl no usa la lista de textos compartidos de Excel.
- Esa prueba nueva encontró un error, ya arreglado: el número de una lectura fonética contaba
  como factura.
- **No probado:** con el NAS de verdad.
- **La batería completa (`bash scripts/verificar.sh`) salió VERDE:** 40.490 pruebas y la
  cobertura de `glosa_service.py` en 88,63 % (el piso es 88,30 %).
  - La primera corrida salió ROJO por 16 pruebas de COOSALUD
    (`test_radicar_coosalud_portal.py`, `test_informe_otra_factura_coosalud.py`). El 15-12
    otra sesión fijó `pypdf==7.3.1` en `requirements-dev.txt`, y este contenedor no la tenía.
  - Con `pypdf` instalada pasaron las 208 de esos archivos, y la batería completa, VERDE. No
    era del cambio.

#### PENDIENTE

- **Yesid:**
  - que termine la copia y correr el bloque 2;
  - mandar los resúmenes `RESUMEN_PARA_EL_CHAT_…`;
  - ~~volver a bajar del NAS los 301 `.crdownload`~~. Corregido en la tarde: abren completos
    y son Excel. Solo se vuelven a bajar los que no se dejen leer
    (`bitacora/2026-12-16_1246_auditoria-guane-comparta-lo-que-dijo-el-bloque-2-y-las-desca.md`).
- **Cuando se fusione el PR:** correr `QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd` y mandar su
  `RESUMEN_PARA_EL_CHAT_ORIGEN_5_…`.
- **Lo que no se abre solo, para mirarlo a mano:** los 20 .XLS viejos, las 56 imágenes y los
  adjuntos de los correos.

#### LO QUE SIGUE

- Con el resumen del origen 5: ver qué clases de Excel trae el NAS y cuáles de las 1.344 por
  buscar tienen algo ahí.
- Lo de siempre de la auditoría:
  - revisar a mano las 127;
  - la fecha de los sellos;
  - el CD (P-230);
  - la lista factura → paciente.

#### CHANGELOG

- `tools/auditoria_documental/que_trae_el_origen.py` y `tools/QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd`
  (nuevos): lo que trae un origen, aparte de los demás.
- `tools/auditoria_documental/leer_hojas.py` (nuevo): lectura rápida de .xlsx, .xlsm, CSV,
  TXT, JSON, XML, .docx y .eml, con el árbol de cifras.
- `tools/auditoria_documental/relacionar.py`: `es_del_nas` y `origenes_del_nas`.
- `tools/auditoria_documental/glosadas_soportes.py` y `leer_soportes.py` (versión
  2026-12-16): el NAS no cuenta como archivo de la Clínica, y en la lectura sus PDF de la 8.1
  van primero.
- Pruebas: `tests/test_tools/test_leer_hojas_auditoria.py` y
  `tests/test_tools/test_que_trae_el_origen_auditoria.py`.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la sección «El NAS de Comparta como origen 5».
- `docs/DECISIONES_DEL_AUDITOR.md`: cómo entra el NAS a la base (lo propuso Claude), en la
  sección 5.12.
