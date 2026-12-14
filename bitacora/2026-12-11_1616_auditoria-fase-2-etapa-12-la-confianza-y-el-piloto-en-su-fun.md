### Auditoría, Fase 2, etapa 12: la confianza y el piloto, en su función (10-12)

Sigue la orden de Yesid del 10-12: «trabaja dia y noche sin parar que los PR los hago yo …
completame todo a mas tarde el sabado a las 6: pm». Es la etapa 12 de partir `analizar`
sin cambiar lo que hace (Fase 2 de su auditoría). Sale de la rama de la etapa 11.

Lo que se hizo:

- **La etapa 12.** Los 128 renglones entre la revisión de las citas y las redes del final: la confianza, el piloto automático, el ajuste del porcentaje por la evidencia y el letrero de la entidad corregida. Se mudó tal cual a `GlosaService._la_confianza_y_el_piloto`, con sus comentarios
  y en el mismo orden. Comparado con el original: idéntico. `analizar` pasa de
  709 a 607 renglones.
- **Las trampas.** Entran 17 valores (6 como `_NO_EXISTE` cuando ese camino no los crea) y salen 4. El letrero sigue después del ajuste del porcentaje y antes del resultado. Detalle en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección
  3r.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó. La etapa entró en
  `tests/el_analisis.py`, y las 47 que leen el texto del motor pasan.
- **Los daños a propósito:** Se dañó a propósito, uno por uno, una muestra de 4 de los 17 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 0 de 4. No notó `_e`, `_val_fact_str`, `_val_pact_str`, `_vf`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- **La batería completa:** La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 24 min 5 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,45 % (el piso de la Fase 1.3 sigue en 88,10 %).

#### PENDIENTE

- Las etapas que siguen, hasta la 14, ya mudadas en ramas locales: a cada una le falta su
  batería, sus textos y su PR.

#### LO QUE SIGUE

- La etapa 13: lo que se sabe de la glosa.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_la_confianza_y_el_piloto` (la etapa 12). `analizar` la llama en
  el mismo punto.
- `tests/el_analisis.py`: la etapa 12 en `ETAPAS_DE_ANALIZAR`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3r.
- `PROYECTO.md`: la Fase 2 con la etapa 12.
