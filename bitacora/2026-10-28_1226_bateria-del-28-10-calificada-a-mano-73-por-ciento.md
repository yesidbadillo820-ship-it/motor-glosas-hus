### Batería del 28-10 calificada a mano: 73 de 100 puntos y 18 % se radica sin tocar (28-10)

**El pedido.** Yesid, 28-10-2026: «dame ejemplos para probar la IA y que me saques un porcentaje de si ya subio el ditamen o sigue mediocre». Corrió `tools\PROBAR_IA_NUEVA.cmd` y subió `BATERIA_IA_20261028_b2.xlsx`:
- corrida 20261028_b2, del 28-10 a las 11:03;
- código 294d4772, con el Liquidador ya fusionado; MP-13 y los arreglos del dictamen todavía no;
- 78 escritos: 26 casos inventados, 3 vueltas cada uno;
- 63 los escribió la IA (Groq gpt-oss-120b) y 15 son texto fijo del motor.

**Lo que dicen los chequeos automáticos del Excel:**
- 74 de 78 pasan todos los chequeos (95 %).
- 6 NO LISTO. Los tres N26 salen así a propósito, así que los de verdad son 3: N22-2, N24-2 y N25-1. Antes eran 13 el 08-10, 1 el 09-10 en la tarde, 5 el 13-10 y 3 de 44 el 14-10.
- Ningún error y ninguna cita grave.
- El único que se escapó sin freno es N15, las 3 vueltas.

**Lo que dice la calificación a mano**, con la misma regla de 10 puntos de los 6 casos que Yesid probó a mano. Cada lote lo calificó un revisor y otro trató de tumbar cada veredicto: cambió 3 de 78. Las normas se compararon con el corpus del motor; lo que el corpus no trae cuenta como menor, no como grave.

| Medida | Resultado |
|---|---|
| Puntos | **570 de 780 (73 %)** |
| Se radica sin tocar | **14 de 78 (18 %)** |
| Con un retoque menor | 32 de 78 (41 %) |
| No se puede radicar | **32 de 78 (41 %)** |
| Escritos de la IA sin tocar | **5 de 63 (8 %)**; 70 % de los puntos |
| Texto fijo sin tocar | 9 de 15 (60 %); 86 % de los puntos |
| Salieron LISTO y no se pueden radicar | **26 de 72 (36 %)** |
| NO LISTO que eran falsa alarma | 0 de 6 |

En los 6 casos a mano de la mañana había salido 70 % de los puntos (42 de 60) y 2 de 6 sin tocar. **Conclusión: el motor ya no deja pasar los errores que sabe buscar, pero el dictamen de la IA sigue mediocre.** Lo que falla son cosas que ningún chequeo mira todavía.

Con la regla de 10 puntos no se calificó ninguna batería anterior. Las de antes solo se pueden comparar por el número de NO LISTO. Esta es la línea de base contra la que se medirá la próxima.

**Lo que más se repite** (detalle en el Excel, hoja «Defectos», con la frase del escrito y cómo se comprobó):
1. **Normas con contenido que no tienen.** Se les atribuye lo que no dicen a la Res. 2284 (la carga de la prueba, «no prevé reducciones»), al Decreto 4747, al Decreto 3752, a la Ley 91 y a la Ley 1438. Son 9 graves y 45 menores. Buena parte viene de la frase que el propio motor le da a la IA (`_FALLBACK_CON_LA_CARGA`, P-53 sin decidir). Otra parte viene de que el corpus no trae esos artículos (Ley 1751 art. 8, Res. 2284 fuera del art. 5, Decreto 1295, Ley 1562), y sin el artículo no hay cómo comprobar.
2. **LISTO que no se puede radicar:** 26. El chequeo «sin citas graves» dio ok en todos.
3. **Afirmar sin prueba:** 18 graves.
   - Cobro doble y cantidades negados (N18 y N19, 4 de 6), en contra de MG-01.
   - «Dispone de la documentación» y «dispone del informe» (N24), que el freno de soportes no atrapa.
   - La cobertura de la Policía «por el régimen especial» (N10).
4. **Tarifa con una cifra que no cuadra:** 12 graves.
   - El freno solo salta cuando no hay cifra: con $109.700 o $55.516 escritos, sale LISTO aunque la cuenta no dé (N22 y N25).
   - N16-2 y N17-1 afirman una tarifa que contradice las tablas del motor.
5. **No contesta la causal:** 7 graves.
   - N02-1 concede la exclusión.
   - N04 no contesta la falta de la indicación en la historia clínica.
   - N15-1 y N15-3 tratan como si existiera el art. 30 de la Ley 1751, que llega al 26.
6. **Redacción:** 40 menores.
   - «FORMLES», siempre con la Circular 030 y en casos distintos: sale del motor, no de la IA.
   - «SULETORIA», «SUJETIVA», «DISCUERNE», «LEE 1562».
   - La entidad sin nombrar: NUEVA EPS 8 veces y FOMAG 1.

**Lo que salió bien en los 78:**
- el valor objetado y el código exactos;
- ningún escrito se funda en la Res. 3047 o en la 2275, que están derogadas;
- nada del art. 168 en FOMAG, Policía ni ARL;
- nada de la T-760;
- los textos fijos de tarifa coincidente (N05, N07) y de ratificación (N20) quedan 10 de 10;
- ningún NO LISTO fue falsa alarma.

**El entregable.** `CALIFICACION_BATERIA_IA_20261028.xlsx` (se le envió a Yesid en el chat) tiene cuatro hojas:
- Resumen;
- Por escrito;
- Defectos: 219, cada uno con la frase y cómo se comprobó;
- Escritos.

No se guarda en el repositorio, porque es un resultado de una corrida, no código. El Excel original de la batería queda en el PC, en `C:\motor-glosas\repo\data\pruebas_ia\`.

#### PENDIENTE
- **Decisiones de Yesid que pesan en la calificación** (están en DECISIONES):
  - P-53: la frase de la carga de la prueba que el motor le da a la IA;
  - P-45: la fecha de radicación usada como fecha del servicio;
  - P-47: la plantilla de extemporánea no nombra la entidad, el código ni el valor;
  - P-59: «pacta sunt servanda» frente a un contrato vencido;
  - P-70: el plan de sanidad de la Policía;
  - P-48: cómo se nombra la notificación en la extemporánea.
- **Un hueco entre dos reglas.** MG-01 dice que alegar que la EPS no probó el hecho equivale a negarlo, pero MG-03 deja por fuera «lo negado». Por eso N14-3 sale LISTO sin romper ninguna regla escrita. Hace falta que Yesid diga qué manda.

#### LO QUE SIGUE
- Esperar a que se fusione el arreglo del dictamen que salió de los 6 casos (sin prueba, papel y textos, citas: ataca «FORMLES», la Circular 030 y las afirmaciones sin prueba). Encima de eso, una tanda con lo de esta batería que no necesita decisión:
  - cargar al corpus los artículos que faltan, que es un dato y no una red nueva;
  - el freno de tarifa con una cifra que no cuadra;
  - el freno de soportes para «dispone de»;
  - la entidad sin nombrar;
  - MG-01 en cobro doble y cantidades;
  - N15, el artículo que no existe.
- Después, que Yesid corra otra vez `tools\PROBAR_IA_NUEVA.cmd` y se califique igual, para comparar contra este 73 %.

#### CHANGELOG
- Sin cambios de código. La calificación y el Excel se armaron fuera del repositorio.
