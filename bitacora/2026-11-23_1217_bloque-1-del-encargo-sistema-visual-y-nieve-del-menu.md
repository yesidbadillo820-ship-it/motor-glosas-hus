### Bloque 1 del encargo: sistema visual y nieve del menú (23-11)

Es el bloque 1 del «Encargo para Claude Code · Motor de Glosas · 23-11-2026».
Su objetivo: que la pantalla se lea cómoda a la primera, sin cambiar de sitio
nada. Va en la rama `opencode/visual-premium`, que sale de `motor-glosas`
a425ea5b, con el bloque 0 ya fusionado. Lleva un commit por tarea, como pide
el encargo, para poder revertir una sola si algo se desborda.

**Cómo quedó cada tarea:**
- **T1.1, hecha. La nieve del menú de Navidad ya no raya los nombres.** La capa
  de cada renglón pasó de 7 px a 3 px, de −3 px a −1 px y de 0,62 a 0,22 de
  opacidad. La nieve sigue, como la pidió Yesid el 06-11.
  - La gruesa (la del mouse, el foco y el renglón elegido) **sigue de 10 px**.
    El encargo la bajaba a 6 px, pero también pedía no tocar
    `test_el_menu_v2_no_repite_iconos_y_lleva_nieve.py`, y esa prueba exige los
    10 px. Las dos cosas no se podían a la vez. Se dejó la prueba como estaba,
    y se avisa: la gruesa va en un solo renglón a la vez y no toca la letra.
- **T1.2 no se hizo** (toda la página a 15 px): choca con PN-71. El 20-11
  Yesid escogió «Empezar por la Bandeja»: la letra crece pantalla por pantalla.
- **T1.3, hecha. El gris tenue cumple el contraste.** Medido con la fórmula de
  WCAG:
  - el de antes (#757682) daba 4,27 sobre #faf8ff y 4,08 sobre #f2f3ff;
  - el nuevo (#5b5d6b) da 6,52 sobre blanco, 6,19 y 5,91;
  - en oscuro, #7c8aa0 ya cumplía (5,07, 5,47 y 4,65), y no se tocó.
- **T1.4, hecha. Los botones de trabajo:**
  - el chico, el de las filas y los de la paginación miden 36 px;
  - el normal mide 40;
  - los íconos de esos botones pasaron a 16 px.
- **T1.5 queda para otro día** (un solo azul y cuatro tamaños de letra): se
  cruza con PN-71, porque cuenta con 15 px en toda la página.
- **T1.6, hecha en lo que faltaba.** Mientras cargan las glosas, la lista
  muestra ocho renglones de espera con el alto de una fila. Así, al llegar los
  datos la pantalla no salta, y si el equipo pide menos movimiento no laten.
  Las acciones de la ficha ya se quedaban arriba al bajar.

**La prueba del navegador daba error.** La prueba frena a propósito la carga de
la lista, para ver los renglones de espera. Después quitaba ese freno mientras la
petición seguía en el aire, y eso tumbaba el proceso de Node antes de que
entregara el resultado. Se comprobó: la versión vieja falló 3 veces de 3. Ahora
el freno se suelta y se queda puesto, y la prueba pasa.

**Qué se probó** (en la nube, con Chromium y datos inventados):
- `test_el_sistema_visual_del_encargo.py`: 19 pruebas, todas pasan.
  - Por el texto, cada tarea; el contraste se calcula con la fórmula de WCAG,
    leyendo los colores de la hoja.
  - En el navegador, a 1366 × 768 y a 1920 × 1080:
    - los ocho renglones de espera miden lo que una fila y se van al llegar
      las glosas;
    - al bajar por la ficha, las acciones siguen arriba;
    - nada se desborda en la bandeja, el lote «Sin calificar», Inicio, Plazos
      y la radicación;
    - la nieve sigue y es fina.
- Las que pide el encargo al cerrar el bloque (diseño, menú, color y menú
  lateral), más las de la bandeja: 275 pruebas, todas pasan.
- Fotos para mirarlas: la bandeja, Inicio, Plazos y la radicación a 1366 × 768,
  y el menú de Navidad. No se suben al repositorio.

#### PENDIENTE
- Mirarlo en el PC de cartera, con su pantalla y su zoom (punto 12).
- T1.5, cuando se decida cómo sigue la letra en las demás pantallas (PN-71).

#### LO QUE SIGUE
- Que Yesid revise el PR y lo fusione si le sirve.

#### CHANGELOG
- `static/tema-navidad.css`: la nieve de `.sn-item::after` (T1.1).
- `static/v2/v2.css`:
  - `--text4: #5b5d6b` en claro (T1.3);
  - `.btn-sm`, `.v2-btn-fila`, `.v2-paginas-botones button` y el botón normal
    (T1.4);
  - `.bj-fila-esqueleto` con su latido y la regla de menos movimiento (T1.6).
- `static/v2/v2-bandeja.js`: `esqueletoDeLaLista()` en la carga de la lista
  (T1.6).
- `tests/test_frontend/test_el_sistema_visual_del_encargo.py` (nueva):
  - por el texto, cada tarea;
  - en el navegador, a 1366 × 768 y a 1920 × 1080: los renglones de espera, las
    acciones de la ficha, que nada se desborde y la nieve.
