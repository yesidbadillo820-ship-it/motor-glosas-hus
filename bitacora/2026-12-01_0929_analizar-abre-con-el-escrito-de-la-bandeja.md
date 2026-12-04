### «Analizar» abre con el escrito de la Bandeja, y «Analizar todos» trae lo que ya está respondido (01-12)

**Lo que pasó.** Con la HUS0000577048 (PPL), Yesid abrió la glosa desde la Bandeja con
«Abrir en Analizar» y le salió el letrero «GLOSA REQUIERE SOPORTES — pendiente de
análisis con IA», con el botón «Analizar ahora». En la Bandeja la misma glosa salía
«Listo para radicar», con el escrito completo. Sus palabras: «SI YO YA LA TENGO
CONTESTADA PORQUE CUANDO SE ABRE EN ANALIZAR SALE SIN EL CONTENIDO QUE YA TRAE DESDE
BANDEJA DE GLOSAS».

**La causa.** La factura tiene una glosa «del libro» (la #9458) y seis conceptos. Las
respuestas, entre ellas los textos de la médica que se pegaron esa mañana, están en los
conceptos.
- La glosa del libro guardó como escrito propio el letrero de «requiere soportes»,
  porque pasa de $ 2 millones.
- La ficha de la Bandeja ya sabía que en ese caso el escrito es el de los conceptos
  (PN-82), y lo decía: «La glosa no tenía el escrito a la mano: este es el de los
  conceptos de la glosa».
- «Analizar» pintaba solo el escrito propio de la glosa, o sea el letrero.

**Arreglo 1: «Analizar» abre con el mismo escrito de la Bandeja.** Usa la misma regla de
la ficha, con el mismo código.
- Si la glosa del libro no tiene un escrito propio al día, pinta el de sus conceptos (o
  su última versión guardada) con el título «📜 Dictamen ya generado».
- Debajo dice de dónde salió: «este es el de los conceptos de la glosa, el mismo de la
  Bandeja».
- Ahí no se ofrece «✍ Corregir a mano», porque cada concepto se corrige en su renglón.
  Sí están «📋 Respuesta de DGH» y «Copiar texto».
- Lo guardado en la glosa no se toca: es solo lo que se ve al abrirla.

**Arreglo 2: «⚡ Analizar todos» trae lo que ya está respondido (MG-34).** Se le avisó a
Yesid que «Analizar todos» volvía a pasar por la IA los renglones con la respuesta de la
médica y la cambiaba por la suya. Contestó: «si, que analizar todos se salte los de la
medica PORQUE YA ESTA PERO QUE TRAIGA TODOS LOS CONCEPTOS DE LA BANDEJA DE UNA VEZ PARA
NO TENER QUE DAR VOLVER ANALIZAR A TODOS».
- Antes de empezar, el motor pregunta qué renglones tienen su respuesta guardada, la
  misma de la Bandeja (`POST /glosas/respuestas-guardadas`).
- Esos se traen como están, sin IA y con su veredicto. Quedan en el lote junto con los
  que se analizan, como en «Seguir con los que faltan».
- El aviso de antes dice cuántos se traen y cuántos se analizan.
- *Lo decidió Claude, y se le dijo a Yesid:*
  - se traen también las respuestas que ya había escrito la IA, no solo las de la
    médica;
  - se analiza un renglón al que el gestor le cambió la acción en la lista;
  - una respuesta sin veredicto guardado se califica al traerla, sin IA y sin guardar;
  - si el motor no alcanza a leer lo guardado, no analiza nada.
- Con la HUS0000577048, los 6 renglones se traen de una vez: no se gasta IA.

**Prueba.**
- `tests/test_api/test_analizar_abre_el_escrito_de_la_bandeja.py`: 5 pruebas, que fallan
  sin el arreglo 1. Con él pasaron también las 3.575 pruebas de la Bandeja, del
  contrato y de pantalla.
- `tests/test_services/test_respuestas_guardadas.py` y
  `tests/test_frontend/test_analizar_todos_trae_lo_respondido.py`: 13 pruebas, que fallan
  sin el arreglo 2. El lote corre en node, con el banco de las pruebas de MG-24.
- Los dos bancos que llaman «Analizar todos» simulan ahora la pregunta al servidor
  (`test_analizar_todos_una_vez_por_glosa.py`, `test_el_lote_como_tablero.py`).

**La revisión salió ROJO después de fusionar el #1342 (01-12, 10:14 a. m.).** Una sola
prueba, `test_matriz_permisos`: la ruta nueva `POST /glosas/respuestas-guardadas` pedía
solo haber entrado, sin decir qué rol la usa. Lleva ahora el mismo permiso que
`/analizar/copiar-al-grupo`, el otro paso de «Analizar todos» (auditor o superior).
- **Lo que costó.** Con la revisión en rojo, el autodespliegue no baja el código, y el
  motor del hospital siguió con el «Analizar todos» viejo. A las 10:12 a. m. Yesid lo
  oprimió en la HUS0000577048 y empezó a analizar los 6 con IA. Se le dijo que lo
  detuviera. Los renglones que alcanzó a analizar perdieron el texto de la médica: el
  de antes queda en sus versiones, y se vuelve a poner con «📋 Respuesta de DGH» y el
  trámite 197774.
- La lección: antes de decir «pruébelo», confirmar que la revisión de lo fusionado está
  en verde y que el autodespliegue ya lo bajó.

#### PENDIENTE
- **Volver a poner el texto de la médica** en los renglones de la HUS0000577048 que el
  «Analizar todos» viejo alcanzó a analizar, con «📋 Respuesta de DGH» y el trámite
  197774, cuando el motor tenga el código nuevo.
- **Verlo en el motor del hospital** con la HUS0000577048, después del autodespliegue:
  - abrirla desde la Bandeja: debe salir el escrito de los 6 conceptos;
  - «⚡ Analizar todos»: el aviso debe decir «6 ya tienen su respuesta guardada» y «No
    se analiza ninguno con IA».
- **Si Yesid quiere que las respuestas de la IA sí se vuelvan a analizar**, se cambia eso
  solo (MG-34).

#### LO QUE SIGUE
- La prueba de Yesid en el motor del hospital.

#### CHANGELOG
- `app/services/bandeja_glosas.py`: `escrito_de_la_ficha(db, glosa)`, que usa
  `_escrito_guardado`, la misma regla de la ficha.
- `app/api/routers/glosas.py` (`GET /glosas/{id}`) y `app/models/schemas.py`
  (`GlosaExpedienteOut`): `escrito_guardado` y `escrito_fuente`. El contrato pasa de 38 a
  40 campos (`tests/test_api/test_contratos_de_respuesta.py`).
- `app/services/respuesta_del_concepto.py`: `respuestas_guardadas(db, concepto_ids)`.
- `app/api/routers/glosas.py`: `POST /glosas/respuestas-guardadas`
  (`RespuestasGuardadasIn` / `RespuestasGuardadasOut`, hasta 5.000 conceptos).
- `static/index.html`:
  - `responderGlosa` pinta `escrito_guardado` cuando viene `escrito_fuente`;
  - `_respuestaDGHAlDia` vuelve a leer ese escrito después de guardar desde la tarjeta;
  - `responderTodosLosConceptos` pasa a `async`. Nuevas: `_loteRespuestasGuardadas`,
    `_lotePartir`, `_loteCambioLaAccion`, `_loteItemGuardado` y `_loteEstadoGuardado`;
  - el lote cuenta lo que faltaba de lo traído (`r.faltan`) y dice cuántos se trajeron.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` y `docs/DECISIONES_DEL_AUDITOR.md` (MG-34).
