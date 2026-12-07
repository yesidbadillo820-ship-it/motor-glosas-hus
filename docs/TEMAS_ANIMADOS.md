# Los temas animados del Motor de Glosas

Son el movimiento de los 16 temas de color que ya se escogen en «Mi cuenta». No son un
sistema aparte ni temas nuevos: cada tema de color gana un fondo que se mueve, un adorno en
la barra de arriba y un movimiento pequeño de la página.

Yesid los pidió así el 02-12-2026 (G-67): «esos temas los quiero bien programados como de
página hecha con mucha programación y dedicación, no que suene a pura página web hecha con
IA». El 04-12-2026 mandó arrancarlos (G-71): «haz todo de una vez… sin necesidad de parar».
La regla con que se aceptan está en PU-31 de `docs/DECISIONES_DEL_AUDITOR.md`.

## En qué va (07-12-2026)

| Frente | Qué trae | Cómo va |
|---|---|---|
| F11 | El motor de los temas, el control «Quieto / Suave / Festivo» y el piloto, **Azul noche** | Fusionado (#1429) |
| F11 (resto) | **Océano**, **Índigo** y **Grafito** | Fusionado (#1433) |
| F12 | **Turquesa**, **Pino**, **Cielo**, **Cobalto**, **Lavanda** y **Uva** | Fusionado (#1434) |
| F13 | **Orquídea**, **Rosa**, **Café de Santander**, **Arena**, **Pizarra** y **Acero**; el botón «Pausar el movimiento» y la página de prueba | Fusionado (#1435) |
| P-292 | El fondo que se mueve ya no cuenta la letra del color del tema: los siete que en claro quedaban tenues ahora se ven. Abajo, en «P-292» | Hecho, en la rama `opencode/temas-animados-p292` |

Falta, de todos, que Yesid los mire en el PC: no hay nada anotado de que ya los haya visto.
El tema de alto contraste no se anima, a propósito.

## Cómo se ve el piloto

1. Entrar al motor y abrir «Mi cuenta».
2. En «Tema de colores», escoger **Azul noche**.
3. Debajo queda «Movimiento del tema»: **Quieto**, **Suave** o **Festivo**.

**En diciembre manda la Navidad.** El disfraz de temporada se pone encima del tema, como
siempre, y la barra de arriba es del disfraz. Para ver el adorno de la barra hay que quitar
el disfraz («Quitar tema» en el aviso de arriba) o abrir el motor con `?festivo=off` al
final de la dirección.

Lo que trae Azul noche:

- **El fondo:** una carta del cielo. Casiopea, Orión y la Cruz del Sur, con sus estrellas
  unidas por líneas finas, arriba y a la derecha del título de la pantalla. Las estrellas
  titilan despacio, en tres tandas, y cada 18 segundos cruza una estrella fugaz.
- **La barra de arriba:** una franja de estrellas en los bordes. En una pantalla ancha se
  ve además la Cruz del Sur, en el hueco entre el buscador y los botones.
- **El movimiento pequeño:** el botón principal se hunde un punto al oprimirlo.

## Océano, Índigo y Grafito

| Tema | El fondo | La barra de arriba | El movimiento pequeño |
|---|---|---|---|
| Océano | Un grabado en tinta de una ola que rompe hacia la izquierda: la cresta se riza y se vuelca, y debajo suben burbujas en tres tandas | Dos hileras de crestas chicas en el borde de abajo, que se mecen a destiempo, y burbujas arriba | La tarjeta del tablero sube un punto al pasar el ratón |
| Índigo | Tres cortinas de aurora: rayos que cuelgan de curvas distintas, enteros arriba y rotos hacia abajo, que se ondulan y se estiran cada una a su ritmo | Rayos cortos de aurora en el borde de arriba, que brillan y se apagan en dos grupos | El renglón del menú se corre un punto al pasar el ratón |
| Grafito | Papel milimetrado: la rejilla se traza sola, primero las horizontales y luego las verticales, la punta del lápiz la recorre a escuadra y se borra para volver a empezar | Una regla de dibujo con su escuadra; la punta corre por la regla | La pestaña sube un punto al pasar el ratón |

**Grafito queda tenue en claro.** La rejilla se distingue 7 del fondo, y la regla pide 12
para decir que «se ve». Un gris no puede ser más oscuro sin que la letra secundaria del
tema baje de 4,5 a 1. Está anotado en el programa (`TENUES`), y la prueba exige que la
lista diga exactamente cuáles quedan tenues. Subirlo es cambiar la regla del contraste, y
eso lo decide Yesid (P-292). **Lo decidió el 07-12-2026, y desde ese día la rejilla se
distingue 14: ya se ve** (abajo, en «P-292»).

**Los temas grises se quedan grises.** El tono de cada capa no se satura más que una vez
y media el color del tema (entre 30 y 95). Sin ese tope, la rejilla de Grafito habría
salido azul vivo, porque un azul se ve más que un gris con el mismo contraste.

## Turquesa, Pino, Cielo, Cobalto, Lavanda y Uva (F12)

Cada uno sale de la línea que el plan le puso (punto 6), dibujado a mano:

| Tema | El fondo | La barra de arriba | El movimiento pequeño |
|---|---|---|---|
| Turquesa | Agua de cenote vista un poco de lado: cae una gota y abre tres anillos que se ensanchan y se borran, uno detrás del otro. Son elipses, porque el agua se ve en perspectiva | El borde de abajo es el agua: caen dos gotas, una a cada lado, y cada una abre su anillo a destiempo | El botón de la barra se encoge un punto al oprimirlo |
| Pino | Un bosque en la loma, a plumilla: tres pinos de tres pisos; la bruma pasa por delante en dos bandas que van en sentido contrario, y caen tres pares de agujas, girando | Dos pinos chicos a cada lado, en el borde de abajo, y la bruma que pasa | El botón del renglón se corre un punto al pasar el ratón |
| Cielo | El sol con su halo de rayos, que respira y gira un poco, y dos nubes de borde redondo que derivan, cada una a su paso | El sol asoma por el borde de arriba, con su halo, y dos nubecitas planas derivan por el de abajo | El enlace de la tarjeta se corre un punto al pasar el ratón |
| Cobalto | Una tarjeta de circuito: el chip con sus patas y tres pistas que doblan a 45 grados y terminan en su anillo; se encienden en orden, como una señal que pasa | Una pista por la franja de arriba y otra por la de abajo, que se encienden por turnos | El botón secundario se hunde un punto al oprimirlo |
| Lavanda | Un manojo de tres espigas, con sus botones en la punta, que se mecen desde abajo; tres pétalos sueltos flotan con el viento y giran | Una espiga chica a cada lado, en el borde de abajo, y un pétalo que pasa | El renglón del menú se encoge un punto al oprimirlo |
| Uva | Un racimo en tinta, con su tallo, su hoja y un zarcillo; el brillo de los granos se enciende por turnos, y en el mosto de abajo revientan burbujas | La parra por el borde de arriba, con un racimo chico colgando a cada lado | El botón principal sube un punto al pasar el ratón |

**Las diez cabeceras, seguidas.** El plan pide mirarlas una debajo de la otra: si dos se
confunden, una se rehace. Claude las miró el 04-12, en claro y en oscuro, con las diez en
«Festivo», y no encontró dos que se confundan. Falta el ojo de Yesid. Las capturas van
fuera del repositorio.

**Pino y Cielo quedan tenues en claro**, como Grafito:

- Pino: el bosque se distingue 9 de su fondo. Un verde más marcado haría bajar de 7 a 1 el
  verde oscuro de los rótulos del tema (`#235c4e`), que se mide como título.
- Cielo: las nubes se distinguen 8. Un celeste más marcado haría bajar de 4,5 a 1 el azul
  de los botones del tema (`#0f73b6`).

Los dos están en `TENUES`, con su porqué. Subirlos es cambiar la regla del contraste, y
eso lo decide Yesid (P-292). En oscuro, los dos se ven (23 y 27). **Desde P-292
(07-12-2026), en claro también: Pino 40 y Cielo 30.**

**Dónde se ve cada cosa.** Se aprendió dibujando F12, y vale para los temas que faltan:

- En la barra de arriba, el buscador, el selector de entidad y los botones tapan el medio.
  Lo que se ve de la firma es la franja de arriba (hasta 7 en el lienzo) y la de abajo
  (desde 25), y los huecos entre los botones.
- En «Inicio», lo que quede más arriba de 62 en el lienzo del fondo queda debajo de la
  barra de pestañas. Por eso el racimo de Uva, el sol de Cielo y los anillos de Turquesa
  van un poco más abajo que los de F11.

**Dos cambios del motor, de paso,** para que quepan los 16 en 30 KB:

- Cada tema escribe sus tonos en un solo renglón, el claro y el oscuro juntos; la hoja
  común escoge el oscuro cuando la página está en oscuro (`body.dark`). Antes eran dos
  renglones por tema. La prueba del navegador mide el color de las dos capas de cada tema,
  en claro y en oscuro.
- El JavaScript sale sin comentarios (el programa que lo arma sí los tiene) y la lista de
  temas va como pares: el dibujo del fondo y el de la barra.

Con los mismos cuatro temas de F11, los dos archivos bajaron de 13.080 a 12.696.

## Orquídea, Rosa, Café, Arena, Pizarra y Acero (F13)

| Tema | El fondo | La barra de arriba | El movimiento pequeño |
|---|---|---|---|
| Orquídea | Una orquídea de frente, a plumilla: tres sépalos, dos pétalos y el labelo, con su tallo y dos capullos. Respira: los sépalos se abren mientras los pétalos se recogen | La vara florida por el borde de abajo, con florecitas que respiran | El botón de cada renglón de «Lo primero de hoy» se corre un punto |
| Rosa | Una rosa: la espiral del botón envuelta por dos pétalos y la copa, el tallo y su hoja. Late como un corazón, dos golpes y una pausa; brillan dos destellos y de vez en cuando se le cae un pétalo | Una rosa chica abajo y dos destellos arriba | La etiqueta del estado late un poco al pasar el ratón |
| Café de Santander | Un tinto en su taza y su plato: suben tres hilos de vapor, uno detrás de otro, y ruedan dos granos con su raya | Un grano a cada lado abajo, y dos hilos de vapor arriba | El renglón de la Bandeja se corre un punto |
| Arena | Tres crestas de duna que se corren despacio, cada una a su paso, y el viento que levanta arena en dos ráfagas | Una duna larga por abajo y arena que vuela por arriba | La pestaña de la Bandeja sube un punto |
| Pizarra | Un tablero: aparecen un subrayado, un chulo y un óvalo, uno detrás de otro, se borran, y del borde cae polvo de tiza | El borde del tablero con su tiza, y el polvo que se levanta | La zona para soltar archivos se agranda un poco |
| Acero | Una lámina de acero cepillado con un remache en cada esquina: cada 12 segundos la cruza un brillo en diagonal | Las rayas del cepillado y los remaches, por arriba y por abajo, y el mismo brillo | El renglón del menú de la ficha se corre un punto |

**Las dieciséis cabeceras, seguidas.** Se miraron una debajo de la otra, en claro y en
oscuro. En la primera pasada se parecían dos parejas y se rehicieron: la barra de Orquídea
(una rama arriba con florecitas de puntos, igual a la parra de Uva) ahora es la vara
florida por el borde de abajo; y los remaches de Acero, solos, se confundían con las
estrellas de Azul noche: ahora van con las rayas del cepillado. Después de eso, Claude no
encontró dos que se confundan. Falta el ojo de Yesid.

### El botón «Pausar el movimiento»

- Va en la barra de arriba, junto al de claro y oscuro (❚❚). Al oprimirlo, todo se queda
  quieto donde estaba y el botón pasa a ► («Seguir el movimiento»). Al oprimirlo otra vez,
  sigue.
- **La pausa no se guarda:** dura hasta que se vuelva a oprimir o se cierre la página.
  «Quieto», en cambio, se queda guardado en el navegador.
- No sale donde nada se mueve: en «Quieto», con «menos movimiento» del sistema, al
  imprimir, ni en la página de siempre cuando se abre dentro de la nueva (ahí está el de la
  nueva).
- Con la pestaña escondida, el movimiento se para solo, como antes.

### La página de prueba

`/static/temas-animados.html`, solo para el equipo: no está en el menú y no la enlaza
ninguna pantalla. Tiene la barra de arriba como la de la página nueva, los 16 temas (y el
de alto contraste y el de siempre) para escoger, «Quieto / Suave / Festivo», el botón de
claro y oscuro, la pausa, y unas letras de muestra encima del fondo. Usa las mismas hojas y
el mismo JavaScript que el motor, y no le pide datos al servidor (solo pregunta, como
todas las páginas del motor, si hay una versión nueva para recargarse). En diciembre no se pone la
Navidad ahí: esa página no carga los disfraces.

### Lo que mostró F13 (P-292)

Con la regla estricta, **en claro, Café, Arena y Acero casi no se ven**: el dibujo se
distingue 4 de su fondo, y «se ve» pide 12. Pizarra queda tenue (7), como Grafito, Pino y
Cielo. En oscuro, Pizarra y Acero quedan apenas por debajo (11,7 y 11,4). Todos están en
`TENUES` con su porqué.

Lo que manda en cada caso es una letra del propio tema: el color de sus botones o de sus
rótulos, que tiene que leerse sobre el fondo que se mueve. Así cambiaría cada uno, medido
por el programa:

| Tema (en claro) | Como va (estricta) | Con los títulos a 4,5 | Sin contar el color del tema |
|---|---|---|---|
| Grafito | 7 | 7 | 14 |
| Pino | 9 | 11 | 40 |
| Cielo | 8 | 8 | 30 |
| Café | 4 | 4 | 22 |
| Arena | 4 | 7 | 24 |
| Pizarra | 7 | 7 | 14 |
| Acero | 4 | 4 | 14 |

- «Con los títulos a 4,5»: medir los títulos como letra. Ayuda poco: lo que manda casi
  siempre es una letra de 4,5.
- «Sin contar el color del tema»: el color de los botones y de los rótulos del tema se
  lee en las pestañas y en los botones, que van arriba y en sus propias cajas; el dibujo
  va debajo de las pestañas. *Lo propuso Claude.* Con eso los siete se ven. El riesgo:
  si en alguna pantalla un rótulo de ese color queda encima del dibujo, se lee menos. Eso
  se mediría en el navegador, pantalla por pantalla, antes de aplicarlo.
- **Yesid lo decidió el 07-12-2026: «sí, aplica la propuesta de P-292».** Cómo quedó, en
  la sección que sigue.

## P-292: el fondo ya no cuenta la letra del color del tema (07-12-2026)

Lo decidió Yesid el 07-12-2026: «sí, aplica la propuesta de P-292».

**Lo que se miró antes de aplicarlo.** En un navegador, contra el motor de prueba, en las
17 pantallas de la página nueva y en 15 de la de siempre (abierta dentro de la nueva), en
claro y en oscuro, con cada tema cuyo tono iba a cambiar: qué texto del color del tema
queda directamente sobre el fondo de la página, sin una caja debajo, y si pasa por encima
del dibujo, también al bajar por la pantalla. Salieron dos:

- la fila de pestañas de la Bandeja («Abiertas» y «Más (5) ▾»), que al bajar por la lista
  pasaba por encima del dibujo;
- el mes de «Resumen del mes» («· 2026-12»).

Desde ese día, los dos llevan el fondo de la página como fondo propio
(`.bj-pestanas` en `static/v2/v2.css` y `#rm-mes` en `static/index.html`). Sin tema
animado no cambia nada: es el mismo color de la página. La pantalla de Tarifas no abrió en
el motor de prueba, así que esa no se pudo mirar.

**Lo que cambió.** En la cuenta del tono del fondo ya no entra la letra del color del
tema (`--st-azul` y `--st-azul-boton`). En la barra de arriba sí sigue contando, porque
ahí la marca y el rol van encima del adorno. Lo que manda ahora en claro es la letra
tenue de la página (`#5b5d6b`) y, en oscuro, la letra tenue del modo oscuro.

| Tema | Fondo, en claro: antes → ahora | Fondo, en oscuro: antes → ahora |
|---|---|---|
| Azul noche | igual (22) | `#020f52` (42) → `#03146b` (54) |
| Océano | `#d2fefe` (13) → `#06f9f9` (49) | igual (16) |
| Índigo | igual (22) | `#070757` (50) → `#0a0a76` (65) |
| Grafito | `#e6e8f2` (**7, tenue**) → `#d4d7e8` (14) | igual (12) |
| Turquesa | `#cdfefe` (15) → `#06f9b0` (69) | igual (22) |
| Pino | `#e1faf1` (**9, tenue**) → `#8cebc0` (40) | igual (23) |
| Cielo | `#dff8fe` (**8, tenue**) → `#8ae5fc` (30) | igual (27) |
| Cobalto | igual (22) | `#020661` (56) → `#03077a` (69) |
| Lavanda | igual (23) | `#100950` (45) → `#160c6e` (60) |
| Uva | igual (27) | `#240740` (35) → `#300a57` (47) |
| Orquídea | `#fad6fa` (22) → `#f8caf9` (29) | `#2f0635` (30) → `#3c0743` (38) |
| Rosa | `#fecdef` (25) → `#fec8ee` (28) | `#370111` (29) → `#480217` (36) |
| Café de Santander | `#f9f4eb` (**4, casi no se ve**) → `#e9d6b4` (22) | igual (25) |
| Arena | `#f8f6ed` (**4, casi no se ve**) → `#e1d9b0` (24) | igual (21) |
| Pizarra | `#e5e9f3` (**7, tenue**) → `#d2d8e9` (14) | igual (**11,7, tenue**) |
| Acero | `#ebf3f4` (**4, casi no se ve**) → `#c5dde0` (14) | igual (**11,4, tenue**) |

- **En claro ya no queda ninguno tenue.** En oscuro siguen tenues Pizarra y Acero, apenas
  por debajo de 12: ahí lo que manda es la letra tenue del modo oscuro, que no es del tema.
- **Océano y Turquesa, en claro, quedan muy vivos** (un turquesa y un verde agua fuertes),
  porque en ellos ya no manda una letra sino el tope de color del tema. Son los mismos
  tonos que ya tenía su adorno de la barra de arriba.
- **Se aplicó en claro y en oscuro.** La propuesta hablaba del color del tema sin
  distinguir el modo, y sus números eran los de claro; aplicarla también en oscuro *lo
  interpretó Claude*. En oscuro cambian siete: se ven más. Si Yesid lo quiere solo en
  claro, se devuelve el oscuro sin tocar lo demás.
- **Lo que sí se sigue contando: el borde del foco**, el que marca dónde está el teclado
  (`--st-azul-vivo`), a 3 a 1, porque se dibuja por fuera de su caja, encima del fondo.
  *Lo propuso Claude* al aplicarla: no cambia ningún tono (se midió en los 16, en claro y
  en oscuro), y así el foco nunca se pierde encima del dibujo.
- **Lo que se cede.** Si una pantalla nueva pone un rótulo del color del tema directamente
  sobre el fondo, encima del dibujo se lee menos: medido con los tonos nuevos, la letra del
  tema da 5,4 a 1 o más en claro y 6,3 o más en oscuro, pero la del color de los botones
  puede bajar a 3,5 en claro (Cielo y Café). Por eso la prueba del navegador mira Inicio,
  la Bandeja y «Resumen del mes», en claro y en oscuro: ningún texto del color del tema
  sin su caja. Las otras pantallas se miraron una vez, el 07-12.
- `TENUES` quedó con dos (Pizarra y Acero, en oscuro), y `TENUE_MINIMO` subió de 3 a 5:
  lo que quede tenue tiene que distinguirse por lo menos eso.

## Quieto, Suave y Festivo

| Modo | Qué se mueve |
|---|---|
| Quieto | Nada. El tema se ve, y queda quieto |
| Suave | Solo el fondo, a la mitad de la velocidad. Es el que queda si no se escoge ninguno |
| Festivo | Todo: el fondo, la barra de arriba y el movimiento pequeño de cada tema |

- Lo escogido se guarda en el navegador de cada equipo.
- **Quieto no es la pausa.** La pausa detiene el movimiento un rato (el botón ❚❚ de la
  barra de arriba); Quieto lo deja así.

## Lo que ningún tema cambia

- **El papel no se disfraza.** En la pantalla «Analizar», donde están el escrito y los
  conceptos de la factura, el fondo que se mueve no se pone.
- **La letra se sigue leyendo.** El color de cada capa sale de una cuenta: es el tono del
  tema que más se ve sin que ninguna letra que quede encima baje de su contraste (4,5 a 1
  la letra, 7 a 1 los títulos).
- **Los colores que avisan no cambian:** el verde de lo listo, el ámbar de lo que vence y
  el rojo de lo vencido son los mismos con cualquier tema.
- **«Menos movimiento» lo apaga.** Si el equipo tiene encendida esa opción del sistema,
  nada se mueve, se escoja lo que se escoja.
- **Con la pestaña escondida no se mueve,** y al volver sigue.
- **Al imprimir no sale nada** del tema.
- **No baja nada de internet** ni trae imágenes: son dibujos escritos a mano.
- **No estorba:** las capas no reciben clics y el lector de pantalla no las lee.
- **El disfraz de temporada va encima.** Un tema animado no reemplaza el disfraz.

## Las medidas del piloto

Salen de `python tools/temas_animados.py`, que las imprime cada vez.

| Dónde | Tono | Sobre | La letra más justa |
|---|---|---|---|
| Fondo, en claro | `#b4defd` | `#f7f8fb` | la tenue (`#5b5d6b`): 4,59 a 1 |
| Barra, en claro | `#afbcfd` | `#fefeff` | la secundaria (`#454e5e`): 4,57 a 1 |
| Fondo, en oscuro | `#03146b` | `#0b0f19` | la tenue del modo oscuro (`#7c8aa0`): 4,56 a 1 |
| Barra, en oscuro | `#0421ae` | `#111726` | el azul de los rótulos (`#7ba5ec`): 4,60 a 1 |

- Qué letra queda encima de cada capa se midió en el navegador el 04-12-2026, en Inicio,
  Bandeja, Vencimientos, Conciliaciones y Radicación, en claro y en oscuro.
- Sobre el fondo de la página van el título de la pantalla (7 a 1) y la letra (4,5 a 1).
  En la barra de arriba no hay títulos: todo es letra.
- **En oscuro, hasta el 07-12 el fondo quedaba más apagado** (se distinguía 42): el azul
  de los rótulos, a 7 a 1, no dejaba más. Desde P-292 esa letra no cuenta sobre el fondo,
  y se distingue 54. Lo que manda ahora es la letra tenue del modo oscuro.
- **Peso:** con el piloto, los dos archivos pesaban 7.863 de los 30.000 que pueden pesar
  con los 16 temas dentro. Con Océano, Índigo y Grafito, 13.080. Con F12, 21.490. **Con
  los 16 y el botón de la pausa pesan 29.883.** Para que cupieran, en F13 cada tema dejó de
  llevar la marca `/* tema */` en la hoja: cada uno empieza en su renglón de tonos.

Los 16, con las medidas que imprime `python tools/temas_animados.py` (desde P-292,
07-12-2026; cómo estaban antes, en la sección «P-292»):

| Tema | Fondo, en claro | Fondo, en oscuro | Piezas animadas | Tipos | Pesa |
|---|---|---|---|---|---|
| Azul noche | `#b4defd` (se distingue 22) | `#03146b` (54) | 8 | 2 | 1.716 |
| Océano | `#06f9f9` (49) | `#032626` (16) | 7 | 3 | 1.874 |
| Índigo | `#dbd3fa` (22) | `#0a0a76` (65) | 5 | 2 | 1.558 |
| Grafito | `#d4d7e8` (14) | `#1d2035` (12) | 4 | 3 | 1.622 |
| Turquesa | `#06f9b0` (69) | `#02271c` (22) | 6 | 2 | 1.299 |
| Pino | `#8cebc0` (40) | `#072719` (23) | 6 | 2 | 1.541 |
| Cielo | `#8ae5fc` (30) | `#02204d` (27) | 6 | 2 | 1.324 |
| Cobalto | `#d3d5fd` (22) | `#03077a` (69) | 5 | 1 | 998 |
| Lavanda | `#e5d1fa` (23) | `#160c6e` (60) | 6 | 2 | 1.363 |
| Uva | `#f3ccf8` (27) | `#300a57` (47) | 5 | 2 | 1.495 |
| Orquídea | `#f8caf9` (29) | `#3c0743` (38) | 4 | 1 | 1.110 |
| Rosa | `#fec8ee` (28) | `#480217` (36) | 7 | 3 | 1.429 |
| Café de Santander | `#e9d6b4` (22) | `#371910` (25) | 7 | 2 | 1.353 |
| Arena | `#e1d9b0` (24) | `#25210e` (21) | 7 | 2 | 1.112 |
| Pizarra | `#d2d8e9` (14) | `#1a2135` (**11,7, tenue**) | 5 | 2 | 1.050 |
| Acero | `#c5dde0` (14) | `#142324` (**11,4, tenue**) | 3 | 1 | 1.093 |

En los 16, cada letra que queda encima da su contraste: lo imprime el programa en la ficha
de cada tema, con la letra más justa. El peso de cada tema cuenta su parte de la hoja y
sus dos dibujos.

## Lo que se vio de paso

- En oscuro, el rótulo «Más (5) ▾» de la Bandeja da 3,6 a 1 sobre el fondo, sin tema
  animado de por medio. Es de antes y no se tocó: queda anotado.
- La Pre-auditoría tiene sus colores fijos y no sigue el tema de color. Por eso no lleva
  todavía ni fondo ni adorno.

## Para quien programe el siguiente tema

1. Todo vive en `tools/temas_animados.py`. Los dos archivos de `static/` no se editan a
   mano: se corre el programa y se commitean.
2. Se escribe primero el **brief**, en una línea: material, movimiento y geometría. El
   tema que no se pueda decir así no está listo.
3. Se dibujan a mano las tres piezas en `ANIMADOS`: el `ambiente` (lienzo de 800 × 450),
   la `firma` (franja de 1600 × 32, de la que se ve el centro), el `css` con sus
   animaciones y la `micro` (una sola regla, con `transform`; el programa le pone «solo en
   festivo» y la apaga con «menos movimiento»). Mirar arriba «Dónde se ve cada cosa».
   Lo que gira o crece sobre sí mismo (una gota, un pétalo) lleva
   `transform-box:fill-box;transform-origin:center`.
4. Cada pieza se llama por lo que es (`ta-estrella`, `ta-ola`), y ese nombre es de un solo
   tema. Nada de nombres con números.
5. Solo se anima `transform` y `opacity`. Cada vuelta dura 4 segundos o más, hay como
   mucho 3 tipos de animación y 24 piezas animadas.
6. El tema se quita de `POR_HACER`.
7. `pytest tests/test_frontend/test_temas_animados.py` vuelve a medir todo: el contraste,
   el peso, lo que se mueve en cada modo, y lo mismo en un navegador de verdad. Si una capa
   queda por debajo de lo que pide «se ve», la prueba falla hasta que se anote en `TENUES`
   con su porqué.
8. La ficha del tema va en la bitácora, con las medidas que imprime el programa.
