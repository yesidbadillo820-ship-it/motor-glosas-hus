### Objeciones DGH: el cruce va por detrás y la página de error se dice con palabras (30-11)

**El pedido.** Yesid cargaba el Dispensario en «Objeciones DGH»
(`DISPENSARIO 26 NOV.xlsx` y `SERVICIOS FACTURADOS DGH.xlsx`, con fecha
26/11/2026). La pantalla dijo: «No se pudo armar el archivo. Unexpected token
'<', "<!DOCTYPE "... is not valid JSON». Preguntó: «esty cargando unas de
dispensario y me sale asi?».

**Qué quiere decir.** El navegador esperaba la respuesta del motor y le llegó
una página web de error. El motor nunca contesta con una página así: la pone
el túnel de Cloudflare en dos casos.
- La petición pasa de unos 100 segundos: error 524.
- El motor no está porque se reinició: error 502. Esa mañana, a las 7:56, se
  fusionó el arreglo de AXA, y el autodespliegue reinicia el motor para
  tomarlo.

Desde la nube no se ve cuál de las dos fue.

**Por qué salía en inglés.** La pantalla leía la respuesta como si fuera del
motor antes de mirar si era un error. Ya sabía decir «tardó más de lo que
aguanta la conexión» o «estaba caído o reiniciándose», pero nunca llegaba ahí.

**Lo que se hizo:**
- «Armar el archivo» corre por detrás, como la mesa de conciliación
  (23-10-2026).
  - El motor contesta «empecé» al instante, y la pantalla pregunta cada 2
    segundos y dice cuánto lleva.
  - El túnel ya no corta el cruce.
  - Mientras corre, el autodespliegue ve el motor ocupado y no lo reinicia.
- Si lo que llega no es la respuesta del motor, la pantalla lo dice con
  palabras: «el servidor respondió con error 524 sin explicación (tardó más
  de lo que aguanta la conexión…)», o con el 502, «(estaba caído o
  reiniciándose)».

**Para el lote del Dispensario.** Se le dijo a Yesid que vuelva a intentar,
porque si fue el reinicio ya pasó. La otra opción es que suba los dos
archivos al chat para armarlos aquí.

#### PENDIENTE
- El lote del Dispensario del 26-11: que Yesid lo vuelva a cargar (con el
  arreglo, o en el chat).
- Cuál de las dos fue. Si vuelve a pasar, con el arreglo la pantalla lo dice.

#### LO QUE SIGUE
- En el PC de cartera, el arreglo llega solo cuando se fusione el PR. Si se
  necesita ya: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).

#### CHANGELOG
- `app/core/por_detras.py`: `/objeciones-dgh/procesar` en `RUTAS_PESADAS`.
- `app/services/por_detras.py`: el aviso de «motor ocupado» nombra también
  los cruces de objeciones.
- `static/index.html` (`objProcesar`):
  - llama con `fetchPorDetras` y muestra el avance con `porDetrasTexto`;
  - una respuesta que no es JSON se explica con `_respuestaSinExplicacion`.
- `tests/test_api/test_por_detras.py`:
  - la ruta en las dos listas fijas;
  - el cruce de punta a punta por detrás;
  - la pantalla con Node: el resultado, y las páginas de error 524 y 502.

  Con lo de antes fallan las 6.
- `docs/OBJECIONES_DGH_WEB.md`: el paso 4.
