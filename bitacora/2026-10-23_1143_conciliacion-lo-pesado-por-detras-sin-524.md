### Conciliación: lo pesado corre por detrás y el túnel ya no corta con «error 524» (23-10)

Después de fusionar el PR #1000, a las 11:23 a. m., Yesid volvió a subir la hoja
de trabajo del 22-10 y recibió otra vez «el servidor respondió con error 524 …
(tardó más de lo que aguanta la conexión, unos 100 segundos)». Esta vez la hoja
pesaba 1,7 MB y traía una sola hoja, «HOJA DE TRABAJO»: ya le había quitado las
ocultas.

**Lo que se comprobó.** Con esa misma hoja, en el contenedor, por la página de
verdad y con la base en disco como en el PC:

| Botón | Tiempo |
|---|---|
| Ver qué sale | 3 s |
| Armar y descargar acta | 16 s |
| Abrir mesa en pantalla | 19,5 s |

En el PC pasó de 100 s, así que allá algo lo hace al menos 5 veces más lento.
Todavía no se sabe qué es: se le pidió a Yesid el registro del motor
(`data\servidor.log`), qué botón pulsó y qué procesador tiene el PC.

**Por qué se arregla de fondo y no solo más rápido.** Cloudflare corta a los 100
segundos cualquier conexión que no haya contestado. Hacer el trabajo más rápido
no alcanza: un PC más lento o una hoja más grande lo vuelven a pasar. Lo que
cambió es la forma de esperar, como ya se hacía en el análisis masivo:
1. La pantalla manda el archivo y el motor contesta al instante «empecé, este
   es el número del trabajo».
2. El trabajo corre aparte, por las mismas rutas de siempre, con los mismos
   permisos, las mismas validaciones y los mismos mensajes de error.
3. La pantalla pregunta cada 2 segundos cómo va y muestra «Armando la mesa…
   Lleva 45 s». Pasados 20 s agrega «con una hoja grande puede tardar unos
   minutos. No cierre esta página».
4. Al terminar, baja la respuesta tal cual: la mesa, el Excel con su nombre o
   el mensaje de error.

Ninguna conexión espera más de unos segundos. Así quedan los cinco botones que
suben la hoja de trabajo o las mallas:
- Ver qué sale;
- Armar y descargar acta;
- Abrir mesa en pantalla;
- Completar con la hoja;
- Completar con las mallas.

**Comprobado como en el PC.** El motor de verdad corrió detrás de un «túnel» de
prueba que corta a los 8 segundos, como Cloudflare a los 100. La prueba se hizo
en Chromium, con la página de verdad y la hoja de Yesid:
- con el código anterior: «524» a los 8,0 s, el mismo error que vio Yesid;
- con el arreglo: la mesa abrió completa, 11.239 renglones, en 20 s; la
  pantalla fue mostrando «Lleva 14 s… 16 s… 17 s», sin ningún error.

**Cuidados:**
- **Cada trabajo lo ve solo quien lo pidió.** Para cualquier otro usuario no
  existe.
- **Topes:** máximo 3 trabajos pesados a la vez (en Python, más hilos no van
  más rápido) y 400 MB guardados. Una respuesta se guarda 15 minutos después de
  terminar.
- **La respuesta se comprime mientras se hace el trabajo.** La mesa de 41 MB
  queda guardada en menos de 1 MB. Comprimirla al bajarla, que es como lo hace
  el motor con todo lo demás, frenaba 2 a 4 s a todos los usuarios; lo encontró
  la revisión del servidor del PR #1000.
- **El autodespliegue no reinicia el motor a mitad de un trabajo.**
  `/sistema/ocupacion` cuenta los trabajos en curso, igual que los análisis.
- **Si el motor se reinicia de todos modos, la pantalla lo dice:** «Ese trabajo
  ya no está en el motor… si era Abrir mesa en pantalla, mire antes en Retomar
  una mesa si la mesa alcanzó a quedar».

**La revisión en contra, y el PDF (PR siguiente al #1001, la misma tarde).**
Yesid fusionó el #1001 antes de que terminara la revisión en contra, así que lo
que encontró va en un PR nuevo. Fueron 15 puntos; 14 se confirmaron:

- **(Grave) Las descargas de la mesa grande seguían esperando con la conexión
  abierta.** Con la hoja del 22-10, en el contenedor: el acta en Excel 14 s y la
  optimizada 30 s; en el PC pasarían de 100. Ahora también van por detrás: las
  tres descargas de la mesa (Excel, optimizada y PDF) y los tres botones del
  acta en Excel (revisar, optimizar y PDF). Eso, además, saca del hilo que
  atiende a todos el trabajo de «Revisar cuadre» y «Descargar Excel
  optimizado».
- **(Grave) La revisión de la sesión era solo la firma del token.** Una cuenta
  desactivada, sin el rol, con la clave temporal o que ya no existe alcanzaba a
  guardar su envío en memoria y a ocupar un cupo. Ahora la capa revisa lo mismo
  que la ruta y, si no cumple, pasa derecho y la ruta contesta lo de siempre
  (401, 403, 428).
- **Uno a la vez por persona, y uno a la vez por página.** Un doble clic abría
  la mesa dos veces y una sola persona podía ocupar los tres cupos. Ahora la
  misma persona recibe «Usted ya tiene un trabajo pesado corriendo (lleva N s)»,
  y la página no lanza un segundo trabajo mientras corre el primero. Comprobado
  en Chromium: con doble clic quedó una sola mesa.
- **Si el túnel falla justo al bajar el resultado, se reintenta.** Antes, un
  solo 502 o 524 en ese momento daba error, aunque el trabajo sí había
  terminado; al repetir, la mesa quedaba duplicada. Si no se puede bajar del
  todo, la pantalla dice la verdad: «El trabajo terminó en el motor… no la abra
  otra vez: búsquela en Retomar una mesa».
- **Sin conexión, la pantalla lo dice:** «Sin conexión con el motor;
  reintentando (el trabajo sigue)». Se rinde a los 3 minutos, contados en tiempo
  y no en intentos, y avisa que el trabajo pudo haber seguido.
- **Detalles del motor:**
  - lo guardado se olvida a los 15 min aunque no llegue otro trabajo;
  - «Diagnóstico» cuenta cada trabajo una sola vez, con lo que de verdad
    tardó;
  - el número del trabajo lleva guiones, para que «Diagnóstico» no abra una
    fila por cada trabajo;
  - si la subida se corta a la mitad, el motor contesta igual, en vez de
    anotarlo como una falla suya;
  - el aviso de «motor reiniciado» explica qué hacer si la mesa se abrió con
    las mallas y quedó llena a medias.
- **Corrección a lo dicho arriba:** con «YA», el autodespliegue espera hasta
  unos 3 o 4 minutos a que terminen los trabajos en curso y después reinicia
  igual. Sin «YA» no reinicia mientras haya uno corriendo.

**El PDF del acta grande: más rápido, pero la mesa entera sigue siendo enorme.**
Con la mesa del 22-10, el PDF no terminaba ni en 14 minutos y pasaba de 3 GB.
El perfilador mostró dos causas:
1. **La celda «TOTAL».** Cada vez que la tabla se parte en una página, la
   librería del PDF vuelve a revisar las celdas combinadas de todo lo que
   falta, y la única era «TOTAL», en la última fila. Con mil páginas, mil
   veces la tabla entera. Ahora la fila TOTAL va en su propia tablita, pegada
   debajo, y la tabla de los renglones deja de medir cuando la hoja se llena.
2. **Cada celda se medía unas 13 veces.** Con las descripciones largas de la
   hoja era lo que más pesaba. Ahora cada párrafo recuerda su medida mientras
   el ancho no cambie.

Medido con renglones de verdad de la hoja del 22-10: 200 renglones, de 13,0 s
a 6,6 s; 400 renglones, de 30 s a 13 s. Se comparó contra el PDF anterior, con
renglones reales y con renglones de prueba: el mismo texto, las mismas páginas
y la misma imagen, salvo la raya sobre TOTAL, un poco más gruesa.

**Lo que NO se resolvió.** Con renglones de prueba, de unas 250 letras, los
11.239 salían en 68 s. Pero con los de verdad, el PDF de la mesa entera, a
través del túnel de prueba, no terminó en 15 minutos. Esa prueba se hizo antes
de la segunda mejora. La razón es el tamaño:
- 1.239 descripciones pasan de 5.000 letras, y una sola llega a 32.680;
- con 400 renglones reales salen 458 páginas;
- la mesa entera daría unas 12.900 páginas (cifra corregida más abajo: unas 7.000).

Cómo debe ir ese texto en el acta que se firma es decisión de Yesid. Quedó
como P-110 en el registro.

**La segunda revisión en contra (PR siguiente al #1002).** Yesid fusionó el
#1002 antes de que terminara. Encontró seis defectos reales; todos se
arreglaron:
- **La fila TOTAL del PDF podía caer sola arriba de una página, sin los
  títulos.** Esto lo trajo el #1002. Ahora la fila vuelve dentro de la tabla,
  sin celdas combinadas: «TOTAL» se centra sobre sus dos columnas y no se
  dibuja la raya del medio. Se ve igual que antes, con a lo más 63 puntos
  distintos de imagen, de los bordes suavizados. Pasaba con 26 y con 59
  renglones.
- **Venía de antes y es serio para un documento que se firma:** al partir
  entre páginas un renglón muy alto, que iba centrado, salían páginas con solo
  la fila de títulos y columnas vacías. En un caso armado a mano se perdía
  además una línea de texto. Ahora los renglones más altos que media hoja van
  con el texto arriba; los demás se ven igual que siempre. Con 400 renglones
  reales: de 458 páginas a 260, y de 13 s a 8,4 s. Ninguna palabra perdida,
  comprobado con 25, 60 y 200 renglones reales.
- **La cifra de la P-110 estaba inflada:** la mesa entera no son unas 12.900
  páginas sino unas 7.000. Se corrigió.
- **Un 503 de la propia ruta** («falta el modelo del acta») se confundía con
  una caída del túnel: la pantalla reintentaba 3 minutos y al final decía que
  se había caído la conexión. Ahora lo que contesta el motor trae una marca, y
  se entrega a la primera.
- **Si la conexión se caía a mitad de la bajada del contenido**, el botón
  decía «Error de conexión» y al repetir la mesa quedaba duplicada. Ahora el
  contenido se baja dentro del reintento.
- **El aviso «Ya hay un trabajo pesado corriendo»** se borraba en 2 s, y el
  segundo clic parecía aceptado. Ahora sale también en un aviso aparte: «Este
  pedido no se hizo».
- **Si la persona recargaba la página y volvía a pedir la misma descarga**,
  recibía «ya tiene un trabajo corriendo» hasta que terminara uno que ya no
  podía bajar. Ahora la misma descarga se engancha a la que sigue corriendo.

#### PENDIENTE

- Saber por qué el PC tardó más de 100 s cuando el contenedor tarda 19. Falta
  la salida del comando de PowerShell que se le pasó a Yesid.
- **P-110: cómo van las descripciones muy largas en el PDF del acta.** Con la
  mesa entera saldrían unas 7.000 páginas. Mientras tanto va completo; ya no se
  cae, solo tarda, y con su contador.
- «Retomar» una mesa grande todavía frena el motor 1 a 4 s mientras arma la
  respuesta (en el PC puede ser más). Lo midió la revisión del servidor; no es
  un 524.

#### LO QUE SIGUE

- Cuando se fusione y pase el autodespliegue, Yesid vuelve a subir la hoja del
  22-10 y pulsa «Abrir mesa en pantalla». Debe ver «Armando la mesa… Lleva N s»
  y la mesa abierta, sin 524. Después, las descargas: el acta, la optimizada y
  el PDF.

#### CHANGELOG

- `app/core/por_detras.py` (nuevo): la capa ASGI `PorDetras`.
  - Solo toma POST con `X-Por-Detras: 1` a las cuatro rutas de la hoja.
  - Corre la petición en un hilo con `asyncio.run` y comprime la respuesta
    allí (`comprimir_si_conviene`, gzip nivel 6).
  - Se declara de primera en `app/main.py`, para quedar pegada a las rutas.
- `app/services/por_detras.py` (nuevo): el registro de trabajos. Guarda el dueño
  (el `sub` del token), los topes y la limpieza.
- `app/api/routers/por_detras.py` (nuevo): `GET /por-detras/{id}` y
  `GET /por-detras/{id}/respuesta`.
- `app/api/routers/sistema.py`: `/sistema/ocupacion` suma
  `trabajos_por_detras_en_curso` a `analisis_en_curso`.
- `app/main.py`: la capa y el router. CORS deja pasar `X-Por-Detras` y muestra
  `X-Trabajo-Id`.
- `static/index.html`:
  - `fetchPorDetras` y `porDetrasTexto`;
  - los cinco botones usan `fetchPorDetras`.
- Pruebas:
  - `tests/test_api/test_por_detras.py` (22). Usan la base SQLite en disco: con
    la de memoria, el trabajo y la pantalla comparten una sola conexión y se
    deshacen el uno al otro lo que guardan. La pantalla se prueba con Node,
    con la función de verdad;
  - `test_el_bot_puede_preguntar_si_hay_gente.py`, puesta al día con el dato
    nuevo de la ocupación.

Lo de la revisión en contra y el PDF (PR siguiente al #1001):
- `app/core/por_detras.py`:
  - `RUTAS_PESADAS` por método: GET para las descargas de la mesa, y POST
    también para revisar, aprender, optimizar y el PDF del acta en Excel;
  - `usuario_que_puede` revisa al usuario como `get_auditor_o_superior`;
  - el cupo se revisa antes de recibir el archivo;
  - si la subida se corta, contesta 400.
- `app/services/por_detras.py`:
  - `Ocupado` (409 para la misma persona, 503 para el motor);
  - `MAX_POR_USUARIO = 1` y `puede_empezar`;
  - `_limpiar` también en `consultar` y `en_curso`;
  - el id con guiones.
- `app/main.py`: el cronómetro no anota el 202 de un trabajo por detrás.
- `app/api/routers/por_detras.py`: el aviso de reinicio habla de las mallas.
- `app/services/acta_conciliacion_pdf.py`:
  - LongTable sin celdas combinadas, y la fila TOTAL aparte;
  - `_ParrafoQueRecuerda`: cada párrafo recuerda su medida.
- `static/index.html`:
  - `fetchPorDetras` con un trabajo a la vez por página, la bajada que
    reintenta y la espera medida en tiempo;
  - `porDetrasAviso`, y `porDetrasTexto` con el aviso sin conexión;
  - las tres descargas de la mesa y los tres botones del acta en Excel usan
    `fetchPorDetras`;
  - el aviso de 403 nombra la pantalla que lo pidió.
- Pruebas:
  - `tests/test_api/test_por_detras.py` (38);
  - `tests/test_services/test_el_pdf_del_acta_grande.py` (3). Con el código
    anterior fallan las dos que prueban la forma: la tabla sin celdas
    combinadas y las celdas que no se vuelven a medir.

Lo de la segunda revisión en contra (PR siguiente al #1002):
- `app/services/acta_conciliacion_pdf.py`:
  - la fila TOTAL vuelve a la LongTable, centrada con sangría negativa;
  - la rejilla, sin la raya del medio en la fila TOTAL;
  - los renglones más altos que media hoja van con `VALIGN TOP`;
  - la medida con ancho cero no se guarda.
- `app/api/routers/por_detras.py`: la bajada lleva `X-Por-Detras-Respuesta`.
- `app/services/por_detras.py`: `el_mismo_en_curso`.
- `app/core/por_detras.py`: una descarga repetida se engancha a la que corre.
- `static/index.html`: `fetchPorDetras` entrega lo que trae la marca, baja el
  contenido dentro del reintento y avisa con `toast` el pedido rechazado.
- Pruebas:
  - `test_por_detras.py`: 42, con 4 nuevas;
  - `test_el_pdf_del_acta_grande.py`: 5. Con el código anterior fallan 7 de
    las nuevas.
