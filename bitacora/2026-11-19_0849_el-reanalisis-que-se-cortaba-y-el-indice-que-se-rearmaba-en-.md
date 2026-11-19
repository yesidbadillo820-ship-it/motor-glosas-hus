### El re-análisis que se cortaba y el índice que se rearmaba en cada despliegue (19-11)

Salió de dos cosas que mostró el PC: la glosa #9444 el 18-11 («error 524» al rehacer el
escrito con la IA de pago) y la foto de Yesid del 19-11 de la tarjeta de «Soportes»
(129.015 facturas, 46.268 archivos, «Armándose ahora…»): «porque esta volviendo hacer
los Archivos en el índice cada vez que hago deploy». Las dos tenían la misma raíz.

**1. Por qué se rearmaba el índice en cada despliegue (G-50).**

- Había dos reglas que se contradecían. Al arrancar, el motor no recorría el servidor
  si el índice tenía menos de 20 horas. Pero el análisis, el re-análisis, la búsqueda
  de «Soportes» y la ficha de la glosa lo daban por viejo a las 6 horas.
- Así, a media mañana, el índice de la madrugada ya «estaba viejo»: el primer análisis
  o la primera búsqueda lo recorría entero (129.015 facturas por la red) y se quedaba
  esperando. El recorrido solo se guarda al terminar, y un despliegue a mitad lo
  perdía. Al volver el motor, el siguiente análisis empezaba otro.
- Y la tarjeta contaba los archivos de ese recorrido desde cero, al lado de las
  facturas del índice de siempre. Parecía que el índice se rehacía desde el principio.
- **Ahora:** una sola regla para todo el motor, el índice vale 26 horas. Lo pone al
  día el recorrido de las 2 a. m., o el botón «Volver a armar el índice». Un
  despliegue no lo vuelve a recorrer.
- La tarjeta muestra los archivos del índice que se está usando. Mientras se recorre,
  el aviso de abajo dice cuánto lleva, y la búsqueda ya no dice «el índice no está
  completo»: busca con el de la última vez, que está completo.
- **El precio, dicho claro:** lo que se suba a `\\Prime` de día aparece en el índice al
  día siguiente, o antes si se pulsa «Volver a armar el índice».

**2. «Re-analizar» ya no se corta a los 100 segundos (glosa #9444).**

- Rehacer el escrito era una sola petición. Con el motor esperando el índice (lo del
  punto 1) y la IA de pago, pasó de 100 segundos y el túnel la cortó.
- La pantalla dijo «El dictamen anterior sigue vigente». **No era cierto:** se probó
  cortando la conexión a los 2 segundos, y el motor siguió, llamó a la IA y cambió el
  escrito.
- **Ahora:** la pantalla manda un número, el motor contesta enseguida y rehace el
  escrito por detrás. La pantalla va preguntando y dice en qué va (por ejemplo, que
  está poniendo al día la lista de soportes, y cuántos segundos lleva).
- Una glosa no se re-analiza dos veces a la vez. La segunda vez dice: «La glosa #N ya
  se está re-analizando desde hace S s. No se lanzó otra vez». Con la IA de pago, dos
  a la vez se cobrarían las dos.
- Si el túnel corta, la pantalla ya no asegura que el escrito sigue igual: dice que no
  se sabe y que abra la glosa de nuevo para verlo.
- Mientras corre un re-análisis, el autodespliegue no reinicia el motor.

**3. Rehacer el escrito con la IA de pago ahora lee los soportes (PN-44).**

- Antes, «Re-analizar» le pasaba a la IA los soportes vacíos: con la IA de pago se
  pagaba sin que viera el soporte, que es para lo que Yesid dijo que es.
- Ahora lee lo mismo que «Analizar glosa»: el texto de los documentos, la lista de lo
  que hay y el mapa de folios. Al terminar, la pantalla dice cuántos documentos leyó,
  o que no encontró ninguno.
- Si la lectura se corta por la red, la IA de pago no se llama y el escrito queda
  igual. El freno del 18-11 (sin servidor no se lanza) también vale al rehacer.
- **El costo, dicho claro:** tarda más (la lectura de folios lleva 1 o 2 minutos) y es
  una llamada más a la IA. La misma factura con la misma glosa no se cobra otra vez en
  14 días.
- En «Automático», rehacer sigue como antes, sin leer los soportes (P-228).

**Cómo se comprobó.**

- Con pruebas armadas: 14 del índice (con la regla vieja de 6 horas fallan 8: sí
  vigilan el arreglo), 9 de la tarjeta, 22 del re-análisis por detrás y 46 de su
  pantalla.
- **Límite:** nada de esto se ha visto todavía en el PC. Falta un despliegue de verdad
  con el índice de la madrugada y un re-análisis de una glosa real.

#### PENDIENTE

- **P-228, la decide Yesid:** si «Re-analizar» en «Automático» también debe leer los
  soportes. Hoy solo los lee con la IA de pago.
- P-226 (la IA de pago cuando la factura no tiene soportes guardados) y P-227 (la «S»
  de «DEVOLUCION S/N») siguen abiertas.
- **En el PC:** ver que después de un despliegue la tarjeta de «Soportes» siga con las
  mismas cifras, y rehacer el escrito de una glosa con la IA de pago para ver el aviso
  de cuántos soportes leyó.

#### LO QUE SIGUE

- En el PC, después de fusionar:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin bots
  corriendo), y mirar la tarjeta de «Soportes» antes y después.
- Seguir el recorrido de los pasos 3 a 11 con las 15 facturas de Yesid.

#### CHANGELOG

- `app/services/soportes_autodiscovery_service.py`: `HORAS_QUE_VALE_EL_INDICE` (26) es
  el `ttl_segundos` del indexador; `_archivos_en_uso` guarda la cifra del índice en
  uso mientras se recorre, y `stats()` devuelve aparte `avance_archivos`.
- `app/services/soportes_reindex_scheduler.py`: `_HORAS_PARA_NO_REPETIR` sale de la
  misma constante.
- `app/services/resultados_analisis.py`: `abrir_si_no_existe(…, rehace_la_glosa)`,
  `el_que_rehace` y `anotar`; `GET /analizar/resultado/{trace_id}` devuelve la `nota`.
- `app/api/routers/analizar.py`: el tramo de los soportes pasa a
  `_sumar_los_soportes_del_servidor`, sin cambios, para que lo use también el
  re-análisis.
- `app/api/routers/glosas.py`: `ReanalizarRequest.trace_id`; con él, la ruta contesta
  202 y corre `_correr_reanalisis_en_fondo` con su propia sesión; sin él, como antes.
  `_soportes_para_rehacer` calienta el índice avisando y, con la IA de pago, lee los
  soportes. La respuesta trae `soportes_leidos` y `avisos`.
- `static/index.html`: `paRehacerPorDetras`, `paQueSeSabeDelEscrito`,
  `paLoQueNoSeSabe`, `paNotaDeSoportes` y la nota de la espera; en «Soportes»,
  `sopRecorriendoTexto` y `sopNoApareceMientrasSeArma`.
- Guía (3.5, 4.20 y sección 6) y registro (G-50, P-228; notas en PN-44 y P-226).
- Pruebas nuevas:
  - `tests/test_services/test_un_despliegue_no_rearma_el_indice.py` (14);
  - `tests/test_frontend/test_soportes_dice_el_avance_del_recorrido.py` (9);
  - `tests/test_api/test_reanalizar_por_detras.py` (22);
  - `tests/test_frontend/test_reanalizar_por_detras_pantalla.py` (46);
  - y las que se pusieron al día en `test_el_indice_frio_no_congela_el_motor.py`,
    `test_revision_pantalla_1910.py`, `test_revision_b_pantalla.py`,
    `test_analizar_ia_de_pago.py`, `test_analizar_como_claude.py`,
    `test_analizar_async.py` y `test_el_motor_mira_el_servidor_de_soportes.py` (esta
    miraba el orden de dos renglones del archivo; ahora mira el orden dentro del
    análisis, que es lo que importa).
