### Temas animados: Océano, Índigo y Grafito — F11 completo (04-12)

**04-12-2026.** Es del frente del Motor de Glosas: el resto de F11 del plan único. Sigue
al piloto Azul noche (nota `2026-12-04_1528_…`), que Yesid fusionó ese mismo día (#1429);
se hizo sin esperar, porque él mandó seguir sin parar (G-71). Si algo del piloto no le
gusta, se corrige en los cuatro a la vez.

**Qué se hizo.** Los otros tres temas de F11, cada uno con su idea y dibujado a mano:

| Tema | Se reconoce por | Fondo | Barra de arriba | Micro |
|---|---|---|---|---|
| Océano | Un grabado de una ola | La cresta se riza y rompe hacia la izquierda; debajo suben burbujas en tres tandas | Dos hileras de crestas chicas que se mecen a destiempo, y burbujas | La tarjeta del tablero sube un punto al pasar el ratón |
| Índigo | Una aurora | Tres cortinas de rayos, enteros arriba y rotos hacia abajo, que se ondulan y se estiran cada una a su ritmo | Rayos cortos en el borde de arriba que brillan y se apagan | El renglón del menú se corre un punto al pasar el ratón |
| Grafito | Papel milimetrado | La rejilla se traza sola (horizontales, luego verticales), la punta del lápiz la recorre a escuadra, y se borra | Una regla de dibujo con su escuadra, y la punta que corre por ella | La pestaña sube un punto al pasar el ratón |

**Las fichas, medidas:**

| Tema | En claro | En oscuro | Piezas animadas | Tipos de animación | Pesa |
|---|---|---|---|---|---|
| Océano | Fondo `#d2fefe` (se distingue 13); la letra más justa da 7,06 a 1 | Fondo `#032626` (16); 4,58 a 1 | 7 | 3 | 1.909 |
| Índigo | Fondo `#dbd3fa` (22); 4,56 a 1 | Fondo `#070757` (50); 7,06 a 1 | 5 | 2 | 1.593 |
| Grafito | Fondo `#e6e8f2` (**7, tenue**); 4,57 a 1 | Fondo `#1d2035` (12); 4,58 a 1 | 4 | 3 | 1.659 |

Qué NO se mueve: en Océano, la espalda de la ola y el agua; en Índigo, nada queda quieto
(son cortinas); en Grafito, la regla y la escuadra. En «Quieto» se ven igual, sin moverse
(la punta del lápiz no sale).

**Tres cambios del motor, de paso:**

- **Cada tema trae su micro,** y todas van juntas en un bloque que el sistema apaga con
  «menos movimiento». Antes la del piloto se apagaba con una regla aparte.
- **Los temas grises se quedan grises.** El tono de las capas no se satura más que una vez
  y media el color del tema. Sin eso, la rejilla de Grafito salía azul vivo.
- **Las capas tenues quedan dichas.** Si una capa no llega a lo que pide «se ve», la prueba
  falla hasta que se anote en `TENUES` con su porqué. Hoy hay una: la rejilla de Grafito
  en claro.
- Para que quepan los 16 temas en 30 KB: los dibujos van con comillas simples dentro del
  JavaScript (no se escapan) y el JavaScript va sin sangrías. Pesan 13.080, y a cada uno
  de los 12 que faltan le quedan 1.410.

**Cómo se probó:** las pruebas de los temas corren solas para cada tema (contraste, peso,
presupuesto, lo que se mueve en cada modo), y las del navegador, con el piloto. Se miró en
el navegador cada tema, en claro y en oscuro. **Sin comprobar:** en el PC, con el ojo de
Yesid.

**Lo que se corrigió en el camino:** en Índigo, en foto quieta, los rayos parecían lluvia.
Ahora cada rayo es entero arriba y se rompe hacia abajo, como la luz que se apaga.

#### PENDIENTE
- Que Yesid mire los cuatro temas en el PC.
- Decidir la rejilla tenue de Grafito en claro (P-292).
- Medir otra vez Cielo y Café con el tope de saturación, cuando se hagan.

#### LO QUE SIGUE
- F12: Turquesa, Pino, Cielo, Cobalto, Lavanda y Uva, con la captura de las diez
  cabeceras seguidas.
- F13: Orquídea, Rosa, Café de Santander, Arena, Pizarra y Acero, el botón «Pausar el
  movimiento» y la página de prueba.

#### CHANGELOG
- `tools/temas_animados.py`: Océano, Índigo y Grafito en `ANIMADOS`; el campo `micro`;
  `saturacion_maxima`; `TENUES`; `_anillos` y `_rayos`; el JavaScript sin sangrías y los
  dibujos con comillas simples.
- `static/temas-animados.css` y `static/temas-animados.js` (generados).
- `docs/TEMAS_ANIMADOS.md`, `docs/DECISIONES_DEL_AUDITOR.md` (PU-31) y `PROYECTO.md`.
- Pruebas: `tests/test_frontend/test_temas_animados.py`.
