### El bloque 0 del encargo: la bandeja y su enlace (23-11, Claude Code)

**Qué se pidió.** Es el bloque 0 del «Encargo para Claude Code · Motor de Glosas ·
23-11-2026»: que el enlace de una glosa sea confiable y que la entidad, la pestaña y
el buscador no se contradigan. Yesid autorizó el 23-11 trabajarlo en su rama
`opencode/<tema>`, subirla y abrir su PR en borrador, sin fusionar.

**Rama:** `opencode/bandeja-enlace`, desde `origin/motor-glosas` 4b2205ad. Ya trae el
paso 1 del agente (#1239) y la nota del 27-10 (#1241). Va un commit por tarea.

**Qué se hizo, tarea por tarea:**
- **T0.1, la entidad de la casilla es la misma de la barra.** Se hizo, adaptado.
  - La función que nombraba el encargo, `V2.fijarEntidad`, no existía. Se creó en
    `static/v2/v2-base.js`.
  - La barra de arriba solo tiene nombres completos y filtra todas las pantallas. Si
    en la casilla queda una entidad completa de la lista (sin importar mayúsculas,
    tildes ni espacios), la casilla toma su nombre y la barra también.
  - Si se escribe solo una parte del nombre, la bandeja busca por esa parte, como
    desde F3 (20-11), y la barra queda en «Todas las entidades».
  - El encargo pedía que «los dos controles nunca muestren valores distintos». Eso
    no se puede con una parte del nombre, porque la barra no la tiene: por eso la
    adaptación.
- **T0.2, el enlace de la fila lleva todo.** Ya estaba hecho desde el 20-11 (F0). La
  fila usa `direccion()`, la misma función de la barra de dirección. El encargo la
  llamaba `enlaceAGlosa()`.
- **T0.3, sin pestaña en la dirección abre en «Abiertas».** Se hizo. Al entrar por el
  menú o por el buscador de arriba, la bandeja abre en «Abiertas». Antes se quedaba
  en la pestaña de la visita anterior, y eso lo había propuesto Claude el 20-11, no
  Yesid. Los enlaces viejos siguen cambiándola: `veredicto=LISTO`,
  `veredicto=NO_LISTO`, `vence=true` y `vencidas=true`.
- **T0.4, «Ver en Todas» deja la dirección escrita.** Ya estaba hecho.
- **T0.5, la prueba que vigila el enlace.** Se hizo:
  `tests/test_frontend/test_la_bandeja_guarda_el_triage.py`.
  - Trae las seis comprobaciones del encargo, que leen el archivo.
  - Recorre el navegador, con coordinación y datos inventados:
    - volver por el menú abre en «Abiertas»;
    - los enlaces viejos siguen mandando;
    - con COOSALUD en la barra, escribir «nueva» deja la barra en «Todas»;
    - « sanitas » hace que la barra tome SANITAS;
    - con la casilla vacía, la barra vuelve a «Todas».
- La guía de uso (3.2) lo explica.

**Cómo se probó:**
- La prueba nueva tiene 16 pruebas y pasan todas. Sin T0.1 y T0.3 fallan 6. Las
  otras 10 vigilan lo que ya estaba hecho y pasan en los dos casos, como debe ser.
- En la primera versión de la prueba, dos casos de T0.1 pasaban también sin el
  cambio, porque la barra arrancaba en «Todas». Se reordenó: ahora arranca en
  COOSALUD, y así sí vigilan.
- Pasan las vecinas de la Bandeja: la dirección, las pestañas, el teclado, los
  botones, «Para aprobar», la letra, el motivo, la confianza y DAN. Fueron 177
  pruebas. Ninguna fijaba lo de antes de T0.3.

#### PENDIENTE
- **Mirar en pantalla, en el PC** (aquí se probó con Chromium y datos inventados):
  - escoger una entidad en la casilla y ver que la barra de arriba la toma;
  - escribir parte de un nombre y ver que la barra queda en «Todas»;
  - estar en «Vencidas», ir a Inicio y volver por el menú: tiene que abrir en
    «Abiertas».

#### LO QUE SIGUE
- El bloque 1 del encargo (sistema visual y la nieve del menú), en su rama.
- T1.2 no va como dice el encargo, porque choca con PN-71 (la letra crece pantalla
  por pantalla).
- T1.5 queda para el final, porque se cruza con PN-71.

#### CHANGELOG
- `static/v2/v2-base.js`: `V2.fijarEntidad(nombre)`.
- `static/v2/v2-bandeja.js`:
  - `igualarLaBarra()` y `nombreLimpio()`;
  - `cambio()` llama a `igualarLaBarra(cont)`;
  - `leerLaDireccion()` aplica `'abiertas'` antes de los enlaces viejos.
- `tests/test_frontend/test_la_bandeja_guarda_el_triage.py` (nueva).
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: «La bandeja recuerda dónde estaba» trae dos
  cosas más.
