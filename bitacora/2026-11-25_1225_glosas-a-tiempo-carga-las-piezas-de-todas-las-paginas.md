### La página «Glosas a tiempo» carga las piezas de todas las páginas (25-11)

**Qué pasó.** Al correr el semáforo completo del arreglo del ADRES 31142, salió
ROJO por dos pruebas que no eran de ese arreglo. Las trajo la página de venta
`static/glosas-a-tiempo.html`, que OpenCode hizo y que entró con el PR #1281
el 25-11 a las 11:17. Se comprobó en una copia limpia de `motor-glosas`, sin el
arreglo del ADRES, y las dos fallaban igual:

- **`test_la_pagina_se_recarga_sola`**: todas las páginas de `static/` cargan
  `version-nueva.js` en la cabeza, para recargarse solas cuando el motor se
  actualiza (MP-14, pedido de Yesid el 28-10). La página nueva no lo cargaba.
- **`test_no_hay_otro_formateador_de_moneda`**: la plata se escribe con un solo
  formato, el de `sinac-ux.js` (`window.SDS_FMT`). La calculadora de la página
  traía su propio `Intl.NumberFormat` en pesos.

Ninguna rama de OpenCode estaba cambiando esa página.

**Lo que se cambió.** Lo mismo que ya tienen `presentacion-ia.html` y
`terapia-fisica-paciente-encamado.html`, las otras páginas sueltas:

- en la cabeza, `sinac-ux.js` (con `defer`) y `version-nueva.js`;
- la calculadora escribe la plata con `window.SDS_FMT`. Si `sinac-ux.js` no ha
  cargado, el respaldo escribe lo mismo ($ 1.234.567).

No se le agregó la hoja de estilos `sinac-ds.css`, que sí cargan las otras dos,
para no cambiarle el aspecto a la página.

**Cómo se probó.**

- Las dos pruebas pasan: 108 de 108 en sus dos archivos.
- En Chromium, la calculadora da lo mismo que antes. Con 1.200 glosas de
  $850.000 da $ 1.020.000.000 en total y $ 17.000.000 por día.
- El único error de la consola es la consulta de la versión del motor
  (`/sistema/version`), que no existe en el servidor de prueba. En el motor sí
  existe.

Entró con el PR #1284 (el del ADRES 31142), que Yesid fusionó el 25-11 a la
1:02 p. m.

#### PENDIENTE

- **Que Yesid diga si la página de venta debe recargarse sola** cuando se
  actualiza el motor. `sinac-ux.js` también le trae los atajos del motor
  (Ctrl+K). Si la página se va a abrir fuera del hospital, puede ser mejor
  sacarla de esas dos reglas, con su motivo escrito en las pruebas. Por ahora
  cumple la regla de «todas las páginas».

#### LO QUE SIGUE

- Nada más en este frente, salvo lo que Yesid decida sobre lo de arriba.

#### CHANGELOG

- `static/glosas-a-tiempo.html`: `sinac-ux.js` (`defer`) y `version-nueva.js`
  en la cabeza. `fmt.format` usa `window.SDS_FMT.cop`, con un respaldo en
  `toLocaleString('es-CO')`.
