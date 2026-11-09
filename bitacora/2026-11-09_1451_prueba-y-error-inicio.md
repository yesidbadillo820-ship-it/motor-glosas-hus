### Prueba y error, pantalla por pantalla: Inicio (09-11)

**Lo que pidió Yesid el 09-11-2026**, con la foto de Inicio del PC: «vamos a empezar con
prueba error y determinar que dejamos que se va que nos sirve y que no, vamos a empezar
con el boton de inicio, dime que hace, para que sirve, que trae de 1 a 10 que tan
recomendable es dejarlo y hacemos pruebas para ver como arranca y que tal se comporta».

**Qué trae Inicio** (`static/v2/v2-inicio.js`):
- **El saludo y dos botones:** «Radicación y plazos» y «Nueva respuesta a glosa».
- **«Lo primero de hoy»:** hasta seis renglones, cada uno con su plata y su botón a la
  bandeja ya filtrada:
  - las vencidas;
  - las mesas de hoy;
  - los escritos detenidos;
  - las ratificadas;
  - lo que vence en 3 días hábiles;
  - lo listo para radicar.
- **Cuatro tarjetas:** glosas abiertas, vencen en ≤ 3 días hábiles, listas para radicar
  y mesas de la semana.
- **«Lo que vence primero»:** la tabla, con buscador y CSV.
- **Dos recuadros:** «Mesas de esta semana» y «Validaciones pendientes».
- **«Valor glosado por entidad»:** las barras.
- **De dónde sale cada cifra:** al pasar el mouse se ve. Todo se filtra con la entidad
  de arriba.

**La prueba**, en una copia del motor con 7.700 glosas ficticias de todos los estados,
un volumen parecido al del PC:
- **Cuánto tarda:** Inicio carga entero en un segundo. Lo más lento es el resumen, unos
  0,4 segundos. Sin errores, con administración y con el gestor.
- **Los botones:** los cuatro de «Lo primero de hoy» llevan a una bandeja con el mismo
  número que prometen.
- **Lo que no salió bien:** se repitieron los dos defectos que se veían en la foto del PC.

**Los dos defectos:**
1. **Las vencidas se cuentan con otra regla que las abiertas.**
   - **El síntoma en el PC:** 4.490 vencidas valen $13.263 millones, y las 5.331
     abiertas, solo $2.224 millones. Si las vencidas fueran parte de las abiertas, no
     podrían valer más.
   - **La causa:**
     - la tarjeta de abiertas cierra con la regla de «Mi día»
       (`app/services/mi_dia.py`), que da por cerradas las respondidas, las ratificadas
       y las anuladas;
     - las vencidas usan la de Vencimientos (`app/services/motor_vencimientos.py`), que
       deja corriendo las respondidas sin radicar (a propósito, PN-22), las ratificadas
       y las anuladas.
   - **En la copia de prueba:** de 5.100 «vencidas», 4.000 estaban abiertas, 900
     respondidas sin radicar, 80 ratificadas y 120 anuladas.
   - **Lo que pasa en pantalla:**
     - el renglón dice «ya se vencieron · Responderlas» también de glosas ya respondidas
       o anuladas;
     - las ratificadas salen dos veces: como vencidas y como «esperan la mesa».
2. **«0 días» en las vencidas.** En la tabla, toda vencida dice «0 días», aunque se haya
   vencido hace meses (`plazo()` de `v2-inicio.js`). PN-23 pide decirlo en palabras:
   «Vencida hace N días».

**Lo que no se pudo ver desde aquí:** cuántas de las 4.490 vencidas del PC son
respondidas, ratificadas o anuladas. Se le dio a Yesid un comando de solo lectura para
verlo.

#### PENDIENTE

- **De Yesid:**
  - correr el comando de solo lectura (cuántas vencidas hay por estado);
  - medir en el PC el tiempo real con Diagnóstico → «¿Qué está lento?»;
  - decir si se arreglan los dos defectos como se propuso:
    - las anuladas y las ratificadas fuera de las vencidas;
    - las respondidas sin radicar en su propio renglón, «Radicarlas»;
    - «Vencida hace N días» en la tabla.

#### LO QUE SIGUE

- Con su respuesta, el arreglo (regla y pantalla), su prueba, la batería y el PR.
  Después, la siguiente pantalla del menú.

#### CHANGELOG

- No se tocó código. Solo esta nota.
