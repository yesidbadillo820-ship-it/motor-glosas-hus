### F0 congelada en el PC: las siete cifras y lo que no cuadra (02-12)

**02-12-2026, 8:21 a. m.** Yesid desplegó el #1368 y corrió en el PC tres cosas: el ensayo,
CONTAR con `--dias 365` y la congelación. Los textos que salieron en pantalla («Marcadas S o
Y (son glosas, P-227)», «Causal DE (control cruzado)») solo existen en la versión del #1368:
se congeló con la buena, no con la del #1364. En el PC, las huellas del CSV y del JSON dieron
OK.
- **8:44 a. m.:** la página del motor abrió (`http://127.0.0.1:8080`, pantallazo de Yesid).
  El motor arranca.
- **8:49 a. m.:** Yesid volvió a correr `--congelar` y la herramienta no lo dejó: «Ya hay
  una línea base congelada». Se congela una sola vez, y en el PC de verdad también frena.
- **Los tres archivos llegaron al chat y se revisaron:**
  - la huella coincide: `sha256sum -c` da OK con el CSV y con el JSON;
  - no traen datos personales. La revisión de la herramienta no encontró nada, y tampoco
    aparecen números de factura, correos, números de cédula ni rutas Y:/Z:. La base sale
    solo por su nombre corto, «motorglosas.db (SQLite)»;
  - el JSON dice que los sacó el programa del commit 1dc9fefe, que trae el mismo
    `tools/linea_base_glosas.py` del #1368, y no trae avisos.

  Quedaron en `data/linea_base/`, guardados byte a byte: `.gitattributes` les quita el
  cambio de finales de línea, porque el JSON va con LF y en Windows git lo podría pasar a
  CRLF, y entonces la huella ya no daría OK.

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

**La hora en la fecha de recepción (PU-24).** Con los números reales, Yesid dejó esta línea:

> «De 7.600 glosas de la línea base (01-01-2026 a 02-12-2026), 41 traen hora en
> fecha_recepcion (0,54 %): 32 a la 01:00:00, 7 a las 12:00:00, 1 a las 14:00:00 y 1 a las
> 05:00:00. Son horas de relleno, no momentos de recepción; se leen por el día del
> calendario, como el informe de Gestión, y a ninguna se le restan 5 horas.»

- La comprobación se hizo sobre la base del PC abierta en modo lectura. El primer conteo, 41
  con hora y 32 antes de las 5 a. m., salió de la consulta que está en el CHANGELOG. El
  reparto por hora lo trajo Yesid.
- La regla del día no cambia, y no se cambió código por esto.
- Claude había dicho que, si la hora era universal, las 32 quedaban contadas un día después.
  No es así: son horas de relleno.
- *Aviso de Claude:* según el código, el DGH trae la hora T00:01:00, un minuto después de
  la medianoche (`app/api/routers/glosas.py`, línea 1571). Si las 32 vienen de ahí, serían
  las 00:01:00 y no la 01:00:00. La línea va tal cual la dio Yesid. Yesid aclaró que el
  aviso se queda como nota pero no explica las 32: ese comentario es de cuando el motor arma
  una glosa desde el DGH, y la fecha de recepción se copia del Excel tal cual
  (`recepcion_service._a_fecha`). No hay nada que corregir por eso.
- **La prueba de la hora (después de congelar).** Va en la rama corta
  `opencode/linea-base-hora-recepcion`, con el PR #1373 en borrador. Es una sola prueba en
  el archivo de pruebas de la herramienta, y la herramienta no se tocó.
  - Las recepciones del 30-11 a la 01:00 y a las 12:00 cuentan el 30, no el 29.
  - Si a la fecha de recepción se le restaran 5 horas, la prueba falla. Se comprobó
    metiendo ese error a propósito, sin guardarlo.
  - La batería completa salió VERDE: pasan 35.729, se saltan 59 y no falla ninguna.

**Lo que no cuadra:**
- **Las cifras 1 y 2 miden la fecha del dictamen, no la respuesta.** Al menos 4.894 de las
  6.133 «vencidas sin dictamen» ya están respondidas: les falta `dictamen_generado_en`. Se le
  preguntó a Yesid (P-289). Se anotó primero como P-288, pero ese número lo tomó el #1370
  (el mapa de defensa de la normativa), que llegó primero a `motor-glosas`.
- **La cifra 6 arranca en cero:** con la meta «bajar», no puede mejorar. Solo avisaría si
  aparecen devoluciones.
- **Las 1.035 glosas sin ítems son las mismas 1.035 sin fecha de vencimiento.** Se
  comprobó con el CSV congelado: la lista del cuadre 2 y la del cuadre 3 tienen los mismos
  números, sin una de diferencia.
- **Al menos el 90,6 % de la plata objetada no tiene código de glosa.** CONTAR da
  $18.795.165.270 «SIN CÓDIGO». Aunque todas las copias ocultas fueran de ahí, en la línea
  base quedarían $17.840.500.030. Eso pesa en la cifra 5 y en F4.

**Una corrección.** El 02-12 se le dijo a Yesid que la comprobación 1 vigila que ninguna
glosa se salga del rango por la hora. No es así: el motor y la consulta leen la fecha de
recepción igual, el día tal cual. Lo que comprueba es que los dos cuentan las mismas glosas en
el rango. Su aviso dice «fecha de recepción con hora», y así se queda: Claude lo había
cambiado y lo devolvió, porque Yesid pidió no tocar la herramienta por esto.

#### PENDIENTE
- **Yesid:** contestar P-289. Su respuesta va textual, con la fecha, debajo de P-289, y se
  quita el «mientras tanto».
- **Fusionar** el PR de la congelación (los tres archivos y el arreglo de la numeración del
  registro) y el de la prueba de la hora (#1373).

#### LO QUE SIGUE
- F1 (el reloj de los cinco hitos) y F3 (la ficha del pagador, con los cinco servicios que ya
  existen). El motor ya arranca, que era la condición de PU-16. Se empiezan después del PR de
  los tres archivos.

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - P-289, nueva (primero se llamó P-288);
  - en PU-24, la línea de Yesid sobre la hora y el aviso del T00:01:00.
- `data/linea_base/`: los tres archivos congelados, `linea_base_glosas_2026-01-01_a_2026-12-02`
  `.csv`, `.json` y `.sha256`, byte a byte como salieron del PC.
- `.gitattributes`: `-text` para los `.csv`, `.json` y `.sha256` de `data/linea_base/`.
- `data/linea_base/LEAME.md`:
  - ya dice que la línea base está congelada, con qué programa y cuándo;
  - la línea de PU-24, y que se comprobó en modo lectura.
- `PROYECTO.md`: F0, congelada en el PC.
- En otra rama, `opencode/linea-base-hora-recepcion` (PR #1373): la prueba de la hora, en
  `tests/test_tools/test_linea_base_glosas.py`.
- La consulta del primer conteo de PU-24, de solo lectura, tal como la corrió Yesid (con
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
