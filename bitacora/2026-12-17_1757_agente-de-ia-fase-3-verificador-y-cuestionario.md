### Agente de IA, Fase 3: el verificador del borrador y el cuestionario de lo que falta (17-12)

Cuarta fase del prompt maestro del agente (G-80), encima de la Fase 2. Lo que cambia para
el área:

- **Un borrador con problemas ya no pasa como bueno.** Antes de guardarlo, el agente lo
  revisa con reglas fijas (sin IA) y separa:
  - lo que **impide liberarlo**: que el motor lo haya calificado NO LISTO, que cite un
    artículo que no existe, que diga mal el valor objetado o que acepte plata;
  - lo que **hay que mirar**: cifras que no salen de la glosa, un número de documento o
    de teléfono, o un escrito sin citas con página en una causal que se prueba con la
    historia clínica.
  El borrador igual queda en la bandeja de aprobación para que la persona lo corrija,
  pero la nota empieza por **«NO LIBERAR TODAVÍA»** y la respuesta dice qué corregir.
- **El agente nunca deja plata aceptada (MG-25).** Si el análisis trae algo aceptado que
  no estaba, el agente deja lo de antes y lo dice.
- **Lo que falta sale como cuestionario numerado**, primero lo que bloquea. El auditor lo
  contesta (por ejemplo: «ya subí la historia clínica al servidor») y el agente vuelve a
  preparar la glosa enseguida, sin esperar las 24 horas de «siguiente». Las notas del
  auditor se guardan sin rutas y sin el nombre del paciente.

Lo que no se hizo, a propósito (lo propuso Claude): **reparar el borrador solo**, con otra
llamada a la IA. Cuesta en cada glosa, y ese gasto lo decide Yesid. Por ahora el borrador
con bloqueos queda para que la persona lo corrija con «Corregir a mano».

#### PENDIENTE

- Que Yesid diga si quiere reparaciones automáticas (una llamada más a la IA por glosa
  con bloqueos) o si se quedan a mano.
- Probar con glosas reales en el PC cuando las fases estén fusionadas.

#### LO QUE SIGUE

- Fase 4: la aprobación humana con huella y una clave de un solo uso, preparar el paquete
  de radicación con su lista de chequeo (sin radicar), y radicar solo con aprobación
  válida y por el camino que ya existe; si no es seguro, decir el paso a mano.

#### CHANGELOG

- `app/services/agente/verificador.py` (nuevo): bloqueos y advertencias del borrador.
- `app/services/agente/faltantes.py` (nuevo): `responder` (ESPERANDO_DATOS → OMITIDO,
  respuestas saneadas, sin la espera de 24 horas, y vuelve a preparar).
- `app/api/routers/agente_trabajos.py`: `POST /agente/trabajos/{id}/responder-faltantes`
  (cupo de IA); `app/core/por_detras.py`: la ruta corre siempre por detrás.
- `orquestador.py`: el verificador antes de guardar; `_guardar_borrador` no sube lo
  aceptado (MG-25); la nota con «NO LIBERAR TODAVÍA».
- `informe.py`: bloqueos y advertencias en lo que falta, `borrador_listo` y el
  `cuestionario`; `modelos.ResultadoAgente.cuestionario`.
- Pruebas: `tests/test_services/test_agente_fase3_verificador.py` (12).
