### Las fotos de Navidad en la entrada del motor (01-12)

**El pedido.** Yesid mandó cinco fotos de Navidad: «SE PODRIAN COLOCAR ESAS FOTOS AL
INICIO DEL MOTOR DE GLOSAS». Luego mandó la captura del ingreso de Medifolios
(server0medifolios.net): «QUE QUEDE ALGO ASI COMO ESTA», y la de la entrada del motor:
«PERO EN LA DE NOSOTROS». Es decir: el panel de la izquierda de la entrada con fotos que
van pasando, el texto encima, las rayitas y el botón de pausa, como el de Medifolios.

**Lo que se vio primero.** En la captura de Yesid la entrada no estaba navideña, aunque
el tema de Navidad va del 1-11 al 31-12. Se abrió la página aquí con la fecha de hoy:
en su navegador el tema estaba quitado («Quitar tema» o «✕ Desactivar tema»), y el botón
gris era el tema de color «Grafito». La captura de aquí salió igual a la suya. No es un
error: es lo que él escogió en ese navegador.

**Lo que se hizo (PN-95).**

- **Las fotos.** Llegaron pequeñas (500 px de ancho; la quinta, 612): en su pantalla
  habrían salido borrosas. Se agrandaron 4 veces con Real-ESRGAN, un programa de mejora
  de imagen de uso libre (licencia BSD), y se pasaron a WebP de 1600 y 800 px. Las cinco
  grandes pesan unos 500 KB entre todas, y las de celular, 200 KB. La quinta va en espejo,
  para que el regalo quede a la derecha, donde el velo es más claro. Están en
  `static/fotos-ingreso/`.
- **La entrada.** En temporada de Navidad, el panel de la izquierda pasa las cinco fotos,
  una cada 7 segundos, detrás de un velo azul. Arriba van la marca y «Motor de Glosas IA»;
  abajo, un texto por foto, las rayitas (una por foto, para saltar a cualquiera) y el
  botón de pausa. Los textos salen de la misma página, no hay frases nuevas:
  1. «¡Feliz Navidad!», en letra manuscrita, con el mensaje del tema;
  2. la frase de la entrada («Las respuestas técnicas y jurídicas…»);
  3. a 5. los tres puntos de «Lo que hace el motor».
- **Cuándo salen.** Del 1-11 al 31-12, las mismas fechas del tema de Navidad, y aunque
  el tema esté quitado en ese navegador. Fuera de temporada, la entrada queda como
  siempre. Una vista previa de otro tema (?festivo=halloween) no lleva fotos.
- **Que no estorben.** Se detienen con la pausa, con el mouse o el teclado sobre el texto
  o los botones, con la pestaña escondida y al entrar al motor. Si el equipo pide «menos
  movimiento», arrancan en pausa. En el celular va solo el título de cada foto, para que
  la caja de entrar no baje.
- **Que se lea.** El velo es más oscuro donde va la letra. Aun con una foto blanca debajo,
  el texto queda a 4,5 a 1 o más, lo que pide la norma de accesibilidad.
- **De paso, un defecto que ya estaba.** La página nueva no cargaba la letra manuscrita
  del saludo de Navidad (Dancing Script). En los navegadores con el tema puesto,
  «¡Feliz Navidad!» salía en la letra de reemplazo: en Windows, Comic Sans. Ya la carga.

**Dos cosas que se corrigieron al probar.**

- Las fotos se detenían con el mouse en cualquier parte del panel. Si el mouse quedaba
  quieto sobre la foto, parecía que no pasaban. Ahora solo se detienen sobre el texto o
  los botones.
- En una pantalla más angosta que la de Yesid, el final del saludo quedaba sobre la parte
  clara del velo (4,47 a 1, por debajo de 4,5). Ahora lo oscuro cubre los primeros 620 px,
  midiendo en píxeles y no en porcentaje.

**Cómo se probó.** `tests/test_frontend/test_las_fotos_de_la_entrada.py`, con 20 pruebas:

- que las fotos estén y pesen poco;
- la temporada, día por día y con el tema quitado;
- en un navegador de verdad: los textos, las rayitas, la pausa, el contraste en dos
  anchos de pantalla, «menos movimiento», el celular, y que fuera de temporada la
  entrada quede como siempre.

Además se miraron las capturas de las cinco fotos en la pantalla de Yesid (1886 × 985),
con el tema puesto y quitado, y en celular.

#### PENDIENTE

- Ver la entrada en el PC: el PR #1356 se fusionó el 01-12. A la 1:05 p. m. Yesid
  todavía no veía las fotos, porque el motor del PC no se había puesto al día. El
  autodespliegue lo hace solo. Para verla de una vez, en PowerShell, en sesión normal,
  sin administrador y sin bots corriendo: `cd C:\motor-glosas\repo` y
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`. Después, Ctrl+F5 en la
  entrada.
- Confirmar de dónde salieron las fotos. Si alguna es de un banco de pago (iStock,
  Shutterstock), hace falta la licencia, porque la entrada se ve desde internet. Lo
  decide Yesid.

#### LO QUE SIGUE

- Si Yesid manda fotos para el resto del año, van en `FOTOS` de
  `static/v2/v2-ingreso-fotos.js`, con su temporada.

#### CHANGELOG

- Nuevo: `static/v2/v2-ingreso-fotos.js` (`window.FotosDelIngreso`: `mostrar`, `parar`,
  `temporada`, `ir`, `estado`).
- Nuevo: `static/fotos-ingreso/navidad-{1..5}-{1600,800}.webp`.
- `static/v2/v2.css`: la sección «Las fotos de la entrada» (`.lh-con-fotos`, `.lh-fotos`,
  `.lh-mensaje`, `.lh-raya`, `.lh-pausa`).
- `static/v2.html`: carga el nuevo JavaScript y la letra Dancing Script.
- `static/v2/v2-base.js`: `mostrarIngreso` llama a `FotosDelIngreso.mostrar()` y
  `abrirLaAplicacion`, a `FotosDelIngreso.parar()`.
- Pruebas: `tests/test_frontend/test_las_fotos_de_la_entrada.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: PN-95.
