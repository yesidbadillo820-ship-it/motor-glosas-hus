### Temas animados: el motor y el piloto Azul noche (04-12)

**04-12-2026.** Es del frente del Motor de Glosas: F11 del plan único. Yesid preguntó «en
que va lo de los temas animados?», y cuando se le dijo que esperaban la semana 4, mandó:
«haz todo de una vez… sin necesidad de parar» (G-71, que va en el PR #1426).

**Qué se hizo.** El primer pedazo de F11, que es el que el plan pide ver antes de seguir:

- **El motor de los temas.** Un programa (`tools/temas_animados.py`) arma los dos archivos
  que usa la página. No es un sistema nuevo: usa la misma lista de los temas de color.
- **El control «Quieto / Suave / Festivo».** Queda en «Mi cuenta», debajo de los temas, y
  se guarda en el navegador.
  - Quieto: el tema se ve y nada se mueve.
  - Suave: se mueve solo el fondo, a la mitad de la velocidad. Es el de entrada.
  - Festivo: se mueve todo.
- **El piloto: Azul noche,** completo, en claro y en oscuro.

**La ficha de Azul noche:**

| | |
|---|---|
| Se reconoce por | Una carta del cielo: constelaciones con sus líneas |
| Ambiente (el fondo) | Casiopea, Orión y la Cruz del Sur, arriba y a la derecha del título. Las estrellas titilan en tres tandas, y cada 18 segundos cruza una fugaz |
| Firma (la barra de arriba) | Una franja de estrellas en los bordes; en pantalla ancha, la Cruz del Sur entre el buscador y los botones |
| Micro | El botón principal se hunde un punto al oprimirlo |
| Qué NO se mueve | Las líneas de las constelaciones, el papel de «Analizar», las tarjetas y la letra |
| Contraste medido, en claro | Fondo `#b4defd`: la letra más justa da 4,59 a 1. Barra `#afbcfd`: 4,57 a 1 |
| Contraste medido, en oscuro | Fondo `#020f52`: el azul de los rótulos da 7,07 a 1. Barra `#0421ae`: 4,60 a 1 |
| Cómo se ve en Quieto | Igual, con las estrellas fijas y sin la fugaz |
| Costo | 1.875 letras de las 30.000 que pueden pesar los 16 temas. 8 piezas animadas, 2 tipos de animación |
| Pruebas | 52: una por regla, y las mismas reglas medidas en un navegador de verdad |

**Lo que no cambia con ningún tema:**

- El papel no se disfraza: en «Analizar» el fondo que se mueve no se pone.
- La letra se sigue leyendo. El color de cada capa sale de una cuenta, con las letras que
  de verdad quedan encima.
- Con «menos movimiento» del sistema, nada se mueve. Al imprimir no sale nada.
- El disfraz de temporada va encima. En diciembre manda la Navidad: para ver la barra de
  arriba del tema hay que quitar el disfraz o abrir con `?festivo=off`.

**Cómo se probó:**

- 52 pruebas nuevas. Las del navegador abren el motor de prueba y miden los tres modos,
  «menos movimiento», la impresión, el papel, el control de «Mi cuenta» y la Navidad
  encima.
- Siguen en verde las de los temas de color, Navidad, Halloween y la Pre-auditoría.
- Se deshizo cada regla, una por una, y las pruebas lo notaron: va en el PR.
- **Sin comprobar:** en el PC, con el ojo de Yesid. Las capturas van fuera del
  repositorio.

**Lo que propuso Claude, y falta que Yesid confirme:**

- que sin escoger nada quede en «Suave»;
- que con el disfraz de temporada puesto no salga el adorno de la barra (el fondo sí);
- qué letras se miden encima de cada capa: sobre el fondo de la página, el título (7 a 1)
  y la letra (4,5 a 1); en la barra de arriba, todo es letra;
- en «Analizar» el fondo se quita, en vez de taparlo con un color: así el papel no cambia
  ni un tono.

**Dos cosas vistas de paso:**

- **En oscuro el fondo queda tenue.** Con los títulos a 7 a 1, el azul de las estrellas no
  puede ser más claro. Si se quiere más vivo, hay que medir ese azul como letra (4,5), y
  eso lo decide Yesid (P-292).
- En oscuro, el rótulo «Más (5) ▾» de la Bandeja da 3,6 a 1 sobre el fondo, sin tema
  animado de por medio. Es de antes. No se tocó.

#### PENDIENTE
- Que Yesid mire el piloto en el PC, en claro y en oscuro, con Azul noche escogido.
- Decidir si en oscuro el fondo se deja tenue o se sube (P-292).
- La Pre-auditoría no sigue el tema de color (tiene sus colores fijos): no lleva fondo ni
  adorno todavía.

#### LO QUE SIGUE
- F11, el resto: Océano, Índigo y Grafito. Después F12 y F13.
- Con 7 a 1 estricto, la cuenta del programa dice que en claro el fondo de Cielo y el de
  Café casi no se van a ver (8 y 10; se ve desde 12). Se le cuenta a Yesid con el número
  cuando se hagan.

#### CHANGELOG
- `tools/temas_animados.py` (nuevo): el catálogo `ANIMADOS`, la cuenta del tono
  (`el_mas_visible`, `tonos`), `armar_css`, `armar_js` y la ficha de cada tema.
- `static/temas-animados.css` y `static/temas-animados.js` (nuevos, generados): 7.863
  letras entre los dos.
- `static/v2.html` y `static/index.html`: cargan esos dos archivos después de los del
  tema de color.
- `docs/TEMAS_ANIMADOS.md` (nuevo): la guía.
- `docs/DECISIONES_DEL_AUDITOR.md` (PU-31) y `PROYECTO.md`.
- Pruebas: `tests/test_frontend/test_temas_animados.py`.
