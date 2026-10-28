### MP-12 · La Navidad va hasta el 31 de diciembre, y la Pre-auditoría también se disfraza (28-10)

**El pedido.** Yesid, 28-10-2026, con una captura de la Pre-auditoría (la cabecera azul «Pre-auditoría — el consolidado como base de datos», las pestañas, las tarjetas de cifras y la tabla larga): «que el tema de navidad se coloque desde el 1 de noviembre hasta el 31 de diciembre y tambien se afecte el apartado de esta pagina y que halloween tambien se vea en esa pagina porque al momento no se ve». Está anotado en DECISIONES, MP-12.

**Lo que se hizo.**
- **Las fechas.** La Navidad sale sola del 1 de noviembre al 31 de diciembre (antes llegaba al 25). Año Nuevo queda del 1 al 2 de enero (antes empezaba el 26 de diciembre). El selector de Usuarios dice «🎄 Navidad (1 nov – 31 dic)».
- **«Quitar tema» alcanza para toda la Navidad.** Lo quitado ahora dura hasta 90 días (antes 60). Con 60 la Navidad de 61 días quedaba justo en el borde: quitada el 1 de noviembre, el 31 de diciembre ya iban 60. Una prueba recorre tres años, día por día, y confirma dos cosas:
  - ninguna temporada dura más que eso;
  - lo quitado un año no apaga el tema del año siguiente.
- **Una sola regla para las dos páginas.** Lo que decide qué tema va hoy estaba escrito solo dentro del motor:
  - la fecha;
  - `?festivo=…` en la dirección;
  - «✕ Desactivar tema» y «Quitar tema»;
  - la vista previa.

  Ahora vive en un archivo aparte, `static/temas-festivos.js`, y lo usan el motor y la Pre-auditoría. Lo que se quita en una página queda quitado en la otra, en ese navegador. El motor hace lo mismo que antes: sus pruebas pasan igual. Solo se les cambió de dónde leen esa parte.
- **La Pre-auditoría (`/preauditoria`) se disfraza en Halloween y en Navidad,** con lo mismo del motor:
  - **Halloween:** la cabecera de noche (morado y negro), con la luna a la derecha del título, telarañas en las esquinas, murciélagos que cruzan y la rayita naranja abajo. La pestaña elegida va de noche con letra naranja; los títulos, en calabaza, y el número de cada paso, en naranja. Los botones azules pasan a morado.
  - **Navidad:** la cabecera de noche de pino, con la guirnalda de luces abajo, la estrella con nieve a la derecha del título y ramas de pino en las esquinas. La pestaña elegida va de noche con letra dorada y raya roja; los títulos y el número de cada paso, en rojo. Los botones azules pasan a la noche de pino (verde casi negro); ver «La revisión» abajo.
  - **En los dos:** el fondo de la página toma el color del tema, con su dibujo casi transparente, y las tarjetas llevan arriba el borde del tema.
  - **El letrero de arriba,** con el saludo, «Quitar tema» y la ✕ para cerrarlo, va en su propio renglón, encima de la cabecera: no tapa la cabecera ni las pestañas.
- **Lo que es dato no se disfraza.** La tabla de facturas, las cifras de las tarjetas, el semáforo y el rojo de «VENCIDA» y de los valores vencidos quedan con sus colores de siempre. Los botones rojos (devolver, borrar) y el verde tampoco cambian.
- **Al imprimir no sale nada del tema,** ni el letrero ni los adornos. Lo que se descarga (el Excel, el PDF del oficio de devolución) lo arma el servidor y no lleva nada del tema.
- **Con «menos movimiento»** en el computador no se mueve nada: no cruzan murciélagos, no cae nieve y las luces no titilan.
- **Los temas sin disfraz** (Año Nuevo, San Valentín…) no cambian la Pre-auditoría: sigue como siempre.

**Cómo se comprobó.**
- **La prueba nueva,** `tests/test_frontend/test_la_preauditoria_se_disfraza.py`, tiene 50 casos. Abre la Pre-auditoría en Chromium con facturas inventadas (ningún paciente) y la fecha del navegador fija, y comprueba esto:
  - el 28 y el 31 de octubre sale Halloween; el 1 y el 15 de noviembre, y el 25 y el 31 de diciembre, la Navidad; el 1 de enero (Año Nuevo) y el 3 de enero, nada;
  - `?festivo=off` la deja normal, y sigue normal al volver;
  - «Quitar tema» la deja quitada; sobre una vista previa, vuelve el tema de la fecha;
  - la tabla, «VENCIDA» y las cifras rojas tienen el mismo color con y sin disfraz, y se leen (4,77 a 1 la más baja);
  - al imprimir, todo queda igual que sin tema;
  - a 390 px la página no se corre a los lados, y el letrero no tapa la cabecera;
  - de 1024 a 1920 px, la luna y la estrella no quedan detrás de ninguna letra ni botón;
  - con «menos movimiento», nada se mueve.
- **Las otras pruebas de los temas:** Halloween tiene 136 casos, Navidad 178 (antes 175) y la de los colores de los temas, 12. Las cuatro corrieron verdes.
- **Toda la carpeta `tests/test_frontend/`** corrió verde: 1.780 pruebas.
- **Cada arreglo se probó también al revés.** Se dañó a propósito y su prueba falló:
  - si la raya de Halloween se sigue moviendo con «menos movimiento»;
  - si el tope de lo quitado queda corto;
  - si el tema le cambia el color a una celda de la tabla.
- **Las fotos** se tomaron con el motor de prueba de verdad: sesión del coordinador, facturas inventadas cargadas en su base vacía, y la fecha del navegador fija. Están en la carpeta de fotos de la sesión:
  - Halloween el 28-10: escritorio de 1440 px, portátil de 1366 px, celular y la pestaña Estadísticas;
  - Navidad: escritorio el 15-11, portátil el 31-12 y celular, más la página entera;
  - con `?festivo=off`;
  - después de «Quitar tema».

  La Pre-auditoría no tiene modo oscuro: no hay foto de oscuro.

**La revisión (28-10, tres revisores).** Encontraron tres cosas, y las tres se comprobaron y se arreglaron:
- **Los enlaces de las tablas sí se disfrazaban.** En el Consolidado, el número de cada factura es un enlace, y en Oficios lo es el radicado; también «No soy yo — cambiar de usuario» en las ventanas. La regla de los enlaces del motor les llegaba: en Navidad salían verdes (el mismo verde de RADICADA) y en Halloween morados. La prueba no lo veía porque solo medía la tabla de Fuentes. Ahora, en la Pre-auditoría, los enlaces quedan en el azul de la página.
- **En Navidad, los colores del disfraz chocaban con los de la página.** En la Pre-auditoría el verde quiere decir «radicar» y el rojo, «devolver» o «vencido». Pasaba esto:
  - en la ventana «Auditar factura», «Dejar pendiente» salía verde al lado de «✔ Soportes completos — radicar»;
  - el botón «Auditar» salía verde junto a RADICADA;
  - todas las tarjetas de cifras llevaban arriba una raya roja, también «OK radicar», «Verde» y «Completados».

  Ahora los botones azules y esa raya van en la noche de pino de la cabecera, un verde casi negro que en esa página no significa nada. Los títulos y el número de cada paso siguen en rojo navideño, porque son encabezados y no un estado. En Halloween (morado y naranja) no había choque y no se tocó.
- **Una prueba de fechas no comprobaba lo que prometía.** Debía asegurar que una Navidad quitada un año vuelva sola al año siguiente. Pero medía de un 1 de noviembre al siguiente (365 días), y lo que cuenta es del 31 de diciembre al 1 de noviembre siguiente (305 días). Con un tope de 320 días la prueba seguía verde, aunque así la Navidad no volvía. Hoy el tope es de 90 días y todo funciona. Ahora la prueba mide bien y hay un caso más: quitada el 31-12-2026, sale el 1-11-2027.

Cómo se comprobó la revisión:
- **Pruebas nuevas.** La de la Pre-auditoría pasó de 50 a 67 casos:
  - abre las cinco pestañas y las ventanas del oficio y de auditar, con datos inventados;
  - compara cada celda, cada enlace y cada chip con y sin tema;
  - comprueba que ningún botón ni ninguna tarjeta tome el verde de radicar o el rojo de devolver.
- **Cada prueba nueva se corrió también con lo de antes, y falló:**
  - con las hojas de antes fallaron 10: los enlaces del Consolidado, de Oficios y de las dos ventanas, más los botones verdes y la raya roja de Navidad;
  - con el tope en 320 fallaron las dos de fechas.
- **Resultados de hoy:**
  - las cuatro pruebas de los temas, 394 casos, en verde;
  - toda la carpeta `tests/test_frontend/`, 1.798 pruebas, en verde.
- **Las fotos se volvieron a tomar** y reemplazan las anteriores. Se tomaron con el motor de prueba y la sesión del coordinador, con facturas inventadas (PRB…, «EPS PRUEBA»). Hay cinco nuevas:
  - el Consolidado en Navidad, en Halloween y sin tema;
  - la ventana «Auditar factura» en Navidad;
  - las Estadísticas en Navidad.

#### PENDIENTE
- **Que Yesid mire las fotos y confirme lo que decidió Claude** (anotado en DECISIONES, MP-12):
  - en la Pre-auditoría no se disfrazan la tabla, las cifras, el semáforo ni el rojo de lo vencido;
  - los botones azules pasan a morado en Halloween y a la noche de pino en Navidad, y en Navidad la raya de las tarjetas de cifras también va en la noche de pino (no en rojo);
  - los enlaces de las tablas de la Pre-auditoría no cambian de color;
  - con los temas sin disfraz la Pre-auditoría no cambia;
  - «Quitar tema» vale para las dos páginas;
  - lo quitado dura 90 días.
- **Visto y no arreglado** (pasa igual sin tema; no es de este cambio):
  - en la Pre-auditoría, el número amarillo de «Pendientes» (#E8A200) se lee mal: 2,2 a 1 sobre blanco. El verde de «OK radicar» da 4,2;
  - en el celular, la pestaña Estadísticas se corre a los lados: mide 402 px en una pantalla de 390, por una tarjeta que pide 380 px de ancho mínimo. La pestaña Fuentes no se corre;
  - en el celular, la cabecera de la Pre-auditoría ocupa cuatro renglones (logo, título, usuario y «Cerrar sesión»).

#### LO QUE SIGUE
- Fusionar antes del viernes 31, junto con la Navidad. El sábado 1 de noviembre la Navidad tiene que salir sola en el motor y en la Pre-auditoría, y el autodespliegue la deja en el PC.

#### CHANGELOG
- `static/temas-festivos.js` (nuevo): `getTemaFestivoHoy` (Navidad 1-11 al 31-12; Año Nuevo 1 al 2-01), `TEMAS_FESTIVOS`, `_elegirTemaFestivo`, `_DIAS_QUE_DURA_LO_QUITADO` (90), `_temaFestivoDeLaPagina` (lee `?festivo=` y lo guardado, y guarda), `_quitarTemaGuardado` (lo que guarda «Quitar tema», y si era vista previa), `_ADORNOS_DISFRAZ` y `_ponerAdornosDelDisfraz(skin, grupos)`.
- `static/index.html`: carga el archivo en `<head>`, y sin su copia:
  - `aplicarTemaFestivo` llama a `_temaFestivoDeLaPagina`;
  - `quitarTemaDeTemporada` llama a `_quitarTemaGuardado`;
  - `_ponerDisfraz` le pasa a `_ponerAdornosDelDisfraz` sus dos grupos (la cabecera y el menú);
  - el selector dice «1 nov – 31 dic».

  Se tocó solo el bloque del tema, el `<head>` y esa opción.
- `static/preauditoria.html`:
  - carga `tema-disfraz-comun.css`, `tema-halloween.css`, `tema-navidad.css` y `temas-festivos.js`;
  - `<body class="pagina-preauditoria">`, y el título va dentro de `.cabecera-titulo` (sin tema se ve igual);
  - el letrero `#banner-festivo-global` con «Quitar tema» y ✕ (`_festivo_cerrado`, como en el motor), que al imprimir no sale;
  - `paPonerTema`, `paLetrero`, `paQuitarTema` y `paCerrarLetrero` van en un bloque propio, después del de la página.
- `static/tema-disfraz-comun.css`, sección 3 (para los dos disfraces):
  - el fondo de la página;
  - la cabecera guarda sus adornos (`isolation`);
  - el título ocupa el alto de la fila;
  - el `::after` del borde de abajo.
- `static/tema-halloween.css`:
  - la cabecera, la luna y la rayita son las mismas reglas del motor, con el selector de la Pre-auditoría al lado;
  - la rayita de la Pre-auditoría se apaga con «menos movimiento»;
  - sección 12 nueva: la luna de alto a alto, los botones de la cabecera, la pestaña elegida, los títulos, el paso, `.btn-azul` y `.btn-borde`.
- `static/tema-navidad.css`:
  - la cabecera y la guirnalda son las mismas reglas del motor, con el selector de la Pre-auditoría al lado;
  - sección 12 nueva: el cielo de alto a alto con la nieve de 56 px, los botones de la cabecera, la pestaña elegida, los títulos, el paso, `.btn-azul` y `.btn-borde`.
- Revisión del 28-10:
  - `static/tema-halloween.css` y `static/tema-navidad.css`, regla de los enlaces (sección 6): `.pagina-preauditoria *` entra en la lista que esa regla deja por fuera;
  - `static/tema-navidad.css`, sección 12: `.btn-azul` con fondo `--nv-noche`, `.btn-borde` con letra y borde `--nv-noche`, y `.pagina-preauditoria .kpi` con `border-top-color: var(--nv-noche)`;
  - `test_la_preauditoria_se_disfraza.py`: `_tono` y `test_los_botones_y_las_tarjetas_no_toman_el_color_de_un_estado` (reemplaza a la que exigía el verde); en Chromium, la API de mentiras sirve también oficios, consolidado, devoluciones, estadísticas, el oficio 1 y la factura 1; pruebas nuevas `test_en_el_navegador_las_tablas_de_cada_pestana_no_se_disfrazan` y `test_en_el_navegador_ningun_boton_ni_tarjeta_toma_el_color_de_un_estado`;
  - `test_el_tema_de_navidad_se_nota.py`: `test_lo_quitado_dura_toda_la_temporada_mas_larga` mide del fin de una temporada al comienzo de la siguiente; nueva `test_quitada_el_ultimo_dia_vuelve_al_ano_siguiente`;
  - `static/sw.js` no cambia: la v13 de este mismo trabajo todavía no se ha publicado (en `motor-glosas` va la v10), y al fusionar ya renueva el caché con estas hojas;
  - `docs/DECISIONES_DEL_AUDITOR.md`, MP-12: lo que decidió Claude queda al día (los enlaces, la noche de pino), sin confirmar.
- `static/sw.js`: el caché sube a la v13.
- Pruebas:
  - `test_el_tema_de_halloween_se_nota.py`: corre `temas-festivos.js` junto con el bloque del tema, `_funcion` busca también en ese archivo, y la luna se lee con sus dos selectores;
  - `test_el_tema_de_navidad_se_nota.py`: las fechas nuevas (26-12 y 31-12 Navidad, 1-01 Año Nuevo); quitada el 1-11, sigue quitada el 31-12; el recorrido de tres años; la guirnalda y la sombra se leen con sus dos selectores; los adornos, en el archivo compartido;
  - `test_temas_festivos_se_leen.py`: lee el catálogo en el archivo compartido;
  - `test_la_preauditoria_se_disfraza.py`: nuevo.
- `docs/DECISIONES_DEL_AUDITOR.md`, MP-12: lo que decidió Claude el 28-10, sin confirmar.
