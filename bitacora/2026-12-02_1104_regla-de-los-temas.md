### La regla de los temas animados y F1 visto en el PC (02-12)

**F1 se vio en el PC.** A las 10:42 a. m. Yesid mandó el pantallazo de la ficha de
HUS0000569913 con el reloj encendido. Claude volvió a contar sus fechas, y cuadran:
- **Radicar:** 11 de 22 días, a tiempo.
- **Formular:** la entidad tenía hasta el 13/11 y glosó el 19/11, con 23 días: tarde.
- **Responder:** quedan 6 días, hasta el 11/12. Salta el festivo del 8 de diciembre.

F1 queda marcado como hecho en `PROYECTO.md`.

**La fecha de recepción de esa glosa (P-293), contestada.** En la ficha salían dos fechas
para el plazo de responder:
- arriba, «vence 09/12/2026», que es la del libro de Cartera;
- en el reloj, «hasta el 11/12/2026».

Yesid mandó el pantallazo de la fila del libro y dijo: «asi se ve y para lo demas decide
tu». La fila trae la fecha del documento en el DGH y la de recepción iguales, el
19/11/2026, así que es coherente: la recepción es el 19/11.
- El 9/12 del libro es el mismo plazo contado desde el 17/11. El motor cuenta desde el
  19/11, que es la fecha del DGH, y da el 11/12. Manda el DGH.
- El 9/12 queda como margen: la respuesta se radica antes de esa fecha.
- No se tocó nada: ni el reloj, ni la regla de la fecha de recepción, ni las cifras del
  libro.
- Quedan dos datos como evidencia para F1 y F2:
  - de la radicación (15/10) a la recepción (19/11) hay 23 días hábiles;
  - de la recepción a la entrega al equipo (30/11) hay 7.

**La regla de los temas.** Yesid contestó lo de los temas, no para adelantarlos sino para
decir cómo los quiere: «esos temas los quiero bien programados como de página hecha con
mucha programación y dedicación, no que suene a pura página web hecha con IA». Con eso
llegó la regla de aceptación de F11, F12 y F13, punto por punto y medible. Quedó así:
- **En la sección 1 del registro, G-67:** su frase y lo que quiere decir. Cada tema se
  dibuja y se programa a mano, con su propia idea, y ninguno sale de copiar el anterior.
- **En la sección del plan único, PU-31:** la regla completa:
  - los criterios de la a) a la ñ);
  - lo prohibido porque suena a IA;
  - cómo se monta sobre lo que hay;
  - las pruebas;
  - el orden de la semana 4: primero el piloto, Azul noche, y los demás solo si Yesid lo
    aprueba.
- **No adelanta nada:** los temas siguen en la semana 4 (PU-08) y F3 va primero.

**La regla, corregida con el plan (P-292).** Como se escribió primero, la regla no decía
lo mismo que el punto 6 del plan en cinco cosas. Ese mismo día llegó la orden de
corregirla: manda el plan, que ya las resuelve con su texto. PU-31 quedó así:
1. **Los 16 temas animados no son disfraces nuevos.** Son el movimiento de los 16 temas
   de color que ya existen, con su mismo nombre. El disfraz de Navidad o de Halloween se
   sigue poniendo encima.
2. **El peso:** 30 KB para los 16 juntos, no 30 KB por tema.
3. **El fondo que se mueve** va detrás del contenido, y se ve. Solo el papel queda sin
   tema: el resultado de Analizar y el cuadro de los conceptos de la factura.
4. **Tres entregas, como dice el plan:** cuatro temas en F11, seis en F12 y seis en F13.
   Ya no van «de dos en dos».
5. **Un solo JavaScript compartido.** El movimiento es todo CSS.

P-292 dejó de ser pregunta: es la nota de esa decisión, con la frase «si Yesid quiere lo
contrario del plan, se cambia el plan primero, no solo la regla».

El bloque que se había copiado al final del plan ya no decía lo mismo que PU-31. Se quitó,
para que no queden dos textos distintos, y en su lugar queda una línea que remite a PU-31.

**Lo que no cuadra todavía.** Al corregir, Claude vio dos límites más en los que la regla
y el plan no ponen lo mismo, y que la orden no nombra:
- **el contraste de los títulos:** la regla pide 3 a 1 en los títulos grandes; el plan,
  7 a 1;
- **qué se puede animar:**
  - la regla deja solo dos propiedades (`transform` y `opacity`);
  - el plan admite una tercera (`background-position`);
  - y la prueba del plan, una cuarta (`filter`).

Claude propone cumplir los dos a la vez, que es quedarse con lo más estricto de cada uno.
Quedó anotado en P-292, sin decidir.

Hoy no se programó nada de los temas.

**Lo comprobado:**
- Existen todos los archivos y pruebas que nombra la regla, y los 16 nombres de los temas
  de color en `tools/temas_de_color.py`.
- Las cuentas de P-293 se hicieron con el calendario de festivos del motor: el 2 y el 16
  de noviembre y el 8 de diciembre.
- Los números nuevos (G-67, PU-31, P-292 y P-293) se miraron antes en `motor-glosas` y en
  las ramas abiertas. P-291 ya la tenía otra rama, la de DAN en 3D.

#### PENDIENTE
- **Yesid:** antes de la semana 4, los dos límites que quedaron en P-292: el contraste de
  los títulos (3 o 7 a 1) y qué se puede animar.

#### LO QUE SIGUE
- F3, la ficha del pagador, con los cinco servicios de pagador que ya existen.
- semana 4: temas con la regla de aceptación del 02-12 (PU-31); piloto Azul noche primero y
  con el visto bueno de Yesid.

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - G-67;
  - PU-31, corregida con el punto 6 del plan;
  - P-292, resuelta como nota de decisión, con los dos límites que quedan abiertos;
  - P-293, contestada.
- `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`: «La regla de los temas (02-12-2026)» quedó en una
  línea que remite a PU-31.
- `PROYECTO.md`: F1 hecho, con P-293 contestada, y F11 con la regla corregida.
