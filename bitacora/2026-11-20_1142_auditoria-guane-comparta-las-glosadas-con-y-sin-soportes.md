### Auditoría Guane / Comparta: las glosadas con y sin soportes (20-11)

**Lo que pidió Yesid.** Subió el cruce del 19-11 a la 1 de la tarde
(`RELACION_FACTURA_SOPORTE_20261119_130434.xlsx`) y escribió: «aca sale esto chorro de facturas
y supestamenta todas tienen soporte yo solo necesito las que me glosaron y de esas cuales
tienen y cuales no para buscarlas».

**Lo que no cuadraba:**
- **El archivo era de la versión 1 del cruce.** Claude lo miró en una carpeta aparte, solo
  las hojas y los títulos de las columnas, sin abrir nada de pacientes. No trae la columna de
  la glosa 8.1.
- **Ese cruce no dice qué trae el PDF.** Solo dice si hay un PDF con el número de la factura;
  «tiene PDF» no es «tiene soporte». Lo que trae cada PDF lo dice la etapa 5, en otro Excel.
- **Hoy hay cinco Excel distintos del caso** y ninguno contestaba la pregunta en un solo
  lugar.

**La herramienta nueva:** `tools\GLOSADAS_SOPORTES_AUDITORIA.cmd` (`glosadas_soportes.py`).
Solo lee la base, tarda un par de minutos y no hace OCR.
- **Solo toma las glosadas con la 8.1.** Pone cada una en un grupo:
  - A, con soportes de la atención;
  - B, solo papeles administrativos;
  - C, solo la factura;
  - D, sin PDF.
- **Por cada factura dice:** la plata, lo que dijo Comparta, qué trae el PDF y en qué página,
  dónde está el PDF, si está en la descarga de la acreencia, y qué hacer para buscarla.
- **A las que no tienen PDF en la acreencia** les suma lo que halló la búsqueda de las
  pendientes, con sus mismas reglas.
- **El Excel** `GLOSADAS_CON_Y_SIN_SOPORTES_<fecha>.xlsx` trae una hoja por grupo, con lo
  que más plata tiene en juego primero.
- **El resumen para el chat** trae la plata de cada grupo, también la de B y C, que el
  informe dejó «[en el Excel]».

**Cómo se probó:**
- 9 pruebas nuevas, con carpetas inventadas.
- Se dañó el código a propósito en 10 partes y las pruebas lo atraparon las 10 veces. En la
  primera tanda fueron 9: faltaba una prueba con pagos, porque en las facturas de prueba lo en
  juego era igual a lo reclamado.

#### PENDIENTE

- **Yesid**, en sesión normal, sin administrador:
  - fusionar el PR;
  - correr `autodeploy_motor_local.cmd YA` y `GLOSADAS_SOPORTES_AUDITORIA.cmd`;
  - subir el resumen.
- **Con el Excel**, buscar en el archivo de la Clínica las de los grupos B, C y D. Empezar
  por las de más plata, que van primero en cada hoja.
- Lo de la nota de las 11:12: las 10 pistas, la búsqueda por paciente y el CD (P-230).

#### LO QUE SIGUE

El resumen de la corrida en el PC. Con él, la plata de cada grupo pasa al informe.

#### CHANGELOG

- `tools/auditoria_documental/glosadas_soportes.py` (versión 2026-11-20), nuevo.
- `tools/GLOSADAS_SOPORTES_AUDITORIA.cmd`, nuevo: CRLF, ASCII, el Python del motor y `pause`.
- `tests/test_tools/test_glosadas_soportes_auditoria.py`, nuevo, con 9 pruebas.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la sección «Las glosadas con y sin soportes, para
  buscarlas (20-11)».
