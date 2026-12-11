### Auditoría, Fase 2, etapa 6: las redes del final de analizar, en su función (10-12)

Sigue la orden de Yesid del 10-12: «trabaja dia y noche sin parar que los PR los hago yo …
completame todo a mas tarde el sabado a las 6: pm». Es la etapa 6 de partir `analizar`
sin cambiar lo que hace (Fase 2 de su auditoría). Sale de la rama de la etapa 5.

Lo que se hizo:

- **La etapa 6.** Los 1.310 renglones entre el letrero de la entidad corregida y la etapa 5: las redes que trabajan sobre el escrito ya escrito (los avisos de conceptos sin responder, cláusulas citadas, la glosa que supera lo facturado, la contradictoria, la anterior a la factura, la doble glosa, la tarifa, el plan de beneficios, la dosis, la cifra SOAT y la devolución) y los retoques del texto final, del (1) al (5). Se mudó tal cual a `GlosaService._las_redes_del_final`, con sus comentarios
  y en el mismo orden. Comparado con el original: idéntico. `analizar` pasa de
  8.771 a 7.521 renglones.
- **Las trampas.** Lleva un `await` (por eso la etapa es `async`) y leía 23 nombres con `locals().get`; los 12 que algún camino no crea se pasan igual, con `locals().get`. Detalle en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección
  3l.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó. La etapa entró en
  `tests/el_analisis.py`, y las 47 que leen el texto del motor pasan.
- **Los daños a propósito:** Se dañó a propósito, uno por uno, una muestra de 8 de los 46 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 6 de 8. No notó `_primer_dia`, `texto_ia`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- **La batería completa:** La batería completa, VERDE: 39.496 pruebas pasan y 112 se saltan, en 30 min 20 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,14 % (el piso de la Fase 1.3 sigue en 87,80 %).

#### PENDIENTE

- Las etapas que siguen, hasta la 14, ya mudadas en ramas locales: a cada una le falta su
  batería, sus textos y su PR.

#### LO QUE SIGUE

- La etapa 7: la revisión de las citas.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_las_redes_del_final` (la etapa 6). `analizar` la llama en
  el mismo punto.
- `tests/el_analisis.py`: la etapa 6 en `ETAPAS_DE_ANALIZAR`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3l.
- `PROYECTO.md`: la Fase 2 con la etapa 6.
