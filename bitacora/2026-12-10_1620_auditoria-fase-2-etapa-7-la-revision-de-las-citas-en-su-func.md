### Auditoría, Fase 2, etapa 7: la revisión de las citas, en su función (10-12)

Sigue la orden de Yesid del 10-12: «trabaja dia y noche sin parar que los PR los hago yo …
completame todo a mas tarde el sabado a las 6: pm». Es la etapa 7 de partir `analizar`
sin cambiar lo que hace (Fase 2 de su auditoría). Sale de la rama de la etapa 6.

Lo que se hizo:

- **La etapa 7.** El `try` de la revisión de las citas, un solo bloque de 1.891 renglones: revisa cada cita del escrito y corrige o quita lo que no tiene respaldo (la cláusula, el contrato inventado o ajeno, el periodo inventado, los signos vacíos, lo que contradice la ficha del contrato y la cifra SOAT cambiada). Se mudó tal cual a `GlosaService._la_revision_de_las_citas`, con sus comentarios
  y en el mismo orden. Comparado con el original: idéntico. `analizar` pasa de
  7.521 a 5.695 renglones.
- **Las trampas.** Entran 50 valores. Tres que algún camino no crea (`_clausulas_contrato`, `_val_fact_str` y `_val_pact_str`) van como `_NO_EXISTE` y la etapa los borra antes de empezar: así la red del valor inventado se sigue saltando igual en el camino del texto fijo. Detalle en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección
  3m.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó. La etapa entró en
  `tests/el_analisis.py`, y las 47 que leen el texto del motor pasan.
- **Los daños a propósito:** Se dañó a propósito, uno por uno, una muestra de 8 de los 50 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 5 de 8. No notó `_val_fact_str`, `_val_pact_str`, `_texto_revisado`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- **La batería completa:** La batería completa, VERDE: 39.496 pruebas pasan y 112 se saltan, en 27 min 58 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,19 % (el piso de la Fase 1.3 sigue en 87,80 %).

#### PENDIENTE

- Las etapas que siguen, hasta la 14, ya mudadas en ramas locales: a cada una le falta su
  batería, sus textos y su PR.

#### LO QUE SIGUE

- La etapa 8: el camino de la IA.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_la_revision_de_las_citas` (la etapa 7). `analizar` la llama en
  el mismo punto.
- `tests/el_analisis.py`: la etapa 7 en `ETAPAS_DE_ANALIZAR`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3m.
- `PROYECTO.md`: la Fase 2 con la etapa 7.
