### La Fase 1 de la auditoría: el contrato de «analizar» y el piso de cobertura (07-12)

**07-12-2026, en la noche.** Es del frente del Motor de Glosas: el plan de la auditoría que
hizo Yesid esa mañana (P-311, `docs/AUDITORIA_DEL_MOTOR_07122026.md`). En la tarde se le
entregó el PR #1444 y se le dijo que lo que quedaba necesitaba su decisión o el PC, y que
la Fase 1 arrancaba cuando él dijera dónde entra el plan. Contestó: «Sigue». Claude lo
entendió como seguir con lo pendiente sin parar (G-71) e hizo la Fase 1. Dónde entra el
plan frente a F14 sigue siendo de él: F14 necesita el PC, y esta fase no la estorba.

**Qué es la Fase 1.** «La red de seguridad del dictamen»: antes de partir `analizar`
(Fase 2), que haya pruebas que avisen si algo cambia sin querer.

- **1.1, los casos de oro:** ya existían. El juego dorado, con 347 papeles reales, corre en
  cada batería.
- **1.2, congelar lo que entra y lo que sale de `analizar`:** hecho. La herramienta
  `tools/contrato_de_analizar.py` saca del código el contrato completo, y
  `tests/golden/contrato_de_analizar.json` lo guarda:
  - los campos que manda la pantalla a «Analizar» (el formulario de `/analizar` y de
    `/analizar/async`), con su tipo, si son obligatorios y su valor por defecto;
  - `GlosaInput`, con los límites (los 50.000 caracteres del texto de la glosa) y las
    reglas que limpian lo que entra;
  - la firma de `GlosaService.analizar`;
  - `GlosaResult`, lo que devuelve;
  - la forma de la respuesta real de siete análisis de ensayo, con la IA reemplazada por un
    texto fijo. Ahí se ven las llaves de cada recuadro (`confianza`, `auto_pilot`,
    `evidencia_soportes`…), que el código declara como un diccionario suelto. Solo la
    forma, nunca los valores: el archivo no lleva nada de un escrito ni de un paciente.

  La prueba `tests/test_api/test_el_contrato_de_analizar.py` compara en cada batería. Si
  algo cambia, dice qué campo y cómo se vuelve a grabar cuando el cambio es a propósito
  (`python tools/contrato_de_analizar.py --grabar`). Comprueba además que cada uno de los
  17 campos que la pantalla le manda a «Analizar» lo reciba la ruta: FastAPI bota en
  silencio el que no conoce.
- **1.3, la cobertura de `glosa_service.py` con un umbral que no baje:** hecho. El gate del
  contenedor (`bash scripts/verificar.sh`) corre la batería midiendo ese archivo, y
  `tools/piso_de_cobertura.py` compara con el piso guardado en
  `tests/golden/piso_de_cobertura.json`. Si baja, el gate sale ROJO. El piso solo sube
  (`--subir`), y queda 0,3 puntos por debajo de lo medido, porque hay renglones que una
  prueba recorre o no según la fecha del día.
  - Arrancó en 87,3 % (la línea base de la Fase 0, 87,7 %, menos el margen). Medido esta
    noche: 87,70 % (7.129 de 8.129 renglones), igual que la línea base, así que el
    piso se queda en 87,3 %.
  - Lo que cuesta: en los 313 archivos de pruebas de servicios que más usan
    `glosa_service.py` (9.983 pruebas), de 155 s a 191 s. En la batería completa,
    en el mismo contenedor y el mismo commit, de 20 min 46 s sin medir a 24 min 5 s midiendo: 3 min 19 s más (16 %).
  - **El gate del PC (`tools\VERIFICAR.cmd`) no la mide.** OpenCode le da 20 minutos a ese
    gate y medir lo alarga; además, en Windows se saltan otras pruebas y el número no
    sería el mismo. *Lo propuso Claude*; si Yesid la quiere también en el PC, lo decide él
    (P-311, punto 5). El encabezado del .cmd lo dice.

**Cómo se probó.**

- Se dañó a propósito el contrato de cinco maneras, y la prueba lo notó las cinco:
  - un campo de `GlosaResult` con otro nombre;
  - el tope del texto de la glosa en 5.000;
  - la ruta asíncrona sin `concepto_id`;
  - una llave del recuadro de riesgo con otro nombre;
  - una regla de `GlosaInput` quitada.
- Con el piso, otras cinco, y también las notaron las pruebas:
  - el gate sin medir;
  - el gate sin comparar;
  - una baja que no frena;
  - un `--subir` que baja el piso;
  - el gate del PC sin su nota.
- La prueba del contrato corrió estable: tres veces en paralelo, y junto con las otras
  que corren el motor de verdad.
- La prueba que corre el gate en una carpeta aparte
  (`tests/test_tools/test_verificar_prepara_herramientas.py`) ahora conoce el paso nuevo,
  con tres casos: que mida y compare, que salga ROJO si bajó y que con `--rapido` no mida.
- Batería completa (`bash scripts/verificar.sh`), en una copia limpia del commit del
  código: **VERDE**. Pasaron 38.228 pruebas, con 84 omitidas, y los 347 casos del juego
  dorado, en 24 min 13 s (la batería sola, midiendo la cobertura, 24 min 5 s). Sin medir,
  la misma batería en el mismo contenedor: 20 min 46 s, con las mismas 38.228 pruebas.

**De paso.** El contenedor va en hora UTC. Esa noche, en Colombia, todavía era 07-12, y los
primeros textos decían «08-12». Se corrigieron antes de guardar. La herramienta del piso
escribe la fecha de Colombia.

#### PENDIENTE
- Yesid decide dónde entra el plan frente a F14 (P-311, punto 1). Mientras tanto, la Fase
  2 (partir `analizar`) no arranca sin su orden: es la que mueve el corazón del motor.
- Si el gate del PC también mide la cobertura (P-311, punto 5).
- Lo de antes de la auditoría (P-311, puntos 2 a 4): el chequeo de los programadores
  apagados, la vida del token y SQLite o PostgreSQL.

#### LO QUE SIGUE
- Fase 2 de la auditoría, cuando Yesid lo diga: partir `analizar` por etapas, una por PR,
  con el contrato y el juego dorado corriendo en cada una.
- Si un cambio de `analizar` es a propósito, se vuelve a grabar el contrato en el mismo PR
  (`python tools/contrato_de_analizar.py --grabar`), y se revisa que la pantalla lea lo
  nuevo.

#### CHANGELOG
- `tools/contrato_de_analizar.py` (nuevo): `contrato_declarado`, `forma`, `diferencias`,
  `explicar`, y `--grabar`.
- `tests/golden/contrato_de_analizar.json` (nuevo): el contrato guardado.
- `tests/test_api/test_el_contrato_de_analizar.py` (nuevo): 30 pruebas. Lo declarado, la
  respuesta de verdad de siete casos, lo que manda la pantalla, el archivo, y que la
  comparación sí ve los cambios.
- `tools/piso_de_cobertura.py` (nuevo) y `tests/golden/piso_de_cobertura.json` (nuevo).
- `tests/test_tools/test_piso_de_cobertura.py` (nuevo): 16 pruebas.
- `scripts/verificar.sh`: la batería corre con `--cov=app.services.glosa_service`, y
  después el paso «La cobertura de glosa_service.py no bajó del piso». La revisión del
  entorno pide también `pytest_cov`.
- `tools/VERIFICAR.cmd`: solo el encabezado, que dice por qué no mide la cobertura (CRLF
  intacto).
- `tests/test_tools/test_verificar_prepara_herramientas.py`: el `python3` de mentiras
  conoce el paso del piso; `TestElPisoDeCobertura`, con tres casos.
- `.gitignore`: `.coverage.*`.
- `CLAUDE.md` (el gate), `PROYECTO.md` (Fase 0 marcada, fusionada el 07-12 con el #1438, y
  la Fase 1), `docs/AUDITORIA_DEL_MOTOR_07122026.md` (sección 3b y punto 5),
  `docs/COBERTURA_LINEA_BASE_07122026.md` y `docs/DECISIONES_DEL_AUDITOR.md` (P-311).
