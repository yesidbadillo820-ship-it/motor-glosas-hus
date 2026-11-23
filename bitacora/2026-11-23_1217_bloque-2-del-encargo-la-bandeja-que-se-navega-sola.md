### Bloque 2 del encargo: la bandeja que se navega sola (23-11)

Es el bloque 2 del «Encargo para Claude Code · Motor de Glosas · 23-11-2026».
Su objetivo: responder diez glosas seguidas sin volver a la lista y sin pelear
con las pestañas. Va en la rama `opencode/bandeja-navegable`, que sale de
`motor-glosas` a425ea5b (con el bloque 0 ya fusionado). Lleva un commit por tarea.

**Lo que ya estaba (desde el 20-11) y no se tocó:**
- T2.1: cinco pestañas a la vista y las demás en «Más». Desde el 23-11 son diez,
  con «Para aprobar».
- T2.2: la casilla de la entidad con la lista de sugerencias.
- T2.5: «‹ Anterior» y «Siguiente ›» en la ficha, y las teclas J y K.
- Los números de página de T2.4.

**Lo nuevo:**
- **T2.3 · La glosa de un enlace aparece aunque esté en otra página.** Si el
  enlace dice página 1 y la glosa quedó en la 3, la bandeja va a la 3 y la marca.
  Si con esa pestaña y esos filtros la glosa no está en la lista, lo dice arriba,
  y su ficha sigue abierta.
  - El motor dice en qué página cae cada glosa con una consulta nueva
    (`/bandeja-glosas/ubicacion`).
  - Para que esa página no se aparte nunca de la que muestra la lista, los
    filtros y el orden salen de las mismas funciones que usa la lista: no se
    copiaron las reglas.
- **T2.4 · «Ir a la página».** Se escribe el número y se oprime Enter. Uno que
  pasa de la última va a la última, y al recargar se queda ahí.
- **T2.6 · La lista se recorre con el teclado.**
  - ↑ y ↓ pasan de fila en fila, e Inicio y Fin van a la primera y a la última.
  - La barra espaciadora abre la ficha, igual que Enter.
  - El lector de pantalla dice en qué fila va.
  - Tab sigue igual, y la fila sigue siendo un enlace: el clic del medio y
    «copiar enlace» funcionan como siempre.

**Qué se probó** (en la nube, con Chromium y datos inventados):
- `test_la_glosa_del_enlace_se_busca_en_su_pagina.py`: 8 pruebas, todas pasan.
  - Con 47 glosas inventadas se recorre la lista página por página. Glosa por
    glosa, la página que dice el motor es la de la lista, con cinco
    combinaciones de filtros.
  - La glosa que no está da 0, y el gestor no ubica la de otra gestora.
- `test_la_bandeja_se_navega_sola.py`: 12 pruebas (3 por el texto y 9 en el
  navegador), todas pasan. Con la bandeja de antes de este bloque, 3 fallan y
  9 no alcanzan a arrancar.
- Esa prueba tenía un error propio, y se arregló. Leía «Pág N de M» del texto
  de toda la paginación, que sigue con los números de los botones pegados
  («Pág 2 de 3» + «123» = «Pág 2 de 3123»). Ahora lo lee de su propio renglón,
  como las demás pruebas de la bandeja.
- Las que pide el encargo al cerrar el bloque, más todas las de la bandeja y su
  API: 366 pruebas, todas pasan.

#### PENDIENTE
- Probarlo en el PC con las glosas reales (punto 12).
- Probarlo con un lector de pantalla de verdad (NVDA): aquí se comprobó el
  atributo que lee, no la voz.

#### LO QUE SIGUE
- Que Yesid revise el PR y lo fusione si le sirve.

#### CHANGELOG
- `app/services/bandeja_glosas.py`:
  - `_consulta_de_la_bandeja()` (los filtros de `lista()`, ahora compartidos);
  - `_orden_de_la_bandeja()`;
  - `ubicacion()`, que cuenta las glosas que van antes con el mismo orden y da
    0 si la glosa no está en esa lista.
- `app/api/routers/bandeja_glosas.py`: `UbicacionOut` y `GET
  /bandeja-glosas/ubicacion`, declarada antes de `/{glosa_id:int}`. La lista de
  siempre no cambió de contrato.
- `static/v2/v2-bandeja.js`:
  - `buscarLaElegida()`, una sola vez por glosa y solo al entrar por un enlace;
  - «Ir a la página» (`[data-ir-a]`);
  - `teclaEnLaLista()`, con `id="bj-fila-<id>"` y `aria-activedescendant`.
- `static/v2/v2.css`: `.bj-ir-a` y `.bj-no-esta`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: 3.2.
- Pruebas nuevas:
  - `tests/test_api/test_la_glosa_del_enlace_se_busca_en_su_pagina.py`
    recorre la lista página por página y compara;
  - `tests/test_frontend/test_la_bandeja_se_navega_sola.py`.
