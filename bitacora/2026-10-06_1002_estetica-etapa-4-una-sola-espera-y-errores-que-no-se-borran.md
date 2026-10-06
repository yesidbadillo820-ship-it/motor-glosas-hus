### Estética, etapa 4: una sola espera mientras analiza, y errores que no se borran solos (06-10)

Es la etapa 4 del plan de estética, aprobado completo por Yesid el 06-10.

**Lo que había.** Se midió en la pantalla de prueba con el código de antes, y
con la respuesta del servidor demorada 25 segundos a propósito:
- **Al hacer clic en Analizar salían tres esperas a la vez:**
  - el telón oscuro, con cinco frases fijas que cambiaban solas cada 2,2
    segundos;
  - la lista de siete «agentes»;
  - el panel «Trabajando en su dictamen…», abajo a la derecha.
- **Los «agentes» se ponían en verde por reloj**, sin preguntarle nada al
  servidor. A los 21 segundos estaban los siete en verde, y el resultado llegó a
  los 26.
- **Si el análisis fallaba:**
  - el aviso rojo se iba solo a los 5,5 segundos;
  - en la pantalla seguía el dictamen de la glosa ANTERIOR, como si fuera el de
    la nueva;
  - a los 8 segundos ya no había ningún aviso, y se veía el escrito anterior con
    su sello.

**Cómo queda:**
1. **Una sola espera, dentro de la zona del resultado** y no flotando encima.
   - Dice «Analizando la glosa…», con un reloj que corre (0:01, 0:02…).
   - Muestra lo que el motor entendió de la glosa (la «detección automática»),
     cuando la hay.
   - Muestra solo los pasos que de verdad va haciendo el servidor: leyó los
     soportes, buscó la tarifa, está redactando… Nada se pone en verde por
     reloj.
2. **Si se cortan los pasos en vivo, la espera no se va.** Avisa que los pasos
   no están disponibles y que el dictamen aparecerá ahí al terminar.
3. **Si el análisis falla, queda una tarjeta roja fija**, con el motivo y un
   botón «↻ Volver a intentar». El formulario no se toca, para poder corregir
   los datos. El dictamen anterior ya no queda a la vista.
4. **Los avisos de error duran 15 segundos**; antes duraban 5,5.
5. El nombre del proveedor de IA, en el paso «Redactando el dictamen con…»,
   solo lo ve el administrador, como se decidió en la etapa 2.

**Medido después, con la misma prueba:**
- a los 0,1, 1,5, 6, 12 y 21 segundos hay una sola espera, y el reloj avanza;
- con el error, a los 8 segundos la tarjeta sigue ahí con su botón.

#### PENDIENTE

- **Ver con Yesid, en el PC y con una glosa real, cómo se ve la espera** con los
  pasos de verdad. En la prueba los pasos son pocos, porque la IA es de mentiras
  y no hay soportes.
- **La «detección automática» solo sale en la primera glosa** después de abrir
  la página. Ya pasaba antes de este cambio: el recuadro vive dentro de la zona
  del resultado, y el primer resultado lo borra. Se puede arreglar sacándolo de
  esa zona, pero cambia dónde se ve. Queda para la etapa 9 (pantallas y
  teclado).
- **Re-analizar desde «Mis glosas» sigue con el telón viejo.** Es una sola
  espera, pero con las frases que cambian solas. Se mira con el lote, en la
  etapa 7.
- **Hay 78 avisos de error que todavía dicen «HTTP 500».** Es lo que sale
  cuando el servidor no explica el error, en vez de decir qué pasó. Van todos
  juntos en la etapa 8, con una sola función que traduzca el número a palabras.

#### LO QUE SIGUE

- La etapa 6: el menú por cargo. El gestor ve Analizar glosa, Mis glosas,
  Vencimientos, Historial, Consulta normativa y Mi día, sin repetidos.

#### CHANGELOG

- `static/index.html`:
  - `analizar()` ya no llama a `showLoading()`;
  - cada salida con error llama a `mostrarErrorAnalisis(titulo, motivo)` (nueva):
    los soportes de más o muy pesados, los dos errores del servidor y la falla
    de conexión;
  - `iniciarNarracion` pone el panel (`.res-espera`, `role=status`) dentro de
    `#result-area`, con el reloj y la copia de la tarjeta de detección:
    - `detener()` solo deja de leer los pasos;
    - `cerrar()` además quita el panel;
    - mensaje nuevo `sin_canal`;
  - el clic de Analizar ya no muestra los agentes simulados
    (`paShowPipeline`), ni esconde el telón cada 200 ms;
  - `toast()`: los de error duran 15 s;
  - estilos `.res-espera*`, `.res-error*` y `@keyframes res-giro` (quieto si el
    equipo pide menos movimiento);
  - «Seleccionaste» pasa a «Seleccionó».
- `tests/test_frontend/navegador/pantalla.js`:
  - `medirEspera` cuenta las esperas visibles y revisa que el reloj avance;
  - `medirError` revisa la tarjeta, su botón y que siga ahí a los 8 segundos.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`:
  - los chequeos de la etapa 4;
  - en el código: que no haya telón ni agentes simulados en el análisis, y
    que la espera vaya dentro del resultado.
- Dos pruebas viejas, puestas al día sin aflojarlas:
  - `test_analizar_async.py`: un final legítimo no reintenta, ahora con
    `detener()`;
  - `test_narracion_espera_al_forense.py`: exige que el panel no se cierre por
    reloj, y que no deje de leer los pasos antes de los 5 minutos.
