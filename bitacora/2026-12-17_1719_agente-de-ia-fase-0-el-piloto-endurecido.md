### Agente de IA, Fase 0: el piloto de la bandeja endurecido (17-12)

Yesid subió dos documentos el 17-12: el prompt maestro del agente de IA del motor
(`PROMPT_AGENTE_IA_MOTOR.docx`) y la auditoría del piloto del agente de bandeja, el del
PR #1547 (`Auditoria_Piloto_Agente_Bandeja_2026-12-17.docx`). Su orden fue: «AHORA VAMOS
A TRABAJAR EN ESTO SIN PARA SIN QUE ME DIGA FUSIONE ESTE PR PARA AVANZAR NADA DE ESO
TENEMOS HASTA EL 23 PARA DEJAR TODO ESTO AL DIA» (G-80 en el registro de decisiones).

La auditoría encontró once fallas del piloto (A1 a A11). Tres eran graves: si el motor no
escribía un escrito de verdad, la glosa quedaba con el letrero y el código RE9901; el
re-análisis guardaba la glosa como RESPONDIDA antes de que el piloto la corrigiera; y si
el servidor de soportes no contestaba, el piloto llamaba a la IA como si la factura no
tuviera soportes. La Fase 0 las cierra todas. Lo que cambia para el área:

- **El piloto no guarda nada hasta el final.** El re-análisis ahora tiene un «modo
  borrador» en el que escribe sin guardar. El agente guarda todo de una vez o no guarda
  nada. Si el motor no deja un escrito de verdad, o algo falla, la glosa queda
  exactamente como estaba, campo por campo.
- **No pisa a nadie.** Si una persona toca la glosa mientras la IA piensa (escribe a mano,
  la radica, cambia el flujo), el agente no guarda su borrador y lo dice
  («cambio_durante_el_analisis»).
- **Sin soportes no hay IA.** Si el índice de soportes se está armando, si el motor no
  alcanza el servidor (como hoy, con la contraseña vencida), si el índice está vacío o si
  la factura no tiene ningún soporte, el agente no llama a la IA y lo dice.
- **La calificación del motor no se esconde.** Un borrador NO LISTO queda para revisión,
  pero la nota, la bitácora (riesgo alto) y la respuesta lo dicen.
- **El código de respuesta ya no cuenta como «la entidad ya decidió».** Antes, una glosa
  con un RE9901 de un intento fallido quedaba por fuera del agente para siempre.
- **«Siguiente» no gasta IA dos veces seguidas en la misma glosa.** Si el motor no
  escribió nada, o la factura no tiene soportes, esa glosa espera 24 horas antes de
  volver a salir en «siguiente» (lo propuso Claude). Pedida por su número, no espera.
- **La nota que ya tenía la glosa se conserva.** La del agente va primero y la de antes
  después.
- **Un trabajo por glosa, también entre procesos.** La tabla nueva `agente_trabajos` lleva
  cada trabajo con su estado. Si otro trabajo ya tiene la glosa, «siguiente» pasa a la
  siguiente. Si el motor se reinicia a mitad, el trabajo caído se cierra solo a los 45
  minutos.
- Los registros del motor ya no copian el texto de los errores, que podía traer rutas o
  nombres de archivo; dicen solo qué tipo de error fue.

Lo que NO cambia: el piloto sigue sin enviar correos, sin radicar y sin dejar nada
RESPONDIDA. La decisión final sigue siendo de una persona.

La guía de la prueba en el PC (`docs/GUIA_PRUEBA_PILOTO_AGENTE_BANDEJA.md`) quedó al día:
el piloto ya está fusionado, un solo trabajo pesado por persona, comparar también lo
aceptado y el código de respuesta antes y después, y los resultados nuevos.

#### PENDIENTE

- Probar el piloto endurecido con una glosa real en el PC, con la guía, cuando este PR
  esté fusionado y desplegado. Hoy el servidor de soportes contesta «Expiró la contraseña
  para esta cuenta»; con eso el agente dirá `soportes_no_disponibles` y no llamará a la
  IA, que es lo correcto. Primero hay que renovar esa contraseña (sistemas).

#### LO QUE SIGUE

- Fase 1 del prompt maestro (núcleo del agente): las herramientas de lectura de la
  glosa, la factura, el expediente y los soportes, con su registro, permisos y tiempos;
  el planificador y el ejecutor. Va en su propia rama, encima de esta (G-80).

#### CHANGELOG

- `app/services/agente/` (nuevo): `config.py` (modo `AGENTE_MODO`, topes),
  `estado.py` (los 15 estados del trabajo y sus transiciones), `modelos.py` (contratos
  Pydantic), `huella.py` (retrato, huella y `bloquear_y_comparar`), `repositorio.py`
  (reclamación atómica, cierre, bitácora con JSON siempre válido) y `orquestador.py` (el
  caso de uso). `app/services/agente_bandeja.py` queda como fachada con los mismos nombres.
- `app/models/db.py` + `alembic/versions/agente_trabajos_17122026_agente_trabajos.py`:
  tabla `agente_trabajos` con el índice único parcial `ux_agente_trabajos_glosa_activa`
  (una fila activa por glosa). La migración mira antes de crear; su `downgrade` no borra
  la tabla (la prueba del esquema exige que bajar hasta la base deje igual lo del modelo).
- `app/api/routers/glosas.py`: `_reanalizar_impl(..., modo_borrador=False)` y
  `_reanalizar_guardar_el_escrito(..., modo_borrador)`, que es obligatorio en esta última
  (la regla de las funciones partidas: quien la llama dice si es borrador). En borrador no cambia el
  estado, no hace commit, ni versión, ni auditoría.
- `app/services/bandeja_glosas.py`: `soportes_de` devuelve `estado_indice` (`listo`,
  `construyendo`, `sin_servidor`, `sin_indice`, `sin_factura`, `error`).
- `app/api/routers/agente_bandeja.py`: sin el `request` que no se usaba; la ruta le pasa el
  id al servicio; el cupo de IA, explicado.
- `app/services/expediente.py`: rótulo de la versión `AGENTE_BORRADOR`.
- Pruebas: `tests/test_services/test_agente_fase0_auditoria.py` (45, una o más por
  hallazgo, sobre SQLite en archivo con dos conexiones); las del piloto, al día con el
  modo borrador (`test_agente_bandeja.py`, `test_agente_bandeja_piloto.py`).
- Docs: `docs/PLAN_AGENTE_BANDEJA.md` (sección «Fase 0»),
  `docs/GUIA_PRUEBA_PILOTO_AGENTE_BANDEJA.md`, G-80 en `docs/DECISIONES_DEL_AUDITOR.md`.
