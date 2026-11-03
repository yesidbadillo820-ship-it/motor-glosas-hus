### El escrito vuelve con su formato en la ficha (30-10)

**Qué pasó.** Con el PR #1046 fusionado, Yesid mandó dos fotos de la ficha de
la bandeja: «se daño el escrito vea comos sale todo feo».

En ese PR el escrito había pasado a párrafos de texto, para arreglar el
punto (4) del mismo día («"El escrito" aparece vacío»). En texto, la tabla de
arriba del escrito quedaba partida renglón por renglón: «CÓDIGO GLOSA /
VALOR OBJETADO / CÓDIGO RESPUESTA / TA0801 / $ 16.600 / RE9901…». Lo dañó el
cambio de Claude.

**Lo que se hizo.**
- **El escrito va otra vez con su formato:** la tabla de colores, el recuadro
  de la argumentación y la nota de abajo. Va en su marco, como antes.
- **Se queda lo que sí arreglaba el punto (4).** El motor manda el escrito
  guardado: el de la glosa; si está vacío, el de sus conceptos; si tampoco,
  su última versión. La ficha dice cuál es.
- **El marco toma el alto del escrito,** entre 420 y 900 píxeles. Antes era
  siempre de 420 y había que bajar dentro de él.
- **Lo que traiga el escrito no corre:** el marco no deja correr programas.

**Cómo se probó.**
- Prueba nueva en `test_la_bandeja_nueva_no_quita_botones.py`:
  - el escrito va en su marco y no en párrafos;
  - el marco no deja correr programas.
- Foto con el motor de prueba y un escrito inventado con el formato del motor
  (`glosa_service`): la tabla y la argumentación se ven como en Analizar.

#### PENDIENTE
- Que Yesid vea la foto (PN-03), y el caso real en el PC: una ficha con
  escrito, después del autodespliegue.

#### LO QUE SIGUE
- Lo que diga Yesid, y las preguntas abiertas (P-153 a P-159).

#### CHANGELOG
- `static/v2/v2-bandeja.js`: el escrito en `<iframe sandbox="allow-same-origin">`
  con `srcdoc`, el escrito guardado que manda el motor y el alto medido al
  cargar.
- `static/v2/v2.css`: `.v2-escrito` vuelve a ser el marco.
- `app/services/bandeja_glosas.py`: el comentario de `parrafos_del_escrito`
  (ahora solo dice si hay texto).
- `docs/DECISIONES_DEL_AUDITOR.md`: la nota en PN-22.
- `tests/test_frontend/test_la_bandeja_nueva_no_quita_botones.py`: la prueba
  nueva.
