### Prueba y error de Radicación y plazos (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, arregle los cuatro y siga con Radicación y
plazos». Es el décimo botón de la prueba y error del menú (4 · Cerrar).

**Cómo se probó, y su límite.**
- En la copia de prueba, con 7.910 glosas ficticias, como administración y como gestor.
- **No se pudo probar el informe de lo radicado en Y:**: en la copia no hay carpeta Y:
  ni índice de soportes. «Armar el informe» se oprimió y contestó claro: «El índice de
  soportes del motor está vacío: no hay nada que contar».
- No se radicó nada: la cola del robot estaba vacía.

**Qué hace.** Junta en una pantalla:
- **lo radicado en Y: y en qué se convirtió:** radicadas → glosadas → ratificadas →
  devueltas, la calidad de los soportes y la evidencia de que se subió (PN-11 y RF-13);
- **lo que vence:** vencidas, críticas (hasta 3 días hábiles), altas (hasta 5) y
  preventivas (hasta 10), con el valor en riesgo;
- **las glosas en riesgo:** una tabla con el filtro por nivel y la búsqueda; cada fila
  abre la glosa en la bandeja;
- **la cola del robot** que radica en los portales.

**Nota: 7 de 10. Se queda:** junta lo que vence y lo radicado. Las críticas y las
vencidas cuadran con el Inicio, pero cuenta como vencidas las glosas anuladas y su
columna «Vence» no dice la fecha del plazo.

**La prueba:**
- **Abre en 0,94 s** (administración) y en 1,19 s (gestor), sin errores en la página.
- **Las cifras cuadran con el Inicio:** 45 críticas y 5.149 vencidas en las dos
  pantallas.
- **La tabla:**
  - «Se muestran 300 de 6.070»; la lista completa está en «Vencimientos»;
  - el filtro «Críticas» deja 45, con días de «Vence hoy» a «3»;
  - «Vencidas» dice «Vencida hace 187» días hábiles (PN-23);
  - la búsqueda sin resultados dice «Nada en riesgo con esos filtros»;
  - una fila abre su glosa en la bandeja.
- **La cola del robot:** «La cola está vacía».

**Lo que no cuadra:**
1. **Las glosas ANULADAS cuentan como vencidas y en riesgo.**
   - En la copia son 120, todas en «Vencidas». Salen en esta pantalla, en
     «Vencimientos», en el Inicio («Además, 5.149 ya vencidas») y en los avisos
     por correo de vencimientos, que salen de la misma lista
     (`/alertas/vencimientos/notificar`).
   - La regla de los vencimientos (`ESTADOS_CERRADOS` en
     `app/services/motor_vencimientos.py`) no trae ANULADA. «Mi día» y el informe de
     gestión sí la dan por cerrada.
   - **Arreglo que propongo:** que la regla de los vencimientos dé por cerrada la
     ANULADA. Es la misma regla para todas las pantallas (PN-22).
2. **«Glosas en riesgo» (6.070) es más que las «Glosas abiertas» del Inicio (5.497), y
   la pantalla no dice por qué.**
   - Está decidido así desde el 30-10 («deben salir de una sola regla»):
     - «En riesgo» cuenta las respondidas sin radicar (907) y las ratificadas (92),
       que el Inicio no cuenta como abiertas;
     - y además las 120 anuladas del punto 1, que no deberían contar.
   - **Arreglo que propongo:** debajo de «Lo que vence», decir qué cuenta, con el
     desglose por estado: pendientes, respondidas sin radicar, esperan soportes y
     ratificadas.
3. **La columna «Vence» no dice la fecha del plazo que cuenta la columna «Días».**
   - Muestra la fecha guardada en la glosa. En 5.868 de las 6.070 filas está vacía
     («—»), aunque el motor sí sabe cuántos días quedan.
   - Donde la hay, puede contradecir a «Días». Por ejemplo, una glosa dice «Vence
     02/11/2026» y «Vencida hace 3», que da el 5 de noviembre con los 15 días hábiles
     y el festivo del 2.
   - **Arreglo que propongo:** «Vence» con la misma regla de «Días» (la fecha de
     recepción más 15 días hábiles, con los festivos; PN-24).
4. **Para Yesid:** esta pantalla le muestra a cada gestor todo el hospital. El Inicio y
   la bandeja le muestran lo suyo. ¿Se le pone «Las mías / Todas», como en la bandeja?
   (Va con P-149.)

**Lo que parece raro pero está bien:**
- Una glosa en estado RADICADA sigue corriendo contra el reloj: en el motor, RADICADA
  es la glosa **recibida**, la que la EPS radicó ante el hospital, todavía sin
  contestar. La respuesta radicada en la EPS es otro estado (RADICADA_EN_EPS).
- El gestor ve casi las mismas vencidas que administración: en la copia, casi todas
  las glosas son de su equipo.

#### Arreglado el mismo día

Yesid: «dale, arregle los tres y siga».

1. **La glosa anulada ya no cuenta como vencida.**
   - La regla de los vencimientos la da por cerrada, como «Mi día» y el informe de
     gestión. Vale para esta pantalla, «Vencimientos», el Inicio y los correos de
     aviso.
   - En la copia, «Vencidas» pasó de 5.149 a 5.029.
   - **Ojo, verificado después en el código:** el motor no tiene cómo poner una
     glosa en ANULADA (no es uno de los estados que se pueden escoger, y ninguna
     carga lo escribe). Las 120 de la copia venían de los datos ficticios. En la
     base real puede que no haya ninguna: el arreglo queda como seguro.
2. **La pantalla dice qué cuenta «en riesgo».** Debajo de «Lo que vence»:
   - «5.950 glosas en riesgo: las que ya vencieron o tienen 10 días hábiles o
     menos para contestar»;
   - el desglose por estado: PENDIENTE 4.766, RESPONDIDA 907, REQUIERE SOPORTES
     171, RATIFICADA 92 y RADICADA 14;
   - por qué son más que las «Glosas abiertas» del Inicio;
   - al oprimir un estado, la tabla muestra solo esas.
3. **«Vence» es la fecha del plazo que cuenta el motor.**
   - Es el último día hábil del plazo: la recepción más 15 días hábiles, con los
     festivos. Ya no hay filas con «—» si la glosa tiene fecha de recepción.
   - El VENCE del libro de Cartera sigue saliendo como dato (PN-23): debajo, en
     pequeño, cuando es otra fecha («Cartera: 05/11/2026»).
   - «Vencimientos», la pestaña vieja, muestra la misma fecha, y sus filtros de
     fecha ya no dejan por fuera las glosas sin VENCE guardado.
   - **De paso, en el Inicio:** el «respondido dentro del plazo» del embudo usa
     esa misma fecha. Antes miraba el VENCE guardado, que casi nunca está.

- **El punto 4** (si el gestor ve lo suyo o todo el hospital) quedó como pregunta
  en el registro: P-182.
- **Comprobado en vivo** en la copia de prueba, sin errores en la página.

**Lo que sigue sin cuadrar, y no se tocó:** «Mis glosas», la pestaña vieja de la
bandeja, también muestra como «Vence» el VENCE guardado de Cartera. Va con P-178,
donde se decide si esa pestaña sigue.

#### PENDIENTE

- **Que Yesid diga qué hacer con el punto 4 (P-182).**
- **En el PC:**
  - armar el informe de lo radicado en Y:, que en la copia no se pudo;
  - mirar si hay glosas ANULADAS en la base real;
  - abrir «Radicación y plazos» con los datos reales y mirar el desglose por
    estado y la columna «Vence».

#### LO QUE SIGUE

- El siguiente botón del menú: **Pre-auditoría** (5 · Facturas nuevas).

#### CHANGELOG

- **La evaluación** no cambió código. **Los arreglos del mismo día:**
  - `app/services/vencimiento_dinamico.py`: `fecha_limite` y `fecha_limite_de`,
    nuevas (el último día hábil del plazo, con la misma cuenta de los días).
  - `app/services/motor_vencimientos.py`:
    - ANULADA entra a `ESTADOS_CERRADOS`;
    - el resumen trae `por_estado`;
    - cada fila trae `fecha_vencimiento` (la del plazo) y `vence_cartera`.
  - `app/api/routers/alertas.py`: la respuesta trae `plazo_dias_habiles`.
  - `app/services/inicio_del_mes.py`: «respondido dentro del plazo» usa
    `fecha_limite_de`.
  - `static/v2/v2-pantallas.js`: `queCuentaEnRiesgo`, `celdaVence` y
    `estadoDeLaFila`, nuevas; el filtro por estado. `static/v2/v2.css`, sus
    estilos.
  - **Pruebas:**
    - `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_radicacion_y_plazos.py`,
      nueva (13);
    - `tests/test_services/test_vencimiento_dinamico.py`, 5 nuevas;
    - `tests/test_services/test_motor_vencimientos.py`, 5 nuevas;
    - `tests/test_api/test_vencimientos_api.py`, 2 nuevas;
    - `tests/test_services/test_inicio_del_mes.py`: las del «respondido», con la
      regla nueva.
  - **Documentos:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.3) y
    `docs/DECISIONES_DEL_AUDITOR.md` (P-181, punto 3; P-182, nueva).
- Lo que se usó para probar está en el scratchpad de la sesión, no en el repositorio:
  `plazos/probar_plazos.js`, `verificar_arreglos.js`, `vencimientos.json`,
  `resumen.json` y las capturas.
