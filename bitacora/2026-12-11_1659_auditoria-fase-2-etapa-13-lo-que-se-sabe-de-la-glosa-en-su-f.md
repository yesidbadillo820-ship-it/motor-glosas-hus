### Auditoría, Fase 2, etapa 13: lo que se sabe de la glosa, en su función (10-12)

Sigue la orden de Yesid del 10-12: «trabaja dia y noche sin parar que los PR los hago yo …
completame todo a mas tarde el sabado a las 6: pm». Es la etapa 13 de partir `analizar`
sin cambiar lo que hace (Fase 2 de su auditoría). Sale de la rama de la etapa 12.

Lo que se hizo:

- **La etapa 13.** Los 64 renglones entre la etapa 3 y la etapa 9: el tipo de glosa, la extemporaneidad, la etapa procesal y la ratificación, los soportes (y su aviso), la urgencia, la tarifa, la entidad y el contrato. Se mudó tal cual a `GlosaService._lo_que_se_sabe_de_la_glosa`, con sus comentarios
  y en el mismo orden. Comparado con el original: idéntico. `analizar` pasa de
  607 a 565 renglones.
- **Las trampas.** Entran 7 valores y salen 10. Después de esta etapa, a `analizar` no le queda ni una regla. Detalle en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección
  3s.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó. La etapa entró en
  `tests/el_analisis.py`, y las 47 que leen el texto del motor pasan.
- **Los daños a propósito:** Se dañó a propósito, uno por uno, una muestra de 4 de los 7 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 4 de 4: cada daño hizo fallar al menos una prueba que ya existía, y después el archivo volvió a quedar como estaba.
- **La batería completa:** La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 22 min 35 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,47 % (el piso de la Fase 1.3 sigue en 88,10 %).

#### PENDIENTE

- Las etapas que siguen, hasta la 14, ya mudadas en ramas locales: a cada una le falta su
  batería, sus textos y su PR.

#### LO QUE SIGUE

- La etapa 14: `analizar` como coordinador.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_lo_que_se_sabe_de_la_glosa` (la etapa 13). `analizar` la llama en
  el mismo punto.
- `tests/el_analisis.py`: la etapa 13 en `ETAPAS_DE_ANALIZAR`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3s.
- `PROYECTO.md`: la Fase 2 con la etapa 13.
