### Mesa de NUEVA EPS: se ve lo ya aceptado, la frase del acta sale sola y los renglones van en Arial 10 (13-10)

**Qué pidió Yesid.** Mandó la HOJA_DE_TRABAJO_NUEVA_EPS (1.299 renglones, 300
facturas) y un pantallazo de la mesa abierta con ella. Pidió cuatro cosas:
1. «No me sale los valores aceptados en la glosa inicial y eso nos puede
   llevar a que el gestor acepte algo que ya había aceptado.»
2. Que lo aceptado se vea en su propia columna, y la observación de la nota
   crédito en la columna Nota crédito.
3. Escribir solo el concepto en TEXTO DE LA CONCILIACIÓN y que salga, en
   mayúsculas: «EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE
   $2.000 POR CONCEPTO DE, MAYOR MVC SEGUN CONTRACTO XXXX.» (o TOTAL), «para
   que todo salga limpio».
4. Ya trabajando: «todo esto debe salir en mayúsculas y en un formato de
   Arial y tamaño de 10».

**Lo que se encontró en su hoja:**
- La hoja titula la columna «VALOR ACEPTADO POR IPS EN RTA TRAMITE GLOSA
  INICIAL», y el motor solo conocía otros nombres. Por eso la mesa abrió con
  Glosado = Por conciliar = $1.739.031.963. Eran 21 renglones y $6.434.158
  ya aceptados que el gestor podía volver a aceptar. En el pantallazo, la
  SO0701 de la HUS0000363784 ya tenía $600 aceptados.
- La nota crédito («CONCEPTO DE NOTA CREDITO», «VALOR NC») es de la factura:
  la hoja la repite en cada renglón. La traen 83 de 300 facturas, y en 62
  viene de un acta de conciliación anterior, no de la glosa inicial. El motor
  no la leía.

**Lo que decidió Yesid** (se le preguntó una vez; quedó en
`docs/DECISIONES_DEL_AUDITOR.md`, MC-01 a MC-06):
- **TOTAL** quiere decir todo lo que está por conciliar en la mesa, aunque en
  la glosa inicial ya se hubiera aceptado algo.
- **Si el hospital no acepta y la EPS levanta,** no se deja escribir y sale
  la frase fija «EN CONCILIACION EPS LEVANTA GLOSA».
- **Mixto,** van las dos frases: «… POR CONCEPTO DE, X. EPS LEVANTA LA
  DIFERENCIA POR EL VALOR DE $1.000.»
- **La nota crédito** se muestra en todos los renglones de la factura.
- **Arial 10 y mayúsculas** en todos los renglones del acta. El encabezado,
  los títulos y las firmas quedan como el modelo.

**Lo que se hizo:**
- **El motor lee la columna de lo aceptado** con el título de NUEVA EPS, y
  también la nota crédito y su valor.
- **En la mesa:**
  - columna nueva «Aceptado glosa inicial», en ámbar;
  - en Nota crédito, «NC de la factura $600: …», con el texto completo al
    pasar el mouse;
  - filtro «Solo los que ya tienen algo aceptado o nota crédito»;
  - tarjeta «Facturas con nota crédito».
- **La frase del acta se arma sola** con el concepto y el valor de Acepta
  IPS:
  - si cambia el valor, se rehace con el mismo concepto;
  - si se acepta sin concepto, avisa «falta escribir el concepto»;
  - un texto que ya empieza por «EN CONCILIACION» se respeta;
  - la misma frase va a la observación de la nota crédito del acta cuando el
    hospital acepta.
- **Botón «Completar con la hoja de trabajo»**, para la mesa que Yesid ya
  tenía abierta con trabajo hecho:
  - llena lo aceptado, la nota y el abogado sin borrar lo decidido;
  - lo que ahora reparte de más sale en una lista para revisar.
- **El Excel del acta:** todos los renglones y la fila TOTAL van en Arial 10
  y en mayúsculas. El alto de cada fila se calcula con la letra nueva, y la
  barra de totales conserva su alto.
- **Los códigos del manual anterior** (208, 545…), que la hoja trae en 3
  números, ya se leen. Antes la mesa los dejaba en blanco y en ámbar: en su
  hoja, 1.135 renglones en ámbar; ahora 160. Al «Completar», la mesa vieja
  recibe 1.055 códigos. Si no traen tipificación, el aviso dice que hay que
  escribirla a mano.

**La revisión (agentes que buscan fallas) encontró, y se arregló:**
- **El acta grande dejaba en Arial 8 toda una columna.** Cuando el acta trae
  más renglones que el modelo, los nuevos compartían el formato. Un solo
  motivo larguísimo achicaba la letra de todos. En su hoja quedaban 1.248
  celdas del motivo en Arial 8; ahora solo bajan las 116 que no caben en 10
  ni con la fila más alta que permite Excel (motivos de 1.200 a 3.100
  letras).
- **«Completar» con el acta en vez de la hoja** borraba la nota crédito de
  toda la mesa. Ahora dice «ese archivo es un acta, no la hoja de trabajo»,
  y una hoja que no traiga la columna de lo aceptado no pone en cero lo que
  ya se sabía.
- **Un texto escrito antes del cambio** (o traído de un acta empezada), como
  «SE ACEPTA $2.000 POR MAYOR VALOR», se volvía el concepto y la frase salía
  con dos valores. Ahora se respeta como está y la mesa lo marca «texto
  escrito a mano: revise el valor»; cuando el gestor escribe el concepto,
  la frase sale sola. «Completar» ya no toca el texto de un renglón al que
  solo le llegó la nota crédito.
- **La casilla del concepto se borraba mientras el gestor escribía** si
  guardaba «Acepta IPS» y pasaba rápido a escribir. Ya no.
- **«Por concepto del mayor valor»** salía «L MAYOR VALOR». Ya no.
- **Una frase retocada a mano** (sin el punto final, con tilde) quedaba
  congelada con el valor viejo. Ahora se reconoce y se rehace.
- **La revisión del acta** vuelve a avisar del renglón aceptado sin
  concepto («aceptada sin concepto»).
- **Un renglón en el que solo levanta la EPS** y que tenía un texto de antes
  muestra debajo de la casilla lo que de verdad sale en el acta.
- **(Venía de antes)** Un motivo que empezaba por «TOTAL…» («TOTAL FACTURADO
  NO CORRESPONDE») cortaba la lectura del acta: el PDF perdía los renglones
  que seguían. Ahora la fila TOTAL es la que no trae factura.

**Comprobado con su hoja real**, que no se sube al repositorio:
- **Al abrir la mesa:**
  - 1.299 renglones, en 2,4 s;
  - aceptado en la glosa inicial: 21 renglones, $6.434.158;
  - por conciliar: $1.732.597.805;
  - 83 facturas con nota crédito.
- **Las frases**, con los casos del pantallazo:
  - parcial: «…PARCIAL POR EL VALOR DE $2.000 POR CONCEPTO DE, MAYOR MVC
    SEGUN CONTRATO 02-01-06-00077-2017.»;
  - total: «…TOTAL POR EL VALOR DE $189.945…»;
  - levanta: «EN CONCILIACION EPS LEVANTA GLOSA»;
  - mixto: «…$10.000… EPS LEVANTA LA DIFERENCIA POR EL VALOR DE $5.100.».
- **El Excel:**
  - todo en Arial 10, salvo 116 motivos de la EPS de más de 1.200 letras,
    que bajan a 9 u 8 para caber;
  - ninguna celda en minúscula;
  - el aceptado de la SO0701 ($600) sale en la columna T.
  - El PDF también sale.
- **Completar:** la misma hoja, abierta como antes del arreglo, quedó con los
  21 renglones y los $6.434.158. La SO0701, que se había aceptado entera
  ($15.700), salió en «revisar» con $600 de más.
- **Pruebas nuevas:** 88, en `tests/test_api/test_mesa_lo_ya_aceptado_y_el_texto.py`.
  Se ajustaron 6 pruebas viejas que esperaban el texto libre, la Bookman 17
  o un renglón aceptado sin concepto.

**Lo que hay que saber:**
- Una mesa abierta antes de este arreglo se arregla con el botón «Completar
  con la hoja de trabajo», subiendo la misma hoja.
- Si después de completar sale «revisar», ese renglón acepta o levanta más
  de lo que queda por conciliar. Lo decide el gestor.
- La frase «EN CONCILIACION EPS LEVANTA GLOSA» va sin punto final, tal como
  la escribió Yesid.
- Cuando la EPS levanta solo una parte y el resto queda ratificado (el
  hospital no acepta nada), la frase sigue siendo esa misma, porque así lo
  pidió. Si se quiere otra para ese caso, se cambia.

#### PENDIENTE

- Que Yesid despliegue, abra su mesa y pulse «Completar con la hoja de
  trabajo» con la misma hoja; luego, que revise lo que salga en «revisar».
- P-57 (de antes, era P-42 en este chat): ¿el renglón sin decidir sale ratificado, como el modelo,
  o pendiente?

#### LO QUE SIGUE

- Desplegar: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin «Ejecutar como administrador»).

#### CHANGELOG

## Sesión 13-oct-2026 — Mesa: lo ya aceptado, la frase del acta y Arial 10

- **`acta_conciliacion_armar.py`:**
  - nuevos alias: «VALOR ACEPTADO POR IPS EN RTA TRAMITE GLOSA INICIAL» para
    `valor_aceptado_tramite`, y los campos `nota_credito_previa` y
    `valor_nc_previa`;
  - `_nota_de_la_hoja()`;
  - `_letra_de_los_renglones()`, con Arial 10 y mayúsculas en los renglones
    y en la fila TOTAL;
  - `_letras_por_linea(…, fuente)`, con el ancho de la Arial;
  - `codigo_del_manual_anterior()` para los códigos de 3 números;
  - los renglones agregados copian el formato (`copy(_style)`) en vez de
    compartirlo, y el alto de línea es `max(1,25 × letra, letra + 3,25)`.
- **`acta_conciliacion_excel`:** la fila TOTAL es la que no trae factura;
  hallazgo nuevo «aceptada sin concepto» en `revisar()`.
- **`acta_conciliacion_excel.LineaActa`:** `nota_credito_previa`,
  `valor_nc_previa`. No van al acta.
- **`models/db.py`:** las columnas `nota_credito_previa`, `valor_nc_previa`
  y `concepto_conciliacion`, en `COLUMNAS_NUEVAS_MESA`; el arranque las
  agrega solo.
- **`mesa_conciliacion.py`:**
  - nuevas: `texto_de_la_conciliacion`, `leer_lo_escrito`, `es_frase_armada`,
    `_lo_guardado`, `_rehacer_texto`, `estado_del_texto` (con
    `texto_a_mano`), `pesos_del_texto` y `completar_con_hoja` (solo llena,
    con `codigos_completados`);
  - `guardar_linea` rehace la frase y la devuelve, con `texto_bloqueado` y
    `falta_concepto`.
- **Rutas:** nueva `POST /conciliaciones/mesa/{id}/completar-con-hoja`, que
  responde 422 si le suben un acta. El JSON de cada renglón trae los campos
  nuevos.
- **`static/index.html`:**
  - la columna nueva;
  - `mesaCeldaTexto`, `mesaCeldaNotaPrevia`, `mesaRepintarTexto` y
    `mesaCompletarConHoja`;
  - el filtro «previo» y la guía.
- **Documentación:**
  - `docs/CONCILIACION_MESA_Y_ACTA.md`;
  - en `docs/DECISIONES_DEL_AUDITOR.md`: MC-01 a MC-06 (sección 5.7), P-57, y G-11 al día
    (la copia diaria y la paginación ya están en D:).
