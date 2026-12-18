### Agente de IA, Fase 1: el núcleo del agente (17-12)

Segunda fase del prompt maestro del agente (G-80), encima de la Fase 0. El agente ya no
es un solo bloque de código: trabaja por pasos, cada paso es una «herramienta» con nombre,
y todo queda anotado. Lo que cambia para el área:

- **Cada trabajo deja su rastro completo.** Qué leyó (la glosa, los servicios glosados, lo
  que alega la entidad, los soportes), cuánto tardó cada cosa y si algo falló. Se ve con
  `GET /agente/trabajos/{número}`, aunque el motor se haya reiniciado.
- **Las pruebas quedan guardadas, con su fuente.** Lo que objeta la entidad y por cuánto;
  si los conceptos suman lo que dice la glosa (y si no cuadran, lo dice); qué documentos
  tiene la factura en el servidor; y lo que el escrito cita de los soportes, con página,
  diciendo si el motor lo halló o no en el PDF. Se ve con
  `GET /agente/trabajos/{número}/evidencias`. Nunca el nombre del paciente ni el nombre de
  un archivo: si una cita lo nombra, no se guarda.
- **El plan sale antes que la IA, y sin IA.** Si a la glosa le falta lo mínimo (el código
  de causal, el texto de la entidad o el valor), el agente no gasta IA y dice qué falta y
  dónde se consigue. También dice qué soporte pide la causal y si está en el índice; si
  no está, avisa (todavía no frena: eso es de la Fase 3).
- **La respuesta para Cartera es una sola**, en español claro: qué se revisó, qué se
  encontró, qué falta, el estado del borrador, qué sigue y «No se envió ni se radicó
  nada».
- **El agente solo puede hacer lo que tiene en su lista.** Hay una sola herramienta que
  escribe en la glosa (dejar el borrador en la bandeja de aprobación). Enviar correos,
  radicar, dejar la glosa RESPONDIDA, cerrar o reasignar glosas no existen como
  herramientas, y una prueba revisa que el paquete del agente ni los nombre.
- Un tope de pasos por trabajo: sin vueltas sin fin.

Lo que NO cambia: el agente sigue sin enviar, sin radicar y sin dejar nada RESPONDIDA. La
procedencia de la glosa (si la entidad tiene o no razón) todavía no la dice: es la Fase 2.

De paso, el 18-12: **una prueba del robot del SIMED que dependía del reloj.** La batería de
esta fase salió ROJA por una sola prueba, que no es del agente:
`test_con_la_subida_de_antes_sale_el_mensaje_del_trabajo_76`. Ya había fallado el 17-12 en la
batería de la Fase 0. La prueba imitaba un cargador que arranca 1,2 segundos tarde. Con la
máquina ocupada por la batería, el robot puso el archivo después de esos 1,2 segundos. Para
entonces el cargador ya escuchaba, y la subida salió bien cuando la prueba esperaba la
falla del trabajo #76. Lo dice la misma falla: la función devolvió vacío, y eso solo
pasa si el botón se dejó oprimir. Ahora el cargador de mentiras despierta con el primer
archivo que le ponen. Ese archivo no le llega y el segundo sí, que es lo mismo que pasó en
el PC, sin depender de la hora. La otra prueba del cargador tardío tenía la misma carrera y
quedó igual. Las 10 pasan, también con la máquina cargada a propósito.

#### PENDIENTE

- Probar el flujo completo con una glosa real en el PC (criterio de salida de la Fase 1),
  cuando esta fase y la 0 estén fusionadas. Las pruebas de aquí usan datos armados.

#### LO QUE SIGUE

- Fase 2: la procedencia de la glosa y los argumentos (contrato, tarifa, normas vigentes
  a la fecha de atención, precedentes), cada uno con su evidencia. Ojo con MG-25: el
  agente puede decir que una glosa parece procedente, pero no acepta nada ni propone
  aceptar; eso lo decide Yesid.

#### CHANGELOG

- `app/models/db.py` + `alembic/versions/agente_nucleo_17122026_pasos_y_evidencias.py`:
  tablas `agente_pasos` y `agente_evidencias` (mira antes de crear; `downgrade` sin efecto,
  como la de la Fase 0).
- `app/services/agente/herramientas.py` (nuevo): el registro (efecto `lectura`,
  `borrador` o `escritura`; nombres prohibidos que no se registran nunca) y las
  herramientas `leer_glosa`, `leer_factura`, `analizar_motivo_eps`, `redactar_dictamen`
  (el re-análisis en modo borrador) y `validar_dictamen`. `revisar_soportes` y
  `guardar_borrador` se registran en el orquestador.
- `app/services/agente/ejecutor.py` (nuevo): solo herramientas registradas, la de
  escritura con permiso, tope de pasos (`config.TOPE_PASOS = 12`), tiempo máximo para las
  asíncronas, reintento de las lecturas, y cada paso con huella y resumen sin textos.
- `app/services/agente/evidencia.py`, `planificador.py`, `informe.py`, `privacidad.py`,
  `consulta.py` (nuevos).
- `app/services/agente/orquestador.py`: el flujo por el ejecutor (Etapas 0 a 8 de la
  sección 8), el desenlace `datos_insuficientes` y el resultado `resultado` en la
  respuesta. Los nombres de antes siguen igual.
- `app/api/routers/agente_trabajos.py` (nuevo) y su registro en `app/arranque/rutas.py`.
- Pruebas: `tests/test_services/test_agente_fase1_nucleo.py`,
  `tests/test_api/test_agente_trabajos.py`.
- `tests/test_tools/test_simed_sube_el_pdf.py` (18-12): el cargador «tarde» ya no es
  `setTimeout(iniciar, 1200)` sino `_ARRANCA_TARDE` (despierta con el primer `change`
  del campo, `{once: true}`). Ninguna prueba depende ya de esos 1,2 s.
