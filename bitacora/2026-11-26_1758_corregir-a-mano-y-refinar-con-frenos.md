### «Corregir a mano» y «Refinar» con frenos (P-256) (26-11) (Claude Code)

Yesid, 26-11-2026, cuando el TA0201 de la HUS0000577566 (FAMISANAR) salió mal dos
veces del «Refinar»: «ya vimos que el boton refinar empeora el escrito en vez de
mejorarlo». Claude propuso dos cosas (P-256) y Yesid contestó: «haga las dos».

**Lo que quedó hecho:**
- **El botón «✍ Corregir a mano».** El gestor cambia el escrito él mismo, sin IA. Se
  abre el escrito guardado, lo corrige y lo guarda. Queda tal cual lo escribió, con su
  versión en «📜 Versiones» y su renglón en «Auditoría». Está en cuatro sitios: el
  resultado (pestaña «Herramientas»), cada concepto del lote, la tarjeta «Dictamen ya
  generado» y la ventana del dictamen («✍ A mano»). Si el dictamen trae un escrito
  por código, se corrige el primero, el mismo que cambia «Refinar», y la pantalla lo
  avisa.
- **«Refinar» con frenos.** Lo que devuelve la IA ya no queda LISTO de una vez: pasa
  por los mismos frenos del análisis. Si la IA escribe que el hospital acepta, nombra
  un código que no sale de ninguna parte, niega un cobro doble sin el registro o
  afirma el contrato sin la fecha del servicio, el escrito queda NO LISTO y la pantalla
  dice por qué. Antes se guardaba con el veredicto del escrito de antes.
- **Lo que se corrige a mano pasa por los mismos frenos.** Los recuadros de esos
  frenos se quitan y se vuelven a poner según el escrito nuevo: si el gestor arregla
  la frase, el recuadro se va. Los avisos que el análisis puso con lo que leyó de los
  soportes no se pueden volver a mirar sin analizar. Si el escrito estaba NO LISTO por
  uno de esos, sigue así, y la pantalla dice que solo se quita volviendo a analizar el
  concepto (y que eso rehace el escrito).
- **La pantalla sigue al escrito nuevo.** El sello, la franja de arriba, «Copiar
  texto», el PDF y «Marcar respondida» dicen lo del escrito cambiado. En el lote, el
  concepto se vuelve a pintar con su franja y sus botones. Si con el cambio queda otro
  número de conceptos NO LISTO, la tarjeta de arriba lo dice, y el botón «Marcar
  factura como RESPONDIDA» sale o se esconde.
- **Un defecto que ya estaba, en el lote.** Cada concepto trae una copia de la pestaña
  «Herramientas». Su botón «🧠 Refinar con IA» abría el panel del primer concepto de
  la lista, y lo refinado se guardaba en la glosa del último analizado. «Validar»,
  «Versiones» y «Guardar como Gold» también trabajaban con la glosa del último. Ahora
  «Refinar» lleva al panel del propio concepto, y los demás trabajan con la glosa del
  concepto donde se hizo clic.
- **Lo que encontró la prueba en el navegador de verdad.** Se corrió el flujo entero
  con clics, contra el motor de prueba. Con una glosa de tarifa sin la fecha del
  servicio, el escrito corregido a mano seguía NO LISTO por dos razones:
  - el recuadro «EL ESCRITO AFIRMA EL CONTRATO O SU TARIFA SIN LA FECHA DEL SERVICIO»
    no se volvía a mirar, y seguía citando la frase del escrito de antes. Ahora se
    vuelve a mirar, igual que «LA RESPUESTA DE TARIFA NO TRAE UNA SOLA CIFRA»;
  - la revisión de citas leía el dictamen entero, recuadros incluidos. La frase que
    cita el recuadro salía como «cita literal falsa», un hallazgo GRAVE que nadie podía
    quitar. Ahora lee solo el escrito del hospital, como el análisis.

  Con los dos arreglos: el escrito bueno queda LISTO, el que acepta queda NO LISTO y,
  al corregirlo otra vez, vuelve a LISTO. No hubo ningún error de JavaScript.
- **Las glosas de ARL y aseguradoras se contestan desde el chat (PRI-28).** Yesid, en
  medio del trabajo: «hay glosas que son de arl osea aseguradoras esas vamos
  analizarlas desde aca y damos respuesta desde aca ya qque esas no se van a mandar
  por el motor». Quedó en el registro, junto a PRI-27.

#### PENDIENTE
- **SURA ARL HUS0000574652 ($ 263.500) vence el 27-11.** Se contesta desde el chat
  (PRI-28). Sus tres conceptos son CL: la observación ($ 210.100) y dos VDRL
  ($ 26.700 cada una). La respuesta la dan las médicas (MG-26), y falta el trámite de
  DGH con su respuesta: el del 25-11 no quedó en el repositorio.
- Que Yesid confirme lo que propuso Claude en P-256: qué frenos se vuelven a mirar,
  qué pasa con los avisos del análisis, el primer escrito de los de varios códigos y
  el texto que no se vuelve HTML. También lo de PRI-28: la respuesta en Word con el
  membrete de SINAC y, en las CL, la de la médica.
- La guía en Word (`docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.docx`) no se volvió a sacar.
  La guía en texto (`.md`) sí trae los dos botones.
- P-260 (la sugerencia de la mesa de conciliación) sigue sin decidir.

#### LO QUE SIGUE
- SURA ARL HUS0000574652, desde el chat, apenas llegue la respuesta de la médica.
- FOMAG HUS0000580849 ($ 117.300), que también vence el 27-11.
- HUS0000576192: el «Texto de la glosa» completo del concepto 23 (tramadol).

#### CHANGELOG
- `app/services/escrito_cambiado.py` (nuevo): `revisar()`, la revisión del escrito
  cambiado sin el análisis; `guardar_el_veredicto()`, con la huella del escrito nuevo y
  el origen («REFINAR» o «A_MANO»); `lo_que_dice()`, lo que necesita la pantalla
  (incluida la revisión de citas nueva).
- `app/api/routers/glosas.py`:
  - `POST /glosas/{id}/refinar` pasa lo de la IA por `revisar()` y guarda su
    veredicto;
  - nuevos `GET` y `POST /glosas/{id}/escrito-a-mano`: el texto, cuántos escritos
    trae el dictamen y el guardado sin IA, con la versión «A_MANO», la Auditoría
    «CORREGIR_A_MANO» y los gemelos del grupo (MG-24).
- `app/services/escrito_del_dictamen.py`: `cambiar_el_escrito(..., nota, escapar)`,
  `NOTA_CORREGIDO_A_MANO` y `cuantos_escritos()`.
- `app/services/glosa_service.py`: los recuadros de cinco frenos pasan a funciones
  (`recuadro_niega_el_cobro_doble`, `recuadro_niega_la_diferencia`,
  `recuadro_frase_ordenada`, `recuadro_contrato_sin_fecha`,
  `recuadro_tarifa_sin_una_cifra`), con el mismo HTML de antes, para que el análisis
  y la revisión pongan el mismo. No hay red nueva: ninguno reescribe el texto.
- `app/utils/html_a_texto.py`: `quitar_recuadros_con_marcas()`. Nunca quita el
  escrito, ni el `<div>` que cambian «Refinar» y «Corregir a mano».
- `static/index.html`: el botón y el editor en los cuatro sitios;
  `pintarVeredictoDelCambio`, `despuesDelCambio`, `_loteDespuesDelCambio`,
  `_loteVeredictoAlDia`; `renderResult(d, destino)`; el «Refinar» de la copia del lote;
  `CURRENT_GLOSA_ID` en el clic de cada concepto.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` y `docs/DECISIONES_DEL_AUDITOR.md` (P-256
  resuelta, PRI-28 nueva).
- Pruebas nuevas:
  - `tests/test_services/test_escrito_cambiado.py` (34);
  - `tests/test_api/test_corregir_a_mano_y_refinar_con_frenos.py` (17, con el motor
    de verdad y la IA reemplazada);
  - `tests/test_frontend/test_corregir_a_mano_en_pantalla.py` (26, las funciones de
    la página corridas con Node);
  - `tests/test_frontend/test_corregir_a_mano_en_el_navegador.py` (5, en Chromium,
    con clics).
- Pruebas ajustadas: `test_un_concepto_no_contesta_la_glosa_de_otro.py` (la firma
  de `renderResult`) y `test_el_lote_espera_al_servidor.py` (el oyente del clic es
  más largo).
