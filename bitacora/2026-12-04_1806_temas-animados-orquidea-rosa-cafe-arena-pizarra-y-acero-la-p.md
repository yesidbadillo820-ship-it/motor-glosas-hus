### Temas animados: Orquídea, Rosa, Café, Arena, Pizarra y Acero, la pausa y la página de prueba (F13) (04-12)

**04-12-2026.** Es del frente del Motor de Glosas: F13 del plan único, el último de los temas
animados. Sigue a F12 (nota `2026-12-04_1658_…`), porque Yesid mandó seguir sin parar
(G-71). Con esto están los 16.

**Qué se hizo.**

| Tema | Se reconoce por | Fondo | Barra de arriba | Micro |
|---|---|---|---|---|
| Orquídea | Una orquídea de frente | La flor respira: los sépalos se abren y los pétalos se recogen | La vara florida por abajo, con florecitas que respiran | El botón de «Lo primero de hoy» se corre un punto |
| Rosa | Una rosa a plumilla | Late como un corazón; brillan dos destellos y se le cae un pétalo | Una rosa chica abajo y dos destellos arriba | La etiqueta del estado late un poco |
| Café de Santander | Un tinto en su taza | Suben tres hilos de vapor y ruedan dos granos | Un grano a cada lado y dos hilos de vapor | El renglón de la Bandeja se corre un punto |
| Arena | Dunas | Tres crestas que se corren, cada una a su paso, y arena que sopla | Una duna larga abajo y arena que vuela arriba | La pestaña de la Bandeja sube un punto |
| Pizarra | Un tablero de tiza | Aparecen un subrayado, un chulo y un óvalo, se borran y cae polvo | El borde del tablero con su tiza y el polvo | La zona para soltar archivos se agranda un poco |
| Acero | Acero cepillado | Cada 12 segundos lo cruza un brillo en diagonal | Las rayas del cepillado, los remaches y el brillo | El renglón del menú de la ficha se corre un punto |

Qué NO se mueve: el tallo de la orquídea, el tallo de la rosa, la taza, el tablero, las
rayas del acero y sus remaches. En «Quieto» se ven igual, quietos; los hilos de vapor, el
pétalo que cae, el polvo y el brillo del acero no salen.

**El botón «Pausar el movimiento».** Va en la barra de arriba, junto al de claro y oscuro
(❚❚). Al oprimirlo todo se queda quieto donde estaba y el botón pasa a ►; al oprimirlo otra
vez, sigue. La pausa no se guarda: dura hasta volver a oprimirlo o cerrar la página.
«Quieto» sí se guarda. No sale en «Quieto», con «menos movimiento», al imprimir, ni en la
página de siempre abierta dentro de la nueva.

**La página de prueba.** `/static/temas-animados.html`, solo para el equipo: no está en el
menú y no la enlaza ninguna pantalla. Muestra los 16 temas, los tres modos, claro y oscuro,
la pausa y unas letras de muestra encima del fondo, con las mismas hojas y el mismo
JavaScript del motor.

**Las dieciséis cabeceras, seguidas.** En la primera pasada se parecían dos parejas y se
rehicieron: la barra de Orquídea (igual a la parra de Uva) ahora es la vara florida por
abajo, y a los remaches de Acero (iguales a las estrellas de Azul noche) se les pusieron
las rayas del cepillado. Después, Claude no encontró dos que se confundan. Falta el ojo de
Yesid. La rosa también se rehízo: la primera parecía un caracol.

**Lo que mostró, y decide Yesid (P-292).** Con la regla estricta, en claro, **Café, Arena y
Acero casi no se ven** (se distinguen 4; «se ve» pide 12). Lo que manda es una letra del
propio tema: el color de sus botones o de sus rótulos. Medido por el programa, sin contar
ese color (va en las pestañas y en los botones, arriba del dibujo) se verían: Café 22,
Arena 24, Acero 14, y también Grafito 14, Pino 40, Cielo 30 y Pizarra 14. *Lo propuso
Claude*; antes de aplicarlo habría que medir en el navegador, pantalla por pantalla, que
ningún rótulo de ese color quede encima del dibujo. Mientras tanto, va la estricta.

**Peso:** los dos archivos pesan 29.883 de 30.000, con los 16 y la pausa. Para que cupieran,
cada tema dejó de llevar la marca `/* tema */` en la hoja, y la ayuda de «Mi cuenta» quedó
más corta (y ahora dice dónde está la pausa).

**Cómo se probó:** las pruebas de los temas son 245; las nuevas miden el botón de la pausa
(en el navegador: está junto al de claro y oscuro, al oprimirlo se para todo y dice
«Seguir», al oprimirlo otra vez sigue, en «Quieto» no sale) y la página de prueba (abre sin
errores, con sus capas, su pausa y los 18 botones de temas; nadie la enlaza). **Sin
comprobar:** en el PC, con el ojo de Yesid.

#### PENDIENTE
- Que Yesid mire los seis en el PC, y la página de prueba.
- Decidir P-292: en claro, Café, Arena y Acero casi no se ven; Grafito, Pino, Cielo y
  Pizarra quedan tenues. Hay una propuesta con números (no contar el color del tema).

#### LO QUE SIGUE
- Con los 16 hechos, F11 a F13 quedan para que Yesid los mire y fusione: #1433, #1434 y el
  de esta rama. Después, F14 (la medición de cierre).

#### CHANGELOG
- `tools/temas_animados.py`: Orquídea, Rosa, Café, Arena, Pizarra y Acero en `ANIMADOS`;
  `POR_HACER` vacío; el botón de la pausa en el JavaScript y su hoja; `TENUES` con seis
  capas más y `TENUE_MINIMO`; la cuenta del peso cuando ya no falta ninguno; sin la marca
  `/* tema */`; la ayuda más corta.
- `static/temas-animados.css` y `static/temas-animados.js` (generados).
- `static/temas-animados.html` (nueva): la página de prueba del equipo.
- `docs/TEMAS_ANIMADOS.md`, `docs/DECISIONES_DEL_AUDITOR.md` (PU-31) y `PROYECTO.md`.
- Pruebas: `tests/test_frontend/test_temas_animados.py` (la pausa, la página de prueba y lo
  que mide la hoja sin la marca de cada tema).
