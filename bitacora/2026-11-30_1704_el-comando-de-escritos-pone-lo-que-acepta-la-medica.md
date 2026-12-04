### El comando de escritos pone también lo que acepta la médica en una CL (30-11)

**Qué pidió Yesid.** «Haz esta tarea aquí: “Que el comando de escritos ponga lo que acepta
la médica”». La tarea la propuso Claude con la HUS0000577180 (SALUD MIA). En el CL0701, la
médica acepta $ 12.940 en el trámite de DGH N.º 197736.

**Qué pasaba.** El comando `tools/pegar_escritos_en_el_motor.py` (PR #1330, del mismo día)
no tocaba la glosa que aceptó plata, porque el escrito del archivo es de defensa. Pero en
una CL va la respuesta de la médica tal cual, también cuando acepta una parte (MG-26), y
MG-25 pide que antes se haga en el motor «◐ Aceptar parcial» por ese valor. Hecho eso, la
glosa tiene plata aceptada y el comando no la tocaba. El texto de la médica había que
pegarlo a mano, que es lo que MG-31 quiere evitar.

**Qué se hizo.** En el archivo, el escrito de la médica lleva «valor_aceptado» (por ejemplo
`"valor_aceptado": 12940`).
- Solo en una CL. En otro código, el comando no lee el archivo y dice por qué: desde el
  motor no se acepta nada (MG-25).
- Entra solo donde el motor ya tiene ese mismo valor aceptado. Si no lo tiene, no lo toca y
  dice: «Primero «◐ Aceptar parcial» por $12.940 en ese concepto y analícelo; después
  vuelva a correr esto». Así el PDF no sale con un texto que acepta plata y $ 0 aceptado
  debajo.
- En un grupo de varios renglones con el mismo escrito, todos deben estar aceptados del
  todo. Una aceptación parcial no pasa a los renglones gemelos: el motor ya lo frenaba en
  «Analizar todos», y el comando habría guardado el primero y parado con un error en la
  mitad.
- El escrito de defensa sigue igual: no toca lo que aceptó plata. Ahora el aviso dice que,
  si es la respuesta de la médica, el archivo debe traer «valor_aceptado».
- La plata se lee y se muestra con el lector único (`tools/_dinero.py`). Ese lector
  entiende también «doce mil».

**Pruebas.** 12 nuevas en `tests/test_tools/test_pegar_escritos_en_el_motor.py`, con una
factura inventada.
- Con el comando de antes fallaban las 12. Con el nuevo pasan las 32 del archivo.
- Pasan también los vigilantes del lector único de pesos y de los errores tragados, y las
  pruebas de «Corregir a mano», de los gemelos y del freno de MG-25.

**Lo que no se probó con un caso real.** El CL0701 de la HUS0000577180 lo pone Yesid hoy
con la copia suelta de Descargas (`poner_escritos_a_mano.py`), que hace la misma revisión
por la página. Este comando todavía no se ha corrido con una CL de verdad.

#### PENDIENTE

- El primer caso real de una CL con este comando. Sirve el ensayo sin `--aplicar` de la
  próxima factura con una CL que acepte la médica, o el de la HUS0000577180 después de
  poner el CL0701: ese debe decir «nada que hacer».

#### LO QUE SIGUE

- Nada más de este frente.

#### CHANGELOG

- `tools/pegar_escritos_en_el_motor.py`:
  - `_lo_que_acepta_la_medica()` lee «valor_aceptado» (solo CL y mayor que cero);
  - `_lo_que_falta_para_aceptar()` revisa el grupo: la suma de lo aceptado igual al valor
    del archivo y, con varios renglones, todos aceptados del todo
    (`respuesta_del_concepto._acepta_todo`);
  - `_por_que_no(glosa, acepta)` y `los_grupos(..., valor_aceptado)` lo usan;
  - el uso, en la cabecera del archivo.
- `tests/test_tools/test_pegar_escritos_en_el_motor.py`: `TestLoQueAceptaLaMedica` (7) y
  `TestElArchivoConLoQueAcepta` (5).
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-31, *lo propuso Claude*.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: «✍ Corregir a mano» dice lo de la médica.
