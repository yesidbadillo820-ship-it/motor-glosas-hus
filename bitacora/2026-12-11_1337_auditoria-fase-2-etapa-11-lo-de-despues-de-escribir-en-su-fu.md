### Auditoría, Fase 2, etapa 11: lo de después de escribir, en su función (10-12)

Sigue la orden de Yesid del 10-12: «trabaja dia y noche sin parar que los PR los hago yo …
completame todo a mas tarde el sabado a las 6: pm». Es la etapa 11 de partir `analizar`
sin cambiar lo que hace (Fase 2 de su auditoría). Sale de la rama de la etapa 10.

Lo que se hizo:

- **La etapa 11.** Los 328 renglones que siguen al escrito: el porcentaje, la auditoría previa, la respuesta de varios códigos y los documentos que el hospital dice haber recibido. Se mudó tal cual a `GlosaService._despues_de_escribir`, con sus comentarios
  y en el mismo orden. Comparado con el original: idéntico. `analizar` pasa de
  979 a 709 renglones.
- **Las trampas.** Entran 39 valores (10 que solo crea el camino de la IA, como `_NO_EXISTE` cuando no existen) y salen 10 (4 solo en algunos caminos). Detalle en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección
  3q.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó. La etapa entró en
  `tests/el_analisis.py`, y las 47 que leen el texto del motor pasan.
- **Los daños a propósito:** Se dañó a propósito, uno por uno, una muestra de 4 de los 39 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 3 de 4. No notó `servicio_ia`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- **La batería completa:** La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 23 min 40 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,42 % (el piso de la Fase 1.3 sigue en 88,10 %).

#### PENDIENTE

- Las etapas que siguen, hasta la 14, ya mudadas en ramas locales: a cada una le falta su
  batería, sus textos y su PR.

#### LO QUE SIGUE

- La etapa 12: la confianza y el piloto.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_despues_de_escribir` (la etapa 11). `analizar` la llama en
  el mismo punto.
- `tests/el_analisis.py`: la etapa 11 en `ETAPAS_DE_ANALIZAR`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3q.
- `PROYECTO.md`: la Fase 2 con la etapa 11.
