### Pre-auditoría: el Excel trae las devoluciones que tuvo cada factura (30-11)

**Qué pidió Yesid:** mandó la captura del historial de la HUS0000591400 en la
página y el `CONSOLIDADO_PRE_AUDITORIA_30-11-2026.xlsx`: «necesito que en excel
tambien me salga los motivos de devolcion que tuvo su concepto».

**El problema:**
- La HUS0000591400 se devolvió el 23-11 por «1- NO SE EVIDENCIA HEV / 2- LA
  TIPIFICACION FEV NO ES VALIDA PARA DOCUMENTOS PDF, SOLO XML» y se subsanó el
  25-11.
- Al subsanar, su observación quedó en «SOPORTES OK», y el Excel solo traía la
  observación de ese momento. El motivo de la devolución quedaba únicamente en
  el historial de la página.
- En el export del 30-11, 1.684 facturas se habían devuelto alguna vez y 1.362
  ya no estaban devueltas. En 1.133 de ellas el Excel solo decía «SOPORTES OK»
  o nada.

**Qué se hizo en el motor** (`app/services/preauditoria_excel.py`):
- **Dos columnas nuevas al final de FACTURAS** (AB y AC). Las de siempre no se
  movieron, por la regla del 22-09:
  - *Motivos de las devoluciones que tuvo*: cada devolución con la ronda, la
    fecha, quién la devolvió y el oficio de devolución, y debajo el motivo.
  - *Concepto (causa) de esas devoluciones*: «R1: …», «R2: …», con la misma
    causa que el motor deduce para la hoja POR QUÉ SE DEVUELVEN.
- **Una hoja nueva, HISTORIAL DE DEVOLUCIONES,** después de DEVUELTAS AL
  DETALLE. Tiene una fila por devolución, con la factura, la entidad, el valor,
  la ronda, la fecha, quién la devolvió, el oficio, el envío, el oficio de
  devolución, el motivo, el concepto y cómo está hoy. Sirve para filtrar por
  concepto, entidad o gestor aunque la factura ya se haya radicado.
- **Una devolución deshecha con «Dejar pendiente» no sale.** El contador de la
  factura ya la descuenta. En la captura, la radicación del 23-11 se revirtió
  antes de devolverla: cuenta una sola devolución, la de las 11:58 a. m.
- **Si el motivo está vacío,** se usa la observación de ese momento. Si
  tampoco hay, dice «(sin motivo escrito)».
- **No hace consultas de más:** usa el mismo recorrido del historial que ya
  hacía. Hay una prueba que lo comprueba con 2 y con 12 facturas.
- CÓMO LEER y `docs/PREAUDITORIA_DOCUMENTACION_TECNICA.md` lo explican.
- Quedó en el registro de decisiones como PA-04. Lo que propuso Claude queda
  marcado: el «concepto» es la causa deducida, y van en dos columnas al final
  más la hoja aparte.

**Las 1.491 radicadas que faltaban en el Excel del 30-11: no se perdió nada.**
- El export del 30-11 (07:55, de ELIAS CARVAJAL) traía 1.785 facturas, y el del
  27-11 traía 3.269. Faltaban justo las que estaban en estado RADICADA.
- Yesid corrió en el PC un comando de solo lectura sobre la base. La base tiene
  3.287 facturas: 1.508 RADICADA, con su historial (1.749 eventos RADICADA).
  Las de ejemplo (HUS0000478668, HUS0000560378, HUS0000593145) están ahí.
- El motor sí las exportó. El subtítulo del RESUMEN de ese archivo dice
  «3287 factura(s) en el consolidado · generado el 30/11/2026 07:55».
- Después, a mano en Excel, se borraron 1.502 filas de FACTURAS: se filtró
  RADICADA y se borraron las filas visibles.
  - Las fórmulas se encogieron solas hasta la fila 1.789.
  - Las 1.785 filas que quedaron siguieron ocultas por el filtro.
- Por eso las cifras de ese archivo no son las del consolidado: el RESUMEN solo
  cuenta lo que quedó. Para las cifras completas se exporta de nuevo.

#### PENDIENTE

- El caso real: cuando se fusione y el PC se actualice, exportar el Excel y
  mirar la HUS0000591400 en FACTURAS (columnas AB y AC) y en HISTORIAL DE
  DEVOLUCIONES.
- Siguen abiertos el P-270 (el Excel ordenado como lo saca el motor) y el P-271
  (la gestora con doble S en la base). Si se aprueba el P-270, el Excel ordenado
  debe llevar también las dos columnas nuevas y la hoja HISTORIAL DE
  DEVOLUCIONES.

#### LO QUE SIGUE

- Fusionar el PR cuando Yesid lo apruebe y mirar el caso real.

#### CHANGELOG

- `app/services/preauditoria_excel.py`:
  - `_reunir` arma `historial_dev` por factura en el mismo recorrido de
    eventos: DEVUELTA y NUEVAMENTE_DEVUELTA; una REVERTIDA retira la devolución
    si fue la última decisión;
  - nuevas `devoluciones_en_texto` (con tope de 32.000 letras por celda) y
    `conceptos_en_texto`;
  - FACTURAS pasa de 27 a 29 columnas, con el filtro hasta AC;
  - hoja nueva HISTORIAL DE DEVOLUCIONES (índice 4).
- `tests/test_services/test_el_excel_trae_las_devoluciones_que_tuvo.py`: 11
  pruebas, con el caso de la captura, varias devoluciones, la devolución
  deshecha, sin motivo, el oficio de devolución, el texto gigante, la base
  vacía y las consultas.
- `tests/test_api/test_preauditoria.py`: el filtro de FACTURAS llega hasta AC.
