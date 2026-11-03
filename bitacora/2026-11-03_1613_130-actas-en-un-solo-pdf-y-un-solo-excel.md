### Las 130 actas: un solo PDF y un solo Excel (03-11)

**Qué pidió Yesid (03-11-2026).** Tenía en `D:\USUARIO CARTERA\Downloads\130
actas.zip` (unos 50 MB) el paquete de actas de conciliación bajado del portal:
130 carpetas, cada una con su PDF y su Excel. Primero: «necesito unificar todos
estos en un solo pdf bien organizado». Después: «pero bueno la idea tambien es
unir los exceles que hay».

#### El PDF: un índice clickeable

El bot que ya existía (`UNIR_PDFS`) une **por carpeta**, y aquí hacía falta lo
contrario: un solo PDF con las 130. El camino son dos pasos —primero se dejan
todos los PDF en una misma carpeta, después se une esa carpeta sola con
`--sin-recursion`— y quedó escrito en el README para que no haya que volver a
deducirlo.

Lo que se le agregó al bot es la opción **`--indice`**: el consolidado queda con
un marcador por acta, con su radicado, de modo que el visor abre el panel de
marcadores y se salta a cualquiera sin recorrer cientos de páginas. Un PDF
ilegible no entra al consolidado, así que tampoco deja un marcador que apunte a
nada. Y la compresión ahora comprueba que el índice sobreviva, igual que ya
comprobaba las páginas: si se perdiera, se conserva el original tal cual.

Sin la opción nada cambia: los cargues de COOSALUD, ADRES y los soportes siguen
saliendo idénticos.

#### El Excel: las 130 actas en una sola tabla

Las actas de la Secretaría traen cuatro renglones de encabezado (las bandas de
colores, las subbandas, la fila de nombres que arranca en `CONSECUTIVO` y la
subfila de `OBJECION GENERAL / ESPECIFICA`) y debajo una fila por factura.
Revisarlas de a una no es trabajo.

El bot nuevo es **`UNIR_ACTAS`** (`tools/unir_actas_conciliacion.py`, con su
botón `tools/UNIR_ACTAS.cmd` para arrastrarle la carpeta encima). Arma un solo
Excel con:

- la hoja **`ACTAS`**: el encabezado del acta copiado tal cual —colores, celdas
  combinadas y anchos— con tres columnas nuevas adelante (`RADICADO`, `ARCHIVO`
  y `FILA_ORIGEN`), para poder devolver cualquier número a su acta y a su
  renglón;
- la hoja **`ORIGEN`**: cuántas filas aportó cada acta y entre qué renglones del
  consolidado quedaron;
- la hoja **`REVISAR`**: solo si hubo algo que mirar.

El orden es **por año y número de radicado**, el mismo del PDF, para poder
revisar los dos uno al lado del otro. (El orden alfabético a secas ponía
`RAD 1024 DE 2025` antes que `RAD 105 DE 2025`, que no es como se lee un
paquete de actas.)

**No suma, no borra filas y no cambia ningún valor.** Los montos siguen siendo
números y las fechas, fechas: el consolidado se puede sumar y filtrar de una.

Lo que **no se deja pasar en silencio**:

- un acta con otras columnas **no se apila** —apilar columnas corridas dañaría
  los números— y queda en `REVISAR` diciendo qué columna difiere y qué debería
  decir. Con `--forzar` se apila igual, y el aviso queda;
- una casilla con fórmula que el archivo guardó sin su resultado sale vacía: se
  cuenta y se dice en qué actas, porque el número no se inventa (se arregla
  abriendo esa acta en Excel y volviéndola a guardar);
- una fila cuyo `CONSECUTIVO` no es un número (un renglón de TOTAL) se apila
  igual, pero marcada, para que el auditor decida si debe sumar;
- un acta vacía, un Excel que no es acta o un archivo dañado se reportan y la
  corrida sigue con los demás.

**Cómo se comprobó.** 17 pruebas en
`tests/test_tools/test_unir_actas_conciliacion.py` sobre actas armadas con la
misma forma que las del portal, y 4 más del índice del PDF. Además se armaron
130 actas de prueba con el encabezado REAL que mandó Yesid —117 columnas, las
cuatro filas de encabezado, las bandas combinadas— y se corrió el bot entero:
2.788 filas en 2,3 segundos, con los colores, las celdas combinadas y los anchos
en su sitio, y sin perder una sola columna.

Gate local VERDE: 23.187 pruebas.

#### PENDIENTE
- **Correr los dos bots con las actas de verdad.** Lo probado es el encabezado
  real sobre datos armados; falta la corrida contra los 130 archivos del
  portal (mandamiento 12). Lo que salga en la hoja `REVISAR` de esa corrida es
  lo que hay que mirar: sobre todo si aparecen fórmulas sin resultado guardado
  o actas con columnas distintas.
- El índice del PDF (`--indice`) solo llega al PC de cartera cuando se fusione
  este cambio y corra el autodespliegue. El PDF que se armó hoy salió ordenado
  pero sin índice.

#### LO QUE SIGUE
- La cuota de Vertex: sigue sin respuesta el caso de soporte de Google
  (#76978865). Cuando llegue, poner las cuatro líneas en el `.env`, reiniciar y
  correr una glosa real.

#### CHANGELOG
- `tools/unir_pdfs_carpetas.py`: opción `--indice` (marcador por documento de
  origen); `comprimir_pdf()` ahora verifica que el índice sobreviva a la
  recompresión. `tools/UNIR_PDFS.cmd` regenerado con el motor embebido al día.
- `tools/unir_actas_conciliacion.py`, `tools/UNIR_ACTAS.cmd` y
  `tools/README_UNIR_ACTAS.md` (nuevos).
- `tools/README_UNIR_PDFS.md`: la opción nueva y el caso de juntar muchos
  documentos sueltos en un solo PDF.
- `tests/test_tools/test_unir_actas_conciliacion.py` (nuevo, 17 pruebas) y
  4 pruebas nuevas en `tests/test_tools/test_unir_pdfs_carpetas.py`.
