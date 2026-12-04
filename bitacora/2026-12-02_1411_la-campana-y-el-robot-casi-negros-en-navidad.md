### La campana y el robot de la barra, casi negros en Navidad (02-12)

**Lo que se vio.** En la captura que mandó Yesid del PC de cartera (1:52 p. m., «Analizar»
dentro de la página nueva), la campana 🔔 y el robot 🤖 de la barra se veían como dos
círculos casi negros, con el dibujo apenas visible. Los botones de al lado (✨, ✓, 💡) se
veían bien. Yesid: «si revísalo».

**La causa.** Se juntaban tres cosas:

- El motor dibuja los emojis de un solo color, el de la letra (`font-variant-emoji: text`
  en `static/index.html`). Así se ven sobrios, como los demás íconos.
- Dentro de la página nueva, la barra de la página de siempre va clara, y sus botones
  llevan fondo claro y letra gris.
- El disfraz de Navidad (`static/tema-navidad.css`, desde el 28-10) les pone fondo azul
  noche a la campana y al robot, para la cabecera oscura de la página sola. Esa regla
  ganaba también adentro.

Resultado: dibujo gris sobre azul casi negro. Se midió en el navegador con el motor de
prueba: contraste de 2,49 a 1, por debajo del mínimo de 3 a 1 para un ícono. Los
vecinos tenían 7 a 1. En modo oscuro sí se veían, porque adentro la letra es clara.

**El arreglo.** La regla del fondo de noche de la campana y el robot ya no se aplica
dentro de la página nueva (`:not(.embebida)`). Allí no hay rama que tapar, que era la
razón de esa regla. Adentro van como sus vecinos:

- en claro, fondo claro y dibujo gris, con contraste de 7 a 1;
- en oscuro, de 7,7 a 1.

En la página sola, la cabecera de Navidad sigue igual.

Yesid fusionó el PR #1388 el mismo 02-12. El autodespliegue lo lleva al PC de cartera.

#### PENDIENTE

- Que Yesid lo vea en el PC de cartera cuando el autodespliegue baje el cambio, después
  de fusionar el PR.

#### LO QUE SIGUE

- Nada más de este frente.

#### CHANGELOG

- `static/tema-navidad.css`: las dos reglas del fondo de noche de `#hdr-notif-btn` y
  `#hdr-asistente-btn` (y su `:hover`) llevan `html[data-skin="navidad"]:not(.embebida)`.
- `tests/test_frontend/test_el_tema_de_navidad_se_nota.py`:
  - `test_adentro_la_campana_y_el_robot_no_llevan_el_fondo_de_la_noche`: ninguna regla de
    la hoja pinta la campana o el robot sin excluir la página de adentro;
  - `test_en_el_navegador_adentro_la_campana_y_el_robot_se_ven`: la página de siempre
    dentro de un marco con `?embebida=1`, como la pone la página nueva. La campana y el
    robot llevan el fondo de su vecino 💡 y se leen (contraste de 4,5 a 1 o más).

  Con la hoja de antes, las dos fallan (fondo azul noche, contraste de 2,49 a 1).
