### F0 congelada en el PC: las siete cifras y lo que no cuadra (02-12)

**02-12-2026, 8:21 a. m.** Yesid desplegó el #1368 y corrió en el PC tres cosas: el ensayo,
CONTAR con `--dias 365` y la congelación. Los textos que salieron en pantalla («Marcadas S o
Y (son glosas, P-227)», «Causal DE (control cruzado)») solo existen en la versión del #1368:
se congeló con la buena, no con la del #1364. En el PC, las huellas del CSV y del JSON dieron
OK.

**La línea base:**
- rango del 01-01-2026 al 02-12-2026, por el día de llegada (el del informe de Gestión);
- corte el 02-12-2026 a las 8:21 a. m., hora de Bogotá;
- 7.600 glosas, $19.681.236.106 y 6.457 facturas, sin copias ocultas ni anuladas.

**Las siete cifras:**
1. Respondidas en plazo: 2,9 %. Son 181 de 6.342: 28 llegaron tarde y 6.133 están vencidas
   sin dictamen.
2. Vencidas sin dictamen: 6.133.
3. Ítems con evidencia citada: 0,0 %. Son 0 de 175.773, porque el gate todavía no ha corrido
   ninguna vez.
4. Ratificación: 0,5 %. Son 34 de 6.361 respondidas.
5. Valor recuperado: 0,8 %. Son $150.323.994 de $19.681.236.106.
6. Devoluciones: 0,0 %. Ninguna glosa tiene la marca '1'.
7. Causas raíz: sin cifra todavía. Sale del informe de F4.

**Los tres cuadres cuadran:**
1. **Contra Gestión:** 7.600 glosas y $19.681.236.105,59 de los dos lados. Quedaron por
   fuera 4.427 copias ocultas ($954.665.240) y ninguna anulada.
2. **Por glosa:** 6.565 tienen ítems que suman su valor, ninguna está descuadrada y 1.035 no
   tienen ítems.
3. **Los plazos:** 181 + 28 + 6.133 + 223 + 1.035 = 7.600.

**Las dos comprobaciones también:**
- la tabla tiene 12.027 renglones: 7.600 de la línea base y 4.427 copias ocultas;
- CONTAR dio 12.027 conceptos y $20.635.901.346, lo mismo que la línea base esperaba.

**Aparte:**
- 261 glosas marcadas S o Y ($851.383.568), que son glosas (P-227);
- por causal DE, ninguna;
- el gate no ha corrido ninguna vez.

**Lo que no cuadra:**
- **Las cifras 1 y 2 miden la fecha del dictamen, no la respuesta.** Al menos 4.894 de las
  6.133 «vencidas sin dictamen» ya están respondidas: les falta `dictamen_generado_en`. Se le
  preguntó a Yesid (P-288).
- **PU-24 («dígame cuántas» glosas cambian de día).** La herramienta no las cuenta. Yesid
  corrió en el PC una consulta de solo lectura, después del corte, y dio esto:
  - 41 glosas de la línea base tienen la fecha de recepción con hora;
  - 32 de ellas traen una hora antes de las 5 a. m. Si esa hora es universal, en Bogotá son
    de la noche anterior y quedaron contadas un día después.

  Las siete cifras no usan el día de cada glosa, solo el rango, así que no cambian, salvo
  que alguna caiga justo el 01-01 (eso no se miró). En F1, el reloj, hay que tenerlas en
  cuenta.
- **Una corrección.** El 02-12 se le dijo a Yesid que la comprobación 1 vigila que ninguna
  glosa se salga del rango por la hora. No es así: el motor y la consulta leen la fecha de
  recepción igual, el día tal cual. Lo que comprueba es que los dos cuentan las mismas
  glosas en el rango. Su aviso decía «fecha de recepción con hora», y se cambió.
- **La cifra 6 arranca en cero:** con la meta «bajar», no puede mejorar. Solo avisaría si
  aparecen devoluciones.
- **Las 1.035 glosas sin ítems y las 1.035 sin fecha de vencimiento parecen las mismas.**
  Tienen el mismo número y las 30 primeras coinciden. Se comprueba con el JSON.
- **Al menos el 90,6 % de la plata objetada no tiene código de glosa.** CONTAR da
  $18.795.165.270 «SIN CÓDIGO». Aunque todas las copias ocultas fueran de ahí, en la línea
  base quedarían $17.840.500.030. Eso pesa en la cifra 5 y en F4.

#### PENDIENTE
- **Yesid:**
  - subir al chat los tres archivos de `D:\USUARIO CARTERA\Documents\LINEA BASE GLOSAS`;
  - confirmar que el motor arranca (la página `http://127.0.0.1:8080`);
  - contestar P-288.
- **Claude:** revisar los tres archivos (que no traigan datos personales y que la huella
  coincida) y dejarlos en `data/linea_base/`. Van en un PR en borrador, junto con el arreglo
  de la numeración del registro.

#### LO QUE SIGUE
- F1 (el reloj de los cinco hitos) y F3 (la ficha del pagador, con los cinco servicios que ya
  existen), cuando Yesid confirme que el motor arranca (PU-16).

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`: P-288, nueva, y en PU-24 cuántas glosas traen la fecha
  de recepción con hora.
- `tools/linea_base_glosas.py`: el aviso de la comprobación 1 ya no dice «fecha de recepción
  con hora».
- `PROYECTO.md`: F0, congelada en el PC.
- La consulta de PU-24, de solo lectura, tal como la corrió Yesid (con
  `.\venv\Scripts\python.exe` y la base abierta con `?mode=ro`):

  ```sql
  SELECT COUNT(*),
         COALESCE(SUM(time(fecha_recepcion) < '05:00:00'), 0)
  FROM historial
  WHERE fecha_recepcion IS NOT NULL
    AND time(fecha_recepcion) <> '00:00:00'
    AND date(fecha_recepcion) BETWEEN '2026-01-01' AND '2026-12-02'
    AND (estado IS NULL OR estado != 'DUPLICADA_OCULTA')
    AND (estado IS NULL OR upper(trim(estado)) != 'ANULADA')
  ```
