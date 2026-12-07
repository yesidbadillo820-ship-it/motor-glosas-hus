### Temas animados: P-292, el fondo ya no cuenta la letra del color del tema (07-12)

**07-12-2026.** Es del frente del Motor de Glosas: los temas animados (F11 a F13 ya están
fusionados, #1429, #1433, #1434 y #1435). Yesid decidió P-292: «sí, aplica la propuesta de
P-292».

**Qué era P-292.** Con la regla estricta, en claro, el dibujo del fondo de Café, Arena y
Acero casi no se veía (se distinguía 4 de su fondo, y «se ve» pide 12), y el de Grafito,
Pino, Cielo y Pizarra quedaba tenue (7 a 9). Lo que no dejaba más era una letra del propio
tema: el color de sus botones o de sus rótulos. La propuesta: no contar esa letra al
escoger el tono del fondo, porque va en las pestañas y en los botones, cada uno en su caja.

**Lo que se miró antes de aplicarla.** En un navegador, contra el motor de prueba: 17
pantallas de la página nueva y 15 de la de siempre (abierta dentro de la nueva), en claro
y en oscuro, con cada tema cuyo tono iba a cambiar. Se buscó qué texto del color del tema
queda directamente sobre el fondo de la página, sin una caja debajo, y si pasa por encima
del dibujo. Salieron dos: la fila de pestañas de la Bandeja («Abiertas» y «Más (5) ▾»),
que al bajar por la lista pasaba por encima del dibujo, y el mes de «Resumen del mes». La
pantalla de Tarifas no abrió en el motor de prueba: esa no se pudo mirar.

**Qué se hizo.**

- Las dos llevan ahora el fondo de la página como fondo propio. Sin tema animado no cambia
  nada, porque es el mismo color.
- El fondo que se mueve ya no cuenta la letra del color del tema. En la barra de arriba sí
  se sigue contando: ahí la marca y el rol van encima del adorno.
- **En claro ya no queda ningún fondo tenue:** Café 22, Arena 24, Acero 14, Grafito 14,
  Pino 40, Cielo 30 y Pizarra 14. Océano y Turquesa quedan muy vivos (49 y 69), con el
  mismo tono que ya tenía su barra de arriba. Orquídea y Rosa, un poco más (29 y 28).
- **En oscuro también** (*lo interpretó Claude*: la propuesta hablaba del color del tema
  sin distinguir el modo): se ven más Azul noche (54), Índigo (65), Cobalto (69), Lavanda
  (60), Uva (47), Orquídea (38) y Rosa (36). Pizarra y Acero siguen tenues (11,7 y 11,4),
  porque ahí manda la letra tenue del modo oscuro, que no es del tema.
- El borde del foco (el que marca dónde está el teclado) se sigue contando, a 3 a 1, porque
  se dibuja por fuera de su caja, encima del fondo. *Lo propuso Claude* al aplicarla: no
  cambia ningún tono.

**Cómo se probó.** Las pruebas de los temas son ahora 247. Las nuevas miran:

- que la letra del color del tema ya no entra en la cuenta y el borde del foco sí;
- que las pestañas de la Bandeja y el mes de «Resumen del mes» llevan su fondo, y que en
  claro ya no queda ninguna capa tenue;
- en un navegador de verdad, en Inicio, en la Bandeja y en «Resumen del mes», en claro y
  en oscuro, que ningún texto del color del tema quede sin su caja. Vio 26 textos de ese
  color en Inicio, 42 en la Bandeja y 1 en «Resumen del mes», todos en su caja.

Se deshizo cada parte del cambio, una por una, y las pruebas lo notaron (el detalle va en
el PR). **Sin comprobar:** en el PC, con el ojo de Yesid.

#### PENDIENTE
- Que Yesid mire en el PC los 16, sobre todo Océano y Turquesa en claro, que quedaron muy
  vivos, y la fila de pestañas de la Bandeja con su fondo.
- Que Yesid diga si lo quiere también en oscuro (se aplicó en los dos modos; si no, se
  devuelve el oscuro sin tocar lo demás).
- La pantalla de Tarifas no se pudo mirar en el motor de prueba.

#### LO QUE SIGUE
- F14, la medición de cierre del plan.

#### CHANGELOG
- `tools/temas_animados.py`: en `tonos()`, sobre el fondo de la página ya no cuentan
  `--st-azul` ni `--st-azul-boton`; `--st-azul-vivo` sigue a 3 a 1. `TENUES` queda con
  Pizarra y Acero en oscuro, y `TENUE_MINIMO` sube de 3 a 5.
- `static/temas-animados.css` (generado): los tonos nuevos.
- `static/v2/v2.css`: `.bj-pestanas` con `background: var(--bg)`.
- `static/index.html`: `#rm-mes` con `background:var(--bg)`.
- `tests/test_frontend/test_temas_animados.py`: las letras que se cuentan, la prueba de
  P-292 y el paso 9 del navegador.
- `docs/TEMAS_ANIMADOS.md` (sección «P-292» y las tablas al día),
  `docs/DECISIONES_DEL_AUDITOR.md` (P-292 resuelta y la nota de PU-31) y `PROYECTO.md`.
