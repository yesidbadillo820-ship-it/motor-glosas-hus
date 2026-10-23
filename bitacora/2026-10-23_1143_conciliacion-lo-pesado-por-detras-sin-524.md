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

#### PENDIENTE

- Saber por qué el PC tardó más de 100 s cuando el contenedor tarda 19. Falta
  la salida del comando de PowerShell que se le pasó a Yesid.
- **El PDF del acta grande.** Lo encontró la revisión del servidor del PR #1000,
  y ya estaba así antes. «Acta firmable (PDF)» y el PDF de la mesa, con 11.239
  renglones, pasan de 100 s: en el contenedor ya pasan de 4 minutos, y el
  tiempo crece más rápido que el número de renglones (4.000 renglones, 36 s).
  Hay que arreglar cómo se arma la tabla del PDF y pasar esos botones a «por
  detrás».
- **«Revisar cuadre», «Descargar Excel optimizado» y «aprender» leen el acta
  grande en el hilo que atiende a todos.** Mientras lo hacen, la página no le
  contesta a nadie: con el acta de 11.239 renglones, entre 7 y 23 s. Ya estaba
  así antes.

#### LO QUE SIGUE

- Cuando se fusione y pase el autodespliegue, Yesid vuelve a subir la hoja del
  22-10 y pulsa «Abrir mesa en pantalla». Debe ver «Armando la mesa… Lleva N s»
  y la mesa abierta, sin 524.
- El PR del PDF del acta grande.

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
