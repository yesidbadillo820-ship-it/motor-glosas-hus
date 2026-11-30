### Auditoría del código del 27-11 y de las glosas respondidas (27-11) (Claude Code)

Yesid, 27-11-2026: «revisa codigo a codigo muy minusiosamente un buen trabajo de auditori y
estas que hemos respondido verifica que ya todos los comando y reglas quedaron muy bien
definidas y entendidas por el motor».

**Lo que se revisó.** Todo lo que entró ese día, del #1299 al #1306: unas 4.000 líneas sin
contar pruebas ni documentos. Se revisó por riesgo, renglón por renglón:
- lo que escribe en Horus (el robot);
- lo que deja radicada una glosa (el libro de radicación y la ventana de «Marcar radicada»);
- lo que envía correos (las direcciones de la plantilla y de la ficha);
- los frenos de hoy, el texto fijo de la tarifa de FOMAG, el rótulo del CUPS, la pantalla,
  las rutas nuevas y la herramienta de recalificar.

**Lo que está bien, comprobado:**
- **El robot de Horus:** empareja cada renglón con su concepto por código, valor y servicio,
  y no escribe encima de lo contestado. La plata sale del lector único. El orden es el de la
  grabación de Yesid, y nunca oprime «Reiniciar glosa».
- **El libro:** la falla de antes del primer guardar queda FALLIDA o para una persona, y la
  de después queda dudosa, nunca se reintenta sola. Una glosa FALLIDA sí se puede volver a
  mandar desde la ventana.
- **El correo:** solo escribe a las direcciones de la plantilla o de la ficha. Las de la
  ficha piden confirmación. Nada sale sin pasar los frenos de hoy.
- **La pantalla:** escapa los nombres y las direcciones (no hay inyección). Las rutas
  nuevas piden sesión, y un gestor solo toca sus glosas.
- **Los frenos de hoy:** si la revisión misma se cae, no frenan. Está hecho así a propósito
  y escrito en el código: los demás escudos siguen.

**Las glosas respondidas ese día:**
- **FOMAG HUS0000580849.** Con el motor completo (la IA reemplazada), el escrito sale sin
  llamar a la IA, con el código RE9901 en su cuadro y sin ningún defecto que bloquee. No hay
  códigos sin fuente ni −15/−20 %, y el rótulo dice «(CUPS 890282; CÓDIGO PROPIO DEL HUS
  890282H)». El robot escribe lo mismo que «Copiar texto» (`escrito_para_la_entidad`): el
  papel entero sin los avisos internos. Yesid pegó solo la argumentación; las dos sirven.
- **SURA ARL HUS0000574652.** Según PRI-28, las de ARL y aseguradoras se contestan desde el
  chat y no por el motor. Se comprobó con la ficha de Cartera: ninguna de sus 24
  aseguradoras y ARL dice «por correo». La ventana dice que se contestan en su plataforma y
  no arma ningún correo. Lo que tenía mal el trámite de DGH de esa factura (los datos del
  paciente fuente, RE9801 con $ 0 aceptado y la fecha imposible) lo escribió la médica, no
  el motor. Que el motor lea ese trámite antes de radicar sigue propuesto (MG-26).

**Lo que se encontró y se arregló:**
1. **La que quedó «para una persona» no podía volver al robot.** Si nadie marcaba el captcha
   de Horus, la glosa pasaba a «La radica una persona». La ventana decía «está
   HUMANO_REQUERIDO», y «Radicar respuestas» solo ofrecía «Ya la radiqué». Lo mismo pasaba con
   las de FOMAG que entraron al libro antes del 27-11, cuando FOMAG no tenía robot. Ahora,
   al volver a oprimir «Radicar» en la ventana, la glosa regresa a la cola con el motivo de
   la vez anterior. Es seguro: el robot nunca deja así una que haya guardado algo, y antes
   de escribir mira que la factura siga en PENDIENTES y sin contestar. La dudosa no vuelve.
2. **El robot podía tomar el renglón de otro servicio.** Con dos o más conceptos del mismo
   código y valor y ninguno de ese servicio, tomaba el primero si los escritos eran iguales.
   Ahora para y dice por qué, igual que cuando hay uno solo.
3. **Un seguro para PRI-28.** Si alguna aseguradora llega a decir «por correo» en la ficha,
   el motor igual no le arma el correo.
4. **Documentos al día:**
   - la guía de arquitectura (§12) todavía decía el orden viejo, con el PDF antes del ✓;
   - la guía del robot no decía cómo volver a mandar una glosa después del captcha;
   - la grabadora quedó en la guía del robot como el paso a paso para cuando un portal
     cambie, con el aviso de borrar el renglón de la clave.

**Cómo se probó:**
- Una prueba por cada arreglo. **Las tres fallan con el código de antes y pasan con el
  arreglo.**
- 177 pruebas del robot, la ventana, el correo y la ruta de FOMAG.
- La batería completa: **VERDE** sobre `6b6afe51`: pasan 33.682 pruebas, 59 se saltan y ninguna falla, en 16 minutos y 57 segundos.

#### PENDIENTE
- **Que Yesid cambie la clave de Horus.** El 27-11 llegó al chat dos veces (en la grabación
  y en el `setx`), y lo que guardó en el PC es la misma.
- Los botones «Sí quedó» y «No quedó» dentro de la ventana de «Marcar radicada» (G-63).
- MG-26: que el motor lea el trámite de DGH antes de radicar las de ARL.
- Que Yesid confirme lo que aplicó Claude (G-62, G-63, PRI-28).

#### LO QUE SIGUE
- Fusionar el PR. El PC se pone al día solo, o en sesión normal:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
- El próximo piloto de FOMAG con otra factura de PENDIENTES.

#### CHANGELOG
- `app/services/radicacion_eps.py`: `volver_a_mandar_al_robot`.
- `app/services/robot_desde_la_ventana.py`: `pedir_al_robot` la usa.
- `static/v2/v2-bandeja.js`: el mensaje de «para una persona» dice que se puede volver a
  oprimir «Radicar».
- `tools/radicar_glosas_fomag.py`: `emparejar` no toma el primero cuando ninguno es su
  servicio.
- `app/services/radicacion_entidades.py`: `_correo_de_la_ficha` no arma correo a una
  aseguradora (PRI-28).
- Pruebas en `test_el_robot_desde_la_ventana.py`, `test_el_correo_de_todas_las_entidades.py`
  y `test_radicar_glosas_fomag.py`.
- `docs/ARQUITECTURA_V3_PILAR1_RPA.md` (§12 y §13), `tools/README_radicar_glosas_fomag.md`
  y `docs/DECISIONES_DEL_AUDITOR.md` (G-63 y PRI-28).
