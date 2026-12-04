### La bandeja se recorre sin volver a la lista: primera tanda de F3 (20-11)

Yesid fusionó F0 (PR #1229) y volvió a decir «sigue». F1 espera P-236 (la letra),
así que se siguió con F3, la «bandeja pro» de la revisión del 20-11 (PN-67),
empezando por lo que más tiempo ahorra al recorrer glosas: la revisión decía «No hay
forma de pasar a la siguiente glosa sin volver a la lista» y «[las filas] no se
pueden recorrer con el teclado».

**Lo que se hizo.**
- **«‹ Anterior · 12 de 78 · Siguiente ›»** en la primera línea de la ficha. Pasa a
  la glosa de al lado sin volver a la lista. En la primera de todas, «Anterior» se
  apaga; en la última, «Siguiente».
- **Las teclas J y K** hacen lo mismo, y **Enter** abre la fila que tiene el foco.
  Al llegar al borde de la página, siguen con la página de al lado. No hacen nada
  mientras se escribe en un campo, con una ventana abierta ni con Ctrl, Alt o ⌘. La
  tecla «?» ya las muestra en la ayuda.
- **La paginación** lleva los números («1 2 3 … 24»), con botones de 36 px (antes
  eran de 26).

**Cómo se comprobó.**
- 16 pruebas, 10 de ellas en el navegador contra el motor de verdad, con 78 glosas
  inventadas del gestor (tres páginas):
  - J y K;
  - los botones;
  - las puntas;
  - Enter;
  - el paso de página y la vuelta;
  - la letra J escrita en el buscador;
  - los números.
  (`tests/test_frontend/test_la_bandeja_se_recorre_con_el_teclado.py`)
- Con el código de antes, esas pruebas fallan.
- La prueba encontró un defecto propio, ya arreglado: la ficha abierta desde la
  dirección llegaba antes que la lista y no sabía su puesto ni si era la última.
- Los guiones del navegador de F0 y de esta tanda dejaban la prueba colgada hasta su
  límite cuando algo fallaba (no cerraban el navegador). Ahora lo cierran siempre: con
  el código viejo, la prueba falla en 41 segundos en vez de quedarse esperando.
- La batería completa: el resultado va en el PR.

#### PENDIENTE
- **Lo demás de F3:**
  - la selección múltiple para reasignar y calificar;
  - la entidad como selector con búsqueda;
  - las 9 pestañas en 5 visibles y «Más»;
  - los botones repetidos de la ficha (copiar y PDF);
  - «Eliminar» con confirmación y «Deshacer».
- **F-10 («Marcar radicada» solo con respuesta):** espera P-238. La captura de esta
  prueba lo muestra: el botón sale en una glosa que dice «Todavía no tiene escrito».
- **Que la ficha avance sola después de cada acción** (lo propone la revisión): no
  se hizo, porque cambia lo que pasa después de cada botón. Se pregunta antes.
- Siguen P-236 (de ahí depende F1) y P-237.

#### LO QUE SIGUE
- La siguiente tanda de F3: la entidad como selector con búsqueda y las pestañas en
  «Más», que no chocan con nada. Después, la selección múltiple.
- F4 (la entrada con el archivo guardado en el servidor), solo de coordinación.

#### CHANGELOG
- `static/v2/v2-bandeja.js`: `barraDePaso`, `posicionDe`, `pasar`, `activarPaso`,
  `actualizarPaso`, `elegirFila`, `enfocarFila`, `numerosDePagina`; `ultimaLista` y
  `alPintar`; el atajo de J y K.
- `static/v2/v2.css`: `.fx-pasar`, botones de página de 36 px, `.bj-pag-n` y
  `.bj-pag-hueco`.
- `static/sinac-ux.js`: J / K en la ayuda de atajos.
- `tests/test_frontend/test_la_bandeja_se_recorre_con_el_teclado.py` (nuevo); el
  guion de `test_la_bandeja_recuerda_donde_estaba.py` cierra el navegador siempre.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.2), `docs/DECISIONES_DEL_AUDITOR.md`
  (PN-67) y `docs/REVISION_DE_EXPERIENCIA_20-11-2026.md` (cómo va).
