### El grabador y el juego dorado aceptan la respuesta de la médica (01-12)

**Qué pidió Yesid.** Con la HUS0000577180 (SALUD MIA) ya radicada por correo: «ya lo hice
entoces que sigue?». Lo que seguía era grabar el papel en el juego dorado (regla del
26-10: cada caso real se graba, una vez y para siempre).

**Lo que se encontró antes de grabar.** Ni el grabador ni el juego dorado contemplaban un
papel que acepta plata. En la HUS0000577180, la hoja del CL0701 es la respuesta de la
médica tal cual (MG-26): «ESE HUS ACEPTA GLOSA $ 12.940…», con RE9801 y sin pedir el
levantamiento.
- **El grabador** (`tools/grabar_caso_real.py`) solo guardaba las hojas con «ESE HUS NO
  ACEPTA». La del CL0701 se habría saltado sin decir nada, y el caso habría quedado
  grabado sin ella.
- **El juego dorado** (`tests/golden/evaluador.py`) le exigía a todo papel «ESE HUS NO
  ACEPTA» y que pidiera el levantamiento. Grabada, esa hoja habría puesto la batería en
  ROJO como si fuera un defecto, y no lo es.

**Qué se hizo.**
- El grabador guarda también las hojas que arrancan con «ESE HUS ACEPTA». La portada
  sigue sin guardarse.
- En el juego dorado, un papel con RE9801 o RE9701:
  - debe arrancar con «ESE HUS ACEPTA»;
  - no tiene que pedir el levantamiento;
  - **debe ser de una CL**. Desde el motor no se acepta nada (MG-25), y un papel que acepte
    en otra causal sale como defecto. Ese control no existía.
- Los 22 papeles grabados hasta hoy son todos RE9901, y se revisan igual que antes.

**Pruebas.** 7 nuevas en
`tests/test_tools/test_el_grabador_guarda_lo_que_acepta_la_medica.py`, con un PDF inventado
de dos hojas.
- Con el código de antes fallaban 4, las del comportamiento nuevo. Las 3 que pasaban
  cuidan que lo de siempre no cambie.
- Pasan las 322 del juego dorado y del grabador que ya existían.

#### PENDIENTE

- Grabar el papel de la HUS0000577180. Yesid sube aquí el «PDF radicable» de la ficha de
  la Bandeja, se graba con el grabador ya arreglado, sin el nombre de la paciente, y entra
  al juego.

#### LO QUE SIGUE

- Nada más de este frente.

#### CHANGELOG

- `tools/grabar_caso_real.py`: `_ARRANQUE` acepta «ESE HUS (NO) ACEPTA».
- `tests/golden/evaluador.py`: `_CODIGOS_QUE_ACEPTAN`; en `_evaluar_papel_real`, el arranque
  según el código, `acepta_solo_en_pertinencia` y `pide_el_levantamiento` solo en las
  defensas.
- `tests/test_tools/test_el_grabador_guarda_lo_que_acepta_la_medica.py`: nuevo.
