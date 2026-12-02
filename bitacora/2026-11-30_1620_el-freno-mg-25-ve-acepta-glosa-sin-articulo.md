### El freno de MG-25 ve «ACEPTA GLOSA», sin el artículo (30-11)

**Qué pidió Yesid.** «Haz esta tarea aquí: “Que el freno MG-25 vea 'ACEPTA GLOSA' sin
artículo”». La tarea la propuso Claude al revisar la CL0701 de la HUS0000577180.

**Qué pasaba.** Desde el motor no se acepta nada (MG-25). Lo que acepta la médica en una
CL va tal cual, pero con «Valor aceptado» puesto en el motor. Si un escrito acepta plata y
nadie escribió ese valor, el freno lo deja NO LISTO.
- El freno pedía «ACEPTA **LA** GLOSA».
- La médica escribe en DGH «ESE HUS ACEPTA GLOSA $ 12.940…», sin el artículo, y el
  freno no lo veía.
- Pegado en el motor sin hacer antes «Aceptar parcial», el escrito quedaba LISTO. El PDF
  salía con RE9901 y $ 0 aceptado debajo de un texto que acepta $ 12.940.

**Qué se hizo.** El freno ve «ACEPTA GLOSA» con el artículo o sin él, también «SE ACEPTA
GLOSA».
- No cuenta «ESE HUS NO ACEPTA GLOSA», ni «LA ENTIDAD ACEPTA GLOSA», ni «ACEPTA GLOSAS».
- Corre solo donde corría: en el análisis cuando se defiende, y en «Corregir a mano» sin
  valor aceptado.
- Las actas de conciliación, que escriben igual («ESE HUS ACEPTA GLOSA PARCIAL POR EL
  VALOR DE…»), no pasan por él.

**Pruebas.** El archivo es `tests/test_services/test_el_freno_mg25_ve_acepta_glosa.py`, con
13 pruebas.
- Con el motor de antes fallaban 6: las cinco formas sin artículo y el texto de la médica
  en «Corregir a mano».
- Medido contra los 29 papeles largos del juego dorado, el freno nuevo no marca ninguno que
  el viejo no marcara.
- Pasan también las 264 pruebas del freno, de «Corregir a mano» y de MG-25.

Quedó anotado en MG-25 como aplicación de Claude, no como decisión nueva.

#### PENDIENTE

- Nada de este frente.

#### LO QUE SIGUE

- Nada de este frente.

#### CHANGELOG

- `app/services/glosa_service.py`: `_RE_EL_HOSPITAL_ACEPTA` con `(?:LA\s+)?GLOSA\b` en las dos
  formas («EL HOSPITAL ACEPTA…» y «SE ACEPTA…»).
- `tests/test_services/test_el_freno_mg25_ve_acepta_glosa.py`: nuevo.
- `docs/DECISIONES_DEL_AUDITOR.md`: la nota del 30-11 en MG-25.
