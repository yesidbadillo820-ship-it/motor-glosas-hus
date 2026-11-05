### El G-42 repetido pasa a G-46, y una prueba para que no vuelva a pasar (05-11)

Yesid, 05-11-2026: «Haz esta tarea aquí: “Renumerar el G-42 repetido del
registro de decisiones”». Era la tarea que dejó la fase 3 (#1080).

**Lo que estaba mal.** El 04-11, dos chats anotaron a la misma hora la siguiente
decisión general, y las dos salieron G-42 en `docs/DECISIONES_DEL_AUDITOR.md`:
- «Un PR por fase, más grande, que se vea en pantalla al fusionarlo»;
- «Lo que producen los bots va a `D:\USUARIO CARTERA\Documents\<FRENTE> <fecha>\`».

Además, esa segunda y las que le siguieron (G-43, G-44 y G-45) quedaron
después del separador de la sección 1, fuera de la lista.

**Lo que se hizo.** Antes se comprobó que la rama de la otra sesión ya estaba
fusionada entera (#1079), que nadie usaba G-46 y que ninguna rama abierta tocaba
el registro.
- «Lo que producen los bots…» pasa a **G-46**, con una línea que dice que
  primero se anotó como G-42. La bitácora de la otra sesión
  (`2026-11-04_1627_…`) la sigue citando como G-42: no se toca, es el registro
  de lo que pasó.
- G-43, G-44, G-45 y G-46 vuelven a la sección 1, en orden, antes de «Ya no se
  hace». No se les cambió ni una palabra.
- G-45 lleva una línea más: esa misma bitácora la llama «PN-25», y en el
  registro no hay ninguna PN-25.
- Se comprobó que lo único que cambió en el registro es el lugar, el número y
  esas dos notas: 7 separadores antes y después, y 5 renglones más.

**Algo que no cuadraba y no era solo el G-42 (mandamientos 8 y 11).** Al buscar
otros números repetidos aparecieron tres más: P-59, P-82 y P-140. Cada uno
nombra dos preguntas distintas. Es la misma causa: dos chats toman el mismo
número siguiente a la vez.
- **Contra la causa:** una prueba nueva pone el gate en ROJO si aparece un
  número repetido nuevo. Se probó contra el registro de la base, y ahí atrapa
  el G-42.
- **Las tres P de antes** quedan anotadas en la prueba como pendientes. Pruebas
  y bitácoras las citan, así que renumerarlas pide ver a cuál apunta cada cita.
  Quedó como tarea aparte.

#### PENDIENTE

- Renumerar **P-59, P-82 y P-140** (la segunda de cada par) y sacarlas de
  `REPETIDAS_CONOCIDAS` en la prueba.
- Esto viaja en la rama con el siguiente cambio de código (la fase 4), sin PR
  propio (`CLAUDE.md`).

#### LO QUE SIGUE

- **Fase 4 de «Radicar facturas», Seguimiento,** en pantalla y sin correos
  (RF-10).
- **El menú (G-45):** arriba, el recorrido de Yesid; lo demás a «Más
  herramientas», sin borrar nada.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`:
  - el G-42 de las carpetas de los bots pasa a G-46;
  - G-43 a G-46 vuelven a la sección 1;
  - una nota en G-45 (PN-25) y otra en G-46 (antes G-42).
- `tests/test_tools/test_el_registro_no_repite_numeros.py` (nuevo, 4 pruebas):
  - ningún número nuevo se define dos veces;
  - la lista de repetidas conocidas no miente;
  - la prueba ve una repetida en un registro inventado;
  - el G-46 quedó en su lugar.
- Pasan las 798 pruebas que leen el registro (9 saltadas).
