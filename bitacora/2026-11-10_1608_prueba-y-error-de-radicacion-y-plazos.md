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

#### PENDIENTE

- Que Yesid diga si se arreglan los tres y qué hacer con el punto 4.
- **En el PC:**
  - armar el informe de lo radicado en Y:, que en la copia no se pudo;
  - mirar cuántas glosas ANULADAS hay en la base real.

#### LO QUE SIGUE

- Los arreglos, si Yesid dice «dale».
- El siguiente botón del menú: **5 · Facturas nuevas** (Pre-auditoría).

#### CHANGELOG

- La evaluación no cambió código.
- Lo que se usó para probar está en el scratchpad de la sesión, no en el repositorio:
  `plazos/probar_plazos.js`, `vencimientos.json`, `resumen.json` y las capturas.
