### MP-12 · La Navidad se pone sola el 1 de noviembre, con el mismo cambio completo de Halloween (27-10)

**El pedido.** Yesid, 27-10-2026, después de pedir Halloween: «y cuando se acabe el mes automáticamente se coloque un tema bien navideño». Está en DECISIONES, MP-12: la Navidad va del 1 de noviembre al 25 de diciembre (antes, solo del 18 al 25). Del 26 de diciembre al 2 de enero sigue Año Nuevo, como estaba.

**Lo que se hizo.** Desde el 1 de noviembre el motor se viste de Navidad solo, sin que nadie toque nada. Usa la misma maquinaria de Halloween: el estilo vive en una hoja aparte, `static/tema-navidad.css`, que solo rige en pantalla. Al imprimir no sale nada.
- **Modo claro** (con el que arranca el motor):
  - la cabecera y el menú quedan de noche de pino (verde muy oscuro);
  - a lo largo del borde de abajo de la cabecera va una guirnalda de luces de colores que titilan despacio;
  - una estrella en el cielo que sobra de la cabecera, con unos pocos copos de nieve que caen;
  - ramas de pino con bolitas en las dos esquinas de arriba;
  - el fondo de la página es crema, con copos, estrellitas y bastones casi transparentes;
  - los botones principales van en rojo navideño y los secundarios en verde;
  - el azul de SINAC pasa a verde pino.
- **Modo oscuro:** noche de pino, con los títulos en dorado y los botones en rojo.
- **La pantalla de entrada:** el panel de la izquierda queda de noche, con una estrella grande, pinos con luces, regalos y nieve. Los campos no se tocan; «Ingresar» va en rojo.
- **Una esfera roja** cuelga en el menú, junto a «Navegación», y un **muñeco de nieve** sale en las pantallas vacías.
- **La lluvia** de la temporada cae con dibujos de color: copos, estrellas, regalos, bastones y esferas.
- **El letrero de arriba** queda de noche con letra crema. Así se corrige, para la Navidad, el contraste bajo que tenía (rojo sobre rosado, 4,3 a 1). Los letreros de los demás temas no se tocaron.
- **Lo morado y rosado de siempre** pasa a rojo y verde durante la Navidad: la vista elegida y el botón de Mis glosas, y la etapa y el tono elegidos en «Todos los campos» de Analizar.
- **«Quitar tema»** del letrero deja quitada toda la Navidad en ese navegador. Antes lo quitado volvía a los 15 días, y la Navidad ahora dura 55.
- **Lo que respeta, igual que Halloween:**
  - el papel no se disfraza: el escrito para la EPS sigue blanco con letra oscura, en claro y en oscuro;
  - toda letra se lee, con 4,5 a 1 o más, también encima del dibujo del fondo;
  - con «menos movimiento» en el computador no se mueve nada y no caen copos;
  - ningún adorno recibe clics ni tapa un botón o una letra, medido en anchos de 390 a 1920 px;
  - no baja nada de internet;
  - en el celular no hay desplazamiento a los lados.

**Cómo se comprobó.**
- La prueba nueva, `tests/test_frontend/test_el_tema_de_navidad_se_nota.py`, tiene 158 casos. Corrió verde junto con la de Halloween (136), sin cambiarle nada a lo que Halloween hace.
- Toda la carpeta `tests/test_frontend/` corrió verde: 1.710 pruebas.
- La prueba de la pantalla de verdad (`test_todo_se_lee_y_se_entra_sin_estorbos`) se corrió además con la Navidad puesta, y también salió verde. Esa prueba mira el contraste del escrito, la entrada y la espera.
- Las fotos se tomaron con el motor de prueba y la fecha del navegador en el 15 de noviembre, para que el tema saliera solo:
  - claro, en escritorio y en portátil;
  - oscuro;
  - celular, claro y oscuro, y con el menú abierto;
  - la entrada;
  - el resultado (papel blanco);
  - el Tablero;
  - Mis glosas vacía;
  - con `?festivo=off`.

**La revisión del 28-10 (tres revisores, en un navegador). Lo que se arregló:**
- **La sombra de la cabecera** oscurecía la letra que queda justo debajo al bajar la página. La letra gris de ayuda daba 3,2 a 1 en los primeros 10 px (en Mando, Contratos y tarifas, Usuarios y Automatización). Ahora la sombra tiene la fuerza de la de siempre, y esa letra da 4,98 a 1 en el primer píxel y más de 5 desde el segundo (medido en Chromium). Se arregló igual en Halloween, que tenía la misma sombra.
- **Quitar una vista previa ya no apaga la Navidad.** Si alguien la miraba antes de tiempo (con `?festivo=navidad` el 30 de octubre) y pulsaba «Quitar tema», la Navidad no salía en todo noviembre ni diciembre en ese navegador, y sin avisar. Ahora, si lo que se ve no es el tema de la fecha, «Quitar tema» quita la vista previa y vuelve «Auto».
- **La nieve se ve en todos los anchos.** La estrella y los copos de la cabecera solo caben en el cielo que sobra entre la marca y los botones. Con los botones a la vista no sobra nada de 1024 a 1280 px, ni de 1536 a 1600 (lo que da un portátil con Windows al 125 %). Ahora los copos también caen en el renglón «Navegación» del menú, alrededor de la esfera, sin tocar la palabra ni el botón de plegar.
- **La entrada:** la nieve del paisaje empezaba con un escalón recto y se veía cortada; ahora sube en curva desde abajo, y los regalos quedan apoyados encima (antes estaban metidos dentro del blanco).
- **La entrada en el celular** casi no era navideña: solo tenía una estrella. Ahora los pinos con los regalos van al pie de la pantalla, debajo de la caja de entrada. Salen solo en pantallas de 780 px de alto o más; en una más baja la caja los taparía a medias.
- **Lo común a los dos disfraces** (que el papel no se disfrace, el tamaño de la lluvia) estaba copiado en las dos hojas: 50 renglones iguales. Ahora vive una sola vez, en `static/tema-disfraz-comun.css`. Halloween se ve igual píxel por píxel (comparado en claro, oscuro, 1024, 1440 y 390 px, y en la entrada).
- **Una precisión sobre la entrega anterior:** a la prueba de Halloween no solo se le cambiaron dos comentarios. Se ajustaron cinco pruebas, porque la Navidad ya trae disfraz y el 15 de noviembre ya es Navidad. Lo que Halloween hace en pantalla no cambió. En esta revisión se le cambiaron tres más: ahora leen la regla del papel en la hoja común.
- **Cómo se comprobó la revisión:** la prueba de Navidad pasa a 175 casos y la de Halloween sigue con 136; las dos corrieron verdes, y toda la carpeta `tests/test_frontend/` también (1.727). Cada arreglo nuevo se probó también al revés: con el defecto puesto otra vez, su prueba falla. Las fotos se volvieron a sacar (01 a 11, más la 12 de la entrada en el celular y la 13 a 1536 px con la nieve en el menú).

#### PENDIENTE
- **Que Yesid mire las fotos y confirme lo que decidió Claude** (anotado en DECISIONES, MP-12):
  - el azul pasa a verde pino;
  - los botones van en rojo y verde;
  - el muñeco de nieve en lo vacío;
  - lo morado de Mis glosas y de la etapa pasa a rojo y verde;
  - «Quitar tema» quita toda la Navidad.
- **Visto y no arreglado** (no es de este cambio; pasa igual sin tema):
  - con la cabecera llena (coordinador, con todos los botones a la vista) y la ventana angosta, los botones de la derecha se montan sobre los de la izquierda. A 768 px, la campana tapa el botón del menú;
  - el letrero de los otros temas sigue con contraste bajo (20 de Julio ~1,9; San Valentín ~4,3);
  - sin tema, la letra gris de ayuda da 4,43 en el primer píxel bajo la cabecera (la sombra de siempre). No se tocó.
- **Visto en la revisión y no arreglado:**
  - en Halloween, la rayita naranja que brilla bajo la cabecera echa su luz unos 3 px hacia abajo: ahí la letra gris de ayuda da 4,2 a 4,4. Halloween termina el 31 y es parte de su diseño; no se tocó;
  - la estrella de la cabecera sigue saliendo solo donde sobra cielo. En los anchos donde no cabe, la Navidad se ve en la nieve del menú, la guirnalda, las ramas y el arbolito con su estrella junto a SINAC;
  - en el celular, la cabecera no tiene cielo: ni estrella ni nieve arriba (la nieve sale al abrir el menú).

#### LO QUE SIGUE
- Fusionar antes del viernes 31. El sábado 1 de noviembre la Navidad tiene que salir sola, y el autodespliegue la deja en el PC.

#### CHANGELOG
- 28-10 (revisión):
  - `static/tema-disfraz-comun.css` (nuevo): el papel no se disfraza y el tamaño de la lluvia con dibujos, para todo disfraz (`html[data-skin]`), dentro de `@media screen`; se enlaza antes de las hojas de cada disfraz;
  - `static/tema-halloween.css` y `static/tema-navidad.css`: sin el bloque copiado; la sombra de la cabecera pasa a `0 4px 24px` al 18 %;
  - `static/tema-navidad.css`: `.disfraz-menu` (la nieve del renglón «Navegación»), `--nv-caida` en `nv-nevar` (82 px en la cabecera, 60 en el menú), `--nv-paisaje` en `#login-screen` (la nieve en curva y los regalos encima), y `.login-form-pane::after` en el celular;
  - `static/index.html`: `_ADORNOS_MENU` y `_ponerDisfraz` con dos grupos de adornos (cabecera y menú); `_mostrarTemaFestivo` (el final de `aplicarTemaFestivo`); `quitarTemaDeTemporada` quita la vista previa si el tema no es el de la fecha;
  - `static/sw.js`: caché v12;
  - pruebas: la de Navidad suma lo común (contra los dos disfraces), la sombra, la vista previa, la nieve del menú, el paisaje y la entrada del celular; la de Halloween lee la regla del papel en la hoja común.
- `static/tema-navidad.css` (nuevo):
  - todas las reglas van dentro de `@media screen` y bajo `html[data-skin="navidad"]`;
  - los dibujos van en SVG dentro de la hoja;
  - la estrella y los copos van en `.dz-cielo`, un pedazo más de la fila de la cabecera. Ocupa solo el hueco entre la marca y los botones, y sin hueco no sale;
  - la guirnalda es `header::after` (10 px, sin clics) y su brillo es `.dz-luces`;
  - las ramas miden 120 px y se esconden por debajo de 980 px. Con 150, a 1024 px la punta pasaba detrás de la campana y del nombre de la persona.
- `static/index.html`:
  - `getTemaFestivoHoy` da Navidad del 1-11 al 25-12;
  - `TEMAS_FESTIVOS.navidad` lleva `skin`, `dibujos`, `corto` y el mensaje nuevo;
  - `_ADORNOS_DISFRAZ.navidad`;
  - el enlace a la hoja;
  - el selector dice «🎄 Navidad (1 nov – 25 dic)»;
  - lo quitado con «Quitar tema» dura hasta 60 días (antes 15).
- `static/sw.js`: el caché sube a la v11.
- `tests/test_frontend/test_el_tema_de_navidad_se_nota.py` (nuevo, 158 casos):
  - la hoja y su alcance, y que solo mueva transform y opacity;
  - el papel idéntico, comprobado en Chromium;
  - la fecha: 31-10 Halloween, 1-11 y 25-12 Navidad, 26-12 Año Nuevo;
  - «Quitar tema», «Desactivar» y «Auto»;
  - el contraste WCAG;
  - en Chromium, que nada tape un botón ni una letra de 390 a 1920 px, la guirnalda, menos movimiento y el menú del celular.
- `tests/test_frontend/test_el_tema_de_halloween_se_nota.py`: sus herramientas reciben la hoja que van a leer y el guion del navegador recibe el disfraz, para que la de Navidad las use. Los ejemplos de «tema sin disfraz» pasan de Navidad a Año Nuevo, y las fechas de «fuera de temporada» pasan del 15 de noviembre al 15 de septiembre.
