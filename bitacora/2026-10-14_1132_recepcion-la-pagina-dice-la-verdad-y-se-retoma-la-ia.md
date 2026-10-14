### Importar recepción: la página dice la verdad, el autodespliegue espera el lote y se puede retomar la IA (14-10)

Frente de las importaciones #11 a #13 de Yesid (14-10-2026). Rama
`wip/recep-pagina`.

Lo que estaba mal y cómo quedó:

- **«IA: 454/454 listas» era falso.** La lista de importaciones contaba como
  contestada cualquier glosa con algo escrito en el dictamen, y el importador
  deja ahí el letrero «Glosa importada desde recepción. Pendiente de
  análisis…». En la #12 había 41 glosas con el letrero. Ahora dice
  «IA: 413 con respuesta de 454 · 41 sin respuesta». El letrero se reconoce
  con los mismos patrones del rescate de las 6 a. m.
- **La hora salía cinco horas corrida** (3:17 p. m. para algo de las
  10:17 a. m.). Ahora sale en hora de Colombia.
- **Todas las importaciones desde el 09-09 se quedaban en «procesando…».**
  La causa: el lote de la IA corre dentro del motor, y el autodespliegue
  (que reinicia el motor de 3 a 17 veces al día) no lo veía cuando
  preguntaba si había trabajo en curso. Reiniciaba en pleno lote y nada lo
  retomaba. Ahora el lote queda anotado mientras corre y el autodespliegue
  espera, igual que espera un «Analizar» suelto. No se tocó el `.cmd`.
- **La insignia ya no dice «procesando…» siempre:** dice «IA trabajando…»
  si de verdad hay un lote corriendo; «✗ la IA se detuvo» si el motor se
  reinició y quedaron glosas sin respuesta; «✗ el correo no salió» si todas
  tienen respuesta pero el correo nunca se mandó.
- **Botón «🤖 Retomar la IA (N sin respuesta)».** Relanza en segundo plano
  las glosas que siguen con el letrero o sin dictamen. Antes de lanzar avisa
  que gasta créditos de la IA y cuánto puede tardar (40 s por glosa, de a 2
  a la vez). Si la importación sigue en LISTO, al terminar manda el correo
  como una importación normal; si ya se mandó, no lo repite. No toca glosas
  cerradas (aceptadas, conciliadas, radicadas en la EPS…) ni las que ya
  marcó un gestor como respondidas.

Cuánto puede demorarse un despliegue ahora: con un lote de 821 glosas que
vayan todas a la IA (40 s cada una, de a 2), el lote tarda unas 4 h 34 min.
El autodespliegue espera la primera hora por «hay gente trabajando», sigue
esperando hasta 3 horas porque hay un lote corriendo, y a las 3 horas aplica
igual (más hasta 3 minutos de espera final): el código nuevo puede llegar
con unas 3 h de retraso, y si ese código llegó cuando el lote empezaba, el
lote quedaría cortado hacia la glosa 540. Para eso está el botón. En la
práctica las extemporáneas y ratificadas no van a la IA (en la #12 sólo iban
42 de 454: unos 14 minutos).

#### PENDIENTE

- Pregunta para Yesid: ¿la IA debe retomarse sola al arrancar el motor en
  las importaciones que quedaron a medias (gasta créditos sin que nadie lo
  pida), o solo con el botón? Mientras tanto: solo con el botón.

#### LO QUE SIGUE

- Probar en el PC con la importación #12: debe decir 41 sin respuesta, y
  «Retomar la IA» debe contestarlas y mandar el correo.

#### CHANGELOG

- `app/services/lotes_recepcion.py` (nuevo): registro en memoria de los lotes
  de recepción en curso, cuenta del historial en una sola consulta, y
  `retomar_ia()`.
- `app/services/auto_responder_service.py`: `procesar_lote_y_enviar_excel`
  anota el lote con try/finally; la regla de «ya tiene respuesta» de
  `procesar_glosa_id` pasa a `dictamen_ya_es_respuesta()` (misma regla).
- `app/api/routers/glosas.py`: `_procesar_recepcion_bg` anota la importación
  desde que empieza; historial honesto con hora UTC; nueva ruta
  `POST /glosas/importar-recepcion/{id}/retomar-ia` (auditor o superior;
  404 / 409 / 0 pendientes).
- `app/api/routers/sistema.py`: `/sistema/ocupacion` suma los lotes en
  `analisis_en_curso` y los dice aparte en `lotes_recepcion_en_curso`.
- `static/importar-recepcion.html`: cuentas, insignias, botón y hora de
  Colombia.
- Pruebas: `tests/test_api/test_recepcion_la_pagina_dice_la_verdad.py`
  (26 pruebas; las 26 fallaban con 93ba422d).
