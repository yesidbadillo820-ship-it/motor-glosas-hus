### La ficha de la Bandeja dice lo que aceptan los conceptos (01-12)

**Qué pidió Yesid.** «Haz esta tarea aquí: “Que la ficha de la Bandeja muestre lo que
aceptan los conceptos”». La tarea la propuso Claude con la captura que mandó Yesid de la
HUS0000577180 (SALUD MIA, glosa #9451), justo antes de radicarla.

**Qué pasaba.**
- La ficha decía «Listo para radicar», pero en «Los valores» decía **Aceptado $ 0**, y en el
  código de respuesta, **RE9901 · leído del escrito**.
- La factura se contestó por conceptos. El CL0701 acepta $ 12.940 con RE9801 (la médica,
  MG-26), y los otros cuatro van en RE9901 con $ 0.
- El PDF y el correo ya decían lo de los conceptos desde el 26-11 (`valores_del_papel`, con
  la HUS0000577566). La ficha seguía mostrando los campos de la glosa del libro, que no se
  ponen al día con lo de los conceptos. A Yesid le hizo dudar antes de enviar.
- En la misma ficha: «Calificado por el motor el 01/12/2026, 01:36 p. m.» a las 8:51 a. m.
  - El motor guarda esa hora en UTC, y la base del PC la devuelve sin la zona.
  - La pantalla la leía como hora de Colombia: cinco horas de más.

**Qué se hizo.**
- Si la factura se contestó por conceptos, la ficha saca lo glosado, lo aceptado y lo que
  queda en disputa de las mismas hojas del PDF (`valores_del_papel`), como el correo.
- El código de respuesta sale de cada hoja, como en el PDF y en el robot de los portales
  (`codigo_de_respuesta.para_el_portal`).
  - Si todas van con el mismo código, sale ese código con su significado.
  - Si van con códigos distintos, salen todos, cada uno con sus conceptos: «RE9801 en
    CL0701; RE9901 en FA0101, SO5801, FA0802 y SO0801». Abajo dice «de sus conceptos, como
    el PDF».
- La glosa sin conceptos contestados sigue como antes.
- No se cambió ninguna cifra guardada: solo lo que muestra la ficha.
- La hora de la calificación sale con su zona (`app.core.tz.a_utc`), y la pantalla la
  muestra en hora de Colombia.

**Pruebas.** 8 nuevas en `tests/test_services/test_la_ficha_dice_lo_de_los_conceptos.py`,
sobre la factura inventada de la prueba del correo (4 conceptos, $ 10.000 aceptados en el
primero).
- Con el código de antes fallaban 6. Las dos que pasaban son las que cuidan que lo de
  siempre no cambie.
- Pasan también 207 pruebas vecinas: Bandeja, correo y carátula, conceptos, veredicto y el
  vigilante de los errores tragados.

**De paso, la batería salía ROJO el primero de cada mes.**
- La prueba de «la plata recuperada con las fechas al revés» pedía «desde hoy hasta el día 1
  del mes». El 01-12 las dos fechas eran la misma, y no había nada que voltear.
- Fallaba también sin este cambio: se comprobó en la rama principal. El motor estaba bien.
- Este chat la arregló, pero otra sesión ya había fusionado su propio arreglo (`56f2093a`).
  Se dejó el de ella, para no tener dos.

**De paso, la HUS0000577180.** El 01-12 a las 08:46, la copia suelta del comando dejó los
cinco escritos en LISTO:
- el CL0701 quedó con el texto de la médica, después de «Aceptar parcial» por $ 12.940;
- los otros cuatro siguieron como estaban.

Sin `--archivo`, el comando suelto tomó primero otro `escritos_*.json`, más nuevo y de otro
formato. Con `--archivo` tomó el de esta factura.

#### PENDIENTE

- HUS0000577180: «Marcar radicada» → «La plataforma no deja: enviarla por correo», con
  GI-33-5783-2026. Antes de enviar, el texto debe decir «Valor glosado: $ 1.044.018. Valor
  aceptado: $ 12.940.».
- Grabar el papel de esa factura en el juego dorado con `--salida` (regla del 26-10).
- La pantalla decía «Contrato vigente» para los dos contratos de SALUD MIA, que según el
  motor vencieron el 31-05-2026. Ningún escrito cita contrato. Sin revisar.

#### LO QUE SIGUE

- Ver la ficha de la HUS0000577180 después del autodespliegue: debe decir Aceptado
  $ 12.940 y «RE9801 · RE9901».

#### CHANGELOG

- `app/services/bandeja_glosas.py`:
  - `codigo_de_los_conceptos()` (nueva);
  - `ficha()` usa el papel de la glosa del libro cuando tiene conceptos contestados.
- `app/services/respuesta_del_concepto.py`: `valores_del_papel(..., papel=)` recibe el papel
  ya calculado, para no calcularlo dos veces.
- `app/services/veredicto_guardado.py`: `leer()` devuelve `calificado_en` con su zona.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: «Los valores» de la ficha.
- `tests/test_services/test_la_ficha_dice_lo_de_los_conceptos.py`: nuevo.
