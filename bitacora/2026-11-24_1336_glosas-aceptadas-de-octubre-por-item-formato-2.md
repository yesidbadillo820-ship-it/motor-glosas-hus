### Glosas aceptadas de OCTUBRE 2026 por ítem: hoja «FORMATO (2)» (24-11)

**Qué pidió Yesid:** con «GFI-CAR-FO-18_FORMATO_GLOSAS_ACEPTADAS_POR_NOTAS_CREDITO_OCT_2026_1.xlsx»
y la circularización de glosas 2026 (igual a la del 20-11): «este es un nuevo
archivo que tenemos que arreglar».

**Qué traía el archivo (comprobado):**
- **La hoja visible y activa es «FORMATO (2)»**: 267 filas, una por ítem, con una
  columna nueva, V «SERVICIO». Por eso, desde la V, todo va una columna corrido:
  - la respuesta queda en la X;
  - la observación de la nota, en la Y;
  - el número de la nota, en la Z.
- **La hoja «FORMATO» de 139 filas, la del 19-11, venía oculta.** No se tocó.
- Son las **mismas 139 notas y el mismo total**, $242.570.343,56:
  - las 61 notas de trámite quedaron partidas en 189 filas, una por servicio,
    cada una con su valor (Q) y su párrafo de respuesta (X);
  - las 78 de acta siguen siendo 78 filas, con la respuesta vacía.

**Defecto de la herramienta, arreglado:** tomaba la primera hoja del libro con
el formato, y esa era la oculta. Habría llenado la hoja vieja.
- Ahora mira primero las hojas visibles, con la activa adelante; las ocultas, al
  final.
- Tiene la opción `--hoja="NOMBRE"`.
- Al terminar dice qué hojas ocultas no se tocaron.

**Lo que se hizo y se entregó:**
- «GFI-CAR-FO-18_FORMATO_GLOSAS_ACEPTADAS_POR_NOTAS_CREDITO_OCT_2026_1 - DILIGENCIADO.xlsx»:
  - **78 actas con respuesta, gestor (BA) y novedad (BB)**: idénticas a las del
    19-11, ya revisadas, en las 78;
  - en la BB va también cada aviso de fecha y de acta sin gestor.
- **Dos trámites corregidos**, en naranja y explicados en la BB. Los dos tienen
  respaldo en la nota crédito:
  - fila 110, HUS0000554610: la respuesta decía «ESE HUS NO ACEPTA GLOSA POR
    FA0801…», que es de otra glosa; se puso el texto de la nota 276170, que
    acredita $857.830 por TA0301;
  - fila 135, HUS0000561939: decía $1.315.200; la nota y el valor de la fila
    dicen $1.310.200.
- «GFI-CAR-FO-18 OCT 2026_1 - REVISAR.xlsx», con 16 puntos.
- Se revisó cada fila de trámite contra su valor y su servicio:
  - 146 de 189 no tienen nada;
  - las demás son diferencias de redacción que se miraron a mano, más lo de
    PENDIENTE.

**El _2 (25-11).** Yesid subió «…OCT_2026_2.xlsx» con una circularización nueva:
«trabajaremos con este ahora».
- **El _2 es el mismo archivo del _1, byte a byte.** Si debía traer cambios o
  correcciones, no los trae.
- La circularización nueva solo agrega el **acta 918** del Dispensario
  (18-11-2026, gestor Iván Arciniegas): 130 renglones de 47 facturas. Ninguna es
  de este octubre, y lo demás de la circularización no cambió.
- Las actas 896 y 914 siguen sin aparecer.
- Se corrió todo otra vez y **sale idéntico a la entrega del 24-11**: 0 celdas
  distintas y los mismos 66 avisos de la herramienta.
- Entregado: «…OCT_2026_2 - DILIGENCIADO.xlsx» y «GFI-CAR-FO-18 OCT 2026_2 -
  REVISAR.xlsx», con los mismos 16 puntos.

#### PENDIENTE
- **Fila 145, HUS0000570678:** el servicio es interconsulta por anestesiología y
  la respuesta dice psiquiatría. La nota crédito también nombra psiquiatría dos
  veces por $17.660. Hay que confirmarlo; no se cambió.
- **Fechas de trámite que no cuadran con la nota:**
  - fila 14, HUS0000530383: la nota dice «trámite 192797 de 25/06/2026», antes
    de la glosa (28/09); la fila dice 05/10;
  - fila 138, HUS0000564496: la nota dice 28/10 y la fila dice 27/10.
- **Filas 172 a 181, HUS0000533276:** una sola respuesta para toda la nota (tope
  agotado) con el total, $1.867.694, en cada uno de los 10 servicios. No se
  cambió.
- **Lo mismo que el 20-11 en las actas** (no se cambian fechas sin su orden):
  - acta 899: 52 filas dicen 14/10 y la circularización 22/10;
  - acta 895: la fila dice 24/09 y la circularización 02/10;
  - fila 255, HUS0000461740: la glosa es posterior al acta;
  - actas 896 y 914: no están en la circularización;
  - acta 898: dos errores de digitación en el texto.

#### LO QUE SIGUE
- Si el formato por ítem se vuelve el de todos los meses, pasar a la herramienta
  la revisión de trámites fila por fila (valor y servicio). Hoy vive solo en este
  chat (`auditar_oct2_tramites.py`).

#### CHANGELOG
- `tools/completar_tramite_glosas_aceptadas.py`:
  - `hojas_en_orden()`: primero las visibles, con la activa adelante;
  - `--hoja=NOMBRE`;
  - error claro si la hoja pedida no existe;
  - al terminar, aviso de las hojas ocultas que no se tocaron.
- `tests/test_tools/test_completar_tramite_glosas_aceptadas.py`:
  - `TestLaHojaOcultaNoSeLlena` (4 pruebas); 3 fallan con la herramienta de
    antes;
  - 50 pruebas en el módulo.
- `tools/GLOSAS_ACEPTADAS_COMO_USAR.md` y la tabla de estado de
  `docs/HANDOVER_TRAMITE_GLOSAS_ACEPTADAS.md`.
