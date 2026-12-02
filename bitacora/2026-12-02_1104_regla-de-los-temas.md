### La regla de los temas animados y F1 visto en el PC (02-12)

**F1 se vio en el PC.** A las 10:42 a. m. Yesid mandó el pantallazo de la ficha de
HUS0000569913 con el reloj encendido. Claude volvió a contar sus fechas, y cuadran:
- **Radicar:** 11 de 22 días, a tiempo.
- **Formular:** la entidad tenía hasta el 13/11 y glosó el 19/11, con 23 días: tarde.
- **Responder:** quedan 6 días, hasta el 11/12. Salta el festivo del 8 de diciembre.

F1 queda marcado como hecho en `PROYECTO.md`.

En esa misma ficha salieron dos fechas para el plazo de responder:
- arriba, «vence 09/12/2026», que es la del libro de Cartera;
- en el reloj, «hasta el 11/12/2026», contado desde la objeción de la hoja I/R del 19/11.

El 9 de diciembre da si se cuenta desde el 17/11. Se le preguntó a Yesid cuál es la fecha
real (P-293). Mientras tanto no se toca el reloj, y lo seguro es responder esa glosa antes
del 9.

**La regla de los temas.** Yesid contestó lo de los temas, no para adelantarlos sino para
decir cómo los quiere: «esos temas los quiero bien programados como de página hecha con
mucha programación y dedicación, no que suene a pura página web hecha con IA». Con eso
llegó la regla de aceptación de F11, F12 y F13, punto por punto y medible. Quedó así:
- **En la sección 1 del registro, G-67:** su frase y lo que quiere decir, que cada tema se
  dibuja y se programa a mano, con su propia idea, y ninguno sale de copiar el anterior.
- **En la sección del plan único, PU-31:** la frase y la regla completa:
  - los criterios de la a) a la ñ);
  - lo prohibido porque suena a IA;
  - cómo se monta sobre lo que hay;
  - las pruebas;
  - el orden de la semana 4: primero el piloto, Azul noche, y los demás solo si Yesid lo
    aprueba.
- **En `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`:** el bloque tal como llegó.
- **No adelanta nada:** los temas siguen en la semana 4 (PU-08) y F3 va primero.

**Lo que no cuadra (P-292).** Antes de escribir, se comparó la regla con el plan y con el
código. En cinco cosas no dicen lo mismo:
1. **Dónde vive cada tema.** El plan dice que los temas animados se montan sobre los temas
   de color que ya existen (`tools/temas_de_color.py`), sin un catálogo nuevo al lado. La
   regla los pone como disfraces nuevos en `static/temas-festivos.js`.
   - Los 16 nombres ya son temas de color, con otras claves: `azul-noche`, con guion, y
     `cafe`.
   - Con la regla quedarían en dos catálogos, y el disfraz de diciembre ya no podría ir
     encima, como pide MP-12.
2. **El peso.** El plan pone 30 KB para los 16 juntos; la regla, 30 KB por tema.
3. **El fondo detrás de la letra.** El plan lo pone «detrás del contenido»; la regla
   prohíbe que algo se mueva detrás de texto.
4. **Cuántos temas por PR.** El plan pone uno por frente, de cuatro o seis temas; la regla,
   dos como máximo.
5. **El JavaScript.** El plan pide cero; la regla admite un reloj compartido.

Claude propuso que la regla mande en lo de calidad y el plan en dónde vive cada tema. Lo
demás lo decide Yesid antes de la semana 4.

Hoy no se programó nada de los temas, como pide el bloque.

**Lo comprobado:** existen todos los archivos y pruebas que nombra la regla.
`tema-halloween.css` pesa 47.896 bytes y `tema-navidad.css` 98.092. Los números nuevos
(G-67, PU-31, P-292 y P-293) se miraron antes en `motor-glosas` y en las ramas abiertas.
P-291 ya la tenía otra rama, la de DAN en 3D.

#### PENDIENTE
- **Yesid:**
  - P-293: la fecha real de recepción de HUS0000569913, el 17 o el 19 de noviembre;
  - P-292: lo que no cuadra entre la regla de los temas y el plan, antes de la semana 4.

#### LO QUE SIGUE
- F3, la ficha del pagador, con los cinco servicios de pagador que ya existen.
- semana 4: temas con la regla de aceptación del 02-12 (PU-31); piloto Azul noche primero y
  con el visto bueno de Yesid.

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`: G-67, PU-31, P-292 y P-293.
- `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`: «La regla de los temas (02-12-2026)», tal como
  llegó.
- `PROYECTO.md`: F1 hecho, y la regla de los temas en F11.
