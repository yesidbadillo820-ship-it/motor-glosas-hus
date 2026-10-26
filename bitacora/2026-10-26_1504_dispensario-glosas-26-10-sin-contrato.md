### Dispensario: respuestas del lote GLOSAS_Y_DEVOLUCIONES_26_OCTUBRE, sin nombrar el contrato (26-10)

**Qué llegó.** Yesid pidió: «tengo estas glosas por trabajar, generame las
respuestas de cada una para subirlas al sistema». El archivo trae 80 facturas
del Dispensario, con 309 objeciones por $94.857.846. Eso cuadra al peso con la
hoja INICIAL. Sobra una de PROTEGER EPS, la HUS0000556973 ($876.500), que queda
fuera por DS-01. Ninguna está vencida: la primera vence el 03-11.

**La decisión.** De las 309 objeciones, 237 son de tarifas, de facturas de
septiembre. El contrato 440 rigió hasta el 30-07, y las plantillas del bot lo
citaban en casi todo. Se le preguntó cómo responderlas y escogió «Sin nombrar
el contrato (Recomendado)». Esa opción la propuso Claude, y quedó en DS-09.

**Lo que se cambió en el bot de lotes:**
- **Ningún escrito nombra el contrato.** Las glosas de tarifas defienden la
  tarifa institucional y van sin cifras. Si la entidad alega que no hay acuerdo
  de voluntades, va el texto del área, literal, sea cual sea la plantilla.
  `--con-contrato` lo vuelve a citar, para un lote de servicios hasta el 30-07.
- **Factura de compra de osteosíntesis:** va con el texto del 17-09
  (Res. 100 y su Anexo 9).
- **Ninguna glosa sin contestar (DS-04).** Lo que el texto del 17-09 no puede
  dar por cierto sube igual y queda en la hoja PARA CONFIRMAR. El espacio
  «[ANEXAR EL ACTO…]» de los insumos fuera del Anexo 9 (P-24) no se sube: en
  su lugar va la plantilla del motor.
- **Plantillas corregidas.** Una revisión de cuatro revisores con verificación
  encontró glosas contestadas con la plantilla equivocada:
  - la pleurectomía de $3,47 millones («misma vía, mismo cirujano») salía como
    pertinencia clínica;
  - 12 glosas de «no lugar a cobro, incluido en…» salían como tarifa o con la
    plantilla genérica;
  - el «además MVC» no se contestaba.
  Las 13 se corrigieron, y en el lote no cambió ningún otro renglón. También
  se quitó la frase «sin acuerdo de las partes», que contradecía el texto del
  área, y la de «referencia anterior», que daba a entender que el contrato
  venció.
- **Hoja CONTROL**, con todas las objeciones del lote. Marca las 5 facturas que
  Cartera tiene como DEVOLUCIÓN y el DGH como glosa.
- **`bot_lote_dispensario.py`** ya no pega los párrafos del 440 sin la bandera.
- **El texto del 17-09** ahora reconoce «SIN EVIDENCIA DE FACTURA DE COMPRA DE
  CASA COMERCIAL» (MAOS).

**El paquete** (`DISPENSARIO_GLOSAS_26102026`, en el chat; tiene datos de
pacientes y no se commitea, G-35):
- `respuestas_glosa_DISPENSARIO_26OCT.xlsx`: 299 objeciones de 80 facturas,
  por $93.871.908.
  - PARA CONFIRMAR: 20 objeciones, $17.019.310.
  - CONFRONTAR CON LA HC: 26 objeciones, $29.910.694.
  - CONTROL.
- `GLOSAS_MEDICAS_LAURA_DIAZ_26OCT.xlsx`: 10 CL de 3 facturas, $985.938.
- `LEEME_DISPENSARIO_GLOSAS_26102026.txt`, con los comandos: piloto con la
  HUS0000567246, el paso opcional de soportes, todas y la segunda pasada.

#### PENDIENTE
- Que Yesid corra el piloto y el masivo, y pegue la salida.
- **Antes de correr, que mire PARA CONFIRMAR y CONFRONTAR CON LA HC.** Las
  primeras vencen el 03-11.
- **Las 43 respuestas que dicen «se anexa»** (11 facturas): decide si suben con
  los soportes del share o si se cambia la frase de las plantillas (P-117).
- El número de GI del lote, para el paquete de evidencias (DS-20).
- Las 10 CL de la Dra. LAURA DIAZ, para el equipo médico.
- El acto de Costos de los insumos FMQ (P-24) y el art. 87 (P-23), que siguen
  abiertos.

#### LO QUE SIGUE
- Leer la salida del robot y cerrar el lote con la segunda pasada.
- Armar el GI cuando llegue el número.

#### CHANGELOG
- `tools/glosas_dispensario/glosa_motor.py`: `arg_sin_contrato`,
  `arg_tarifa_sin_contrato` y `alega_sin_acuerdo` (con `_NEGADO` para lo que la
  entidad niega; «convenio de tarifas» y «tarifa contractual» cuentan como
  otro documento). También `alega_ademas_mvc` y las reglas 4-bis y 4-ter de
  `clasificar`, más «PACIENTE REMITIDO». `redactar(..., con_contrato=False)`.
  En LISTA_PRECIOS: «no procede la glosa», ya no «la glosa total». MATERIALES
  ahora nombra el ítem de materiales del grupo quirúrgico y ya no afirma que
  el insumo «no figura en los listados» sin haberlo cotejado.
- `tools/glosas_dispensario/gen_lote.py`: `--con-contrato`, texto del 17-09
  para la factura de compra, y hojas PARA CONFIRMAR y CONTROL. Lee de INICIAL
  el profesional y la DEVOLUCIÓN. Chequeos de DS-08, DS-09 y P-24.
- `tools/glosas_dispensario/bot_lote_dispensario.py`: `--con-contrato`. Sin la
  bandera, solo agrega lo leído en el PDF, y nunca toca el texto del 17-09.
  `--redactar-aceptacion` exige la bandera.
- `app/services/factura_de_compra.py`: «EVIDENCIA» en `_DE_PASO`, la forma
  «SIN EVIDENCIA DE FACTURA DE COMPRA», y «MAOS» y «DE CASA COMERCIAL» en lo
  que el texto contesta.
- Pruebas: `tests/test_tools/test_lote_dispensario_sin_contrato.py`, nueva, y
  dos casos más en `test_la_factura_de_compra_del_17_09.py`.
- Docs: DS-09 ratificada, P-24 anotada y P-117 nueva en
  `docs/DECISIONES_DEL_AUDITOR.md`. Punto 10 de
  `docs/CONTEXTO_DISPENSARIO_GLOSAS.md` y `tools/glosas_dispensario/README.md`.
