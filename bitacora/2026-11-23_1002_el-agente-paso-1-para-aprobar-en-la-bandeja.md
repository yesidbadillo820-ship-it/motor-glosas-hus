### El agente de glosas, paso 1: «Para aprobar» en la Bandeja (23-11)

**Qué se pidió.** Yesid, el 23-11-2026: «la idea es convertir este motor en un agente
de código y auditoria especializado y 100% practico y funcional». Escogió empezar por
la auditoría de glosas (PN-80 en `docs/DECISIONES_DEL_AUDITOR.md`). El primer paso es
que lo que la máquina deja listo se apruebe donde se trabaja, en la Bandeja.

**Qué se hizo.**
- La Bandeja nueva tiene la pestaña **Para aprobar**: los escritos que el piloto
  automático dejó listos y que esperan el clic de una persona. Lleva su número.
  Cuando hay alguno se ve sin abrir «Más», y cuando no hay ninguno va detrás de «Más».
  Vacía, dice «Nada para aprobar».
- La ficha de un borrador dice **lo que decidió el piloto**: la regla, la confianza,
  el riesgo y con qué se escribió el escrito. Trae dos botones:
  - **Liberar: queda respondida**;
  - **Devolver a revisión**, con el porqué si se escribe uno.

  Los dos quedan en la bitácora del piloto, a nombre de quien hizo el clic.
- **Cada gestor ve, libera y devuelve solo los suyos**, con la regla de «Las mías» y
  su equipo (PN-70). Coordinación y administración, los de todos. Antes, cualquiera
  liberaba los de cualquiera, y la pantalla vieja de borradores también le mostraba
  todos a todos. Desde hoy ahí también ve solo los suyos.
- En los borradores ya no sale «Marcar respondida». Desde ese estado no funcionaba,
  porque el flujo no tiene ese paso, y «Liberar» hace lo mismo.

**Dos huecos que salieron al hacerlo, y se cerraron.**
- **Liberar una glosa sin escrito.** El corte del OCR, cuando los soportes no se leen
  completos, deja la glosa en el mismo estado de borrador pero sin escrito.
  «Liberar» la dejaba «respondida» sin una sola palabra, y lo mismo pasaba con el
  letrero del importador («Pendiente de análisis…»). Ahora el motor no lo deja: dice
  «Esta glosa no tiene escrito…». La ficha lo explica en amarillo y no trae el
  botón. Se contesta en «Analizar» o se devuelve a revisión.
  - Si el corte fue al volver a analizar una glosa que ya tenía escrito, el escrito
    de antes se queda. La ficha lo dice, y esa sí se puede liberar después de
    revisarla.
  - La ficha decide con la misma regla del motor. Un escrito que solo está en los
    conceptos o en una versión guardada se ve, pero no cuenta para liberar.
- **Una decisión de la entidad que no existía.** «Liberar» le ponía a la glosa la
  fecha en que **decidió la entidad** (levantó, ratificó o aceptó), y la entidad no
  había decidido nada: el hospital apenas respondió. Con esa fecha y sin decisión,
  la glosa liberada salía en «Desde su última visita» como una decisión de la
  entidad, en blanco. Se comprobó con el motor: antes salía (1 decisión, «None»);
  con el arreglo, no sale. «Liberar» ya no pone esa fecha.

**Cómo se probó.**
- 24 pruebas de las rutas (`tests/test_api/test_para_aprobar_en_la_bandeja.py`): la
  pestaña, su número, la ficha, cada uno lo suyo, sin escrito no se libera y no se
  inventa la decisión. Sin el cambio fallan 19 de las 24; las otras 5 deben pasar
  en los dos casos.
- 12 en el navegador (`tests/test_frontend/test_para_aprobar_en_el_navegador.py`),
  contra el motor de prueba con borradores:
  - la pestaña sale a la vista con su número y trae solo los del gestor;
  - la ficha ofrece «Liberar» solo si hay escrito, también en la que detuvo el
    OCR con el escrito de antes;
  - «Liberar» y «Devolver» funcionan;
  - sin borradores, la pestaña vuelve detrás de «Más».

  Sin el cambio de pantalla fallan todas.
- La guía de uso lo explica: la sección 3.2, la tabla de la ficha y el pie de
  «Analizar».
- **Batería (G-51): VERDE**, el 23-11, sobre 06e765a1, que es `motor-glosas`
  14642f51 más el paso 1. Pasaron el formato, los errores y el juego dorado (297).
  En la batería completa pasaron 31.901 y 58 quedaron saltadas, con 4 procesos, en
  16 minutos.
  - Una corrida anterior, sobre 80b8117d, dio **ROJO por el formato**: un renglón
    largo en una prueba nueva. Ahí pasaron 31.869 y 58 quedaron saltadas.
  - Ninguna se murió por memoria. Cada proceso usó entre 1,5 y 2,2 GB, de 16 GB.

**Visto de paso, sin tocar.** La ruta `/autopilot/batch-aprobar`, que aprueba en lote,
también pone la fecha de decisión de la entidad al marcar respondida. Nada la llama:
ni la página ni los bots. Si algún día se usa, hay que quitarle esa fecha, como a
«Liberar».

#### PENDIENTE
- **Probarlo con un borrador real.** El piloto automático está prendido en el PC desde
  el 03-09. En la Bandeja nueva, la pestaña «Para aprobar» dice cuántos hay. Se libera
  o se devuelve uno y se mira que quede como se espera.
- **El Word de la guía de uso** (`docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.docx`) no se
  regeneró: el `.md` es el que está al día.

#### LO QUE SIGUE
- **Paso 2 del agente: «Trabajar esta lista».** En la Bandeja, toma las glosas que se
  están viendo y dice antes cuántas son y cuánto cuesta, en un ensayo que no cambia
  nada. Después las pasa por el motor:
  - califica sin IA las que tienen escrito;
  - pone el texto fijo a las ratificadas y a las extemporáneas;
  - pasa por la IA las que no tienen escrito.

  Las que pasan las reglas del piloto quedan en «Para aprobar».
- **Paso 3:** que avise que sigue vivo mientras trabaja y se pueda retomar si se corta.

#### CHANGELOG
- `app/services/bandeja_glosas.py`:
  - funciones nuevas `_para_aprobar()`, `es_de_quien()` y
    `lo_que_decidio_el_piloto()`, esta con `detenida_por_ocr` y
    `se_puede_liberar` (la regla de `liberar()`);
  - `lista(..., para_aprobar)`;
  - `resumen()["para_aprobar"]`;
  - `ficha()["piloto"]`.
- `app/api/routers/bandeja_glosas.py`: el parámetro `para_aprobar`,
  `ResumenOut.para_aprobar`, `PilotoOut` y `FichaOut.piloto`.
- `app/api/routers/autopilot.py`:
  - `_solo_lo_suyo()` le da 403 al gestor con el borrador de otro, en
    `liberar` y `devolver`;
  - `borradores` filtra por «Las mías» para el gestor;
  - el 409 de `sin_escrito`.
- `app/services/auto_pilot_worker.py`: `liberar()` devuelve `sin_escrito` si
  `sin_dictamen_real(dictamen)`, y ya no pone `fecha_decision_eps`.
- `static/v2/v2-bandeja.js` y `static/v2/v2.css`:
  - la pestaña `aprobar` y el filtro `para_aprobar`;
  - los botones `liberar` y `devolver`;
  - `loQueDecidioElPiloto()`, `BORRADOR_DEL_PILOTO` y el vacío propio;
  - `.fx-piloto` y `.fx-piloto-ocr`.
- Pruebas:
  - `navegador/motor_de_la_bandeja.py` siembra cuatro borradores con
    `BANDEJA_CON_BORRADORES=1`;
  - la fixture pasó a `arrancar_el_motor_de_la_bandeja()`;
  - `test_la_bandeja_filtra_mejor.py` cuenta diez pestañas y «Más (5)».
- Docs: la guía (3.2 y el pie de «Analizar») y PN-80 en DECISIONES.
