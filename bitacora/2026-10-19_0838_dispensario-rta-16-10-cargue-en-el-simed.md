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

**El cargue (09:11 a 09:24, con el robot del PR #971 ya fusionado).**
- **Piloto:** la HUS560227 salió NO_PENDIENTE: ya estaba enviada. Para el
  GI hay que tomarle pantallazo a mano (DS-19).
- **HUS564583, con sus soportes:** OK, «Registro de respuesta a glosa
  completado», pantallazo `HUS564583_20261019_091345.png`.
  - El robot avisó «Sin botón 'Iniciar subida' visible» en las 4
    objeciones, así que **falta comprobar** que los PDF quedaron en la
    pestaña Soportes. Se le pidió a Yesid un pantallazo.
- **La pasada masiva:** 22 OK, cada una con su pantallazo.
  - Entre las OK van las 4 de textos largos (2.359 a 2.609 caracteres): el
    control del texto las leyó completas, así que el SIMED admite al menos
    2.609 caracteres.
  - La 560553 salió SIN_PENDIENTES: su objeción ya estaba contestada, pero
    la factura no se había enviado. Se envía con `--rehacer`.
- **El control del valor objetado frenó 3 facturas en su primera corrida
  real.** En las tres, el DGH y el SIMED no reparten igual lo objetado:
  - HUS561308: el DGH tiene un renglón de $99.162; la #1 del SIMED es de
    $49.581, la mitad.
  - HUS566084: la #4 del DGH ($136.938) en el SIMED son dos objeciones de
    $68.469, la #4 y la #5. Por eso todo lo de después corre un puesto: la
    #6 del SIMED es $1.880, que es la #5 del DGH. La #1 a la #3 quedaron
    contestadas; la factura no se envió.
  - HUS560489: el DGH tiene dos objeciones ($4.613.969 de UCI, con
    $2.485.566 aceptados, y $1.279.443 de habitación). El SIMED tiene **una
    sola**, de $2.946.706, que es justo la mitad de la suma del DGH. No se
    contestó.
  - Sin el control, el robot habría puesto el texto y el aceptado en la
    objeción que no era. En la 560489 le habría puesto 2.485.566 aceptados
    a otra objeción.
- **Lo que se armó para la 561308 y la 566084** (lo propuso Claude):
  `RESPUESTAS_DISPENSARIO_RTA_16102026_SEGUN_SIMED.xlsx`, con las
  objeciones como están en el SIMED. Todas llevan el mismo texto de tarifas
  y $0 aceptados, que es lo mismo que dice el DGH en todos sus renglones de
  esas dos facturas.
  - Dos renglones son supuestos: la #2 de la 561308 ($49.581) y la #7 de la
    566084 ($89.179). El robot los compara antes de contestar y, si no
    existen, los descarta.
- **La 560489 la decide Yesid:** cómo se contesta en el SIMED una sola
  objeción de $2.946.706 con dos respuestas del DGH. Se le pidió el
  pantallazo de esa grilla.
- **Las notas:** Yesid no había corrido el comando que las trae, así que la
  carpeta `NOTAS` no existía y el robot de notas paró sin tocar nada.

**Segunda vuelta (09:58 a 10:01).**
- Con el Excel «según SIMED», la HUS561308 y la HUS566084 quedaron OK, con
  pantallazo.
  - Los dos supuestos eran ciertos: la #2 de la 561308 es de $49.581 y la
    #7 de la 566084 es de $89.179.
- La HUS560553, con `--rehacer`: OK, con pantallazo.
- **Van 27 de las 30 facturas enviadas.** 26 tienen pantallazo del robot; la
  560227 ya estaba enviada y su pantallazo se toma a mano.
- **Faltan las 3 que aceptan valor.** Las tres esperan algo de Yesid y su
  nota:
  - HUS560489: cómo se contesta la objeción única del SIMED.
  - HUS561225 y HUS561333: el texto de la objeción sin respuesta en el DGH.

**Las notas no están en el share (10:09 a 10:13).**
- `verificar_cuv_notas.py` no encontró nota de la 560489, la 561225 ni la
  561333. Buscó en septiembre (1.158 carpetas) y en octubre (523).
- Para descartar una falla del buscador, se buscaron en la misma corrida
  las notas del 14-10, y salieron las dos: NCDGH336132 y NCDGH336292, con
  CUV OK. El buscador funciona.
- En octubre, las carpetas más nuevas (NCDGH336639 a NCDGH336643) se
  crearon esa misma mañana, entre las 7:43 y las 10:13. Se le pasó a Yesid
  un comando para ver a qué factura y por qué valor es cada una: el buscador
  solo reconoce una nota cuando ya tiene su RIPS.
- **Resultado:** las 10 notas más nuevas (NCDGH336634 a NCDGH336643, del
  17-10 al 19-10) son de otras facturas, y todas tienen CUV. **Las notas del
  lote no se han hecho.** Se le dejó a Yesid el mensaje para pedírselas a
  Facturación.
- **Ojo con el valor de dos notas.** La 561225 y la 561333 tienen cada una
  una objeción sin respuesta en el DGH. Si Yesid acepta algo en ellas, el
  valor de esa nota cambia. Por eso esas dos notas se piden cuando él
  decida esas objeciones.

**El informe del cargue (19-10).** Yesid pidió el informe de lo subido y de
lo pendiente. Se le entregó `INFORME_CARGUE_DISPENSARIO_RTA_16102026.xlsx`,
con cuatro hojas:
- RESUMEN: facturas y valores por estado, todos con fórmulas, y las fuentes.
- POR FACTURA: las 30 facturas, con estado, hora y pantallazo.
- PENDIENTES: 9 puntos, con quién los resuelve y el siguiente paso.
- POR OBJECION: los 44 renglones del DGH, con su objeción en el SIMED y de
  dónde salió el texto.

Las cifras: 26 facturas enviadas ($2.583.180 objetados) y 1 que ya estaba
enviada ($43.279). Quedan 3 pendientes ($9.329.827 objetados y $3.734.976
aceptados), que suman el lote completo: $11.956.286.

#### PENDIENTE

- **El código y el texto de la SO0401 de la HUS561225 y de la TA0101 de la
  HUS561333.** Los pasa Yesid; con eso se arma el Excel de esas dos facturas.
- **Las 3 notas del share:** la salida del comando que las busca.
- **La HUS560489:** decide Yesid cómo se contesta la única objeción del
  SIMED. Después, su nota.
- **Comprobar que los 3 PDF quedaron en Soportes de la HUS564583.**
- **El pantallazo a mano de la HUS560227 para el GI** (NO_PENDIENTE).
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
