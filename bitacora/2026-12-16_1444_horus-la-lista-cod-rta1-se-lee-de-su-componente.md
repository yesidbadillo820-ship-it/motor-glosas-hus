### Horus: el robot lee la lista «Cod. rta1» desde su componente (16-12)

**Lo que pasó.** El ensayo de la HUS0000585876 (FOMAG, GI-33-5883-2026) falló dos veces
en el PC con el mismo mensaje.
- A las 13:07, con el robot de antes: «No pude dejar RE9901 en «Cod. rta1»».
- A las 14:22, ya con el arreglo del #1537: «La lista de Horus no mostró ninguna opción».

El arreglo del #1537 escribía el código para que la lista lo trajera, y así tampoco salió
nada. La lista no mostró ni el letrero de «sin datos». Horus no guardó nada en ninguno de
los dos ensayos.

**Lo que se sabe y lo que no.**
- *Comprobado.* El formulario del 27-11 ya traía «Cod. rta1», «Cod. rta2» y «Cod. rta3»,
  así que el robot no está leyendo otra columna.
- *Comprobado.* Ese día el robot escogió RE9901 en un renglón TA0201 igual a este (la
  HUS0000580849).
- *Comprobado.* Hoy el menú de la lista no pinta ninguna opción para el robot.
- *Sin comprobar.* No se sabe si Horus mandó la lista vacía o si el menú no se pintó. Se le
  pidió a Yesid el pantallazo `debug_screenshots\142244_dropdown_sin_RE9901_0.png` y que
  mire si a él le salen códigos al darle clic.

**El arreglo.** La lista «Cod. rta1» es un componente de Vuetify 2, y Vue deja el componente
pegado a su casilla. El robot ahora lee de ahí qué códigos trae Horus, sin depender de que
el menú se pinte, y escoge el código como lo hace el clic en la opción (`selectItem`).
1. Abre la lista y espera hasta 16 segundos a que Horus la llene. Si Horus pide los códigos
   a su servidor al abrirla, es ahí cuando los pide.
2. Si la lista no trae el código, lo escribe, por si Horus busca en su servidor lo escrito.
3. Si tampoco, escribe solo los números (9901), por si la lista los trae sin «RE».

Si al final el código no está, el robot para sin guardar nada y dice cuál de estos casos fue:
- **la lista trae otros códigos y no ese:** los muestra, y queda para que una persona decida
  qué responder, como antes;
- **la lista llegó vacía:** dice «Horus no trajo ningún código en esa lista (0 códigos…)» y
  copia las llamadas que Horus hizo a su servidor mientras tanto, con su respuesta (por
  ejemplo, «GET /api/… → 500»). Solo van el método, la ruta sin lo que va después del «?»
  y la respuesta, y los números largos de la ruta se tapan.

El robot ya no oprime Escape con la lista cerrada: en un cuadro de Vuetify, Escape puede
cerrar el formulario. Si la casilla no trae componente de Vue, el robot hace lo de antes.

**Cómo se probó.** El Horus de mentira tiene ahora una lista como la de hoy: el componente
de Vue con sus códigos y un menú que nunca se pinta. Hay 6 pruebas nuevas:
- la lista que no se pinta;
- la que Horus llena al abrirla;
- la que busca en su servidor lo que se escribe;
- la envuelta en otro componente de Horus;
- la que llega vacía;
- la que no trae el código.

Con el robot de antes, las 6 fallan con el mismo mensaje del PC. Con el arreglo, pasan.
Pasan también las 33 pruebas del robot con el Horus de mentira.

**Además: una prueba que `motor-glosas` tenía en ROJO desde el #1538.** La batería completa
sobre lo fusionado (`894c36317`, el mismo árbol del #1537) dio 40.972 que pasan y 1 que falla:
`test_los_botones_de_adentro_que_llevan_a_otra_pagina_pasan_por_afuera`.
- La prueba contaba cuatro «location.href» a otra página: los dos botones del menú lateral
  y dos textos con que las restricciones del cargo los reconocían.
- El #1538 cambió esas restricciones para que lean la pantalla de cada botón con
  `snPantallaDe()`, que a esos dos botones no les encuentra ninguna. Por eso quitó los dos
  textos, pero no actualizó la prueba.
- Ahora la prueba pide los dos del menú y comprueba que las restricciones usen
  `snPantallaDe()` y dejen pasar el botón sin pantalla.

#### PENDIENTE
- Correr el ensayo de la HUS0000585876 con este arreglo y, si sale bien, «🤖 Radicar en
  Horus» con el GI-33-5883-2026.
- Si dice «0 códigos», es Horus el que no trae la lista para ese renglón. Con las llamadas
  que copia el robot y el pantallazo de Yesid se sabe si Horus falla o si exige otra cosa
  antes de dar los códigos.

#### LO QUE SIGUE
- El ensayo de la HUS0000585876 en el PC, apenas se fusione.

#### CHANGELOG
- `tools/radicar_glosas_fomag.py`:
  - `_JS_LISTA_VUE`, `_lista_vue`, `_como_esta_la_lista`;
  - `_LoQuePideHorus`: las llamadas de Horus a su servidor, sin datos;
  - `_escoger_en_la_lista_vue`: abre, espera, escribe, escoge;
  - `ESPERA_DE_LA_LISTA_S = 16`;
  - `_elegir_codigo` usa la lista de Vue primero. Sin componente, hace lo de antes.
- `tests/test_tools/test_radicar_glosas_fomag.py`:
  - `listaVue` en el Horus de mentira;
  - 6 pruebas nuevas en `TestEnElHorusDeMentira`.
- `tests/test_frontend/test_una_sola_pagina.py`: dos «location.href» sueltos, no cuatro, y
  las restricciones del cargo con `snPantallaDe()` (lo que cambió el #1538).
