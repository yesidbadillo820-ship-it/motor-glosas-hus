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

**Lo que mostró el PC (09-11, 3:00 p. m.).** Yesid corrió las dos pruebas y mandó la
salida del comando y la foto de «¿Qué está lento?».
- **Las 4.490 vencidas, por estado y flujo** (el total cuadra con la pantalla:
  4.490 y $13.263.361.959):
  - RESPONDIDA, con el flujo en RESPONDIDA: 2.322 glosas, $12.592.498.938;
  - RESPONDIDA, con el escrito en BORRADOR: 2.062, $309.575.096. Es lo que deja la IA
    al importar la recepción, cuando nadie marca el escrito como aprobado o radicado;
  - RESPONDIDA, con el flujo en RADICADA: 43, $26.602.189. RADICADA es el valor con
    que nace toda glosa, no «radicada en la EPS»;
  - EXTEMPORANEA: 34, $105.366.959;
  - RATIFICADA: 15, $149.300.517;
  - REQUIERE_SOPORTES: 12, $78.932.260;
  - RADICADA (recibida y sin trabajar): 2, $1.086.000.
  - No hay anuladas.
- **Lo que quiere decir:**
  - 4.427 de las 4.490 (98,6 %, $12.928.676.223) ya tienen respuesta escrita en el
    motor. Les falta radicarse en la EPS o, si ya se radicaron por fuera, que el motor
    lo sepa;
  - sin respuesta quedan 48 ($185.385.219): las extemporáneas, las de soportes y las
    2 sin trabajar;
  - las 15 ratificadas son de conciliación.
  - El renglón «ya se vencieron · Responderlas» no dice la verdad.
- **«RADICADA» quiere decir tres cosas en el motor.**
  - En el flujo del escrito (BORRADOR → EN_REVISION → APROBADA → RADICADA): radicada
    ante la EPS.
  - Como valor de arranque de toda glosa nueva: nada.
  - En la recepción y el piloto automático: recibida, pendiente.
  - Por eso no se pueden sacar a ciegas de las vencidas.
- **La velocidad** («¿Qué está lento?», un minuto, 83 peticiones):
  - al abrir Inicio, el resumen tardó 4,4 s y las dos listas, 3,0 s cada una, las tres
    a la vez;
  - el mismo resumen, pedido otra vez, tardó unos 0,4 s (las dos veces promediaron
    2,4 s), lo mismo que en la copia de prueba;
  - en la copia, con escritos de 25 KB por glosa (una base de 224 MB), el resumen
    pasa de 0,3 a 0,6 s. El tamaño de los escritos no explica la demora;
  - lo más probable, sin comprobar: la demora sale de pedir todo a la vez mientras
    otras personas usan el motor;
  - `/sistema/version` se pidió 26 veces en el minuto (301 ms en promedio). Es el aviso
    de versión nueva: cada pestaña abierta pregunta cada 30 s. Es liviano;
  - el contador de pantallas (`POST /uso/pantalla`) tardó 2,8 s una vez, cuando
    coincidió con un «Analizar». Las otras dos, menos de 0,1 s. La página no lo espera.
- **Lo que ya está decidido (PN-23, palabras de Yesid):** las vencidas bajan de 0 en
  todas las pantallas, también en Inicio. El «0 días» de la tabla se arregla sin
  preguntar: «Vencida hace N días».
- **Lo que falta decidir:** si una glosa respondida, pero no marcada como radicada en la
  EPS, cuenta como vencida. Eso lo propuso Claude en PN-22 y Yesid no lo ha confirmado.

#### PENDIENTE

- **De Yesid:**
  - ¿Las 4.427 respondidas ya se radicaron en la EPS por fuera del motor? Si es así,
    hay que marcarlas, con su autorización y con un piloto.
  - ¿Cuentan como vencidas mientras no estén marcadas? Lo que propone Claude: sacarlas
    a un renglón propio de «Lo primero de hoy», «Respondidas sin marcar como
    radicadas», y dejar en «vencidas» solo las 48 sin responder. Las ratificadas, solo
    en conciliación.

#### LO QUE SIGUE

- **Los arreglos, con su respuesta, en un solo PR con la batería, junto con los de
  «Subir Excel»** (`2026-11-09_1524_prueba-y-error-subir-excel.md`):
  - «Vencida hace N días» en la tabla (PN-23, sin preguntar);
  - la regla de las vencidas y los renglones de «Lo primero de hoy»;
  - que el contador de pantallas conteste sin esperar a la base.

#### CHANGELOG

- No se tocó código. Solo esta nota.
