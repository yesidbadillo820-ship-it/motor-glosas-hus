### MASIVO del LOTE 03 de COOSALUD para el Ing. Nelson (19-10)

Sigue a `bitacora/2026-10-19_1033_lote-04-coosalud-…`, donde quedó que el
LOTE 03 entró a DGH como las recepciones 196260 a 196270 y que para el MASIVO
faltaban el export de SEGUIMIENTO y la radicación del hospital.

**Lo que mandó Yesid:**
- el export de SEGUIMIENTO de esas recepciones (`RECEPCIONES_DE_OBJECIONES.xlsx`,
  34 columnas): 11 facturas, 486 ítems, $50.360.041;
- la orden de sacar la radicación de la BD de Cartera: «REVISAR ACA EN ESTE
  ARCHIVO QUE FECHA LLEVAN "Z:\SERVIDOR GLOSAS\F\RECEPCIÓN DE GLOSAS (NO
  ELIMINAR CARPETA)\BD GLOSAS Y RADICACION A SEPT 2026.xlsx"». Las 11 no están
  en la hoja GLOSAS_Y_DEVOLUCIONES del 13-10.

**Cómo se sacó la radicación.** Él corrió el script `sacar_de_bd_radicacion.py`
que se le pasó, y que está en el chat, no en el repositorio. El script copia a
un CSV los renglones de las 155 facturas pendientes. Las 11 del LOTE 03
aparecen en la hoja BD RADICACION, con NIT 900226715. De ahí salió
`RADICACION HOSPITAL LOTE 03 (BD Cartera).xlsx`, que dice el renglón de cada
una. Las radicaciones van del 22-04 al 14-05-2025.

Ojo con el script: tomaba la columna «Valor Factura» como si fuera el número
de la factura. Con eso trajo 3 renglones de otras entidades que tenían valor
365100. Se filtraron en el análisis y el script quedó corregido.

**El MASIVO:** `MASIVO COOSALUD 19102026.xlsx`.
- 11 facturas, 486 ítems y $50.360.041.
- Todo va RE9502, con aceptado 0 y fecha 19/10/2026.
- Los días se cuentan desde esa radicación hasta la fecha de cada glosa en VCO
  (20-09 a 06-10-2026). Dan de 329 a 354 días hábiles.
- Se entregó con el correo para el Ing. Nelson (CO-30) y un LEEME.

**Lo comprobó un verificador aparte**, que no leyó el código del bot y contó
los días con su propia lista de festivos. No encontró discrepancias:
- están los 486 Oid, ni uno de más;
- las 34 columnas siguen iguales celda por celda;
- el encabezado es el del 13-10;
- la fecha y los días de cada ítem coinciden con la BD y con la fecha de su
  glosa en el portal.

Dejó dos avisos, que van en el LEEME:
- En 47 ítems DGH junta glosas de dos fechas, y el texto lleva los días de la
  más antigua. Ejemplo: el Oid 1556992 dice 344 y su glosa propia daría 354.
  Las dos cuentas pasan de 20 días. Se le ofreció rehacerlo si prefiere los
  días de cada glosa.
- La BD trae dos facturas radicadas un sábado (26-04-2025). No cambia la
  cuenta.

**Otros datos para él:**
- DGH guardó 486 ítems de los 490 renglones del OBJECIONES: son 2 menos en la
  HUS366393 y 2 menos en la HUS366738, y el valor cuadra al peso.
- En VCO, 8 de las 11 quedaron con RE9901 y 3 con RE9502 (P-58).

**Arreglo en el bot de trámites** (`tools/respuesta_tramites_dgh.py`):
- se caía al final si la carpeta de `--salida` no existía;
- con una hoja de solo FACTURA y FECHA RADICACION decía «0 pasan de 20 días
  hábiles» y luego sacaba todo RE9502.

Ahora crea la carpeta y dice «11 sin días ni FECHA RECEPCION: se cuenta hasta
la fecha de cada glosa». El LOTE 03 corrido otra vez sale idéntico.

#### PENDIENTE

- Que Yesid mande el correo al Ing. Nelson con el MASIVO adjunto y avise
  cuando quede cargado.
- Que diga si los 47 ítems de dos fechas se dejan con los días de la glosa
  más antigua (así va) o con los de la propia.
- **P-58:** qué se hace en VCO con las 8 del LOTE 03 que quedaron con RE9901.
- Lo que seguía abierto del frente:
  - el LOTE 05 (ZIP de VCO de la HUS357770, la HUS364022 y la HUS364044);
  - el P-74 (9 sin servicios, 9 en saldo cero);
  - las 122 devueltas, que necesitan su propia respuesta.

#### LO QUE SIGUE

- Con la confirmación del cargue, anotar el LOTE 03 como cerrado en DGH.
- Si otra factura falta en la hoja GLOSAS_Y_DEVOLUCIONES, buscar su
  radicación en la misma BD antes de pedir otra hoja (CO-04).

#### CHANGELOG

- `tools/respuesta_tramites_dgh.py`:
  - `procesar()` crea la carpeta de la salida;
  - `main()` separa las facturas de la hoja que traen días de las que no, y
    dice cómo se cuentan estas.
- `tests/test_tools/test_respuesta_tramites_fecha_de_cada_glosa.py`: la prueba
  `test_hoja_de_solo_radicacion_cuenta_hasta_cada_glosa_y_lo_dice` usa una hoja
  de solo radicación y una salida en una carpeta nueva. Falla con el código
  anterior.
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - CO-04, de dónde sale la radicación de la factura que falta en la hoja;
  - P-58, cómo quedaron las 11 del LOTE 03.
