### Agente de IA, Fase 4: la aprobación humana y la radicación asistida (17-12)

Quinta fase del prompt maestro del agente (G-80), encima de la Fase 3. Lo que cambia para
el área:

- **Aprobar es ver y decir sí, con lo que se vio.** La pantalla del trabajo muestra el
  escrito completo, lo que dice el verificador en ese momento y lo que falta. Al aprobar,
  el motor comprueba que el escrito sigue siendo el mismo que se vio (una huella del
  texto, el código de respuesta y lo aceptado). Si alguien lo cambió, aunque sea una
  letra, pide volver a mirarlo.
- **La aprobación da una clave de un solo uso que vence en 10 minutos.** Sirve para una
  sola cosa (liberar o radicar), solo a quien aprobó y solo con ese mismo escrito. El
  motor no guarda la clave, solo su huella.
- **Liberar y rechazar usan los clics de siempre.** Liberar es el mismo botón de la
  bandeja de borradores: la glosa queda RESPONDIDA a nombre de quien aprobó. Rechazar
  pide el motivo y devuelve la glosa a revisión manual. Si el verificador frena el
  escrito, se puede aprobar igual (G-79), y queda escrito que fue así.
- **Preparar la radicación no radica.** Hace la lista de chequeo con los escudos de
  siempre (escrito real, frenos de calidad de hoy, liberada por una persona, renglones
  del robot, que no esté ya radicada) y arma el PDF radicable para comprobarlo. Si todo
  pasa, el trabajo queda «listo para radicar».
- **Radicar va por el mismo robot de «Marcar radicada», con el GI del día.** Solo pasa en
  modo completo y en las entidades donde el robot escribe la respuesta (FOMAG, SIMED,
  DUSAKAWI, GENESIS), una glosa por vez. En el modo de siempre (asistido) o en otra
  entidad, el agente dice «no disponible» y da los pasos exactos de «Marcar radicada».
  Cuando la entidad ya la tiene radicada, «Seguimiento» cierra el trabajo con el número
  y el comprobante.

Lo propuso Claude: los 10 minutos de la clave; que solo se apruebe el último trabajo de
cada glosa; y que el agente no ofrezca enviar correos, porque el correo sale de
«Marcar radicada» con el GI que da una persona.

#### PENDIENTE

- Decidir si en el PC se prende el modo completo (`AGENTE_MODO=completo`). Mientras no,
  el agente prepara todo y la radicación la hace una persona.
- Probar con glosas reales en el PC cuando las fases estén fusionadas.
- Que Yesid diga si quiere reparaciones automáticas (sigue pendiente de la Fase 3).

#### LO QUE SIGUE

- Fase 5: la pantalla sencilla para lanzar el agente, ver pasos, evidencia, faltantes y
  borrador, y aprobar; y las métricas sin datos de pacientes (tiempos, bloqueos,
  correcciones humanas).

#### CHANGELOG

- `app/models/db.py` y la migración `agente_aprobaciones_17122026`: la tabla
  `agente_aprobaciones` (acción, estado, quién, huella del contenido, huella del token,
  vencimiento, bloqueos a la vista, «Aprobar igual», motivo del rechazo y resultado).
- `app/services/agente/aprobacion.py` (nuevo): `huella_del_contenido`, `para_aprobar`,
  `aprobar`, `validar`, `consumir` (UPDATE condicionado), `usar`, `liberar`
  (`auto_pilot_worker.liberar`) y `rechazar` (`auto_pilot_worker.devolver`).
- `app/services/agente/radicacion.py` (nuevo): `por_donde`, `preparar` (lista de chequeo
  y PDF en memoria), `radicar` (`robot_desde_la_ventana.pedir_al_robot`, solo en modo
  completo) y `seguimiento` (RADICADO con el comprobante; OMITIDO si la radicaron por
  fuera).
- `verificador.revisar_ahora`: el verificador sobre lo guardado, para la aprobación.
- `estado.py`: ESPERANDO_APROBACION ↔ LISTO_PARA_RADICAR; `config.py`: los 10 minutos.
- `app/api/routers/agente_trabajos.py`: `GET …/aprobacion` y `POST …/aprobar`,
  `…/liberar`, `…/rechazar`, `…/preparar-radicacion`, `…/radicar`, `…/seguimiento`.
- Pruebas: `tests/test_services/test_agente_fase4_aprobacion.py` (17) y tres más en
  `tests/test_api/test_agente_trabajos.py` (usuario sin rol, errores en español).
