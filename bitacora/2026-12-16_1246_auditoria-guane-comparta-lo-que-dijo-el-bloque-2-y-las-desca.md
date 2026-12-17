### auditoria guane comparta: lo que dijo el bloque 2 y las descargas sin confirmar del NAS (16-12)

Frente: auditoría Clínica Guane – Comparta (sección 5.12 de las decisiones). Sigue a
`bitacora/2026-12-16_1041_auditoria-guane-comparta-el-nas-de-comparta-como-origen-5-y-.md`.

**Lo que mandó Yesid.** Corrió el bloque 2 con el NAS como origen 5. Subió:
- el reconocimiento de las 11:12;
- los resúmenes de la etapa 2 (12:06), de la lectura con `--demas` (12:21) y de la búsqueda
  de las pendientes (12:22);
- la bitácora del procesamiento.

Además escribió la ruta `D:\AUDITORIA_GUANE_COMPARTA_2026\02_DOCUMENTOS_CLASIFICADOS.zip`, que
no llegó. Ningún programa de la auditoría escribe en esa carpeta: el reconocimiento solo la crea.

**Lo que dijo el bloque 2** (el detalle está en `docs/AUDITORIA_GUANE_COMPARTA.md`, en «Lo que
dijo el bloque 2 con el NAS de verdad»):
- **Etapa 2:** el NAS pasó en 51 minutos, sin errores de archivo.
  - De sus 1.587 PDF, solo 360 son nuevos; los demás son copia de PDF que ya estaban.
  - Excel: 4.218, de ellos 1.860 distintos. Correos: 49, de ellos 6 distintos.
  - Las 76 huellas del expediente (SAMAI) siguen coincidiendo.
- **Lectura:** 124 PDF escaneados nuevos, 1.136 páginas, en 13 minutos. Las glosadas siguen
  igual: 1.134 con PDF y 607 sin él. El NAS no trajo ningún PDF con la forma de la acreencia
  para esas 607.
- **Pendientes:** de las 609, ahora 559 tienen «algo con su número» ($221.134.027); el 20-11
  eran 7.
  - El salto lo trajo el archivo de la Clínica (origen 4, del 09-12): 542 de las 544 halladas
    por el nombre.
  - Del NAS son 29.
  - Lo de la Clínica prueba que la factura existe, no que se entregó con la acreencia
    (GC-07).

**Lo que no cuadraba: los 301 `.crdownload` no quedaron a medias.**
- En la mañana se dijo que había que volver a bajarlos. Pero el reconocimiento los abrió
  todos como ZIP («no se pudieron abrir: 0»), y por dentro traen las partes de un Excel.
- 281 tienen un nombre de la forma que Chrome le pone a lo que nadie confirmó («Sin confirmar
  123456.crdownload»). El número lo pone Chrome al azar, y el nombre real se perdió.
- La etapa 2 tomó cada parte por un documento. Casi seguro, de ahí salen los 157 «muy grandes
  para leerlos en memoria» (110 GB), que antes del NAS no estaban.
- Con la herramienta del bloque 3 como estaba, eso habría salido mal en el PC:
  - habría leído cada parte suelta, sin columnas, así que contaba también los números de las
    columnas de plata;
  - habría cargado en memoria hojas de varios GB, con 4 procesos a la vez, y podía colgar el
    PC.

**Lo que se hizo en el código (lo propuso Claude, con G-68):**
- `que_trae_el_origen.py`, versión 2026-12-16.2:
  - cada descarga sin confirmar que por dentro es un Excel o un Word vuelve a ser un solo
    documento, con la huella del archivo entero, y se lee como libro;
  - lo de adentro de un ZIP que pasa de 512 MB se lee por partes;
  - los temporales del Excel van a D: (`14_BASE_DE_DATOS\TEMPORALES_DEL_EXCEL`) y se borran al
    terminar, porque C: tenía 5,68 GB libres;
  - la hoja `Descargas_a_medias` pasa a llamarse `Descargas_sin_confirmar`, y dice de cada una
    qué es, si se leyó y qué hacer.
- `buscar_pendientes.py`, versión 2026-12-16: el número de «Sin confirmar 123456.crdownload» no
  se busca como factura. También lo usa `que_trae_el_origen.py`. El 16-12 salió «un ZIP con su
  número» en una pendiente, que puede ser eso.

**Cómo se probó:**
- 5 pruebas nuevas y un caso cambiado en `test_que_trae_el_origen_auditoria.py`, y una de 5
  casos en `test_buscar_pendientes_auditoria.py`.
- Usan:
  - un Excel completo llamado «Sin confirmar 139632.crdownload», con el número de una glosada;
  - uno al que le falta la hoja;
  - uno igual a otro Excel;
  - un CSV dentro de un ZIP, leído por partes;
  - los temporales en el disco del destino.
- Primero se hicieron 6 daños a propósito, y las pruebas notaron 5: faltaba la prueba del Excel
  repetido. Se agregó, y con ella notaron los 6.
- **No probado:** con el NAS de verdad.
- **La batería completa (`bash scripts/verificar.sh`) salió ROJO, pero no por este cambio.**
  - Pasaron 40.502 pruebas; la cobertura de `glosa_service.py` quedó en 88,62 % (piso
    88,30 %).
  - Fallaron 16 pruebas de la pantalla de Analizar glosa, en 7 archivos, y 5 archivos de pruebas
    quedaron sin formato. Vienen del PR #1533 («Analizar glosa: quitar manejadores en línea
    para la CSP»), fusionado hoy a las 11:58.
  - En una copia limpia de `motor-glosas` (c4babb52) falla igual: 16 pruebas en esos mismos 7
    archivos, y los mismos 5 archivos sin formato.
  - Varias fallas son de las pruebas, que no conocen `escHtml`. Pero la que abre la pantalla de
    verdad dice que el gestor ve todo el menú, no sus 6 tareas, y que mientras corre un lote
    falta «Detener». Eso puede ser un daño real en el PC. Se le avisó a Yesid.
- PR #1538, en borrador.

#### PENDIENTE

- **El bloque 3 se corrió primero con la versión vieja (16-12, tarde).** Yesid lo arrancó antes
  de que se fusionara el #1538, con la versión «2026-12-16» del #1534.
  - Esa versión no junta las partes de las descargas sin confirmar: tenía 5.480 hojas por leer
    en vez de 2.035.
  - Leía cada parte de adentro como un texto aparte y la cargaba entera en la memoria. Había
    partes de cientos de MB, y un XML de hoja no tiene saltos de renglón.
  - Lo más probable, por el código y sin medirlo en el PC: con cada número encontrado volvía a
    leer todo el bloque, de hasta 64 MB.
  - A las 2 h 49 min llevaba 4.265 y calculaba 64 horas. Se cortó.
- **El conteo con la versión nueva** (solo cifras, comando del chat del 16-12):
  - del origen 5 hay 2.035 hojas y textos distintos. Ya están leídos 1.568, y sirven, porque
    `leer_hojas.py` no cambió;
  - faltan 467, que pesan 31,0 GB: 419 Excel (26,9 GB; el más grande, de 914 MB), 36 TXT
    (2,9 GB; el más grande, de 1.135 MB) y 12 libros sin confirmar (1,2 GB);
  - en los Excel de 10 a 500 MB, cada proceso leyó de 12 a 13 MB por segundo. Con 4 procesos,
    lo que falta serían unos 15 a 40 minutos;
  - dos Excel chicos tardaron mucho: uno de 9,3 MB, 31 minutos, y otro de 6,9 MB con 1.059.700
    renglones, 12 minutos. No se sabe si fue por ellos o porque el PC estaba ahogado con la
    versión vieja. Si se repite con la nueva, se mira.
- **Yesid:** correr el bloque 3 otra vez, ya con la versión «2026-12-16.2», y mandar su
  `RESUMEN_PARA_EL_CHAT_ORIGEN_5_…`. Se puede cortar con Ctrl+C y vuelve donde iba.
- **Volver a bajar del NAS** solo las que la hoja `Descargas_sin_confirmar` diga. Los 301 ya no
  se vuelven a bajar todos.
- ~~La rama principal está en ROJO por el PR #1533~~: se arregló en el #1538, y las 3 pruebas
  que quedaron viejas, en el #1537 y el #1540. La batería quedó en VERDE el 16-12 (ver
  `bitacora/2026-12-16_1333_analizar-glosa-lo-que-dejo-roto-el-pr-1533-de-la-csp.md`).
- **Lo que se mira a mano**, sin cambios: los 20 .XLS viejos, las imágenes y los adjuntos de los
  correos.

#### LO QUE SIGUE

- Con el resumen del origen 5:
  - ver qué clases de Excel trae el NAS;
  - ver cuáles de las 1.344 por buscar tienen algo ahí, sobre todo las 29 que el NAS trae
    por el nombre.
- Separar, de las 559 con «algo con su número», lo que es solo el archivo de la Clínica (prueba
  que la factura existe) de lo que viene de Comparta (puede probar la entrega).

#### CHANGELOG

- `tools/auditoria_documental/que_trae_el_origen.py` (2026-12-16.2):
  - `libros_sin_confirmar`, `un_documento_por_libro`, `descargas_sin_confirmar`,
    `estado_de_las_descargas`, `_las_descargas_en_el_resumen`, `_leer_de_adentro` y
    `temporales_en`;
  - `inventario` trae `descargas` en vez de `a_medias`;
  - la hoja del Excel es `Descargas_sin_confirmar`.
- `tools/auditoria_documental/buscar_pendientes.py` (2026-12-16): `_NOMBRE_DE_CHROME` en
  `por_el_nombre`.
- `tools/QUE_TRAE_EL_ORIGEN_AUDITORIA.cmd`: el encabezado dice lo de las descargas sin
  confirmar (CRLF, solo ASCII).
- Pruebas: `tests/test_tools/test_que_trae_el_origen_auditoria.py` y
  `tests/test_tools/test_buscar_pendientes_auditoria.py`.
- Documentación: `docs/AUDITORIA_GUANE_COMPARTA.md` y `docs/DECISIONES_DEL_AUDITOR.md`
  (5.12, marcado «lo propuso Claude»).
