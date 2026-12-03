### «Validar» y «Mi día» de la página de siempre, con las cuentas del motor (03-12)

**03-12-2026.** Yesid fusionó el arreglo del plazo (#1402) y dijo «sigue con lo de la
página». No dijo si ya lo miró en el PC. Se siguió con lo que la página todavía sacaba
del número guardado (P-305), mirando primero qué pantallas llaman de verdad cada ruta.

**Lo que se hizo:**
- **«🛡️ Validar» (antes de radicar) ya no dice «extemporánea» de una glosa que llegó a
  tiempo.** Ese botón revisa el escrito, y uno de sus avisos es «La glosa tiene N días
  hábiles (extemporánea) pero no se argumenta como tal». Los días los sacaba del número
  guardado, y salía mal en tres casos:
  - una glosa importada con el VENCE del libro ya pasado: decía «25 días», aunque la
    entidad hubiera glosado a los 7;
  - una glosa analizada justo el día 20, que todavía es a tiempo: decía «25»;
  - una extemporánea de verdad: decía siempre «25», llegara a los 21 o a los 90.

  Ahora usa los días que de verdad tardó la entidad, con la regla del motor: lo que
  anotó la recepción o las dos fechas de la glosa. Si no hay dato, no avisa nada. Y no
  le pide ese argumento a la glosa ratificada, a la de una aseguradora o ARL ni a la que
  el técnico marcó, igual que el revisor del dictamen.
- **«Mi día» cuenta con los días de hoy.** Cinco recuadros le decían al gestor qué tenía
  contra el reloj con el número guardado:
  - el aviso rojo «Tiene N glosa(s) críticas»;
  - la lista de chequeo (vencidas y críticas);
  - las sugerencias de orden;
  - los avances rápidos;
  - las observaciones («N glosa(s) vencidas»).

  Una glosa vencida que tenía guardado «10» no salía en el aviso rojo, y una ya radicada
  en la entidad sí salía «vencida». Ahora usan la regla de la Bandeja, con el umbral del
  área para «crítica» (3 días hábiles, PN-24).
- **Se revisó un pendiente del 01-12 y ya estaba hecho:** el Formato DGH limpia el
  escrito de cada concepto con la glosa que lo contestó, como el MASIVO. Quedó así desde
  ese mismo día, con su prueba (`test_el_texto_fijo_de_la_glosa_no_tapa_la_respuesta_del_concepto`).

**Cómo se supo qué tocar.** Se cruzó cada ruta que lee el número guardado con lo que
llaman las páginas (`static/`):
- de las rutas de una sola glosa, la única con pantalla era «Validar»;
- de las 13 de «mi trabajo», cinco tienen pantalla: son las de arriba;
- las de estadísticas, administración y sistema que leen ese número no las llama
  ninguna pantalla.

**Cómo se probó:**
- 38 pruebas nuevas: 24 de «Validar» y 14 de «Mi día». Las 13 que ya tenían esas rutas
  siguen pasando.
- Se deshizo cada cambio (24 veces) y las pruebas lo notaron. Una no lo notaba, el
  umbral de la lista de chequeo: se le agregó su prueba.
- La batería completa, al cierre.

#### PENDIENTE
- **En el PC, después de fusionar:** abrir una glosa importada en la página de siempre,
  darle «🛡️ Validar» y ver que no avise «extemporánea» si llegó a tiempo. Y mirar el
  aviso rojo de «Mi día».
- Quedan 140 sitios en 15 archivos que nombran el número guardado. Ninguno lo llama una
  pantalla, según el cruce de arriba. Se confirman con el mapa de uso (F8), y ahí se
  pasan a la cuenta de hoy o se apagan.
- Sigue abierta la pregunta de P-305: qué cuenta como «mías» en la campana.

#### LO QUE SIGUE
- El 02-01-2027, con el mapa de uso (F8), decidir qué se hace con las rutas que nadie
  llama.

#### CHANGELOG
- `app/services/vencimiento_dinamico.py`: `dias_de_la_entidad(glosa)` (la extemporaneidad)
  y `dias_si_corre(glosa)` (para contar o escoger).
- `app/api/routers/glosas.py`: `POST /glosas/{id}/validar` con `dias_de_la_entidad`, sin
  ratificadas, aseguradoras ni las que marcó el técnico.
- `app/services/glosa_service.py`: lo que se le dice a la IA del validador («Días hábiles
  que tardó la entidad en glosar: N» o «sin dato»).
- `app/api/routers/usuarios.py`: `/yo/glosas-criticas`, `/yo/checklist-personal`,
  `/yo/sugerencias-orden`, `/yo/insights` y `/yo/quick-wins`.
- `static/index.html`: el aviso rojo lee el umbral (`umbral_dias`).
- `tests/test_api/test_validar_con_los_dias_de_la_entidad.py` (24) y
  `tests/test_api/test_mi_dia_con_los_dias_de_hoy.py` (14); el candado de
  `test_el_plazo_vivo.py`, al día (140).
- `docs/DECISIONES_DEL_AUDITOR.md` (P-306) y `PROYECTO.md`.
