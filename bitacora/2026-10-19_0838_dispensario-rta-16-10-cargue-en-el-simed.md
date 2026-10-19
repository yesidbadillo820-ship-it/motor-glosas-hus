### Dispensario: lote DISPENSARIO_RTA_16102026 para el SIMED (19-10)

**Qué llegó.** Yesid mandó dos archivos para subir al SIMED «con sus
respectivas notas»:
- `RTA_DISPENSARIO__16_OCT.xlsx`: export del DGH, hoja MARY, con las
  respuestas ya confirmadas. Son 30 facturas y 44 objeciones: $11.956.286
  objetados y $3.734.976 aceptados.
- `SOPORTES.zip`: 3 PDF de la HUS0000564583. Son la respuesta de
  interconsulta (folio 37), el resultado de patología y las emisiones
  otoacústicas, y cuadran con lo que dicen sus textos.

**Las notas no venían en el zip.** Son tres:
- HUS560489: $2.485.566.
- HUS561225: $396.448 ($247.461 + $148.987).
- HUS561333: $852.962.

Se le dio el comando que las busca en el share por número de factura
(`verificar_cuv_notas.py`, periodo 202610), compara el valor de cada nota
con lo aceptado y copia a `NOTAS\` solo las que tienen CUV y cuadran.

**Lo que no cuadraba, y lo que decidió Yesid** (quedó en DS-27 del registro):
- **17 objeciones de tarifas venían del DGH con el texto dañado.** No
  tenían tildes y traían palabras pegadas: «SESUSCRIBI», «PRESTACIN»,
  «CLUSULA». Las otras 11 traían ese mismo texto bien escrito. Se comprobó
  letra por letra que es el mismo texto: el dañado es el bueno sin las
  letras con tilde y sin los signos. En el lote del 14-10 no había pasado.
  Eligió «El bien escrito».
- **Dos objeciones están confirmadas en el DGH sin código ni texto:** la
  SO0401 de la HUS561225 ($35.951) y la TA0101 de la HUS561333 ($297.486).
  Eligió pasar él el código y el texto. Mientras llegan, esas dos facturas
  quedan fuera del cargue, junto con sus notas.
- **Se aplicó otra vez DS-27, como dice P-59.** Las CL médicas ya escritas en
  el DGH las sube el robot, y los textos del contrato 440 van como en el DGH.
  Se le avisa en una línea.

**El paquete** (`DISPENSARIO_RTA_16102026.zip`, armado en el chat):
- `RESPUESTAS_DISPENSARIO_RTA_16102026.xlsx`, con 28 facturas y 37
  objeciones: $8.519.871 objetados y $2.485.566 aceptados (solo la
  HUS560489). Lleva las hojas CONTROL (Oid y consecutivos del DGH, y de dónde
  sale cada texto) y PENDIENTE_TEXTO.
- `SOPORTES\HUS564583.pdf`: los 3 PDF unidos en uno, como se hizo con la
  557404 el 14-10.
- `LEEME.txt`.

**Dos controles nuevos en el robot de respuestas** (`responder_glosas_simed.py`):
- **El valor objetado.** El «# Objeción» del Excel sale del orden del
  detalle en el DGH, y que ese orden sea el del SIMED solo se comprobó una
  vez (HUS557907). Si no lo fuera, el texto y el aceptado quedarían en otra
  objeción, y el portal no lo notaría, porque el total seguiría cuadrando con
  la nota. Ahora, antes de contestar, compara el «Vl Glosa Inicial» de la
  grilla con el «Valor Objetado» del Excel. Si no es el mismo, no la contesta
  y la factura no se envía (OBJECION_NO_CUADRA).
- **El texto completo.** Este lote trae cuatro textos de 2.359 a 2.609
  caracteres; lo más largo subido antes fue de 1.481. Ahora el robot lee lo
  que quedó en el campo y, si el portal lo cortó, no confirma (TEXTO_CORTADO).
  Antes, además, cortaba en silencio todo lo que pasara de 4.000 caracteres;
  ahora para.

**Lo que está probado y lo que no.** Los dos controles se probaron en un
Chromium de verdad, con una grilla armada como la del SIMED y un campo con
tope de 2.000 caracteres. Contra el SIMED real todavía no se han corrido.

**La revisión.** Tres revisores y un escéptico por cada hallazgo:
- **El paquete:** sin ningún hallazgo. Están los 44 renglones, cada uno
  donde va, con los mismos valores, códigos y textos. Los 17 reemplazos son
  el mismo texto y el PDF unido tiene sus 6 páginas en orden.
- **El robot:** se confirmaron dos cosas y quedaron corregidas.
  - Si una factura paraba por objetado o por texto cortado y además tenía
    una objeción guardada con otro aceptado, el reporte no la nombraba ni
    decía que hacía falta `--rehacer`. Ahora el reporte dice todo lo que la
    frenó, y VALOR_ERRADO va primero.
  - Faltaba la prueba de una objeción cruzada entre otras que sí cuadran.
- **Lo descartado:** cinco hallazgos más, porque no ocurren con los datos
  reales o el robot ya para del lado seguro. Se agregaron de todos modos la
  prueba con `--rehacer` y que una celda de objetado en blanco no se compare.

#### PENDIENTE

- **El código y el texto de la SO0401 de la HUS561225 y de la TA0101 de la
  HUS561333.** Los pasa Yesid; con eso se arma el Excel de esas dos facturas.
- **Las 3 notas del share:** la salida del comando que las busca.
- **El cargue:** piloto de una factura, la HUS564583 con sus soportes, la
  HUS560489 con su nota y después las demás.
- Del 14-10 siguen abiertos: el GI de ese lote (para el PDF de evidencias),
  los pantallazos a mano de la 555832 y la 557404, la ventana «Soportes NC»
  de la 557907 y el PDF y el XML repetidos en la 552402.
- **La clave del SIMED sigue sin cambiarse** (DS-17).

#### LO QUE SIGUE

Que Yesid corra el comando de las notas y pase los dos textos. Después, el
piloto y el cargue con los robots.

#### CHANGELOG

- `tools/responder_glosas_simed.py`:
  - `leer_excel_respuestas` lee la columna opcional «Valor Objetado», con
    el mismo lector de montos del aceptado (`_monto_de_celda`);
  - `abrir_modal_objecion(..., objetado=)` llama a `comprobar_objetado`
    (`objetado_de_fila`, `_monto_en_columna`), que puede lanzar
    `ObjecionNoCuadra`;
  - `llenar_informacion_glosa` llama a `comprobar_texto_escrito`, que puede
    lanzar `TextoCortado`. Un texto de más de `MAX_DETALLE` (4.000) ya no
    se corta: para;
  - `procesar_factura` tiene los estados OBJECION_NO_CUADRA y
    TEXTO_CORTADO, sin reintento y sin envío. Cuando una factura no se
    envía, el detalle dice todos los motivos (valor errado, objetado,
    texto cortado y fallidas).
- Pruebas: `tests/test_tools/test_simed_objetado_y_texto.py`.
- Guías: `docs/CONTEXTO_DISPENSARIO_GLOSAS.md` (los dos controles y los
  estados). Registro: DS-27 en `docs/DECISIONES_DEL_AUDITOR.md`.
