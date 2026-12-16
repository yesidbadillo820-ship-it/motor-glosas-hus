### Lo que dejó el #1534 (CSP) en la pantalla de Analizar: el menú del gestor, Enter en la contraseña y la batería roja (16-12)

El #1534 («Analizar glosa: quitar manejadores en línea para la CSP en modo
aviso») se fusionó hoy en `motor-glosas`, y con él la batería quedó en ROJO.
Se revisó, uno por uno, cada botón que cambió: casi todos hacen lo mismo que
antes, incluido «Marcar factura como RESPONDIDA» del lote. Hubo dos fallas
reales y dos pruebas mal apuntadas.

**Lo que veía el gestor en el PC (una vez llegara el autodespliegue):**

1. **El menú.** «Analizar» se iba a «Más herramientas», y ese grupo quedaba
   abierto al entrar. La decisión de Yesid del 06-10 es «6 arriba, el resto
   plegado». La causa: el #1534 le quitó el `onclick` solo al botón
   «Analizar» del menú, y el código que reparte el menú reconoce cada botón
   leyendo ese `onclick`. Por lo mismo, Ctrl+K y el buscador («nueva glosa»)
   no encontraban «Analizar».
2. **Enter en la contraseña ya no entraba.** El #1534 solo lo conectó en el
   código de 6 cifras.

**El arreglo:**

- El menú reconoce sus botones de las dos formas, con o sin `onclick`
  (`_snPantallaDe` y `_snBotonDe` en `static/index.html`). Pasan por ahí:
  - el menú del gestor;
  - las restricciones del cargo, para que un botón sin `onclick` que no es
    del gestor también se esconda;
  - Ctrl+K, el buscador, los enlaces a un panel y los informes.
- Enter en la contraseña vuelve a entrar (`static/csp-analizar.js`).
- Una prueba nueva hace de guarda. Si a otro botón del menú se le quita el
  `onclick` y alguna parte lo sigue buscando por él, la prueba dice cuál.

**Las pruebas que estaban mal apuntadas (fallaban en el `motor-glosas` limpio):**

- El navegador de prueba (`pantalla.js`) buscaba «Detener» y «Seguir con los
  que faltan» con `data-pa-accion`, pero esos botones todavía usan `onclick`.
  Ahora los busca de las dos formas.
- `test_el_lote_espera_al_servidor` no podía leer `procesarConceptosSecuencial`.
  La causa era un `.replace(/"/g,'&quot;')` que sobraba, porque `escHtml` ya
  convierte las comillas. Se quitó; el botón queda igual.
- `test_el_markup_del_menu_es_el_mismo_que_esta_en_git` comparaba contra git,
  y solo pasaba antes del commit. Ahora compara igual los dos lados.

#### PENDIENTE

- Ver en el PC, después del autodespliegue de este arreglo, que el gestor
  entra con sus 6 tareas arriba y «Más herramientas» plegado.

#### LO QUE SIGUE

- Si se siguen quitando `onclick` para la CSP, hay que usar `_snBotonDe` en
  las búsquedas del menú. La prueba nueva avisa cuál falta.

#### CHANGELOG

- `static/index.html`:
  - `_snPantallaDe` entiende `data-pa-accion="sidebar-tab"` y `data-pa-dato`;
  - `_snBotonDe(pantalla)` es nuevo;
  - las usan `aplicarRestriccionesRol`, `irAPanel`, `navReporte`, los dos
    sitios de Ctrl+K y «nueva glosa» del buscador;
  - sale un `.replace` que sobraba en el botón de «Marcar respondida» del lote.
- `static/csp-analizar.js`: Enter en `login-pass` llama a `doLogin()`.
- `tests/test_frontend/navegador/pantalla.js`: «Detener» y «Seguir» se buscan
  con `onclick` o con `data-pa-accion`.
- `tests/test_frontend/test_el_menu_lateral_se_ve_profesional.py`: la
  comparación con git normaliza los dos lados.
- `tests/test_frontend/test_el_menu_reconoce_los_botones_sin_onclick.py`
  (nuevo, 6 pruebas en node), que fallan sin el arreglo:
  - las dos formas;
  - las 6 tareas del gestor sobre el menú de verdad;
  - el cargo esconde un botón sin `onclick`;
  - las búsquedas usan la ayuda;
  - la guarda;
  - Enter en la contraseña.
