### auditoria guane comparta: carpetas de evidencia por factura (17-12)

Frente: auditoría Clínica Guane – Comparta (sección 5.12 de las decisiones). Sigue a
`2026-12-17_0836_auditoria-guane-comparta-la-radicacion-de-comparta-segun-sus.md`.

**Lo que pidió Yesid (17-12-2026):** «lo que sigue es todo lo que evidenciamos lo saquemos en
carpetas, ejemplo si estan soportes de la factura xxxx enfonces se hace una carpeta con estas
para poder refutar lo que llego en la acreencias». Dio las rutas del recurso (origen 1), la
acreencia (origen 2) y el NAS (origen 5).

**Lo que se hizo:** la herramienta `tools/CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd`
(`carpetas_de_evidencia.py`, versión 2026-12-17). Es el `INFORME_POR_FACTURA` de GC-05.
- De cada glosada (con `--todas`, de cada reclamada) reúne lo que lleva su número en esos
  orígenes: sus PDF, otros archivos con su número, las páginas de otros PDF que la nombran y,
  del NAS, los renglones de las hojas de cálculo y los correos.
- Le arma una carpeta en `10_INFORMES_POR_FACTURA\EVIDENCIA_POR_FACTURA_<fecha>\<grupo>\<factura>`
  con la copia de cada archivo, una vez aunque esté repetido, y `00_FICHA_<factura>.txt`.
- La ficha dice de dónde sale cada archivo, con su huella y sus copias idénticas. Dice también
  qué trae cada PDF (factura, detalle de cargos, registros clínicos, autorización…), lo
  reclamado, lo que está en juego y lo que dijo Comparta.
- El grupo de la carpeta sale de los PDF de la carpeta. Por eso una glosada a la que el NAS le
  trae soportes queda en `A_Con_soportes`, y la ficha dice también el grupo sin el NAS.
- Una factura sin nada en esos orígenes no tiene carpeta: el índice la cuenta (GC-06).
- **Los originales no se tocan (GC-02).** Se copian, lo de adentro de un ZIP se saca sin tocar
  el ZIP, y cada copia se lee otra vez del disco para comprobar su huella. Cada corrida va en
  su propia carpeta, y nada se sobrescribe.
- Entrega el índice `INDICE_DE_EVIDENCIA_POR_FACTURA_<fecha>.xlsx` y el resumen para el chat,
  solo con cifras.

**Cómo se probó:**
- 15 pruebas, con carpetas inventadas: el mismo PDF en la acreencia, el recurso (en un ZIP de
  adentro) y el NAS; un PDF solo en el NAS; un acta que nombra la factura en su segunda página;
  una imagen y un PDF vacío.
- 18 daños a propósito. Primero las pruebas notaron 16: faltaba comprobar la copia leída otra
  vez del disco. Se sumó, y con eso notaron los 18.
- **No probado:** con los orígenes de verdad.

**Lo que se cambió antes de sacar el PR (17-12, en la tarde).** Mientras corría la batería de
esa versión (salió VERDE: 40.945 pruebas), Yesid mandó el cruce de radicación con el NAS de
verdad. Ahí se vio que, de 77.481 renglones de radicación con el número de una reclamada,
62.030 son de otra IPS con el mismo número. La primera versión los habría puesto en la ficha
como evidencia, y les habría dado carpeta a facturas que no tienen más que eso. Por eso:
- **La radicación de Comparta va en la ficha.** Va solo con los renglones con el NIT de la
  Clínica: la fecha de radicación y la de recepción, el consecutivo, el archivo y la hoja de
  Comparta, y la huella SHA-256 del archivo.
- **Los renglones de otra IPS no van ni dan carpeta:** solo se cuentan. Los sin NIT van
  aparte, para revisarlos.
- **Las demás hojas:** sus renglones van como antes, con un aviso de que ahí no se mira el NIT.
- `--conciliacion`: la fecha de la hoja ESCANER de la Clínica en cada ficha y en el índice.
- **El índice y el resumen traen la radicación.** El resumen suma la columna «radicadas» por
  grupo y una tabla de la radicación de las glosadas.
- **Si al bloque 3 le faltan hojas, el resumen y cada ficha lo dicen con un «OJO».** También
  lo dicen si el bloque 3 no se ha corrido.
- **`--piloto`:** arma una sola carpeta, la de la glosada con más plata en juego que tenga
  archivos y radicación de la Clínica. En la misma corrida dice cuánto se copiaría con
  todas. El piloto de la guía era `--solo 139632`, pero ese es un número de las pruebas, que
  puede no estar entre las glosadas de verdad.
- 20 pruebas. Con la radicación y el piloto se hicieron 24 daños a propósito, y las pruebas
  los notaron todos después de sumar dos casos que faltaban:
  - una factura que no tiene más que su radicación con el NIT de la Clínica (la CGU-183132
    de las pruebas);
  - la cuenta del piloto cuando hay facturas sin carpeta.

  Los 18 daños de la primera versión se notan también.

**El PR #1552 se fusionó (17-12, 13:00), y Yesid corrió el piloto (14:07).**
- Antes terminó el bloque 3: leyó 2.033 de las 2.035 hojas del NAS, y faltan 2 (0,17 GB).
  También corrió el cruce otra vez, a las 13:45; eso lo trabajó el chat de los GI (nota
  `2026-12-17_1400_…` en la rama `claude/invoice-audit-bot-qa2koy`).
- Volver a leer las hojas de radicación tardó 19 minutos: 625 hojas en 415 archivos.
- La carpeta del piloto es de una glosada con $35.513.641 en juego, radicada por Comparta y
  sin fecha en el ESCANER. Queda en `C_Solo_la_factura`, se le dejaron por fuera 30 renglones
  de otra IPS y lleva 5 archivos del NAS: su PDF y 4 PDF con páginas sueltas.
- **Con todas:** 1.741 carpetas, 1.278 archivos y 0,30 GB. Todas tienen carpeta porque todas
  salen en alguna hoja del NAS, como el listado de la acreencia.
- **La revisión del chat de los GI** (`REVISION_RADICACION_20261217_140255.txt`), que Yesid
  subió a este chat:
  - De las 679 glosadas sin radicación de la Clínica, solo 16 tienen fecha en el ESCANER. Hay
    594 sin fecha y 69 que no están en él.
  - En el grupo A son 392 de 395 sin fecha en el ESCANER o fuera de él; en el B, 96 de 98.
  - De las 92 con dos fechas de radicación, la primera cae siempre el día 1 del mes: el
    01/01/2020, el 01/12/2019 o el 01/11/2019. Sale de 3 hojas con la columna «FECHA
    RADICA». En 90 de ellas el ESCANER trae la otra fecha. Lo más probable es que esa primera
    sea una fecha de corte (lo propuso Claude, sin comprobar).
  - En las fichas salen las dos fechas, y el ESCANER se compara con la más cercana.

**Las carpetas de todas las glosadas, hechas (17-12, 15:51; versión 2026-12-17.2).** Yesid
corrió el comando sin `--piloto`, después del cruce de las 15:23:
- `D:\AUDITORIA_GUANE_COMPARTA_2026\10_INFORMES_POR_FACTURA\EVIDENCIA_POR_FACTURA_20261217_155118`,
  con el índice `INDICE_DE_EVIDENCIA_POR_FACTURA_20261217_155118.xlsx` al lado y el resumen
  `RESUMEN_PARA_EL_CHAT_EVIDENCIA_20261217_155118.txt` en `00_CONTROL_Y_BITACORA`;
- se copiaron 1.163 PDF enteros y 115 PDF con páginas sueltas, 0,33 GB: 1.173 de la
  acreencia, 79 del NAS y 26 del recurso. Hay 4 archivos vacíos, que no se copian;
- se dejaron por fuera 55.187 renglones de otra IPS con el mismo número;
- frente al ESCANER: 605 sin fecha en el escáner, 114 que no están y 16 sin esa fecha de
  Comparta. El resto de la tabla está en el resumen, que Yesid pegó cortado.

**El NAS, ya casi completo (17-12, 15:52).** `QUE_TRAE_EL_ORIGEN` con `--procesos 1 --minutos 0`
dio el resumen con 2.033 de las 2.035 hojas leídas. Para las 1.344 por buscar dice lo mismo
que el 16-12: ningún soporte de la atención. Una de las 2 que faltan no se deja leer y hay que
volver a bajarla del NAS (0,17 GB; hoja `Descargas_sin_confirmar` del Excel
`QUE_TRAE_EL_ORIGEN_5_20261217_155245.xlsx`).

#### PENDIENTE

- **Yesid:** primero, terminar el bloque 3 y volver a correr el cruce. Los comandos están en
  la nota de la radicación.
- **Yesid:** armar todas, con el mismo comando del piloto sin `--piloto`. Tarda unos
  20 minutos en volver a leer las hojas de radicación, más lo que tome copiar los 0,30 GB.
  (El piloto ya se corrió el 17-12 a las 14:07; los dos comandos quedan abajo.)

  ```
  cd C:\motor-glosas\repo
  .\tools\autodeploy_motor_local.cmd YA
  .\tools\CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --origen 1 --origen 2 --origen 5 --conciliacion "D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx" --piloto
  .\tools\CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd --destino "D:\AUDITORIA_GUANE_COMPARTA_2026" --origen 1 --origen 2 --origen 5 --conciliacion "D:\USUARIO CARTERA\Downloads\CONCILIACION GUANE.xlsx"
  ```
- Mandar el `RESUMEN_PARA_EL_CHAT_EVIDENCIA_…` del piloto y el de la corrida completa.

#### LO QUE SIGUE

- Con el resumen: cuántas glosadas tienen carpeta en cada grupo, y si el NAS subió alguna a
  `A_Con_soportes`.
- La revisión a mano de las carpetas de `A_Con_soportes`, para ver que el soporte sea el que
  pide el Anexo Técnico 5 para ese servicio. Lo decide Yesid, con el apoderado.

#### CHANGELOG

- `tools/auditoria_documental/carpetas_de_evidencia.py` (nuevo, versión 2026-12-17).
- `tools/CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd` (nuevo; CRLF, solo ASCII).
- `tests/test_tools/test_carpetas_de_evidencia_auditoria.py` (nuevo, 15 pruebas).
- `docs/AUDITORIA_GUANE_COMPARTA.md`: «Las carpetas de evidencia por factura» y la fila «6 a 11»
  del estado.
- (17-12, en la tarde) `carpetas_de_evidencia.py`: la radicación de Comparta en la ficha, el
  índice y el resumen (con `radicacion_comparta.renglones_de_radicacion`); `tiene_evidencia`
  (los renglones de otra IPS no dan carpeta); `--conciliacion`; `--piloto` con
  `escoger_piloto` y `proyectar`; el «OJO» de lo que le falta al bloque 3. Sigue en la
  versión 2026-12-17, porque la primera no se llegó a fusionar.
- (17-12, en la tarde) `tests/test_tools/test_carpetas_de_evidencia_auditoria.py`: 20 pruebas
  (5 nuevas); el NAS de prueba lleva las hojas de radicación de las pruebas del cruce.
- (17-12, en la tarde) `carpetas_de_evidencia.py` versión 2026-12-17.2: la fecha de corte de un
  informe va aparte en la ficha y en el índice, y no cuenta como radicación (ver la nota de la
  radicación). Una prueba más: 21.
