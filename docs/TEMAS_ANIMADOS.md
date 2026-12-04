# Los temas animados del Motor de Glosas

Son el movimiento de los 16 temas de color que ya se escogen en «Mi cuenta». No son un
sistema aparte ni temas nuevos: cada tema de color gana un fondo que se mueve, un adorno en
la barra de arriba y un movimiento pequeño de la página.

Yesid los pidió así el 02-12-2026 (G-67): «esos temas los quiero bien programados como de
página hecha con mucha programación y dedicación, no que suene a pura página web hecha con
IA». El 04-12-2026 mandó arrancarlos (G-71): «haz todo de una vez… sin necesidad de parar».
La regla con que se aceptan está en PU-31 de `docs/DECISIONES_DEL_AUDITOR.md`.

## En qué va (04-12-2026)

| Frente | Qué trae | Cómo va |
|---|---|---|
| F11 | El motor de los temas, el control «Quieto / Suave / Festivo» y el piloto, **Azul noche** | Hecho. Falta que Yesid lo mire en el PC |
| F11 (resto) | Océano, Índigo y Grafito | Por hacer |
| F12 | Turquesa, Pino, Cielo, Cobalto, Lavanda y Uva | Por hacer |
| F13 | Orquídea, Rosa, Café de Santander, Arena, Pizarra y Acero; el botón «Pausar el movimiento» y la página de prueba | Por hacer |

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

## Quieto, Suave y Festivo

| Modo | Qué se mueve |
|---|---|
| Quieto | Nada. El tema se ve, y queda quieto |
| Suave | Solo el fondo, a la mitad de la velocidad. Es el que queda si no se escoge ninguno |
| Festivo | Todo: el fondo, la barra de arriba y el botón |

- Lo escogido se guarda en el navegador de cada equipo.
- **Quieto no es la pausa.** La pausa detiene el movimiento un rato; Quieto lo deja así.
  El botón de la pausa llega con F13.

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
| Fondo, en oscuro | `#020f52` | `#0b0f19` | el azul de los rótulos (`#7ba5ec`): 7,07 a 1 |
| Barra, en oscuro | `#0421ae` | `#111726` | el azul de los rótulos (`#7ba5ec`): 4,60 a 1 |

- Qué letra queda encima de cada capa se midió en el navegador el 04-12-2026, en Inicio,
  Bandeja, Vencimientos, Conciliaciones y Radicación, en claro y en oscuro.
- Sobre el fondo de la página van el título de la pantalla (7 a 1) y la letra (4,5 a 1).
  En la barra de arriba no hay títulos: todo es letra.
- **En oscuro el fondo queda tenue.** Es el precio de los 7 a 1: un azul más claro detrás
  le bajaría el contraste al azul de los rótulos. Si Yesid lo prefiere más vivo, hay que
  bajar ese mínimo a 4,5 sobre el fondo que se mueve, y eso lo decide él (P-292).
- **Peso:** los dos archivos pesan 7.863 de los 30.000 que pueden pesar con los 16 temas
  dentro. A cada uno de los 15 que faltan le quedan 1.475.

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
   la `firma` (franja de 1600 × 32, de la que se ve el centro) y el `css` con sus
   animaciones y su micro.
4. Cada pieza se llama por lo que es (`ta-estrella`, `ta-ola`), y ese nombre es de un solo
   tema. Nada de nombres con números.
5. Solo se anima `transform` y `opacity`. Cada vuelta dura 4 segundos o más, hay como
   mucho 3 tipos de animación y 24 piezas animadas.
6. El tema se quita de `POR_HACER`.
7. `pytest tests/test_frontend/test_temas_animados.py` vuelve a medir todo: el contraste,
   el peso, lo que se mueve en cada modo, y lo mismo en un navegador de verdad.
8. La ficha del tema va en la bitácora, con las medidas que imprime el programa.
