### El motor envía aunque el escrito esté NO LISTO, si el gestor lo decide (HUS0000578311, 17-12)

**Qué pasó.** La HUS0000578311 de FAMISANAR ($ 47.875.403) vencía el 17-12.
- «Analizar todos» ya había contestado sus 129 conceptos (882 renglones), con $ 0 aceptado y
  RE9901 en todos. El PDF radicable que bajó Yesid lo comprueba: no trae conceptos sin
  responder ni avisos internos.
- Algunos escritos quedaron NO LISTO, y en «Marcar radicada» el botón «Enviar a FAMISANAR»
  estaba apagado.
- Yesid decidió enviarla así: «SI ESTAN MAL QUE ESTE MAL ESA MERDA ASI LAS VOY A ENVIAR».
- Claude le dijo que copiara el correo y lo enviara él. Yesid: «QUE HP LE DIJE DE LOS PUTOS
  CAMINOS FACILES». El que envía es el motor (G-79).

**El arreglo** (lo propuso Claude):
- Con el escrito NO LISTO, la ventana trae «Enviar igual a <entidad>».
  - Antes de enviar pregunta, y dice que queda anotado que fue decisión del gestor.
  - El motor envía, la deja radicada con el GI y arma la carpeta del GI, como siempre.
- La radicación dice «Se envió con el escrito NO LISTO PARA RADICAR por decisión de …», con
  el motivo. La auditoría guarda `ENVIADA_NO_LISTA_POR_DECISION_DEL_GESTOR`.
- Solo salta ese freno. Siguen frenando:
  - el borrador del piloto sin liberar;
  - las direcciones de la ficha que Cartera no ha confirmado (P-264);
  - lo ya radicado o ya enviado.
- Sin la decisión del gestor, el NO LISTO frena igual que antes. Ahora el mensaje dice que
  se puede enviar igual.

Archivos:
- `app/services/envio_de_la_respuesta.py`: `aunque_no_listo` en `enviar_la_respuesta`,
  `_enviar` y `_lo_que_la_frena`.
- `app/api/routers/glosas.py`: `EnviarCorreoInput.aunque_no_listo`.
- `static/v2/v2-bandeja.js`: el botón y lo que manda.

**Comprobado.** Hay 6 pruebas nuevas en
`tests/test_services/test_enviar_igual_aunque_no_este_listo.py`:
- sale y queda anotado;
- sin la decisión sigue frenando;
- no salta el borrador ni lo ya radicado;
- un escrito LISTO no dice que salió NO LISTO;
- la ventana trae el botón y lo pide al servidor.

Con ellas pasan 553 de las cercanas: envío, un correo por GI, control de envíos, «Marcar
radicada» por su canal y calidad.

También quedaron en `docs/DECISIONES_DEL_AUDITOR.md`:
- la G-78 (nada de recuadros con preguntas y botones);
- la G-79.

#### PENDIENTE
- En el PC, después de fusionar: `autodeploy_motor_local.cmd YA`. Después, en la
  HUS0000578311: «Marcar radicada» → GI de FAMISANAR → «Enviar igual a FAMISANAR».

#### LO QUE SIGUE
- Ver por qué quedaron NO LISTO los escritos de la HUS0000578311 («Por qué este veredicto»
  en la ficha), para que el motor no frene escritos buenos.

#### CHANGELOG
- `app/services/envio_de_la_respuesta.py`, `app/api/routers/glosas.py`,
  `static/v2/v2-bandeja.js`: el envío por decisión del gestor (G-79).
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: «Enviar igual a …».
- `docs/DECISIONES_DEL_AUDITOR.md`: G-78 y G-79.
- `tests/test_services/test_enviar_igual_aunque_no_este_listo.py`: 6 pruebas.
