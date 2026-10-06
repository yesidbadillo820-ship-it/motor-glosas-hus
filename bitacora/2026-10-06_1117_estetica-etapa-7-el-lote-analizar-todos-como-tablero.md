### Estética, etapa 7: «Analizar todos» como tablero, con detener y seguir con los que faltan (06-10)

Es la etapa 7 del plan de estética, aprobado completo por Yesid el 06-10.

**Lo que había.** Mientras corría «Analizar todos»:
- Lo único que se veía era un aviso por concepto que se borraba solo
  («Analizando 3/22»). En pantalla pasaba el resultado de cada concepto, uno
  encima del anterior.
- No había cómo saber cuántos iban ni cuáles habían fallado, ni cómo parar.
- Cada concepto sacaba además su propio aviso de «Análisis completado» o «Error
  en el análisis». En un lote de 22 eran 22 avisos, y tapaban el encabezado del
  resumen.
- Si algo fallaba, la única salida era analizar los que faltaban uno por uno.
- Se podía volver a pulsar «Analizar todos» con el lote corriendo, y arrancaban
  dos lotes encima.

**Cómo queda.** La lista de conceptos de la izquierda es el tablero:
- **Cada renglón dice su estado:** «En cola», «Analizando…», «✓ Listo», «⛔ No
  listo para radicar», «✖ Falló: (el motivo)» o «— No se intentó: (el
  motivo)».
- **Arriba van la cuenta y una barra:** «Analizando el lote: van 12 de 22», con
  «10 listos · 1 no listo para radicar · 1 falló · 9 en
  cola» (y el que va corriendo, que es el 13).
- **La espera de la derecha** dice qué concepto es: «Concepto 13 de 22 del
  lote».
- **«⏹ Detener después de este concepto».** El concepto en curso termina; los
  demás quedan «sin intentar», con ese motivo en la lista roja.
- **«↻ Seguir con los que faltan (N)».**
  - Analiza SOLO los que no tienen dictamen y los junta con los que ya estaban,
    en el orden del lote.
  - Lo que salió bien no se repite: no se le paga dos veces a la IA por lo
    mismo, y el PDF consolidado los trae todos.
  - Si en pantalla ya hay otra factura, no sigue, porque el dictamen quedaría
    guardado con el número de la otra.
- **No se puede arrancar un segundo lote encima del primero:** «Analizar
  todos» se desactiva mientras corre.
- **Ya no sale un aviso por concepto;** el tablero y la tarjeta de error lo
  dicen.

**De paso, dos arreglos más:**
- **Un lote nuevo podía quedarse con los dictámenes de la factura anterior.** Si
  todos los conceptos fallaban, la memoria del PDF consolidado seguía con los de
  antes. Ahora arranca vacía.
- **«Regenerar con IA» (el botón del dictamen ya guardado) ya no abre el telón
  viejo de frases que cambian solas.** Era lo que quedó pendiente de la etapa 4.
  - La espera va dentro del resultado, con su reloj.
  - Si falla, queda una tarjeta fija con el motivo y «Volver a intentar», y el
    dictamen anterior sigue a la vista debajo, porque sigue siendo el vigente.
  - Antes, el error decía «HTTP 500».

**Medido en la pantalla de prueba:**
- Una factura de tres conceptos; el segundo falla a propósito.
- Mientras corre: «van 0 de 3», el primero «Analizando…», los otros «En
  cola», Detener a la vista, «Analizar todos» desactivado, y a la derecha
  «Concepto 1 de 3 del lote».
- Al terminar:
  - «Lote terminado: 2 de 3 con dictamen»;
  - el segundo dice «✖ Falló: falla de prueba del concepto 2»;
  - aparece «↻ Seguir con los que faltan (1)».
- Al seguir:
  - analizó solo el segundo;
  - «3 de 3»;
  - el resumen dice «✓ Lote completado — 3 dictámenes generados», con los tres
    en orden.
- Ningún aviso por concepto. Todo el tablero pasa el contraste, incluido el
  rótulo «Conceptos vinculados a esta factura», que antes daba 4,37 a 1.

#### PENDIENTE

- **Ver con Yesid, en el PC, un lote real** (por ejemplo, la factura
  HUS0000549506, la de 22 conceptos).
- **Si se cierra la página a mitad del lote, se pierde lo que dice el
  tablero.** Los dictámenes que alcanzaron a salir sí quedan guardados en
  Historial; lo que se pierde es la cuenta en pantalla. Que el tablero aguante
  un F5 queda como idea para más adelante; no estaba en el plan.

#### LO QUE SIGUE

- La etapa 8: una sola paleta, pieza por pieza. Ahí van:
  - los 78 avisos que dicen «HTTP 500»;
  - la mesa de conciliación;
  - la librería de gráficos dentro del motor;
  - la «N» de «Consulta Normativa».

#### CHANGELOG

- `static/index.html`:
  - funciones nuevas: `_loteClave`, `_loteMarcar`, `_lotePintarProgreso`,
    `_correrLote`, `detenerLote` y `seguirLote`, y la tabla `_LOTE_TEXTO`;
  - `responderTodosLosConceptos`:
    - numera los conceptos (`_lote_n`) y arma `window._lote`;
    - no arranca otro lote encima;
    - limpia `_lote_resultados`;
  - `procesarConceptosSecuencial`:
    - recibe `previos` y los junta, en orden, al final;
    - marca cada renglón;
    - mira `_L.detener` después de cada concepto;
    - guarda `_lote_resultados` siempre;
    - ya no saca un aviso por concepto;
  - `analizar()` no saca avisos por concepto dentro de un lote (`_enLote`);
  - la espera dice «Concepto n de N del lote» (`.res-espera-lote`);
  - `reanalizarConIA` usa `_esperaEnResultado` y `_errorEnResultado` (nuevas)
    en vez del telón;
  - estilos `.lote-progreso*` y `.lote-estado-*`, y el rótulo de la lista de
    conceptos con `--sinac-blue-700`.
- `tests/test_frontend/test_el_lote_como_tablero.py` (nueva): corre las
  funciones reales del lote con Node:
  - detener;
  - seguir con los que faltan, sin repetir y cada uno con su dictamen;
  - no seguir si cambió la factura;
  - no arrancar un segundo lote;
  - no heredar dictámenes de otra factura.
- `tests/test_frontend/navegador/pantalla.js`: `medirLote` corre un lote de
  tres conceptos en el navegador, con uno que falla y luego se sigue.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`: las
  exigencias del tablero en el navegador, y en el código (falla con la página
  de antes).
