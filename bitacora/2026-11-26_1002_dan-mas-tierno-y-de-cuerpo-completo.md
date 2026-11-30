### DAN, más tierno y de cuerpo completo (26-11) (Claude Code)

Yesid, el 26-11-2026, con la imagen de un personaje de caricatura: «como sugerencia y
plan para mas adelante o trabajo en simultameno como lo que estamos haciendo me gustaria
que DAN fuera mas asi mas vomo amigable mas tierno, claro que de cuerpo completo».

Claude le mandó un boceto original con los seis estados y cómo quedaría en la barra de
arriba de la página nueva, donde hoy solo se le ve la cabeza. Yesid: «me gusta DAN, hazlo
así» (PN-83).

**Lo que quedó hecho (rama `claude/fix-import-audit-issues-xRJw7`):**

- **El dibujo nuevo, en `static/glosin.js`.** Sigue siendo el robot verde y azul de SINAC:
  - cabeza grande de muñeco, ojos con dos brillos y mejillas rosadas;
  - los audífonos a los lados, la antena con el corazón y el cuerpo con el suyo.

  De la imagen se tomó el estilo, no el personaje.
- **Cada estado tiene su postura y su boca:**
  - reposo, con los bracitos abajo;
  - saluda con la mano arriba (y la mueve);
  - piensa mirando hacia arriba, con los puntos;
  - celebra con los dos brazos arriba, estrellitas y un salto;
  - preocupado, con las manos juntas, las cejas y la gota;
  - duerme con los ojos cerrados y las zetas.
- **En la barra de arriba va de cuerpo completo,** con 40 px de alto. Antes el recorte
  solo dejaba ver la cabeza.
- **En «Analizar» se sienta sobre la caja como antes,** del mismo tamaño. Las medidas que
  lo dejan entero (encima, al lado o con la caja más abajo) no cambian.
- **Se conserva lo de antes:** el gorro de Navidad en diciembre, el parpadeo, el corazón
  que late, quieto con movimiento reducido y fuera del papel al imprimir.
- **Comprobado en el navegador, contra el motor:** los pies y los ojos quedan dentro del
  dibujo en la barra, y cada estado muestra su postura y su boca.

#### PENDIENTE
- Que Yesid lo vea en el PC, después de fusionar el PR y de que el motor se ponga al día.

#### LO QUE SIGUE
- Si algo no le gusta al verlo en su pantalla (el tamaño en la barra, el gorro), se ajusta
  sobre este mismo dibujo.

#### CHANGELOG
- `static/glosin.js`: el dibujo nuevo (`VISTA`, `CORAZON`, `brazos`), las posturas
  (`gl-pose-abajo`, `gl-pose-saluda`, `gl-pose-arriba`, `gl-pose-juntos`) y las bocas de
  cada estado. El mismo `viewBox` sirve para la caja y la barra: la barra quedó en 31 × 40 px.
- `tests/test_frontend/test_glosin_el_robotcito.py`: el cuerpo completo en la barra y la
  postura y la boca de cada estado, en el código y en el navegador.
