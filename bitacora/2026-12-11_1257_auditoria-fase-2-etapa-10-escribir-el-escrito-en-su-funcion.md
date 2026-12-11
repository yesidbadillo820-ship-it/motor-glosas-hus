### Auditoría, Fase 2, etapa 10: escribir el escrito, en su función (10-12)

Sigue la orden de Yesid del 10-12: «trabaja dia y noche sin parar que los PR los hago yo …
completame todo a mas tarde el sabado a las 6: pm». Es la etapa 10 de partir `analizar`
sin cambiar lo que hace (Fase 2 de su auditoría). Sale de la rama de la etapa 9.

Lo que se hizo:

- **La etapa 10.** La cadena `if argumento_fijo: … elif usa_plantilla: … else:` (274 renglones), con la llamada al camino de la IA adentro: donde se escribe el escrito por el camino elegido. Se mudó tal cual a `GlosaService._escribir_el_escrito`, con sus comentarios
  y en el mismo orden. Comparado con el original: idéntico. `analizar` pasa de
  1.109 a 979 renglones.
- **Las trampas.** Entran 59 valores (4 como `_NO_EXISTE` cuando ese camino no los crea) y salen 48 (32 solo en algunos caminos). Detalle en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección
  3p.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó. La etapa entró en
  `tests/el_analisis.py`, y las 47 que leen el texto del motor pasan.
- **Los daños a propósito:** Se dañó a propósito, uno por uno, una muestra de 4 de los 59 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 2 de 4. No notó `cada_codigo_con_su_seccion`, `rec`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- **La batería completa:** La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 23 min 5 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,45 %, y el piso de la Fase 1.3 subió de 88,00 % a 88,10 %.

#### PENDIENTE

- Las etapas que siguen, hasta la 14, ya mudadas en ramas locales: a cada una le falta su
  batería, sus textos y su PR.

#### LO QUE SIGUE

- La etapa 11: lo de después de escribir.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_escribir_el_escrito` (la etapa 10). `analizar` la llama en
  el mismo punto.
- `tests/el_analisis.py`: la etapa 10 en `ETAPAS_DE_ANALIZAR`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3p.
- `PROYECTO.md`: la Fase 2 con la etapa 10.
