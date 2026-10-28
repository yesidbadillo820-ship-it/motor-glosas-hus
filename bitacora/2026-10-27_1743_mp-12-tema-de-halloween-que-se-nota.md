### MP-12 · El tema de Halloween se nota en todo el motor, y ya se puede quitar (27-10)

**El pedido.** Yesid, 27-10-2026: «habria una posibilidad de cambiarle como el color a el motor y colocarle algo asi de hallowean, como algo muy tematico?». Sobre el tema que había: «si se nota el tema solo que no es algo muy visible y no genera nada de cambios es como que solo sale una calbaza y ya». Después agregó: «y cuando se acabe el mes automáticamente se coloque un tema bien navideño». Está anotado en DECISIONES, MP-12.

**Lo que había.** Del 25 al 31 de octubre, el tema festivo de Halloween («Día de los Niños») solo cambiaba el ícono del saludo, teñía de naranja algunos bordes, ponía un letrero arriba y dejaba caer emojis durante 9 segundos. Además, «✕ Desactivar tema» no lo quitaba: volvía a «automático» y, como la fecha caía en temporada, el tema se ponía otra vez solo.

**Lo que se hizo.** Cuando el tema de Halloween está activo, el motor se viste completo. El estilo vive en una hoja aparte, `static/tema-halloween.css`, y solo rige en pantalla: al imprimir no sale nada.
- **Modo claro** (con el que arranca el motor):
  - la cabecera y el menú quedan de noche, con luna, estrellas, telarañas, una arañita colgando y una línea naranja que brilla;
  - el fondo de la página es color calabaza, con murciélagos y calabacitas casi transparentes;
  - los botones principales van en naranja y el azul de SINAC pasa a morado.
- **Modo oscuro:** noche morada, con los títulos en naranja.
- **La pantalla de entrada** también: el panel de la izquierda queda de noche, con luna, murciélagos y calabazas, y el botón «Ingresar» va en naranja. Los campos no se tocan.
- **Murciélagos** que cruzan la cabecera de vez en cuando, y un fantasmita en las pantallas vacías.
- **La lluvia** de la temporada cae con dibujos de colores, y no sale mientras alguien está escribiendo su clave.
- **El papel no se disfraza** (regla del 06-10): el escrito para la EPS sigue blanco con letra oscura, en claro y en oscuro. Una prueba con el navegador lo comprueba.
- **La letra se sigue leyendo:** todo par de letra y fondo del disfraz tiene contraste de 4,5 a 1 o más, también sobre el dibujo del fondo.
- **Con «menos movimiento»** en el computador, no hay animaciones ni murciélagos.
- **El tema se puede quitar:**
  - «✕ Desactivar tema» (en Usuarios) los apaga todos, aunque la fecha caiga en temporada;
  - el enlace «Quitar tema» del letrero quita solo el de esta temporada. En Navidad, o al año siguiente, el tema vuelve solo;
  - «Auto», o `?festivo=auto`, lo devuelve.
- **Un arreglo para todos los temas:** el letrero de arriba ahora le deja a la página su alto real. En el celular ocupa tres renglones y tapaba la cabecera y el menú. También la franja de capacitación queda en su sitio.

**Revisión en contra.** Tres revisores (lectura, que no dañe nada, que se note) dejaron 17 hallazgos, y se corrigieron 13:
- la luna tapaba botones en anchos de pantalla comunes;
- el menú del celular quedaba debajo de la cabecera;
- la entrada no tenía nada de Halloween;
- la lluvia caía detrás de la entrada;
- el dibujo del fondo bajaba el contraste;
- la telaraña tapaba «Salir»;
- «Quitar tema» apagaba también la Navidad;
- el saludo salía repetido.

Los que no se tocaron ya fallaban antes del disfraz: la pestaña activa de Mis glosas (4,40) y el encabezado de Vencimientos en oscuro. Las fotos finales están en el chat del 27-10.

#### PENDIENTE
- **Que Yesid mire las fotos y confirme lo que decidió Claude** (anotado en DECISIONES, MP-12):
  - el azul de SINAC pasa a morado en todo el motor durante la temporada, también en la entrada;
  - el fondo calabaza es #FFF7ED: con uno más oscuro, el rojo de «Vencidos» quedaba debajo de 4,5;
  - el fantasmita reemplaza el dibujo de siempre en lo vacío;
  - «Quitar tema» del letrero quita solo el de la temporada;
  - existe `?festivo=auto`.
- **El tema de Navidad**, con el mismo cambio completo, del 1-11 al 25-12. Tiene que estar fusionado antes del 31-10 para que salga solo.
- **Visto y no arreglado** (no es de este cambio):
  - el letrero de los otros temas tiene contraste bajo (20 de Julio ~1,9; Navidad y San Valentín ~4,3);
  - en oscuro hay cajas blancas escritas a mano con letra clara (Gold, Soportes, Tablero).

#### LO QUE SIGUE
- Fusionar antes del viernes 31. El autodespliegue lo deja en el PC.
- El tema de Navidad sobre esta misma base.

#### CHANGELOG
- `static/tema-halloween.css` (nuevo): todas las reglas dentro de `@media screen` y bajo `html[data-skin="halloween"]`. Los dibujos van en SVG dentro de la hoja; no se baja nada de internet.
- `static/index.html`:
  - `TEMAS_FESTIVOS.halloween` lleva `skin:'halloween'` y el título «¡Feliz Halloween!»;
  - `aplicarTemaFestivo` pone o quita `data-skin` y respeta `off` y `off:<tema>:<fecha>`;
  - «Quitar tema» en el letrero;
  - `_hacerEspacioAlAviso`, con ResizeObserver y `--alto-aviso`;
  - la lluvia queda pendiente mientras se ve la entrada;
  - el selector dice «🎃 Halloween / Día de los Niños».
- `static/sw.js`: sube la versión del caché.
- `tests/test_frontend/test_el_tema_de_halloween_se_nota.py` (nuevo, 136 casos):
  - la hoja y su alcance;
  - el papel idéntico con y sin disfraz, comprobado en Chromium;
  - el contraste WCAG de la paleta;
  - la lógica de `off` y `auto`, corrida en node con la fecha fija;
  - menos movimiento;
  - la cabecera y el menú en el celular.
