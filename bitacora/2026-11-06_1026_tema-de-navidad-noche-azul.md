### Tema de Navidad: «noche azul», como el video que mandó Yesid (06-11)

**Qué pidió.** Yesid mandó un video de un tema navideño de WordPress («Jingle
Bells», de una tienda de plantillas): «mira este video ese diseño de tema de esa
pagina algo asi es lo que me gustaria para el motor, ve dandome un visto bueno
mientras le envio lo de famisanar».
- Se le mandaron cuatro capturas del motor con ese estilo: la entrada, «Analizar
  glosa», el Tablero y el antes y después.
- Era una vista previa, sin tocar el motor.
- Contestó: «Si visto bueno AL TEMA». Quedó anotado en MP-12.

**Lo que cambió** (en `static/tema-navidad.css`; no se movió ningún selector):
- **La noche:** pasa del verde pino al azul, en la cabecera, el menú y la
  entrada. El azul SINAC y las demás variables cambian tono por tono y con la
  misma luz, así que todo lo que se leía se sigue leyendo. Las variables
  conservan su nombre (`--nv-verde…`), aunque ya no sean verdes.
- **La cabecera:**
  - una corona verde menta con moño rojo, en vez de la estrella;
  - pinitos y un regalo blancos al pie del cielo;
  - una franja de nieve, en vez de los bombillos de colores;
  - sin ramas en las esquinas.
- **El menú:** la opción elegida va en rojo (antes en dorado).
- **La página:** blanca con copos azul noche al 6 % (antes crema con bastones).
  El 6 % es el tope que cuida que la letra se lea encima. Los títulos de cada
  pantalla y «Mi día» van en azul noche; el rojo queda en botones y detalles.
- **El saludo** («Buen día») va en letra manuscrita, Dancing Script, que se
  carga de Google Fonts junto con las demás letras en `static/index.html`. Sin
  conexión sale la cursiva del equipo.
- **La entrada:**
  - arriba, la corona;
  - copos solo a la derecha y arriba, lejos de la letra;
  - «¡Feliz Navidad!» en letra manuscrita, encima de «Motor de Glosas IA»;
  - al pie, a todo lo ancho, colinas de nieve con pinos, regalos y estelas de
    estrellas en blanco.
- **En el celular:** la franja de arriba lleva solo la corona. El pie de la
  entrada lleva el mismo paisaje, pero con pinos azul noche y nieve gris
  azulada, porque el blanco no se vería.
- **Lo que no cambió:**
  - el papel para la EPS, que no se disfraza;
  - al imprimir no sale nada del tema;
  - «Quitar tema»;
  - las fechas: del 1 de noviembre al 31 de diciembre;
  - los botones principales, en rojo.

Los dibujos (la corona, los pinos, los regalos, las colinas y los copos) son
propios: se tomó el estilo del video, no sus imágenes.

**Pruebas.**
- Las del tema de Navidad, las de Halloween, las de la Pre-auditoría y las de
  los temas festivos: 385 pruebas, todas pasan.
- Ocho de ellas se ajustaron porque pedían a propósito lo de antes (la
  estrella, la guirnalda, las ramas, el verde y el paisaje viejo). Siguen
  cuidando lo mismo:
  - que nada tape un botón, de 768 a 1920 px;
  - que el paisaje no se vea cortado y que los regalos se apoyen en la nieve;
  - que en el celular el paisaje solo salga si cabe;
  - que lo elegido y los botones tengan el color del tema.
- Las capturas finales se tomaron con el motor de verdad (sin la base de datos)
  en 1440 × 900 y en un celular de 390 × 844.

**Lo que se vio y no se tocó.**
- En Vencimientos, los títulos de las columnas de la tabla casi no se leen:
  letra gris oscuro sobre fondo oscuro.
- Pasa con cualquier tema, por cómo están escritas `thead th` y
  `.tbl-modern th` en `static/index.html` (renglones 1687 y 1870).
- Se le ofreció a Yesid arreglarlo de una vez; no lo ha aprobado.

**El menú de la página nueva (v2), 06-11 por la tarde.**
- **Lo que pidió Yesid**, con la foto del menú de la v2: «ESTA ZONA TAMBIEN ME
  GUSTARIA QUE FUERA PARTE DEL TEMA LA VEO ASI COMO MUY PALIDA».
- **Por qué se veía así:** la v2 solo recibía del tema el azul de la noche. La
  esfera que cuelga y la nieve que cae están en el renglón «Navegación» del menú
  de la página de siempre, y la v2 no lo tiene.
- **Lo que lleva ahora**, todo con dibujos que ya tenía el tema:
  - el cielo, con los copos del fondo de la página en blanco y estrellitas
    doradas;
  - al pie, el bosque nevado de la entrada: pinos, tres regalos y la estrella
    fugaz. Es el mismo dibujo, recortado al ancho del menú y a su tamaño.
    - La caja de SINAC queda sobre la nieve.
    - Primero se puso al final de la lista, pero en una pantalla baja se
      cortaban los pinos. Con «Más herramientas» abierta, la lista baja con su
      barra y el bosque no se habría visto.
    - Por eso va fijo en el pie: nunca tapa una opción.
  - nieve sobre el letrero «Res. 2284/2023 · vigente»;
  - los dibujos de cada opción en dorado;
  - la opción elegida en cinta roja, con una franja de bastón de caramelo;
  - «4462 vencidas» en rojo, para que se siga notando como alerta;
  - el número de «Más herramientas» en verde menta, y un copo dorado en la raya.
- **Lo que se cuidó:**
  - **La letra se lee.**
    - Los copos van al 16 % y las estrellitas al 20 %.
    - Con las estrellitas al 55 % del primer dibujo, la letra más tenue del
      menú (la flechita «↗») quedaba por debajo de 4,5. Ahora todo da 4,5 o
      más.
  - **Lo demás no cambia:**
    - nada de esto sale al imprimir;
    - los adornos no reciben clics;
    - no se mueve nada nuevo;
    - con el menú plegado quedan los dibujos dorados, la cinta y los copos.
  - **Se probó en el navegador:**
    - a 1440×900, en claro y en oscuro;
    - en una pantalla de 768 px de alto;
    - plegado;
    - con «Más herramientas» abierta, como en su foto.

**Nieve en los botones y un dibujo por botón (06-11, en la noche).**
- **Lo que pidió Yesid**, con las fotos del menú: «tambien me gustaria que los
  botones tuvieran algo asi como nieve de navida y que no salgan repetidos veo
  que se ven algunos repetidos». En la foto había dos aviones de papel iguales.
- **Los repetidos eran 17 botones:**
  - tres gráficas de barras: Informes, Mando ejecutivo y Tablero;
  - tres lápices: Analizar glosa, Salud Total y Sugerencias;
  - tres aviones: Radicar facturas, Radicación ante entidades y Radicar en
    portales;
  - dos engranajes, dos bandejas, dos documentos, dos validadores, dos flechas
    de importar, dos relojes y dos pre-auditorías;
  - y el del Buzón nuevo, que salía igual a «Bandeja de glosas».
- **Ahora** cada botón tiene su propio dibujo: hoja de cálculo, buzón de cartas,
  lista con chulos, archivo, gráfica que sube, red, edificio, globo, tacómetro,
  torta, pulso, insignia, capas, bombillo, llave, corazón y clip.
  - En la pantalla se contaron 37 botones y ninguno repetido.
  - La prueba `tests/test_frontend/test_el_menu_v2_no_repite_iconos_y_lleva_nieve.py`
    no deja repetir ni el nombre ni el trazo.
- **La nieve (lo propuso Claude):**
  - cada botón lleva encima una capita fina, con la nieve del letrero de la norma
    en grumos;
  - al pasar el mouse, o al llegar con el teclado, le cae una capa gruesa, y el
    elegido la conserva;
  - nunca tapa la letra: va en el borde de arriba, sobre el relleno;
  - sin animación si el equipo pide menos movimiento.

#### PENDIENTE

- Que Yesid diga si se arregla lo de los títulos de la tabla de Vencimientos.
- El modo oscuro en azul noche no lo ha visto Yesid.
- El menú de la v2 ya tiene el visto bueno de Yesid («si visto bueno»). Falta
  fusionarlo y que llegue al PC.

#### LO QUE SIGUE

- Al fusionarse, el autodespliegue lo deja en el PC.

#### CHANGELOG

- `static/tema-navidad.css`:
  - la paleta y los modos claro y oscuro, en azul noche (con la misma luz);
  - en la cabecera, la corona, los pinitos y la franja de nieve; `.dz-luces` y
    `.dz-rama` con `display: none`;
  - el menú, con lo elegido en rojo;
  - los copos de la página;
  - los títulos y «Mi día» en `--nv-verde-noche`, y `#pa-saludo-texto` en
    Dancing Script;
  - en la entrada, la corona, los copos, `--nv-paisaje` (de noche, a todo lo
    ancho) y `--nv-paisaje-dia` (para el pie del celular), y
    `.login-hero-claim::before` con «¡Feliz Navidad!»;
  - en el celular, solo la corona en la franja de arriba.
- `static/index.html`: Dancing Script en el enlace de Google Fonts.
- `tests/test_frontend/test_el_tema_de_navidad_se_nota.py`: ocho pruebas
  ajustadas al diseño nuevo, cuidando lo mismo.
- `docs/DECISIONES_DEL_AUDITOR.md`: MP-12, la «noche azul» del 06-11.
- 06-11 por la tarde: `static/tema-navidad.css`, sección «4b. El menú de la
  página nueva (v2)», con sus reglas bajo `.pagina-v2 .sidebar-nav`:
  - el cielo (`background-image`);
  - `.sn-pie`, con el bosque, `padding-top: 84px` y la nieve desde los 76 px;
  - `.sn-norma::before`, la nieve del letrero;
  - `.sn-ico` en dorado;
  - `.sn-item.active` en cinta roja, y su `::before` de bastón;
  - los avisos rojo y verde;
  - `.sn-mas` con el copo.
- `tests/test_frontend/test_el_tema_de_navidad_se_nota.py`: 4 pruebas del menú
  de la v2 y 35 de contraste de su letra.
  - Una de ellas cuida que el bosque no tape pinos ni regalos y que su nieve
    siga en el pie sin raya.
  - Con las estrellitas al 55 % o con `overflow` en la cinta, fallan 9.
- 06-11 en la noche:
  - `static/v2/v2-base.js`: 17 dibujos nuevos en `TRAZOS`, y los `ico` de «Más
    herramientas»;
  - `static/v2.html`: «Subir Excel» con la hoja de cálculo;
  - `static/tema-navidad.css`: `.sn-item::after`, la capita de nieve, con
    `:hover`, `:focus-visible` y `.active`, y sin animación con
    `prefers-reduced-motion`;
  - la prueba nueva, con 7 casos.
