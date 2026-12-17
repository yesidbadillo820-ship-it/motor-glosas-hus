### Auditoría, Fase 2, etapa 9: elegir el camino del escrito, en su función (10-12)

Sigue la orden de Yesid del 10-12: «trabaja dia y noche sin parar que los PR los hago yo …
completame todo a mas tarde el sabado a las 6: pm». Es la etapa 9 de partir `analizar`
sin cambiar lo que hace (Fase 2 de su auditoría). Sale de la rama de la etapa 8.

Lo que se hizo:

- **La etapa 9.** Los 708 renglones que deciden el camino: el texto fijo de cada caso, la plantilla o la IA, y lo que cada camino necesita (el CUPS verificado, si se abstiene, el párrafo de citas, las ubicaciones y las correcciones previas). Se mudó tal cual a `GlosaService._elegir_el_camino`, con sus comentarios
  y en el mismo orden. Comparado con el original: idéntico. `analizar` pasa de
  1.750 a 1.109 renglones.
- **Las trampas.** Entran 23 valores y salen 31 (7 solo en algunos caminos: `analizar` guarda solo los que existen). Detalle en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección
  3o.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó. La etapa entró en
  `tests/el_analisis.py`, y las 47 que leen el texto del motor pasan.
- **Los daños a propósito:** Se dañó a propósito, uno por uno, una muestra de 4 de los 23 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 4 de 4: cada daño hizo fallar al menos una prueba que ya existía, y después el archivo volvió a quedar como estaba.
- **La batería completa:** La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 28 min 49 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,35 % (el piso de la Fase 1.3 sigue en 88,00 %).

#### PENDIENTE

- Las etapas que siguen, hasta la 14, ya mudadas en ramas locales: a cada una le falta su
  batería, sus textos y su PR.

#### LO QUE SIGUE

- La etapa 10: escribir el escrito.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_elegir_el_camino` (la etapa 9). `analizar` la llama en
  el mismo punto.
- `tests/el_analisis.py`: la etapa 9 en `ETAPAS_DE_ANALIZAR`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3o.
- `PROYECTO.md`: la Fase 2 con la etapa 9.
