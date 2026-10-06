### Las pruebas nuevas arrancaron y el plan de la estética quedó listo (06-10)

Yesid fijó el alcance de este chat: «tu función es solo encargarte del motor
y que todo funcione al pie de la letra y ayudarme con conflictos en ramas».
Por eso no se agregaron al filtro de GitHub las carpetas de los proyectos que
no son del motor.

**Las pruebas nuevas.** A las 08:08 la revisión de GitHub del último cambio de
la rama principal salió toda en verde, y no había ramas con conflictos. Se le
pasaron los pasos: confirmar que el PC tiene el código, el ensayo de la
batería nueva, la batería de verdad y volver a correr la HUS0000549506.

- **El ensayo corrió en el PC a las 08:22** (archivo
  `BATERIA_IA_20261006_b2_ensayo.xlsx`). Los 78 análisis terminaron sin
  ningún error, en 7 minutos, sobre la copia de la base. Las «fallas» del
  ensayo no cuentan, porque el escrito es un texto fijo de prueba.
- **Una falla sí es del motor y no depende de la IA: el caso N17.** Si la
  glosa escribe el valor con comas y punto decimal («1,234,500.00»), el
  escrito sale con «$ 1,234,500.00» y debería decir $ 1.234.500. Pasó en las
  3 vueltas. Es el pendiente del 05-10 que quedó en «¿se arregla?».

**El plan de la estética.** Página con el plan:
https://claude.ai/artifact/C3PbbJgRE1cGKmZ5TCv17p (privada, de Yesid).
- Se armó con una copia del motor con la base vacía, sin pacientes, y una
  glosa inventada (TA0201, FAMISANAR, $ 85.000). Las capturas y las medidas
  salen de ahí.
- **Lo más grave:** en el modo oscuro, que es con el que arranca el motor
  desde el 03-09, el escrito y el aviso «El escrito no está listo para
  radicar» tienen un contraste de 1,09 a 1 y de 1,14 a 1. Casi no se ven, y
  para leer bien hace falta por lo menos 4,5 a 1. En claro dan 14,35 a 1. La
  pantalla de Yesid del 05-10 estaba en claro, por eso él no lo había visto.
- Otras medidas de la pantalla:
  - El resultado de una glosa tiene 12 bloques y 3.222 px.
  - El escrito, con su sello LISTO / NO LISTO, empieza a 1.000 px.
  - Imprimir y Copiar están a 3.079 px.
  - Mientras analiza salen 3 indicadores de espera a la vez, y al entrar,
    2 recorridos de bienvenida.
  - El menú tiene 19 botones para el gestor y 30 para el coordinador, con
    «Contratos» repetido.
  - Al coordinador le sale «No tiene permiso para esto» apenas entra.
  - En el celular, la página se sale por la derecha.
- **Nueve etapas cortas, en este orden:**
  1. Que todo se lea.
  2. Que hable como el hospital.
  3. El resultado en tres capas: veredicto, escrito y pestañas.
  4. Una sola espera, y errores que no se borran.
  5. Entrar sin estorbos.
  6. Un menú por cargo.
  7. El lote como tablero.
  8. Una sola paleta.
  9. Celular y teclado.
- Ninguna etapa toca el texto del escrito ni el PDF.

#### PENDIENTE

- **Decisiones de Yesid sobre la estética:**
  - con qué modo arranca el motor (recomendado: claro);
  - qué tareas ve el gestor en el menú;
  - uno o ningún recorrido de bienvenida;
  - si los gestores usan el celular;
  - si las etapas 1, 2 y 5 van juntas en un solo cambio (ahorra unos 96
    minutos de GitHub).
- **N17:** ¿se arregla la lectura del valor con comas y punto decimal? Toca
  plata, así que lo decide Yesid. La propuesta es convertir solo cuando el
  formato no tenga duda y marcar para revisar cuando la tenga.
- **Visto en el registro del autodespliegue del 05-10, sin comprobar si pasa
  siempre:** a las 14:53 el PC no pudo preguntarle a GitHub por la revisión
  automática y aplicó igual. El repositorio es privado, y sin la llave
  `data\github_token.txt` el semáforo de GitHub no frena nada en el PC.

#### LO QUE SIGUE

- Yesid corre la batería de verdad (`tools\PROBAR_IA_NUEVA.cmd`, sesión
  normal, de 25 a 75 minutos, a una hora tranquila) y manda el Excel.
- Yesid vuelve a correr «Analizar todos» de la HUS0000549506. El
  ecocardiograma (concepto 21) tiene que dar $ 626.400.
- Con sus decisiones, arrancar la etapa 1 del plan de estética.
