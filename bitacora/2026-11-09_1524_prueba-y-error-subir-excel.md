### Prueba y error, pantalla por pantalla: Subir Excel (09-11)

**Lo que pidió Yesid el 09-11-2026**, con la foto del botón «Subir Excel» (1 · Recibir)
y de sus tres pestañas: «seguimos ahora con este boton». Es la segunda pantalla de la
prueba y error. La primera fue Inicio (`2026-11-09_1451_prueba-y-error-inicio.md`).

**Qué trae «Subir Excel»: tres pestañas.**
1. **Libro de Cartera** (`#/entrada`; `static/v2/v2-entrada.js` y
   `app/services/entrada_unica.py`). Revisa el libro GLOSAS_Y_DEVOLUCIONES sin IA y sin
   cargar nada:
   - reconoce las hojas y cruza la lista de Cartera con los conceptos de DGH;
   - corre sus reglas (16 en esta prueba);
   - deja los problemas en el buzón, una incidencia por causa, y saca un reporte en
     Excel;
   - «Importar a la bandeja…» es una autorización que usa la pestaña Recepción.
   - La ven todos los que trabajan glosas. Lleva «En prueba».
2. **Recepción** (`#/importar-recepcion`; `static/importar-recepcion.html` y
   `app/services/recepcion_service.py`). Es la que mete las glosas a la bandeja:
   - cada fila del mismo libro queda como una glosa, sin repetir las que ya estaban;
   - marca las ratificadas y las extemporáneas, y pone su semáforo de días;
   - reparte a cada gestor lo suyo y le avisa por correo;
   - pone a la IA a escribir la respuesta (gasta créditos) y deja el Excel-respuesta,
     con botones para retomar o rehacer la IA.
   - Solo la ven coordinación y administración.
3. **Importación masiva** (`#/importacion-masiva`, la página de siempre en un marco;
   `/glosas/importar-masiva`). Es para cualquier lista de glosas con columnas ENTIDAD,
   FACTURA, VALOR, CÓDIGO…, no para el libro de Cartera:
   - previsualiza y calcula el costo de la IA (US$0,05 por glosa);
   - al confirmar, crea cada glosa y la manda a la IA en el mismo paso.
   - La ven los gestores. Lleva «En prueba» y conserva el aspecto viejo.

**La prueba**, en una copia del motor con 7.700 glosas ficticias, sin correo y sin IA
configurados. Se usó un libro ficticio del tamaño del real del 26-10: 202 facturas
(190 iniciales y 12 ratificadas), 2.518 conceptos y 18 entidades.
- **Libro de Cartera:**
  - abre en 0,2 s y revisó el libro en 0,57 s (2,4 s con la subida);
  - encontró 5 incidencias con 181 casos, y el buzón dice «5 abiertas»;
  - el reporte en Excel bajó bien;
  - subido otra vez, lo revisa de nuevo y no duplica nada;
  - sin errores de la página.
- **Recepción:**
  - abre en 0,3 s y registró las 202 glosas en 4,1 s;
  - subido otra vez, no duplicó ninguna;
  - la IA siguió por detrás. En la copia, sin IA, quedaron 5 con texto fijo, 171 en
    «requiere soportes» y 14 con error;
  - no salió ningún correo, porque no hay correo configurado;
  - sin errores de la página.
- **Importación masiva:**
  - abre en 0,7 s y previsualizó 25 filas en 0,7 s (US$1,25 estimados);
  - procesó las 25 en 10 s. Sin IA, 18 fallaron y **no quedaron creadas**. Solo
    quedaron las 7 de texto fijo (TA0201 y TA0801);
  - aun así, la pantalla dijo «COMPLETO · 100 %» en verde.

**Lo que no cuadra:**
1. **Tres cuentas de vencidas para el mismo libro, el mismo día:**
   - **Libro de Cartera: 66.** Cuenta con la columna VENCE del libro, que Cartera pone
     a 13 días hábiles de la recepción.
   - **Recepción: 81.** Su semáforo cuenta como vencida también la que vence hoy (15), y
     su rojo es «menos de 5 días hábiles», no 3.
   - **Inicio y Vencimientos, ya importadas: 22.** Cuentan 15 días hábiles desde la
     recepción (PN-24).
   - **Ya está decidido**, con palabras de Yesid: PN-22 («deben salir de una sola
     regla») y PN-24 (15 días para todas; crítica a 3 días). Se arregla sin preguntar.
     El VENCE de Cartera se sigue mostrando como aviso, sin contar como vencida.
2. **Importación masiva dice «COMPLETO · 100 %» en verde con 18 de 25 fallidas.**
3. **Importación masiva no crea la glosa si la IA falla.** Recepción sí la crea, y la
   IA la completa después.
4. **El mismo libro dos veces en Libro de Cartera:** el aviso «Es el mismo archivo…»
   queda en el historial del proceso, no en la pantalla.

**Las notas, de 1 a 10:**
- Libro de Cartera: **8**. Se deja.
- Recepción: **8**. Se deja: es la puerta de entrada de verdad.
- Importación masiva: **4**. Puede irse. Diagnóstico del PC dice «0 lotes en los
  últimos 7 días». Antes de decidir, falta ver cuándo se usó por última vez.

**Lo que se vio de paso:** el «Libro de Cartera» y la «Recepción» leen el mismo libro y
hacen la mitad del trabajo cada uno. El camino de la entrada única (G-47 a G-49) es
que el auditor suba el libro una sola vez. Eso no se tocó.

#### PENDIENTE

- **De Yesid:**
  - correr el comando de solo lectura que dice cuántas veces se usó cada pestaña y
    cuándo fue la última;
  - decir si «Importación masiva» se queda, baja a «En prueba» plegado o se quita del
    menú;
  - si quiere, subir el libro de Cartera más reciente en «Libro de Cartera». Esa
    pestaña no carga ni manda nada. Después, mirar «¿Qué está lento?».

#### LO QUE SIGUE

- **Los arreglos, en un solo PR con la batería, junto con los de Inicio:**
  - una sola regla de vencimiento en «Libro de Cartera» y en «Recepción»
    (PN-22 y PN-24, sin preguntar);
  - que «Importación masiva» diga la verdad cuando fallan filas, si se queda;
  - que «Libro de Cartera» avise en pantalla cuando el libro ya se había subido.

#### CHANGELOG

- No se tocó código. Solo esta nota y la de Inicio.
