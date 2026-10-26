### La memoria del trabajo para los chats de claude.ai (skill contexto-cartera-hus) (26-10)

**Qué pidió Yesid (26-10-2026).** «puedo ahora también hacer un skill que sea
enfocado en que cada vez que yo abra un chat no relea lo que ya se ha subido si
no al contrario ya tenga clara esa información y ya sepa de qué hablar».

Antes de eso había armado él mismo una skill llamada «instrucciones» con sus
reglas, porque no encontró «Preferencias personales». Se le explicó que una
skill solo se activa cuando el tema coincide con su descripción. Las reglas que
valen para todos los chats van en el recuadro «Instrucciones para Claude», en
la pantalla de su perfil.

**Lo que quedó hecho.**
- **La skill `contexto-cartera-hus`.** Su fuente está en
  `docs/skills_claude_ai/contexto-cartera-hus/SKILL.md`. Se activa cuando se
  habla de glosas, cartera, DGH, COOSALUD, Dispensario, ADRES, SIIFA, las
  demás entidades, el motor o los bots. Le dice al chat:
  - que lea primero el registro de decisiones y la guía de la plataforma;
  - que mire la bitácora reciente para saber en qué va cada frente;
  - que no pregunte lo que ya está decidido.

  Trae además un resumen de cómo responderle, los 10 frentes de trabajo, las
  reglas del OBJECIONES para DGH y cómo se le dan los comandos del PC.
- **Lo que lleva el zip:**
  - `DECISIONES_DEL_AUDITOR.md`;
  - las 5 guías `CONTEXTO_*.md`;
  - las notas de `bitacora/` de los últimos 30 días;
  - un `FECHA_DEL_PAQUETE.txt` con la fecha y el commit.

  **No viajan** las notas de los frentes personales (la salud de la familiar, el
  manga, el ICFES, la academia y la hoja de vida) ni las de la red del hospital.
  FAMILIAR sí viaja, porque es una entidad de trabajo: el primer filtro la
  sacaba por error, y se corrigió.
- **El empaquetador `tools/empaquetar_skills_claude.py`**, con su botón
  `tools/EMPAQUETAR_SKILLS_CLAUDE.cmd` (doble clic, sesión normal, sin
  administrador). Arma los dos zip, el del membrete y el de la memoria, en
  `Documentos\SKILLS_CLAUDE` del PC. Como la memoria es una foto del día, se
  vuelve a correr cuando cambien las decisiones y se reemplaza la skill en
  claude.ai.
- Se le entregó por el chat el zip de hoy: 114 notas, 526 KB.

**Cómo se comprobó.** 7 pruebas en
`tests/test_tools/test_empaquetar_skills_claude.py`:
- el encabezado de las dos skills, que pide claude.ai;
- que la memoria lleva las decisiones, las guías y la bitácora;
- que lo personal no viaja y FAMILIAR sí;
- que solo viajan los días pedidos;
- el zip del membrete;
- la consola.

Se corrieron también las pruebas que revisan todos los `.cmd`.

#### PENDIENTE
- Que Yesid suba `contexto-cartera-hus.zip` en claude.ai (Configuración →
  Skills), pase sus reglas al recuadro «Instrucciones para Claude» y decida si
  deja o borra su skill «instrucciones».
- Probarla: en un chat nuevo, preguntar «¿en qué quedó el Dispensario?» o
  «¿qué reglas tiene el OBJECIONES de DGH?», sin subir nada.

#### LO QUE SIGUE
- La extensión de archivos (Filesystem) del programa de escritorio. Es el
  punto 1 de la lista que él ordenó: 3, 1, 2, 4.

#### CHANGELOG
- `docs/skills_claude_ai/contexto-cartera-hus/SKILL.md` (nuevo).
- `tools/empaquetar_skills_claude.py` y `tools/EMPAQUETAR_SKILLS_CLAUDE.cmd`
  (nuevos, CRLF).
- `tests/test_tools/test_empaquetar_skills_claude.py` (nuevo, 7 pruebas).
- `docs/DECISIONES_DEL_AUDITOR.md`: G-37.
