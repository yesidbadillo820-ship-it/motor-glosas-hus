### La bandeja recuerda dónde estaba: fase F0 de la revisión (F-07) (20-11)

Yesid fusionó el PR #1227 (PN-63 a PN-67) y dijo «sigue». Lo siguiente del plan
de la revisión del fin de semana (PN-67) era la fase F0: que la bandeja recuerde
su sitio en la dirección. La parte 2 de la revisión lo daba por hecho, pero en el
repositorio no estaba.

**Lo que se hizo.**
- **La dirección lleva el sitio completo.** Antes, al recargar, al volver de
  «Analizar glosa» o al pasar el enlace a un compañero, la bandeja caía siempre en
  «Abiertas», página 1. Ahora `#/bandeja?…` guarda siete cosas: la pestaña, la
  causal, la entidad, «Las mías / Todas», lo buscado, la página y la glosa
  abierta. Al volver, la fila de la glosa queda a la vista.
- **Las tres reglas de la revisión.**
  - Si se cambia la entidad en la barra de arriba, esa manda sobre la del
    enlace.
  - Los enlaces viejos (los de Inicio y los de correos anteriores) siguen
    entrando, y la dirección se reescribe al formato nuevo.
  - «Atrás» sale de la bandeja: lo que se hace adentro no suma pasos.
- **De paso:**
  - una página que ya no existe lleva a la última;
  - el gestor que abre un enlace con «Todas» ve las suyas, como siempre, y la
    dirección lo dice.

**Cómo se comprobó.**
- Las tres pruebas de F0, en un navegador y contra el motor de verdad, con 83
  glosas inventadas (`tests/test_frontend/test_la_bandeja_recuerda_donde_estaba.py`,
  34 pruebas). Cubren:
  - cada uno de los siete datos;
  - todo junto, y al recargar;
  - la vuelta de «Analizar»;
  - la barra de arriba;
  - los enlaces viejos;
  - «Atrás».
- **Contraprueba:** con el código de antes, las mismas pruebas fallan. La recarga
  caía en la página 1 con otra glosa, la vuelta de «Analizar» perdía la página y
  la causal, y la barra de arriba no mandaba.
- La batería completa: el resultado va en el PR.

#### PENDIENTE
- **P-237 (lo vio la prueba):** «Las mías» de la bandeja y «Mis glosas» cuentan
  como del gestor las glosas de un gestor con nombre parecido (contiene su nombre
  o el comienzo de su correo). Con «gestor@…», le salían las de «OTRA GESTORA DE
  PRUEBA». PN-65 dejó la regla estricta solo en «Radicar respuestas». Decide
  Yesid.
- **P-238:** F-10 de la revisión («Marcar radicada» solo con respuesta) choca con
  P-192. Lo que se radica a mano en el portal solo se anota con ese botón.
  Claude propone confirmarlo con un motivo en vez de esconderlo. Decide Yesid.
- **P-236 sigue abierto**, y de ahí depende F1 (la letra de toda la página).
- **En el PC:** que un gestor use la bandeja con datos reales y vuelva de
  «Analizar»: la prueba fue con glosas inventadas.

#### LO QUE SIGUE
- **F3, la bandeja pro,** sin F-10 hasta P-238:
  - «Siguiente / Anterior» y j/k;
  - selección múltiple;
  - la entidad como selector con búsqueda;
  - la paginación con números.
- **F4:** la entrada con el archivo guardado en el servidor (solo coordinación,
  PN-63).
- **F1,** cuando Yesid decida P-236.

#### CHANGELOG
- `static/v2/v2-bandeja.js`:
  - `direccion`, `leerLaDireccion` y el aviso `v2:entidad-de-arriba`;
  - `fijarDireccion` escribe el sitio completo y se llama en cada cambio
    (pestaña, alcance, página, «Ver en Todas», filtros, ficha);
  - `restaurarFila` deja la fila abierta a la vista (`block: 'center'`);
  - la página de más va a la última;
  - el alcance que aplicó el motor manda en la dirección.
- `static/v2/v2-base.js`: la barra de arriba avisa (`v2:entidad-de-arriba`)
  antes de volver a pintar.
- `tests/test_frontend/navegador/motor_de_la_bandeja.py` (nuevo): el motor con
  glosas inventadas para el navegador.
- `tests/test_frontend/test_la_bandeja_recuerda_donde_estaba.py` (nuevo).
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.2), `docs/DECISIONES_DEL_AUDITOR.md`
  (PN-67, P-237, P-238) y `docs/REVISION_DE_EXPERIENCIA_20-11-2026.md` (cómo va).
