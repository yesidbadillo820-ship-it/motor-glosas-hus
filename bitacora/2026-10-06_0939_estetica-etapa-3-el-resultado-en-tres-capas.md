### Estética, etapa 3: el resultado en tres capas, con el veredicto y los botones siempre a la vista (06-10)

Es la etapa 3 del plan de estética, aprobado completo por Yesid el 06-10.

**Lo que había.** El resultado de una glosa eran 12 bloques, uno debajo del
otro, que medían 3.222 px. El sello LISTO / NO LISTO empezaba a 1.000 px, e
Imprimir y Copiar estaban a 3.079 px, casi al final.

**Cómo queda:**
1. **Una franja con el veredicto, que se queda fija arriba al bajar por el
   escrito.**
   - Dice «NO LISTO PARA RADICAR», «VALIDADO POR EL CONTROL DE CALIDAD» o
     «REVISE EL ESCRITO ANTES DE RADICAR», y cuántas cosas faltan.
   - Trae los botones Imprimir / PDF radicable, Copiar texto, Marcar
     respondida y Nueva glosa.
   - Debajo van los motivos, uno por uno.
   - Usa los mismos datos del sello de siempre: no se inventó ningún criterio
     nuevo para decir «listo».
2. **La evidencia, las correcciones del motor y el escrito.**
3. **Lo demás, en dos pestañas:**
   - «Por qué este veredicto»: las medallas, el riesgo, la recomendación, la
     confianza, las citas y el piloto automático.
   - «Herramientas»: el auditor forense, los casos parecidos, validar,
     refinar, versiones y guardar como modelo.

No se quitó ninguna pieza; la prueba revisa que estén todas.

**Dos decisiones viejas que se respetaron, y que cambian la maqueta del plan.**
- En la maqueta, la evidencia iba en una pestaña después del escrito. Pero el
  09-09 se decidió que el renglón del contrato y los soportes van ANTES del
  escrito y de la conclusión del motor: si el auditor lee primero la
  conclusión, ya no revisa.
- El 31-08 se decidió que lo que el motor corrigió solo se ve antes del
  escrito.
- Por eso el escrito empieza a 896 px, no justo debajo del veredicto. Lo que sí
  queda siempre a la vista es el veredicto con sus botones.

**Medido en la pantalla de prueba:**
- la franja del veredicto empieza a 117 px;
- Imprimir y Copiar se ven sin bajar;
- al bajar hasta el final, la franja sigue arriba;
- los textos pasan el contraste en claro y en oscuro.

De paso, el letrero rojo del piloto automático tenía 4,41 a 1 de contraste.
Ahora los colores del servidor usados como letra van en un tono más oscuro
(`colorDeLetra`).

#### PENDIENTE

- Ver con Yesid, en el PC y con una glosa real, si le sirve el orden nuevo: la
  franja arriba, después la evidencia y luego el escrito.

#### LO QUE SIGUE

- La etapa 4: una sola espera mientras analiza, y errores que no se borran
  solos.

#### CHANGELOG

- `static/index.html`:
  - `renderResult` arma las piezas por separado (`cabecera`, `veredicto`,
    `escrito`, `porque`, `herramientas`, `pestanas`) y las ordena en tres
    capas. El bloque del escrito y su sello quedan idénticos.
  - Funciones nuevas: `resCambiarPestana`, `resMostrarPestana`,
    `resTeclaPestana` (flechas) y `colorDeLetra`.
  - `toggleRefinarInline` y `validarPreRadicacion` abren la pestaña
    «Herramientas».
  - Estilos `.res-veredicto*` y `.res-pestana*`.
  - «Dile qué cambiar» y «Escribe la instrucción» pasan a «usted».
- `tests/test_frontend/navegador/pantalla.js`: `medirCapas` mide dónde empiezan
  el veredicto y el escrito, si los botones se ven sin bajar, si la franja
  queda fija, las pestañas y las piezas.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`: chequeos
  de la etapa 3, y en el código, el orden de las capas.
