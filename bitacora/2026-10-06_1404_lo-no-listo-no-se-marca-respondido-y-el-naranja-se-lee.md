### Lo «no listo» no se marca como respondido, y el naranja se lee (06-10)

Dos preguntas que quedaron abiertas en las etapas 8 y 9 del plan de estética.
Yesid las contestó el 06-10:
- «¿Se esconde "Marcar factura como RESPONDIDA" mientras haya conceptos "no
  listos"?» — **sí**.
- «¿Se oscurece un poco el naranja del motor?» — **sí**.

**1. «Marcar factura como RESPONDIDA» ya no sale con conceptos «NO LISTO».**
- **En la tarjeta final del lote «Analizar todos»** (lo que se preguntó):
  - antes, con conceptos «NO LISTO PARA RADICAR», el botón verde seguía ahí. Un
    clic sacaba la factura de pendientes con escritos que no se pueden
    radicar;
  - ahora, en su lugar dice: «No se puede marcar como RESPONDIDA: N
    concepto(s) dicen «NO LISTO PARA RADICAR». Arréglelos primero.» Es el
    mismo aviso que ya salía cuando faltaban conceptos.
- **En el resultado de una sola glosa**, el botón «Marcar respondida» salía
  al lado del sello «NO LISTO PARA RADICAR». Se aplicó lo mismo:
  - con ese sello, no sale;
  - con los otros dos («validado» y «revise el escrito»), sale como antes;
  - es la misma acción y la misma regla. Si Yesid prefiere dejarlo ahí, se
    devuelve con un cambio de un renglón.
- **Dónde NO se pudo aplicar**, porque el motor no guarda si el escrito salió
  «NO LISTO»: ese dato existe mientras se analiza, pero no queda en la base.
  - la tarjeta «Dictamen ya generado», que sale al abrir una glosa analizada
    antes;
  - en Mis glosas: el menú de cada glosa, marcar varias a la vez y el envío
    rápido del piloto automático;
  - el tablero por estados.

  Ahí se puede seguir marcando como antes.

**2. El naranja del motor se oscureció un poco: de #E65100 a #C44500.**
- **Por qué:** como letra, el naranja de antes daba 3,79 a 1 sobre blanco y
  3,46 a 1 sobre su fondo claro (#FFF3E0), y para leer bien hace falta por lo
  menos 4,5 a 1. Ese fondo claro es donde más se usa: la pestaña activa del
  menú, los días por vencer y el riesgo medio.
- **El nuevo** da 5,00 a 1 sobre blanco y 4,56 sobre su fondo claro. Es el
  mismo tono, solo un poco más oscuro, y deja un margen pequeño. El más claro
  de ese tono que pasa en los tres fondos claros es #C64500, pero queda justo
  en 4,50.
- **En modo oscuro se queda el de antes:** sobre fondo oscuro, un naranja más
  oscuro se lee peor. El resultado, que es papel claro también en modo oscuro,
  lleva el nuevo.
- **Las páginas sueltas** que cargan el sistema de diseño (pre-auditoría,
  importar masiva, etc.) lo reciben por el color de respaldo de
  `sinac-ds.css`.

**Medido en la pantalla de prueba, antes y después:**
- el menú pasó de `rgb(230, 81, 0)` a `rgb(196, 69, 0)`;
- con la glosa de prueba (sale «NO LISTO», con 3 cosas por arreglar), antes
  salía «Marcar respondida» y ahora no.

#### PENDIENTE

- **Guardar en la base si el escrito salió «NO LISTO»**, para cerrar también
  los otros caminos de arriba. Lo más seguro sería que el propio servidor no
  deje marcar como respondida una glosa así, venga de donde venga.
  - Es un cambio más grande: una columna nueva en la base y un cambio en el
    flujo de estados, que también usa el piloto automático.
  - Le toca decidirlo a Yesid.
- **El naranja en modo oscuro tampoco llega a 4,5** sobre las tarjetas oscuras
  (4,17 a 1). No se tocó: el modo oscuro es opcional y la pregunta era
  oscurecer. Va con la segunda parte de la etapa 8.
- **Señalado de paso:** el color «revisar» del sistema de diseño (#A67500)
  da 4,07 a 1 sobre blanco, también por debajo de 4,5. Va con la segunda
  parte de la etapa 8.
- La prueba del navegador cubre el caso «NO LISTO» (el botón no sale). El
  caso contrario (sale cuando el escrito no está bloqueado) lo cubre la
  comprobación del código, porque la glosa de prueba siempre sale «NO
  LISTO».

#### LO QUE SIGUE

- La segunda parte de la etapa 8, con la propuesta de empezar por una prueba
  que no deje subir la cuenta de colores sueltos.
- Los controles chicos de las otras pantallas a 390 px (Mis glosas,
  Vencimientos, Consulta normativa, Historial).

#### CHANGELOG

- `static/index.html`:
  - tarjeta final del lote: `btn-marcar-respondida` solo con
    `!faltaron.length && !_noListos`; si no, el aviso `lote-sin-marcar` dice
    por qué (faltan conceptos, o N dicen «NO LISTO PARA RADICAR»);
  - resultado de una glosa: `btn-indiv-respondida` solo si `!qgBloqueado`;
  - `--c-amber` en `:root` pasa a `#C44500`; `body.dark` conserva `#E65100`;
    el papel del resultado en modo oscuro (`body.dark #p-analizar
    .result-area`) lleva `#C44500`.
- `static/sinac-ds.css`: el respaldo de `--sds-amber` pasa a `#C44500`, con una
  nota en el comentario del 31-08.
- `tests/test_frontend/test_el_naranja_se_lee.py` (nueva): el contraste sobre
  los tres fondos claros, el mismo tono, el modo oscuro, el papel del
  resultado y el respaldo de las páginas sueltas. Con la página de antes
  fallan 4 de 6.
- `tests/test_frontend/test_el_lote_como_tablero.py`: con un concepto «NO
  LISTO» no se ofrece marcar la factura; sin bloqueos, sí.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py` y
  `navegador/pantalla.js`: el navegador lee el veredicto y comprueba el botón
  según el veredicto; además, una comprobación en el código.
- `tests/test_frontend/test_menu_lateral.py`: el token del naranja con su valor
  nuevo.
