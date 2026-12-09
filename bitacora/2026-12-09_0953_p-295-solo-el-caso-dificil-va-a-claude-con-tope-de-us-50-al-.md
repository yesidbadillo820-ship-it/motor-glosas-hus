### P-295: solo el caso difícil va a Claude, con tope de US$ 50 al mes (09-12)

Yesid lo decidió el 09-12-2026 al contestar el informe de decisiones pendientes (G-73):
«P-295: c). El gate sigue revisando y solo el caso de verdad difícil va a Claude (PN-44).
Mientras se construye, la bandera se queda encendida, con tope de gasto de Anthropic en
US$ 50 al mes. Que la medición diga en qué glosa salió cada cita frenada.» Rama
`opencode/p295-gate-sin-claude-salvo-lo-dificil`, PR en borrador contra `motor-glosas`.

**1. El control de calidad sigue revisando todo, pero ya no escoge la IA.** Hasta hoy,
con la bandera encendida, el control de calidad mandaba primero a Claude (la IA de pago)
toda glosa de FAMISANAR, POSITIVA, FOMAG, SUMIMEDICAL, la PPL, la Policía y las Fuerzas
Militares, y la de las demás desde $ 1 millón, ratificada o extemporánea, con dos
códigos o más, sin código o larga. Y en su segundo intento también iba a Claude lo que
el primero no pasó. En la semana de prueba fueron 73 llamadas y US$ 7, donde antes no
había ninguna. Ahora escribe la IA de siempre (Groq) en los tres intentos, y a Claude va
solo lo que ya iba sin la bandera:
- lo que el análisis marca como caso difícil: desde $ 10 millones, dos soportes o más
  con $ 5 millones o más, tres códigos o más, un texto de más de 4.000 letras o una
  palabra como «trasplante» o «tutela»;
- lo que el administrador pide con «IA de pago».

**2. Tope de US$ 50 al mes para Claude.** Antes de cada llamada a Claude se suma lo
gastado desde el primer día del mes, en hora de Bogotá. Con el tope alcanzado, la
llamada no sale:
- el análisis sigue con la IA gratis;
- «IA de pago» no se lanza, y dice por qué y que no se gastó nada;
- Diagnóstico → «Gasto de la IA» muestra cuánto va del mes y si ya se llegó.

El tope se cambia con `TOPE_CLAUDE_USD_MES` en el `.env` del PC, y con 0 no sale ninguna
llamada. De paso se arregló la cuenta: hasta hoy solo quedaba anotada la llamada
principal del análisis. No quedaban la respuesta cortada que se vuelve a pedir, la
lectura de los PDF, las herramientas, el asistente, el auditor forense, los extractores
de contratos ni las pruebas de Diagnóstico. Ahora las anota todas el punto único por
donde el motor habla con Claude, así que la suma del mes es la de verdad.

**3. En qué glosa salió cada cita frenada.** `MEDIR_QUALITY_GATE.cmd` lo dice debajo de
la lista de citas inválidas: la factura, el código, la entidad y el número de la
grabación, para poder revisarla. Desde hoy la grabación de cada análisis guarda lo que
el control de calidad frenó en cada intento. Las grabaciones de antes solo traen las
citas que dejaron el escrito NO LISTO, que el recuadro del freno nombra. Por eso la
semana del 02-12 al 09-12 ya se puede revisar.

Pruebas: 23 nuevas del reparto, el tope, la cuenta, la «IA de pago» y Diagnóstico.
Además, 4 de la medición y la que ataba la frase de la medición de tiempos al reparto
viejo. Con el código de antes fallan 16 y la nueva no carga. Con el arreglo pasan todas.

#### PENDIENTE
- **Ver en el PC que el gasto baja.** Después de fusionar, correr
  `MEDIR_QUALITY_GATE.cmd` con unos días de análisis: las llamadas a Claude deben bajar a
  las del caso difícil. Ojo: la cifra de Claude puede subir un poco frente a la semana
  de prueba, porque ahora sí se anotan todas las llamadas (antes faltaban).
- **Revisar las citas frenadas de la semana del 02-12 al 09-12** con la lista nueva
  («En qué glosa salió cada cita frenada»). Así se ve si son normas inventadas o
  normas de verdad que le faltan al corpus; las 12 dudosas del informe están ahí.
- Marcar la casilla «P-295» de `PROYECTO.md` y el punto del registro cuando se fusionen
  este PR y el de G-73. La casilla y la marca nacen en el PR de G-73, y se dejaron así
  para que los dos no choquen.

#### LO QUE SIGUE
- En el PC, después de fusionar (PowerShell normal, sin administrador):
  `cd C:\motor-glosas\repo` y
  `.\tools\MEDIR_QUALITY_GATE.cmd --desde 2026-12-02 --hasta 2026-12-09`.
- Seguir con P-262: las 117 de PENDIENTES en Horus, cruzadas con el motor (solo lee).

#### CHANGELOG
- `app/services/gasto_de_claude.py` (nuevo): `tope_usd`, `inicio_del_mes`,
  `gastado_este_mes`, `estado_del_mes`, `tope_alcanzado`, `respuesta_de_tope` (402 sin
  salir a internet) y `anotar` (la fila de `ai_calls` de cada llamada que contesta).
- `app/services/anthropic_endpoint.py`: `postear_sync` y `postear_async` miran el tope
  antes y anotan el costo después; el cuerpo de siempre pasó a `_postear_sync` y
  `_postear_async`.
- `app/services/glosa_service.py`: `_log_metricas_anthropic` ya no escribe `ai_calls`
  (deja solo el renglón del registro); la escribe el punto único.
- `app/services/quality_gate_adapter.py`: `CADENA_DE_SIEMPRE` y `modelos_del_gate`. Sin
  `modelo_override_forzado`, los tres intentos van por la cadena de siempre. La corrida
  también se anota en la grabación.
- `app/services/quality_gate_recorder.py`: `razones_del_resultado`, de un solo sitio.
- `app/services/grabadora_glosas.py`: `Sesion.corridas_del_gate`,
  `anotar_corrida_del_gate` y `entradas["quality_gate"]` (la repetición no lo lee).
- `app/api/routers/analizar.py`: «IA de pago» con el tope alcanzado → 409 en claro.
- `app/api/routers/sistema.py` y `static/index.html`: `tope_del_mes` en
  `/sistema/metricas-ia/billing-forense` y `topeDelMesHtml` en Diagnóstico.
- `tools/medir_quality_gate.py`: `citas_del_recuadro`, `citas_frenadas_de`, `la_glosa` y
  `Medicion.glosas_por_cita`; en pantalla, 10 glosas por cita (todas en el JSON).
- `tools/medir_tiempos_de_analizar.py`: la frase del reparto dice que fue hasta el
  arreglo de P-295 (`ENTIDADES_QUE_EL_GATE_MANDABA_A_CLAUDE`).
- Pruebas: `tests/test_services/test_solo_lo_dificil_va_a_claude.py` (nueva);
  `tests/test_tools/test_medir_quality_gate.py` y
  `tests/test_tools/test_medir_tiempos_de_analizar.py` al día.
- Guías: `docs/QUALITY_GATE_F6.md` y `docs/TIEMPOS_DE_ANALIZAR.md`.
- Sin cambio en la base: no hay migración de Alembic.
